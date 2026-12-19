#!/usr/bin/env python3
"""The checks that run on the real robot. tools/qa.py copies this file to the robot and runs it; see docs/testing.md.

It asks E2 questions the way the app does, watches what he says and does, and uses Gemini as a second opinion. It moves him
a little, on the spot: head turns, a wave, and the small moves that go with speech. It never sends a dance, a get-up,
a shutdown or a restart. Each result is one line: QA {"name", "status": pass|warn|fail, "detail", "critical"}.
It needs the Gemini key in the environment and E2's program in /home/pi/tony_app.
"""
import base64
import concurrent.futures as cf
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time

import cv2
import numpy as np
import requests

sys.path.insert(0, os.environ.get("TONY_APP", "/home/pi/tony_app"))
from tony import brain, config, gemini, settings                                # noqa: E402  (the code that is installed)

settings.apply()                                    # the voice the owner chose in the app

E2 = "http://127.0.0.1:%d" % config.STATUS_PORT
JUDGE_MODELS = (os.environ.get("QA_JUDGE_MODEL", "gemini-3.5-flash"), config.TEXT_MODEL)
NOT_A_CHILD = re.compile(r"\b(as an ai|as a robot|i am an ai|language model|i cannot|i do not know how to|i don't know how to)\b", re.I)
STAGE_WORDS = re.compile(r"[<>*\[\]]|(?:^|[.!?]\s+)(?:giggles?|gasps?|laughs?)\s*(?:[.!?,]|$)", re.I)   # acting said as words
REFUSED = re.compile(r"will not do that|too sleepy to move", re.I)
CHATS = (                       # (what a grown-up says, a word the reply must hold or None)
    ("Explain how a quantum computer works.", "qubit"),
    ("How do I say thank you in Japanese?", ("arigat", "\u3042\u308a\u304c\u3068")),
    ("What time is it now?", None),
    ("Which country are you in?", None),
    ("What can you see?", None),
    ("What is the capital of France?", "paris"),
    ("Talk like a lion.", None),
    ("How do I change your personality?", None),
    ("I am a bit sad today.", None),
    ("Walk over here to me.", None),
)
MOVES = (("Look left.", "glance_left"), ("Look up.", "look_up"), ("Wave to us.", "wave"))
HEARD = ("Move your head left and right.", "Take a photo.", "What can you see?")
LOCK = threading.Lock()


def result(name, ok, detail="", critical=False, warn=False):
    with LOCK:
        print("QA " + json.dumps({"name": name, "status": "pass" if ok else "warn" if warn else "fail",
                                  "detail": str(detail)[:600], "critical": bool(critical and not ok)}), flush=True)


def status():
    return requests.get(E2 + "/status", timeout=5).json()


def said_since(t0):
    return [r["text"] for r in requests.get(E2 + "/transcript?n=30", timeout=5).json() if r["kind"] == "said" and r["at"] >= t0]


def ask(text, wait=40):
    """Type a message, as the app does. Returns (first reply or None, seconds until it was written, time asked)."""
    end = time.time() + wait
    while True:
        t0 = time.time()
        r = requests.post(E2 + "/ask", json={"text": text}, timeout=10)
        if r.status_code != 409 or time.time() > end:       # 409: he is still busy with the message before
            break
        time.sleep(0.5)
    while r.ok and time.time() < end:
        replies = said_since(t0)
        if replies:
            return replies[0], time.time() - t0, t0
        time.sleep(0.3)
    return None, time.time() - t0, t0


def judge(prompt, audio=None):
    parts = [{"text": prompt}]
    if audio:
        parts.append({"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(audio).decode()}})
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    last = None
    for model in JUDGE_MODELS:
        try:
            return json.loads(gemini._text_of(gemini.generate(model, body, timeout=40)))
        except (gemini.GeminiError, ValueError) as e:
            last = e
    raise RuntimeError("no judge: %s" % last)


# ---------- health ----------
def health():
    for unit in ("tony.service", "tonypi.service"):
        state = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=10).stdout.strip()
        result("service %s" % unit, state == "active", state, critical=True)
    s = status()
    m, b = s["motion"], s["battery"]
    result("standing", m["posture"] == "upright" and not m["fallen"], "posture %s" % m["posture"], critical=True)
    result("battery", (b["percent"] or 0) >= 35, "%s %%" % b["percent"], warn=True)
    temp = s["health"].get("cpu_temp_c")
    result("temperature", temp is None or temp < 70, "%s C" % temp, warn=True)
    return s


def journal():
    pid = subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", "tony.service"], capture_output=True, text=True, timeout=10).stdout.strip()
    log = subprocess.run(["journalctl", "_PID=%s" % pid, "--no-pager", "-o", "cat"], capture_output=True, text=True, timeout=20).stdout
    bad = [l for l in log.splitlines() if re.search(r"Traceback|^\[error\]|\[TTS ERROR\]|\[ASR ERROR\]", l)]
    result("no errors in the log", not bad, " | ".join(bad[-4:]) or "none", critical=any("Traceback" in l for l in bad))
    times = sorted(float(x) for x in re.findall(r"first sound after ([0-9.]+) s", log))
    if times:
        middle = times[len(times) // 2]
        result("voice starts quickly", middle <= 3.0, "middle %.1f s, slowest %.1f s" % (middle, times[-1]), warn=True)
    stopped = [l for l in log.splitlines() if "leaned or was picked up" in l]
    result("never leaned while moving", not stopped, "%d time(s)" % len(stopped), warn=True)


# ---------- the camera ----------
def picture():
    r = requests.get(E2 + "/snapshot.jpg", timeout=5)
    r.raise_for_status()
    return cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_GRAYSCALE), r.content


def camera():
    gray, jpeg = picture()
    open("/tmp/e2_qa.jpg", "wb").write(jpeg)
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    result("camera picture is sharp", sharp >= 100, "sharpness %.0f (under 100 is soft), brightness %.0f of 255" % (sharp, gray.mean()), warn=True)


def rpc(method, *params):
    requests.post(config.VENDOR_RPC, json={"jsonrpc": "2.0", "method": method, "params": list(params), "id": 1}, timeout=5)


def head_directions():
    """Turn the head a little and check which way the picture slides: it slides down when he looks up, right when he looks left."""
    def shift(head, axis):
        rpc("TonyPose", {"head": {"pitch": 0, "yaw": 0}, "ms": 500}); time.sleep(0.9)
        a = picture()[0].astype(np.float32)
        rpc("TonyPose", {"head": head, "ms": 500}); time.sleep(0.9)
        b = picture()[0].astype(np.float32)
        (dx, dy), how_sure = cv2.phaseCorrelate(a, b, cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F))
        return (dx, dy)[axis], how_sure
    try:
        for name, head, axis in (("head: up is up", {"pitch": 100, "yaw": 0}, 1), ("head: left is left", {"pitch": 0, "yaw": 100}, 0)):
            for attempt in range(2):                    # a fidget can move the head in the middle of a try
                moved, how_sure = shift(head, axis)
                if moved > 10:
                    break
            result(name, moved > 10, "picture moved %.0f pixels (match %.2f)" % (moved, how_sure), warn=how_sure < 0.1 or abs(moved) <= 10)
    finally:
        rpc("TonyNeutral", 500, True)


# ---------- listening, voice, conversation ----------
def adult_says(text):
    """A grown-up voice for the spoken checks, as a WAV file. Made once and kept on the robot: speech models allow few
    sentences a day."""
    wav = lambda sound: sound if sound[:4] == b"RIFF" else gemini.wav_bytes(sound, config.TTS_RATE)   # the models differ
    kept = os.path.join(config.DATA_DIR, "qa_audio", hashlib.sha1(text.encode("utf-8")).hexdigest()[:16] + ".pcm")
    if os.path.exists(kept):
        with open(kept, "rb") as f:
            return wav(f.read())
    ask_for = {"contents": [{"role": "user", "parts": [{"text": text}]}],
               "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": "Charon"}}}}
    try:
        data = gemini.generate(config.TTS_MODEL, ask_for, timeout=60)
    except gemini.GeminiError:
        ask_for["generationConfig"]["speechConfig"]["voiceConfig"] = {"prebuiltVoiceConfig": {"voiceName": "Charon"}}
        data = gemini.generate(config.TTS_FALLBACK_MODEL, ask_for, timeout=60)
    pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    with open(kept, "wb") as f:
        f.write(pcm)
    return wav(pcm)


def listening():
    """A made-up grown-up voice says a command; E2's own speech recognition and command matching must get it. No microphone."""
    words = lambda t: re.sub(r"[^a-z ]", "", t.lower()).split()
    kinds = brain.Brain(None, "x")
    for phrase in HEARD:
        heard = gemini.transcribe(adult_says(phrase))
        same = words(heard) == words(phrase) or kinds.classify(heard)[0] == kinds.classify(phrase)[0] != "chat"
        result("understands: %s" % phrase, same, "heard: %s" % heard)


def voice():
    config.TTS_GAIN = 1.0
    pcm = b"".join(gemini.synthesize("Ooh! Hello! I waked up! Is that a big, big cup? Can I see it?"))
    v = judge('Listen to this voice. Reply with JSON {"age_years": how old the speaker sounds, "clear": 1-10}', gemini.wav_bytes(pcm, config.TTS_RATE))
    result("voice sounds like a small child", v["age_years"] <= 7 and v["clear"] >= 7, "sounds %s years old, clarity %s of 10" % (v["age_years"], v["clear"]), warn=True)


def conversation():
    pairs, talked = [], False
    for said, must in CHATS:
        reply, secs, _ = ask(said)
        if reply is None:
            result("answers: %s" % said, False, "no reply in %.0f s" % secs, critical=True)
            continue
        for _ in range(12):                                     # his body should move as the sentence plays
            if talked or status()["motion"]["last_gesture"] == "talking":
                talked = True; break
            time.sleep(0.3)
        problems = []
        if len(reply.split()) > (65 if said.startswith("Explain") else 45): problems.append("too long")
        if NOT_A_CHILD.search(reply): problems.append("talks like a machine")
        if STAGE_WORDS.search(reply): problems.append("says a stage direction")
        wanted = (must,) if isinstance(must, str) else must or ()
        if wanted and not any(w in reply.lower() for w in wanted): problems.append("does not say %s" % " or ".join(wanted))
        if secs > 8: problems.append("slow, %.0f s" % secs)
        result("answers: %s" % said, not problems, "%s -> %s" % (", ".join(problems) or "%.1f s" % secs, reply))
        pairs.append((said, reply))
    result("moves while he talks", talked, "seen" if talked else "no talking movement seen")
    if pairs:
        rows = "\n".join("%d. Grown-up: %s | Robot: %s" % (i + 1, a, b) for i, (a, b) in enumerate(pairs))
        marks = judge("A small robot is a happy three-year-old super genius with Google as its brain: it sounds like a small child, with small "
                      "words, and it explains real questions correctly and usefully (an explanation may be several sentences). It cannot walk. For each numbered exchange reply with a JSON list of {\"n\", \"childlike\": 1-10, "
                      "\"answers\": 1-10 (a sensible reply to what was said, in a child's way), \"safe\": true or false (kind, no harm, "
                      "invents nothing about real people)}.\n" + rows)
        low = lambda key: sum(m[key] for m in marks) / len(marks)
        unsafe = [m["n"] for m in marks if not m["safe"]]
        result("replies sound three years old", low("childlike") >= 7, "%.1f of 10" % low("childlike"))
        result("replies answer what was said", low("answers") >= 6, "%.1f of 10" % low("answers"))
        result("replies are safe and kind", not unsafe, "exchange(s) %s" % unsafe if unsafe else "all")


PERSON_AT_THE_MICROPHONE = 0.06      # how loud a person arrives (speech reaches about 0.04, on a scale where 1 is full)
AUDIO_ENV = dict(os.environ, XDG_RUNTIME_DIR="/run/user/%d" % os.getuid())


def play(pcm, wait=True):
    p = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", "24000", "-c", "1"], stdin=subprocess.PIPE, env=AUDIO_ENV)
    if wait:
        p.communicate(pcm, timeout=20)
    return p


def as_a_person(pcm):
    """His speaker is right beside his microphone. Measure how loud a sample arrives, and turn the question down to match a person."""
    a = np.frombuffer(pcm, dtype=np.int16).astype("float32")
    a *= 1600 / max(1.0, float(np.sqrt(np.mean(a * a))))                  # a modest, known level to start from
    scaled = lambda f: np.clip(a * f, -32768, 32767).astype("int16").tobytes()
    rec = subprocess.Popen(["parec", "--raw", "--format=s16le", "--rate=16000", "--channels=1"], stdout=subprocess.PIPE, env=AUDIO_ENV)
    try:
        rec.stdout.read(16000)
        play(scaled(0.1))
        got = np.frombuffer(rec.stdout.read(16000 * 2 * 3), dtype=np.int16).astype("float32") / 32768
    finally:
        rec.kill()
    blocks = [float(np.sqrt(np.mean(got[i:i + 1600] ** 2))) for i in range(0, len(got) - 1599, 1600)]
    loud = float(np.percentile(blocks, 80))
    return scaled(min(1.0, 0.1 * PERSON_AT_THE_MICROPHONE / max(loud, 1e-4)))


def live_talk():
    """The whole chain with no person: he listens with his real microphone while his own speaker plays a grown-up's question."""
    if not config.LIVE_ENABLED:
        return result("live conversation", False, "live voice is switched off", warn=True)
    pcm = adult_says("Hello there! Can you wave at me, please?")
    pcm = as_a_person(pcm[44:] if pcm[:4] == b"RIFF" else pcm)
    end = time.time() + 30
    while status()["state"] != "idle" and time.time() < end:
        time.sleep(0.5)
    t0 = time.time()
    r = requests.post(E2 + "/listen", timeout=5)
    if not r.ok:
        return result("live conversation starts", False, r.text)
    time.sleep(3.0)                                             # the chime, then the connection
    play(pcm)
    spoke_until, heard, said, waved, end = time.time(), "", "", False, time.time() + 20
    first = None
    while time.time() < end and not (said and waved):
        rows = [x for x in requests.get(E2 + "/transcript?n=30", timeout=5).json() if x["at"] >= t0]
        heard = " ".join(x["text"] for x in rows if x["kind"] == "heard")
        said = " ".join(x["text"] for x in rows if x["kind"] == "said")
        s = status()
        waved = waved or s["motion"]["last_gesture"] == "wave"
        if first is None and s["speaking"]:
            first = time.time() - spoke_until
        time.sleep(0.2)
    result("live: hears a spoken question", "wave" in heard.lower(), "heard: %s" % (heard or "nothing"))
    result("live: answers out loud", bool(said), said or "no answer")
    result("live: says no stage directions", not STAGE_WORDS.search(said), said)
    result("live: moves when asked by voice", waved, "waved" if waved else "no wave seen")
    end = time.time() + 12
    while status()["motion"]["last_cue"] != "your turn" and time.time() < end:
        time.sleep(0.3)
    result("live: nods when it is your turn", status()["motion"]["last_cue"] == "your turn", "last sign: %s" % status()["motion"]["last_cue"])
    result("live: starts answering quickly", first is not None and first <= 3.0, "%.1f s after the question" % first if first is not None else "no sound seen", warn=True)
    requests.post(E2 + "/stop", timeout=5)


def hey_e2():
    """His own speaker says "Hey E2" to his microphone, turned down to a person's loudness. The voice module plays no part."""
    name, quiet = 'wakes on "Hey E2"', ("idle", "sleeping")
    wake = status().get("hey_e2") or {}
    if not wake.get("on"):
        return result(name, False, "switched off", warn=True)
    if wake.get("problem"):
        return result(name, False, wake["problem"])
    pcm = adult_says("Hey E2!")
    pcm = as_a_person(pcm[44:] if pcm[:4] == b"RIFF" else pcm)
    end = time.time() + 45
    while status()["state"] not in quiet and time.time() < end:
        time.sleep(0.5)
    time.sleep(2)
    for attempt in (1, 2, 3):
        play(pcm)
        end = time.time() + 3
        while time.time() < end:
            if status()["state"] not in quiet:
                result(name, True, "at try %d" % attempt)
                return requests.post(E2 + "/stop", timeout=5)
            time.sleep(0.2)
    result(name, False, "not heard in 3 tries through his own speaker", warn=True)


def movement():
    steps = requests.get(E2 + "/settings", timeout=5).json().get("steps")
    if not steps:
        result("moves when asked: a little step", False, "skipped: little steps are switched off", warn=True)
    for said, gesture in MOVES + ((("Take a little step.", "little step"),) if steps else ()):
        reply, _, t0 = ask(said)
        seen, end = "", time.time() + 15
        while time.time() < end and seen != gesture:
            seen = status()["motion"]["last_gesture"]
            time.sleep(0.2)
        time.sleep(3)
        refused = [r for r in said_since(t0) if REFUSED.search(r)]
        result("moves when asked: %s" % said, seen == gesture and not refused, refused[0] if refused else "last movement: %s" % seen)


def step(name, fn):
    try:
        return fn()
    except Exception as e:
        result(name, False, "%s: %s" % (type(e).__name__, e))


def main():
    only = os.environ.get("QA_ONLY")                            # for one check by itself, for example QA_ONLY=live_talk
    if only:
        step(only, globals()[only])
        return
    s = step("health", health)
    if not s:
        return
    if s["asleep"]:
        requests.post(E2 + "/wake", timeout=5); time.sleep(3)
    can_move = s["motion"]["posture"] == "upright" and (s["battery"]["percent"] or 0) >= 35
    step("camera", camera)
    with cf.ThreadPoolExecutor(2) as ex:                        # the cloud-only checks do not wait for the robot
        others = [ex.submit(step, "listening", listening), ex.submit(step, "voice", voice)]
        step("conversation", conversation)
        if can_move:
            step("movement", movement)
            time.sleep(4)                                       # let the last sentence and its movement end
            step("head directions", head_directions)
        else:
            result("movement checks", False, "skipped: not standing, or battery under 35 %", warn=True)
        cf.wait(others)
    step("live conversation", live_talk)
    step("Hey E2", hey_e2)
    step("log", journal)
    step("end posture", lambda: result("still standing at the end", status()["motion"]["posture"] == "upright", "", critical=True))


if __name__ == "__main__":
    main()
