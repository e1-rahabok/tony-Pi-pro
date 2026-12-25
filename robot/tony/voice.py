"""Listening and speaking. Wake word from the WonderEcho Pro module (vendor code imported, not copied), our own
recording and Gemini calls for the rest."""
import hashlib
import math
import itertools
import os
import subprocess
import sys
import threading
import time
from . import config, gemini, wakephrase

def sad_beeps(rate=24000):
    """A high note then a low one, twice. It needs no internet and no file."""
    out = bytearray()
    for _ in range(2):
        for hz in (660, 440):
            out += b"".join(int(7000 * math.sin(2 * math.pi * hz * i / rate)).to_bytes(2, "little", signed=True) for i in range(rate // 5))
        out += bytes(rate // 2)
    return bytes(out)

class Voice:
    def __init__(self):
        self.muted = False
        self.speaking = False
        self._aplay = None
        self._kws = None
        self.lock = threading.Lock()
        self.last_info = {}             # what the last listen() saw, for the log: result, loudest level, seconds spoken
        self.on_play = lambda playing: None   # told when the sound of a sentence starts and ends, so the body can move with it
        self.kws_lock = threading.Lock()      # the wake-word module is read by one thread at a time
        self.interrupted = False              # the last sentence was cut off with the wake word
        self.phrase = wakephrase.HeyE2()      # "Hey E2", heard in software while he waits

    # --- wake word ---
    def _open_kws(self):
        sys.path.append("/home/pi/large_models/speech_pkg")
        from speech import awake
        self._kws = awake.WonderEchoPro(config.WAKE_PORT)
        self._kws.start()

    def heard_wake_word(self):
        """A quick look, without waiting, for use while he is talking."""
        if self._kws is None:
            return False
        try:
            with self.kws_lock:
                return bool(self._kws.wakeup())
        except Exception as e:
            print("[voice] wake device problem: %s" % e, flush=True)
            return False

    def flush_wake(self):
        """Forget a wake word heard before now."""
        if self._kws is not None:
            try:
                with self.kws_lock:
                    self._kws.start()
            except Exception as e:
                print("[voice] wake device problem: %s" % e, flush=True)

    def _listen_for_interrupt(self, done):
        self.flush_wake()
        while not done.wait(0.05):
            if self.heard_wake_word():
                self.interrupted = True
                self.shut_up()
                return

    def wait_for_wake(self, timeout=1.0):
        """True if "Hello Hiwonder" or "Hey E2" was heard within timeout seconds. The microphone is free again when it returns True."""
        end = time.time() + timeout
        while time.time() < end:
            if self.phrase.heard(self.speaking):
                self.phrase.close()
                return True
            try:
                if self._kws is None:
                    self._open_kws()
                with self.kws_lock:
                    heard = self._kws.wakeup()
                if heard:
                    self.phrase.close()
                    return True
            except Exception as e:
                print("[voice] wake device problem, reopening: %s" % e, flush=True)
                self._kws = None
                time.sleep(1.0)
            time.sleep(0.05)
        return False

    # --- sound out ---
    def _play_pcm(self, pcm, rate):
        """pcm: the whole sound, or an iterator of pieces that are played as they arrive."""
        with self.lock:
            self._aplay = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(rate), "-c", "1"],
                                           stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
            p = self._aplay
        try:
            for piece in ([pcm] if isinstance(pcm, bytes) else pcm):
                p.stdin.write(piece); p.stdin.flush()
        except (BrokenPipeError, ValueError, OSError):
            pass                                  # shut_up() stopped the player
        except gemini.GeminiError as e:
            print("[TTS ERROR] stopped part way: %s" % e, flush=True)
        try:
            p.stdin.close()
        except (BrokenPipeError, ValueError, OSError):
            pass
        p.wait()

    def chime(self):
        import numpy as np
        t = np.linspace(0, 0.12, int(24000 * 0.12), endpoint=False)
        tone = (np.sin(2 * np.pi * 880 * t) * 9000).astype("int16")
        tone2 = (np.sin(2 * np.pi * 1320 * t) * 9000).astype("int16")
        self._play_pcm(np.concatenate([tone, tone2]).tobytes(), 24000)

    def speak(self, text):
        """Speak text unless muted. Returns True when it was actually spoken."""
        if self.muted or not text.strip():
            return False
        pcm = self._kept(text)
        if pcm is None:
            try:
                asked = time.monotonic()
                pieces = gemini.synthesize(text)
                pcm = itertools.chain([next(pieces)], pieces)      # wait for the first piece, then start talking
                print("[voice] first sound after %.1f s" % (time.monotonic() - asked), flush=True)
            except (gemini.GeminiError, StopIteration) as e:
                print("[TTS ERROR] %s" % e, flush=True)
                return False
        self.speaking, self.interrupted = True, False
        done = threading.Event()
        if self._kws is not None:
            threading.Thread(target=self._listen_for_interrupt, args=(done,), daemon=True).start()
        try:
            self.on_play(True)
            self._play_pcm(pcm, config.TTS_RATE)
        finally:
            done.set()
            self.speaking = False
            self.on_play(False)
        return True

    # --- sentences saved on the robot, so he can say them with no internet ---
    def _phrase_path(self, text):
        how = "|".join((config.TTS_MODEL, config.TTS_VOICE, config.TTS_STYLE, str(config.TTS_PITCH), text))
        name = hashlib.sha1(how.encode("utf-8")).hexdigest()[:16]
        return os.path.join(config.DATA_DIR, "phrases", name + ".pcm")

    def _kept(self, text):
        try:
            with open(self._phrase_path(text), "rb") as f:
                return f.read() or None
        except OSError:
            return None

    def keep(self, text):
        """Make the sound of a sentence now and save it. Returns True when it is saved."""
        pcm = self._kept(text)
        try:
            if not pcm:
                pcm = b"".join(gemini.synthesize(text))
                self._save(self._phrase_path(text), pcm)
            self._save(self._any_path(text), pcm)          # still there if the voice settings change while offline
        except (gemini.GeminiError, OSError) as e:
            print("[TTS ERROR] not saved: %s" % e, flush=True)
            return False
        return True

    def _any_path(self, text):
        return os.path.join(config.DATA_DIR, "phrases", "any-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:16] + ".pcm")

    def _save(self, path, pcm):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".part", "wb") as f:
            f.write(pcm)
        os.replace(path + ".part", path)

    def _saved_sound(self, text):
        pcm = self._kept(text)
        if pcm is None:
            try:
                with open(self._any_path(text), "rb") as f:
                    pcm = f.read() or None
            except OSError:
                pass
        return pcm

    def speak_offline(self, text, instead=None):
        """Say a sentence with no internet: from its saved sound, else the saved sound of `instead`, else two sad beeps,
        so people can tell he is working."""
        if self.muted:
            return False
        pcm = self._saved_sound(text) or (self._saved_sound(instead) if instead else None)
        self.speaking = True
        try:
            self._play_pcm(pcm or sad_beeps(), config.TTS_RATE)
        finally:
            self.speaking = False
        return True

    def shut_up(self):
        with self.lock:
            p = self._aplay
        if p and p.poll() is None:
            p.kill()

    # --- sound in ---
    def listen(self, max_wait=None):
        """Record one utterance and return its text ('' if nothing clear was said). max_wait: seconds to wait for speech."""
        wav = self._record(max_wait)
        if not wav:
            self.last_info["result"] = "no speech started"
            return ""
        try:
            text = gemini.transcribe(wav)
        except gemini.GeminiError as e:
            print("[ASR ERROR] %s" % e, flush=True)
            self.last_info["result"] = "recognition failed: %s" % str(e)[:80]
            return ""
        self.last_info["result"] = "heard" if text else "recorded but no clear words"
        return text

    def _record(self, max_wait=None):
        """Wait for speech, record it, return WAV bytes (None if nothing was said). 2026-12-16 rework, from a noisy room:
        the room's own noise floor (about 0.01 to 0.02) sat right under the old fixed trigger (0.02), and speech from
        the robot's microphone only reaches about 0.04. So the trigger follows the measured noise floor, the 0.5 s
        before the trigger is kept (the first word was being lost), a pause of ASR_SILENCE_SECONDS ends the utterance
        (a polite assistant does not cut in), and quiet recordings are boosted before they go to Gemini."""
        import numpy as np
        import sounddevice as sd
        from collections import deque
        self.phrase.close()                                    # one reader of the microphone at a time
        max_wait = max_wait or config.ASR_MAX_WAIT
        rate, block = config.ASR_RATE, int(config.ASR_RATE * 0.1)
        pre = deque(maxlen=int(config.ASR_PREROLL_SECONDS / 0.1))
        seen = []                                              # every level before speech started, for the floor
        chunks, started, quiet, waited, spoke, voiced = [], False, 0.0, 0.0, 0.0, 0.0
        loudest, ignored, elapsed, thr = 0.0, 0, 0.0, config.ASR_THRESHOLD
        self.last_info = {"threshold": config.ASR_THRESHOLD}
        with sd.InputStream(samplerate=rate, channels=1, dtype="float32", device=config.AUDIO_DEVICE, blocksize=block) as s:
            s.read(int(rate * config.ASR_SETTLE_SECONDS))       # drop the speaker's own chime tail
            while True:
                data, _ = s.read(block)
                elapsed += 0.1
                level = float(np.sqrt(np.mean(np.square(data))))
                loudest = max(loudest, level)
                self.last_info["loudest"] = round(loudest, 4)
                if elapsed >= max_wait + config.ASR_MAX_RECORD:
                    return None
                if not started:
                    waited += 0.1
                    seen.append(level); pre.append(data.copy())
                    if len(seen) >= 5:
                        floor = float(np.percentile(seen[-40:], 20))
                        thr = min(config.ASR_THRESHOLD_MAX, max(config.ASR_THRESHOLD, floor * config.ASR_FLOOR_FACTOR))
                        self.last_info["threshold"] = round(thr, 4); self.last_info["floor"] = round(floor, 4)
                    if level >= thr:
                        started = True; chunks = list(pre); pre.clear(); spoke = 0.1 * len(chunks); voiced = 0.1
                        quiet = 0.0
                    elif waited >= max_wait:
                        self.last_info["ignored_noises"] = ignored
                        return None
                else:
                    chunks.append(data.copy()); spoke += 0.1
                    if level >= thr:
                        quiet = 0.0; voiced += 0.1
                    else:
                        quiet += 0.1
                    if quiet >= config.ASR_SILENCE_SECONDS or spoke >= config.ASR_MAX_RECORD:
                        if voiced < config.ASR_MIN_VOICED_SECONDS and waited < max_wait:
                            ignored += 1                      # a click or an echo, not speech: forget it and keep waiting
                            chunks, started, quiet, spoke, voiced = [], False, 0.0, 0.0, 0.0
                            continue
                        break
        self.last_info["spoke_s"] = round(spoke, 1); self.last_info["ignored_noises"] = ignored
        audio = np.concatenate(chunks)[:, 0]
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        if 0 < peak < 0.5:                                       # quiet microphone: boost, at most 8 times (18 dB)
            audio = audio * min(0.7 / peak, config.ASR_MAX_BOOST)
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("int16").tobytes()
        wav = gemini.wav_bytes(pcm, rate)
        try:                                                   # the last recording, kept on the robot only, for debugging
            with open(os.path.join(config.DATA_DIR, "last_listen.wav"), "wb") as f:
                f.write(wav)
        except OSError:
            pass
        return wav
