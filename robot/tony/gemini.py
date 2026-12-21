"""Small Gemini client for text, vision, speech recognition and speech output. Uses only requests and the standard library."""
import base64
import datetime
import json
import os
import time
import wave
import io
import requests
from . import config

class GeminiError(Exception):
    pass

class SpeechLimit(GeminiError):
    """The speech model has made all the sentences it may for now."""

class Stats:
    """Counters the dashboard shows."""
    def __init__(self):
        self.calls = 0
        self.errors = 0
        self.last_error = ""
        self.last_error_at = 0.0
        self.quota_blocked = False
        self.credit_gone = False        # error 402: the billing credit is used up, so nothing works until it is added
STATS = Stats()

def _key():
    k = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not k:
        raise GeminiError("no Gemini API key in the environment")
    return k

def generate(model, body, timeout=40):
    STATS.calls += 1
    try:
        r = requests.post(config.GEMINI_URL.format(model=model), json=body,
                          headers={"x-goog-api-key": _key(), "Content-Type": "application/json"}, timeout=timeout)
    except requests.RequestException as e:
        _fail("network: %s" % e)
        raise GeminiError("network problem: %s" % e)
    if r.status_code != 200:
        quota = r.status_code == 429
        STATS.quota_blocked = quota
        STATS.credit_gone = r.status_code == 402
        msg = "HTTP %d%s" % (r.status_code, " (quota)" if quota else " (credit)" if STATS.credit_gone else "")
        _fail(msg)
        raise GeminiError(msg)
    STATS.quota_blocked = STATS.credit_gone = False
    return r.json()

def _fail(msg):
    STATS.errors += 1
    STATS.last_error = msg
    STATS.last_error_at = time.time()

def _text_of(data):
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return " ".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought")).strip()

def chat(system_prompt, turns, image_jpeg=None, max_tokens=200, search=False):
    """turns: list of (role, text) with role 'user' or 'model'. Returns the reply text."""
    contents = []
    for i, (role, text) in enumerate(turns):
        parts = [{"text": text}]
        if image_jpeg and i == len(turns) - 1 and role == "user":
            pics = image_jpeg if isinstance(image_jpeg, (list, tuple)) else [image_jpeg]      # one picture or several
            for pic in pics:
                if pic:
                    parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(pic).decode()}})
        contents.append({"role": role, "parts": parts})
    body = {"systemInstruction": {"parts": [{"text": system_prompt}]}, "contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.9}}
    if search and config.SEARCH_ENABLED:
        body["tools"] = [{"google_search": {}}]                 # he may look things up first
    return _text_of(generate(config.TEXT_MODEL, body))

def transcribe(wav_bytes):
    body = {"contents": [{"parts": [
        {"text": "Transcribe this audio exactly, in the language spoken (usually English). Reply with only the words spoken. "
                 "The speaker is usually Iwan talking to a small robot called E2 (said \"E two\"). If a word sounds like one of the names Iwan, E2, E1 or Hiwonder, write that name. "
                 "If there is no clear speech, reply with exactly: <noise>"},
        {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav_bytes).decode()}}]}]}
    t = _text_of(generate(config.TEXT_MODEL, body))
    return "" if (not t or "<noise>" in t.lower()) else t

def _shape(pcm):
    """Raise the pitch and set the loudness of a piece of 16-bit mono sound."""
    if config.TTS_GAIN == 1.0 and config.TTS_PITCH == 1.0:
        return pcm
    import numpy as np
    a = np.frombuffer(pcm, dtype=np.int16).astype("float32")
    if config.TTS_PITCH != 1.0 and len(a) > 1:
        a = np.interp(np.arange(0, len(a) - 1, config.TTS_PITCH), np.arange(len(a)), a)
    return np.clip(a * config.TTS_GAIN, -32768, 32767).astype("int16").tobytes()

_full_until = 0.0        # the speech model said "no more today": use the other one until then, then ask again
voice_used_up = False    # the other one said the same: he cannot make any new sentence for now
_back_at = 0             # when the daily limit starts again (Unix time)


def next_daily_reset(now=None):
    """Google starts its daily limits again at midnight in California."""
    try:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo("America/Los_Angeles")
    except Exception:
        zone = datetime.timezone(datetime.timedelta(hours=-8))
    local = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(zone)
    tomorrow = (local.date() + datetime.timedelta(days=1))
    return int(datetime.datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=zone).timestamp())


def voice_back_at():
    """When he can make new sentences again, or None when he can now."""
    return _back_at if voice_used_up and time.time() < _back_at else None


def synthesize(text):
    """Yields 16-bit mono PCM at 24 kHz, piece by piece as Gemini makes it, so E2 can start talking before the end.
    Google allows each speech model only so many sentences a day; when the first one is full, the second one speaks."""
    global _full_until, voice_used_up, _back_at
    if time.monotonic() >= _full_until:
        try:
            yield from _speech(config.TTS_MODEL, {"text": text, "speech_metadata": {"style": config.TTS_STYLE}}, {"voice": config.TTS_VOICE})
            voice_used_up = False
            return
        except SpeechLimit:
            _full_until = time.monotonic() + config.TTS_RETRY_SECONDS
            print("[TTS] the daily limit of %s is used up: using %s" % (config.TTS_MODEL, config.TTS_FALLBACK_MODEL), flush=True)
    # The older model takes the style as part of the words, not as a setting of its own.
    try:
        yield from _speech(config.TTS_FALLBACK_MODEL, {"text": "Say this as %s: %s" % (config.TTS_STYLE, text)},
                           {"prebuiltVoiceConfig": {"voiceName": config.TTS_VOICE}})
    except SpeechLimit:
        voice_used_up = True
        _back_at = next_daily_reset()
        raise
    voice_used_up = False


def _speech(model, part, voice):
    body = {"contents": [{"role": "user", "parts": [part]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": voice}}}
    if model == config.TTS_MODEL:
        body["generationConfig"]["responseFormat"] = {"audio": {"mimeType": "AUDIO_L16", "sampleRate": config.TTS_RATE}}
    STATS.calls += 1
    got, spare = False, b""
    try:
        with requests.post(config.GEMINI_STREAM_URL.format(model=model), json=body, stream=True, timeout=60,
                           headers={"x-goog-api-key": _key(), "Content-Type": "application/json"}) as r:
            if r.status_code != 200:
                STATS.quota_blocked = r.status_code == 429
                STATS.credit_gone = r.status_code == 402
                _fail("HTTP %d" % r.status_code)
                raise (SpeechLimit if r.status_code == 429 else GeminiError)("HTTP %d" % r.status_code)
            STATS.quota_blocked = STATS.credit_gone = False
            for line in r.iter_lines(chunk_size=4096):
                if not line.startswith(b"data:"):
                    continue
                for p in (json.loads(line[5:]).get("candidates") or [{}])[0].get("content", {}).get("parts", []):
                    inline = p.get("inlineData") or p.get("inline_data")
                    if inline and inline.get("data"):
                        pcm = spare + base64.b64decode(inline["data"])
                        even = len(pcm) - len(pcm) % 2                   # a sample is two bytes: keep a half one for the next piece
                        pcm, spare = pcm[:even], pcm[even:]
                        if pcm:
                            got = True
                            yield _shape(pcm)
    except (requests.RequestException, ValueError) as e:
        _fail("network: %s" % e)
        raise GeminiError("network problem: %s" % e)
    if not got:
        _fail("no audio")
        raise GeminiError("the speech model returned no audio")

def wav_bytes(pcm_int16_bytes, rate):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm_int16_bytes)
    return buf.getvalue()
