"""Small Gemini client for text, vision, speech recognition and speech output. Uses only requests and the standard library."""
import base64
import json
import os
import time
import wave
import io
import requests
from . import config

class GeminiError(Exception):
    pass

class Stats:
    """Counters the dashboard shows."""
    def __init__(self):
        self.calls = 0
        self.errors = 0
        self.last_error = ""
        self.last_error_at = 0.0
        self.quota_blocked = False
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
        msg = "HTTP %d%s" % (r.status_code, " (quota)" if quota else "")
        _fail(msg)
        raise GeminiError(msg)
    STATS.quota_blocked = False
    return r.json()

def _fail(msg):
    STATS.errors += 1
    STATS.last_error = msg
    STATS.last_error_at = time.time()

def _text_of(data):
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return " ".join(p.get("text", "") for p in parts if p.get("text") and not p.get("thought")).strip()

def chat(system_prompt, turns, image_jpeg=None, max_tokens=200):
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
    return _text_of(generate(config.TEXT_MODEL, body))

def transcribe(wav_bytes):
    body = {"contents": [{"parts": [
        {"text": "Transcribe this audio exactly in English. Reply with only the words spoken. "
                 "If there is no clear speech, reply with exactly: <noise>"},
        {"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(wav_bytes).decode()}}]}]}
    t = _text_of(generate(config.TEXT_MODEL, body))
    return "" if (not t or "<noise>" in t.lower()) else t

def synthesize(text):
    """Returns 16-bit mono PCM at 24 kHz, already scaled by the gain."""
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": config.TTS_VOICE}}}}}
    data = generate(config.TTS_MODEL, body, timeout=60)
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    for p in parts:
        inline = p.get("inlineData") or p.get("inline_data")
        if inline and inline.get("data"):
            pcm = base64.b64decode(inline["data"])
            if config.TTS_GAIN != 1.0:
                import numpy as np
                a = (np.frombuffer(pcm, dtype=np.int16).astype("float32") * config.TTS_GAIN)
                pcm = np.clip(a, -32768, 32767).astype("int16").tobytes()
            return pcm
    raise GeminiError("the speech model returned no audio")

def wav_bytes(pcm_int16_bytes, rate):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm_int16_bytes)
    return buf.getvalue()
