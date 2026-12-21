"""A live conversation (Gemini Live API): what E2 hears goes to Gemini as it happens, and the answer plays as it arrives.

E2's microphone sits next to his speaker and hears his own voice far louder than a person's, so while he talks Gemini is
sent silence. To cut in, say the wake word: the wake-word module listens by itself. If the live connection cannot be
made, the caller falls back to the turn-by-turn way (record, send, answer)."""
import base64
import json
import queue
import subprocess
import threading
import time
from . import config, gemini
from .brain import STOCK_REFUSAL, written

_STR = lambda *values: dict({"type": "STRING"}, **({"enum": list(values)} if values else {}))
MOVES = {"wave": ["wave"], "look_left": ["glance_left"], "look_right": ["glance_right"], "look_up": ["look_up"],
         "look_down": ["look_down"], "look_left_and_right": ["glance_left", "glance_right"],
         "little_step": ["step"]}


def _tool(name, description, **properties):
    fn = {"name": name, "description": description}
    if properties:
        fn["parameters"] = {"type": "OBJECT", "properties": properties, "required": list(properties)}
    return fn


TOOLS = [{"functionDeclarations": [
    _tool("move", "Move your body because someone asked you to look somewhere, wave, take a step, walk or come closer.", what=_STR(*MOVES)),
    _tool("take_photo", "Take a photo or screenshot of what you see, when asked."),
    _tool("remember", "Save one short fact about Iwan because he asked you to remember it.", fact=_STR()),
    _tool("presenting", "Turn presenting mode on (quiet and short, for a talk or a customer) or off (playtime), when asked.", on={"type": "BOOLEAN"}),
    _tool("end_chat", "End the conversation when the person says goodbye or that is all."),
]}]


def setup_message(system_prompt):
    """The first message of a session. tools/qa_robot.py uses it too, so the test talks the way E2 does."""
    return {"setup": {
        "model": "models/" + config.LIVE_MODEL,
        "generationConfig": {"responseModalities": ["AUDIO"],
                             "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": config.TTS_VOICE}}}},
        "systemInstruction": {"parts": [{"text": system_prompt + "\nSound like " + config.TTS_STYLE + "."}]},
        "tools": TOOLS + ([{"googleSearch": {}}] if config.SEARCH_ENABLED else []),   # Google is his brain
        "inputAudioTranscription": {}, "outputAudioTranscription": {},
        "contextWindowCompression": {"slidingWindow": {}},          # without it a session with pictures ends after 2 minutes
        "realtimeInputConfig": {"automaticActivityDetection": {"silenceDurationMs": config.LIVE_SILENCE_MS}},
    }}


def audio_message(pcm):
    return {"realtimeInput": {"audio": {"data": base64.b64encode(pcm).decode(), "mimeType": "audio/pcm;rate=16000"}}}


def open_socket():
    from websockets.sync.client import connect
    return connect(config.LIVE_URL + "?key=" + gemini._key(), open_timeout=8, max_size=2 ** 24)


class Player:
    """Plays the answer in its own thread, so hearing from Gemini is never blocked by the speaker."""
    def __init__(self, voice, on_start):
        self.voice, self.on_start = voice, on_start
        self.q = queue.Queue()
        self.busy = False           # sound is playing or waiting to play
        self.ended = 0.0            # when the last sentence finished
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def add(self, pcm):
        self.busy = True
        self.q.put(pcm)

    def end_turn(self):
        self.q.put(None)

    def stop(self):
        """Cut the sentence off now."""
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break
        self.voice.shut_up()
        self.q.put(None)

    def close(self):
        self.stop()
        self.q.put("close")
        self.thread.join(timeout=5)

    def _pieces(self, first):
        yield first
        while True:
            piece = self.q.get()
            if piece is None or piece == "close":
                return
            yield piece

    def _run(self):
        while True:
            first = self.q.get()
            if first == "close":
                return
            if first is None:
                self.busy = False
                continue
            self.voice.speaking = True
            try:
                self.on_start(True)
                self.voice._play_pcm(self._pieces(first), config.TTS_RATE)
            finally:
                self.voice.speaking = False
                self.on_start(False)
                self.ended = time.monotonic()
                self.busy = not self.q.empty()


class Live:
    def __init__(self, tony, open_ws=open_socket, clock=time.monotonic):
        self.tony, self.open_ws, self.clock = tony, open_ws, clock
        self.ws = None
        self.done = threading.Event()
        self.send_lock = threading.Lock()
        self.heard, self.said = "", ""
        self.asked = ""                  # what was heard this turn, already written down
        self.restarts = 0
        self.lines = []                  # (who, text) of this conversation, for the memory of it
        self.moving = False              # this turn has its own movement, so no talking movement on top
        self.dropping = False            # he was cut off: ignore the rest of that answer
        self.last_activity = clock()
        self.player = None

    # ---------- the session ----------
    def run(self):
        """Returns False if the live connection could not be made, True once the conversation is over."""
        try:
            self.ws = self.open_ws()
            self.send(setup_message(self.tony.brain.system_prompt()))
            if "setupComplete" not in json.loads(self.ws.recv(timeout=8)):
                raise RuntimeError("no setupComplete")
        except Exception as e:
            self.tony.event("error", "live voice unavailable: %s" % str(e)[:160])
            self._close()
            return False
        self.player = Player(self.tony.voice, self._on_sound)
        mic = threading.Thread(target=self._microphone, daemon=True)
        mic.start()
        self.tony.your_turn()                       # connected and listening
        threading.Thread(target=self._attend, daemon=True).start()
        try:
            self._receive()
        except Exception as e:
            self.tony.event("error", "live voice stopped: %s: %s" % (type(e).__name__, str(e)[:160]))
        finally:
            self.done.set()
            self.tony.stop_thinking()
            self._finish_turn()
            self.player.close()
            self._close()
            mic.join(timeout=3)
        return True

    def send(self, message):
        with self.send_lock:
            self.ws.send(json.dumps(message))

    def _close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass

    def _idle_limit(self):
        return config.PRESENTING_FOLLOWUP_SECONDS if self.tony.presenting else config.CONVERSATION_FOLLOWUP_SECONDS

    def _receive(self):
        started = self.clock()
        while not (self.done.is_set() or self.tony.quit.is_set() or self.tony.shutting_down):
            now = self.clock()
            if now - started > config.LIVE_MAX_SECONDS:
                return
            if self.player.busy:
                self.last_activity = now
                if self.tony.voice.heard_wake_word():
                    self.tony.event("wake", "cut in with the wake word")
                    self.dropping = True
                    self.player.stop()
            elif now - self.last_activity > self._idle_limit():
                self.tony.event("listen", "Quiet, so I closed the conversation. Say the wake word to start again.")
                return
            try:
                raw = self.ws.recv(timeout=0.1)
            except TimeoutError:
                continue
            if self.handle(json.loads(raw)) is False:
                return

    # ---------- what Gemini sends ----------
    def handle(self, message):
        """One message from Gemini. Returns False when the conversation is over."""
        if "goAway" in message:
            return False
        answer = message.get("serverContent", {})
        if "toolCall" in message or "modelTurn" in answer or "outputTranscription" in answer:
            self._show_heard()                  # as he starts to answer, so the app shows it while he talks
        for call in message.get("toolCall", {}).get("functionCalls", []):
            result = self.call_tool(call.get("name"), call.get("args") or {})
            self.send({"toolResponse": {"functionResponses": [{"id": call.get("id"), "name": call.get("name"), "response": {"output": result}}]}})
            self.last_activity = self.clock()
        content = message.get("serverContent", {})
        piece = content.get("inputTranscription", {}).get("text", "")
        if piece:
            self.heard += piece
            self.last_activity = self.clock()
            self.tony.state = "thinking"
            self.tony.start_thinking()
            if self.tony.brain.classify(self.heard)[0] == "stop":          # acted on at once, not at the end of the turn
                self.tony.event("heard", self.heard.strip()); self.heard = ""
                self.tony.emergency_stop("said stop")
                return False
        self.said += content.get("outputTranscription", {}).get("text", "")
        if STOCK_REFUSAL.search(self.said):
            return self._start_again()
        for part in content.get("modelTurn", {}).get("parts", []):
            data = part.get("inlineData", {}).get("data")
            if data and not self.dropping and not self.tony.voice.muted:
                self.last_activity = self.clock()
                self.player.add(gemini._shape(base64.b64decode(data)))
        if content.get("interrupted"):
            self.player.stop()
        if content.get("turnComplete"):
            self.player.end_turn()
            self._finish_turn()
            self.dropping = False
            self.last_activity = self.clock()
            if self.done.is_set():                                         # end_chat: let the goodbye play out first
                end = self.clock() + 8
                while self.player.busy and self.clock() < end:
                    time.sleep(0.1)
                if not self.tony.presenting:
                    self.tony.gestures(["wave"])                           # goodbye
                return False
        return True

    def _show_heard(self):
        heard, self.heard = self.heard.strip(), ""
        if heard:
            self.asked = (self.asked + " " + heard).strip()
            self.tony.last_heard = heard
            self.tony.event("heard", heard)
            self.lines.append(("grown-up", heard))

    def _start_again(self):
        """A stock refusal: cut it off, open a fresh session and ask the same thing again. Not for ever."""
        self.player.stop()
        self.said, asked = "", self.asked
        self.restarts += 1
        self.tony.event("listen", "Gemini would not answer, so I started the conversation again.")
        if self.restarts > 2:
            return False
        so_far = "".join("\n%s: %s" % line for line in self.lines[-6:])
        ws = self.open_ws()
        ws.send(json.dumps(setup_message(self.tony.brain.system_prompt() + ("\nThis conversation so far:" + so_far if so_far else ""))))
        if "setupComplete" not in json.loads(ws.recv(timeout=8)):
            raise RuntimeError("no setupComplete")
        with self.send_lock:
            old, self.ws = self.ws, ws
        try:
            old.close()
        except Exception:
            pass
        if asked:
            self.send({"realtimeInput": {"text": asked}})
        self.last_activity = self.clock()
        return True

    def _finish_turn(self):
        """Write down what was said, and act on the few things that are not left to Gemini."""
        self._show_heard()
        asked, said = self.asked, written(self.said.strip())
        self.asked, self.said, self.moving = "", "", False
        if asked:
            self.tony.local_command(asked)
        if said:
            self.tony.last_said = said
            self.tony.event("said", "(muted) " + said if self.tony.voice.muted else said)
            self.lines.append(("E2", said))

    def call_tool(self, name, args):
        t = self.tony
        try:
            if name == "move" and args.get("what") in MOVES:
                self.moving = True
                threading.Thread(target=t.gestures, args=(MOVES[args["what"]],), daemon=True).start()
                return "You are doing it now."
            if name == "take_photo":
                return t.photo()
            if name == "remember":
                return t.keep_fact(str(args.get("fact", ""))[:200])
            if name == "presenting":
                t.set_presenting(bool(args.get("on")))
                return "Presenting mode is %s." % ("on: be quiet and short" if t.presenting else "off: playtime")
            if name == "end_chat":
                self.done.set()
                return "Say a tiny goodbye."
        except Exception as e:
            t.event("error", "%s failed: %s" % (name, e))
            return "That did not work."
        return "You cannot do that."

    # ---------- what E2 hears and does ----------
    def _on_sound(self, playing):
        self.tony.state = "speaking" if playing else "listening"
        if playing:
            self.tony.stop_thinking()
            self.tony.voice.flush_wake()
        if not (playing and self.moving):
            self.tony.move_with_speech(playing)
        if not playing and not self.done.is_set():
            self.tony.your_turn()

    def _attend(self):
        """While he listens, find your face and keep his face towards yours."""
        self.tony.find_person()
        while not self.done.wait(config.ATTEND_SECONDS):
            if not (self.player.busy or self.moving):
                self.tony.look_at_person()

    def _microphone(self):
        import numpy as np
        import sounddevice as sd
        block = 1600                                                       # a tenth of a second at 16 kHz
        next_frame = 0.0
        try:
            with sd.InputStream(samplerate=16000, channels=1, dtype="float32", device=config.AUDIO_DEVICE, blocksize=block) as stream:
                stream.read(int(16000 * config.ASR_SETTLE_SECONDS))        # drop the chime's tail
                while not self.done.is_set():
                    data = stream.read(block)[0][:, 0]
                    own_voice = self.player.busy or time.monotonic() - self.player.ended < config.LIVE_TAIL_SECONDS
                    if own_voice:
                        data = np.zeros_like(data)
                    self.send(audio_message((np.clip(data * config.LIVE_MIC_GAIN, -1, 1) * 32767).astype("int16").tobytes()))
                    if not own_voice and time.monotonic() >= next_frame:
                        next_frame = time.monotonic() + config.LIVE_FRAME_SECONDS
                        jpeg = self.tony.camera.jpeg()
                        if jpeg:
                            self.send({"realtimeInput": {"video": {"data": base64.b64encode(jpeg).decode(), "mimeType": "image/jpeg"}}})
        except Exception as e:
            if not self.done.is_set():
                self.tony.event("error", "microphone: %s" % str(e)[:160])
                self.done.set()
