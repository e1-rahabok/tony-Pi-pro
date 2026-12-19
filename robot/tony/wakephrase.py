"""The second wake word, "Hey E2". The WonderEcho module knows only its own word, so this one is heard in software: a small
speech model (vosk) on the robot's own processor. The microphone is open for it only while E2 waits to be woken. Nothing is
recorded and nothing leaves the robot. The library and the model are put in E2's data folder by tools/setup_hey_e2.sh."""
import collections
import json
import sys
import threading
import time
from . import config

RATE, BLOCK = 16000, 3200                                  # a fifth of a second
SAME = ("hey e two", "hey e to", "hey e too")              # the model cannot tell these apart
# The model may only answer with these. The other entries give words that sound alike somewhere else to go.
GRAMMAR = ["hey e two", "hey e to", "hey e too", "hey you", "hey you too", "hey it's me", "[unk]"]


def spotted(text):
    return any(said in text for said in SAME)


class HeyE2:
    def __init__(self):
        self.lock = threading.Lock()
        self.problem = ""                                  # why it is not listening, for the status page
        self._model = self._rec = self._stream = None
        self._audio = collections.deque(maxlen=30)         # the newest six seconds
        self._retry_at = self._quiet_until = self._looked = 0.0

    def heard(self, speaking=False):
        """A quick look, without waiting. True once when "Hey E2" was said. speaking: his own voice is ignored."""
        if not config.HEY_E2_ENABLED:
            self.close()
            return False
        with self.lock:
            now = time.monotonic()
            if now < self._retry_at:
                return False
            try:
                if self._stream is None:
                    self._open()
                elif now - self._looked > 8:               # he was busy for long (a dance): what he heard then is stale
                    self._audio.clear()
                    self._rec.Reset()
                self._looked = now
                if speaking:
                    self._quiet_until = now + config.LIVE_TAIL_SECONDS
                while self._audio:
                    block = self._audio.popleft()
                    if now < self._quiet_until:
                        self._rec.Reset()
                    elif self._feed(block):
                        self._rec.Reset()
                        print("[wake] Hey E2 heard", flush=True)
                        return True
            except Exception as e:
                if self.problem != str(e)[:160]:
                    print("[wake] cannot listen for Hey E2: %s" % e, flush=True)
                self.problem, self._retry_at = str(e)[:160], now + 60
                self._close()
        return False

    def _feed(self, pcm):
        if self._rec.AcceptWaveform(pcm):
            return spotted(json.loads(self._rec.Result()).get("text", ""))
        return spotted(json.loads(self._rec.PartialResult()).get("partial", ""))

    def _open(self):
        import numpy as np
        import sounddevice as sd
        if config.PYLIB_DIR not in sys.path:
            sys.path.append(config.PYLIB_DIR)              # after the robot's own libraries, so they stay in charge
        import vosk
        if self._model is None:
            vosk.SetLogLevel(-1)
            self._model = vosk.Model(config.HEY_E2_MODEL)
        self._rec = vosk.KaldiRecognizer(self._model, RATE, json.dumps(GRAMMAR))

        def got(data, frames, when, status):
            self._audio.append((np.clip(data[:, 0] * config.LIVE_MIC_GAIN, -1, 1) * 32767).astype("int16").tobytes())
        self._audio.clear()
        self._stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", device=config.AUDIO_DEVICE, blocksize=BLOCK, callback=got)
        self._stream.start()
        self.problem = ""

    def _close(self):
        stream, self._stream = self._stream, None
        self._audio.clear()
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

    def close(self):
        """Let go of the microphone, before anything else records."""
        with self.lock:
            self._close()
