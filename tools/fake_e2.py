"""A pretend E2 status feed (port 9040) for trying the Android app with no robot.

Run it next to tools/fake_robot.py. It answers /status, /transcript, /video, /ask, /mute,
/wake, /stop and /shutdown with made-up but realistic data, and moves nothing. It also serves /history, /sessions
and /services. The history is made with the robot's own history.py on a temporary file: 4 earlier runs and a live one
that gets a new sample every 10 seconds.

    python tools/fake_robot.py --bind 127.0.0.1      # the vendor side (ports 9030, 8080)
    python tools/fake_e2.py                          # E2's side (port 9040)
    adb reverse tcp:9030 tcp:9030
    adb reverse tcp:8080 tcp:8080
    adb reverse tcp:9040 tcp:9040

Then type 127.0.0.1 in the app ("Enter address") and press Connect. Needs: pip install flask pillow
"""
import io
import math
import os
import random
import sys
import tempfile
import threading
import time

from flask import Flask, Response, jsonify, request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "robot"))
os.environ.setdefault("TONY_DATA", tempfile.mkdtemp())
from tony import history as hist          # the same code the robot runs, so the app sees the same shapes

app = Flask(__name__)
state = {"muted": False, "asleep": False, "asked": [], "steps": [],
         "kinds": {"Home_Wifi_Name": "home", "Phone_Hotspot": "phone"}, "fail": os.environ.get("FAKE_WIFI_FAIL", "")}

_ORDER = [("seen", "Seen"), ("joined", "Joined"), ("address_given", "Address given"),
          ("gateway_reached", "Gateway reached"), ("internet_reached", "Internet reached")]


def _link():
    """The five Wi-Fi steps. Run with FAKE_WIFI_FAIL=address_given (or gateway_reached, internet_reached) to see a failure."""
    fail, steps, blocked = state["fail"], [], False
    texts = {"seen": "The network name is in the scan list.", "joined": "Joined Home_Wifi_Name.", "address_given": "Address given: 192.168.1.26.",
             "gateway_reached": "The router answers.", "internet_reached": "The internet answers."}
    bad = {"address_given": "The router gave no IPv4 address.", "gateway_reached": "The router does not answer.",
           "internet_reached": "The internet does not answer. A hotel page may need a login."}
    ok_labels = []
    for key, label in _ORDER:
        if blocked:
            steps.append(dict(key=key, label=label, ok=False, checked=False, text="Not checked yet.")); continue
        if key == fail:
            steps.append(dict(key=key, label=label, ok=False, checked=True, text=bad[key])); blocked = True; continue
        steps.append(dict(key=key, label=label, ok=True, checked=True, text=texts[key])); ok_labels.append(label)
    summary = ("Last step that worked: %s. Failed: %s." % (ok_labels[-1], dict(_ORDER)[fail])) if fail else "All five steps work."
    return dict(steps=steps, failed=fail, summary=summary, mode="client")


H = hist.History(os.path.join(tempfile.mkdtemp(), "fake_history.db"))


def _seed():
    """Four earlier runs and the start of a live one, with a falling battery, busy and quiet spells, Wi-Fi dips and some chat."""
    rnd = random.Random(7)
    now = time.time()

    def run(start, minutes, pct0, pct1, reason, chat=(), wifi_dips=()):
        cur = H.db.execute("insert into sessions(start_ts, end_ts, end_reason, start_pct, end_pct) values(?,?,?,?,?)",
                           (start, start + minutes * 60, reason, pct0, pct1))
        sid = cur.lastrowid
        calls = errors = 0
        for m in range(minutes):
            ts = start + m * 60
            busy = (m % 9) in (2, 3, 4)
            calls += 2 if busy else 0
            dbm = -44 - rnd.random() * 5 - (26 if m in wifi_dips else 0)
            failed = "address_given" if m in wifi_dips else ""
            H.db.execute("insert into samples values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (ts, sid, pct0 - (pct0 - pct1) * m / max(1, minutes - 1) + rnd.random(), m, max(0, (pct0 - pct1) * 0.6 - m * 0.6),
                          (30 if busy else 9) + rnd.random() * 8, 0.3 + (0.8 if busy else 0.1), (59 if busy else 52) + rnd.random() * 3,
                          41 + rnd.random() * 3, 51000 - m, dbm, failed, "speaking" if busy else "idle", calls, errors))
            if failed:
                H.db.execute("insert into events(ts, session_id, kind, text) values(?,?,?,?)", (ts, sid, "wifi", "Wi-Fi: address given failed (joined, no address)"))
        for k, (m, kind, text) in enumerate(chat):
            H.db.execute("insert into events(ts, session_id, kind, text) values(?,?,?,?)", (start + m * 60 + k, sid, kind, text))
        return sid

    chat1 = [(3, "heard", "Hello Tony, what do you see?"), (3, "said", "I see a desk, a green plant and a very tall coffee cup. Is it yours?"),
             (4, "heard", "Tell me a short joke."), (4, "said", "Why did the robot go to school? To improve its byte!")]
    run(now - 3 * 86400, 62, 100, 20, "low battery, clean shutdown", chat1, wifi_dips=(18, 19, 44))
    run(now - 26 * 3600, 25, 78, 55, "no clean stop (power cut or crash)", chat1[:2], wifi_dips=(7,))
    run(now - 9 * 3600, 48, 100, 38, "clean shutdown", chat1 + [(30, "heard", "What is on my screen?"), (30, "said", "A chart that goes down, like my battery.")])
    run(now - 5400, 35, 62, 41, "clean shutdown", chat1[2:])
    sid = H.begin_session(80.0)
    H.db.execute("update sessions set start_ts=? where id=?", (now - 40 * 60, sid))
    for m in range(40):
        busy = (m % 9) in (2, 3, 4)
        H.db.execute("insert into samples values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (now - (40 - m) * 60, sid, 78 - m * 0.55, m, 43 - m * 0.6, (30 if busy else 9) + rnd.random() * 8, 0.4, (59 if busy else 52) + rnd.random() * 3,
                      42, 50000, -48 - rnd.random() * 4, "", "idle", m // 2, 0))
    H.db.execute("insert into events(ts, session_id, kind, text) values(?,?,?,?)", (now - 20 * 60, sid, "volts", "display 11.7 V, estimate set to 57 %"))
    H.db.commit()


_seed()


def _live():
    n = 40
    while True:
        time.sleep(10)
        n += 1 / 6.0
        H.sample(pct=max(5, 78 - n * 0.55), run_min=round(n, 1), minutes_left=max(0, 43 - n * 0.6), cpu_pct=12 + 10 * abs(math.sin(n)),
                 load1=0.4, temp_c=54 + 3 * math.sin(n / 3), mem_pct=42, disk_free_mb=50000, wifi_dbm=-48 - 3 * abs(math.sin(n)), wifi_failed="",
                 state="idle", gemini_calls=int(n // 2), gemini_errors=0)


threading.Thread(target=_live, daemon=True).start()


@app.route("/history")
def history_series():
    rng = request.args.get("range", "session")
    try:
        out = H.series(request.args.get("metric", "pct"), rng, int(request.args.get("points", 120)))
    except ValueError as e:
        return jsonify(ok=False, error=str(e)), 400
    out["markers"] = H.markers(rng)
    return jsonify(out)


@app.route("/sessions")
def history_sessions():
    return jsonify({"sessions": H.sessions(int(request.args.get("n", 20))), "db_bytes": H.size_bytes(), "detail_days": 30, "chat_days": 90})


@app.route("/sessions/<int:sid>/chat")
def history_chat(sid):
    return jsonify({"session": sid, "lines": H.chat(sid)})


@app.route("/history/clear", methods=["POST"])
def history_clear():
    H.clear()
    return jsonify(ok=True)


@app.route("/services")
def services():
    def unit(name, group="e2", state="active", enabled="enabled", since=5400, restarts=0, detail="running"):
        return {"name": name, "unit": name + ".service", "group": group, "state": state, "detail": detail, "enabled": enabled, "since_s": since if state == "active" else None, "restarts": restarts}
    return jsonify({"services": [unit("tony", since=2400), unit("tonypi", since=2450, restarts=1), unit("wifi", state="inactive", enabled="disabled", detail="dead"),
                                 unit("joystick", state="inactive", enabled="disabled", detail="dead"), unit("remote"), unit("button_scan"), unit("find_device"),
                                 unit("multi_control_server"), unit("multi_control_client"),
                                 unit("NetworkManager", "network", since=5500), unit("wpa_supplicant", "network", since=5500), unit("systemd-timesyncd", "network", since=5500),
                                 unit("fake-hwclock", "network", detail="exited"), unit("ssh", "network", since=5500), unit("avahi-daemon", "network", since=5500), unit("wayvnc", "network", since=5400),
                                 unit("pipewire", "sound", since=5300), unit("pipewire-pulse", "sound", since=5300), unit("wireplumber", "sound", since=5300)],
                    "others": ["ModemManager", "accounts-daemon", "colord", "containerd", "cron", "cups", "cups-browsed", "haveged", "lightdm", "polkit", "rtkit-daemon", "triggerhappy", "udisks2"],
                    "system": {"cpu_pct": 14.2, "mem_pct": 42.0, "mem_total_mb": 8062, "disk_free_mb": 50000, "disk_total_mb": 117000, "load1": 0.4, "uptime_s": 5500, "cpus": 4},
                    "history": {"db_bytes": H.size_bytes(), "on": True}})


@app.route("/status")
def status():
    return jsonify(
        version="0.1.0", state="sleeping" if state["asleep"] else "idle", time="", uptime_s=1234,
        muted=state["muted"], speaking=False, asleep=state["asleep"], who="Alex",
        last_heard="Tell me a short joke.", last_said="Why did the computer cross the road? To get to the other byte.",
        last_wake_s_ago=42,
        talk_mode="", real_time=True,
        battery={"percent": 78, "minutes_left": 47, "minutes_measured": False, "charging": False,
                 "level": "ok", "source": "run-time estimate", "volts": 12.2,
                 "estimates": {"asleep": 94, "waiting": 67, "active": 47, "moving": 28}},
        gemini={"calls": 12, "errors": 0, "last_error": "", "last_error_s_ago": None, "quota_blocked": False, "voice_back_at": None},
        camera_ok=not state["asleep"], faces_ready=True, photos_signed_in=True,
        motion={"last_gesture": "glance_left", "paused_s": 0, "last_error": "", "legs_enabled": False,
                "fidgets": 3, "posture": "upright", "fallen": False},
        health={"cpu_temp_c": 52.1, "wifi_dbm": -52, "load1": 0.4},
        shutdown={"active": bool(state["steps"]), "steps": [{"t": "", "text": x} for x in state["steps"]]},
        dance={"now": state.get("dance", ""), "list": [{"id": i, "label": n, "seconds": s} for i, n, s in (
            ("dance1", "Dance 1 (music)", 51), ("dance2", "Dance 2 (music)", 68), ("dance3", "Dance 3 (music)", 82),
            ("dance4", "Dance 4 (music)", 56), ("wave", "Wave", 4), ("bow", "Bow", 4))]},
    )


@app.route("/dance", methods=["POST"])
def dance():
    state["dance"] = (request.get_json(silent=True) or {}).get("name", "")
    print("dance:", state["dance"], flush=True)
    return jsonify(ok=True)


@app.route("/transcript")
def transcript():
    base = [
        {"at": 1, "kind": "heard", "text": "Hello Hiwonder. What do you see in front of you?"},
        {"at": 2, "kind": "said", "text": "I see a friendly person at a desk and a tidy shelf of wooden boxes."},
        {"at": 3, "kind": "heard", "text": "Tell me a short joke."},
        {"at": 4, "kind": "said", "text": "Why did the computer cross the road? To get to the other byte."},
    ]
    return jsonify(base + [{"at": 5 + i, "kind": "heard", "text": m} for i, m in enumerate(state["asked"])])


@app.route("/video")
def video():
    from PIL import Image, ImageDraw

    def frames():
        n = 0
        while True:
            im = Image.new("RGB", (320, 240), (20, 30, 60))
            d = ImageDraw.Draw(im)
            for i in range(0, 320, 20):
                d.line([(i, 0), (i - 80 + (n * 4) % 160, 240)], fill=(40, 110, 170), width=2)
            d.ellipse([110 + (n * 3) % 40, 70, 210 + (n * 3) % 40, 190], fill=(230, 190, 160))
            d.text((12, 10), "FAKE CAMERA", fill=(255, 255, 255))
            b = io.BytesIO()
            im.save(b, "JPEG")
            f = b.getvalue()
            n += 1
            yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(f)).encode()
                   + b"\r\n\r\n" + f + b"\r\n")
            time.sleep(0.12)

    return Response(frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/mute", methods=["POST"])
def mute():
    state["muted"] = bool((request.get_json() or {}).get("muted"))
    return jsonify(ok=True)


@app.route("/wake", methods=["POST"])
def wake():
    state["asleep"] = False
    return jsonify(ok=True, asleep=False)


@app.route("/wifi")
def wifi():
    saved = [dict(name=n, active=(n == "Home_Wifi_Name"), kind=k) for n, k in state["kinds"].items()]
    return jsonify(connected=True, ssid="Home_Wifi_Name", signal=72, ip="192.168.1.26", mode="client", saved=saved, switching=False, last_switch="", link=_link())


@app.route("/wifi/scan")
def wifi_scan():
    return jsonify(networks=[dict(ssid="Hotel Guest", signal=61, secured=True, saved=False, active=False),
                             dict(ssid="Office", signal=48, secured=True, saved=False, active=False)])


@app.route("/wifi/kind", methods=["POST"])
def wifi_kind():
    b = request.get_json() or {}
    if b.get("kind") not in ("home", "phone", "other") or b.get("ssid") not in state["kinds"]:
        return jsonify(ok=False, error="The kind must be home, phone or other.")
    state["kinds"][b["ssid"]] = b["kind"]
    return jsonify(ok=True)


@app.route("/wifi/add", methods=["POST"])
def wifi_add():
    b = request.get_json() or {}
    state["kinds"][b.get("ssid", "?")] = b.get("kind", "other")
    return jsonify(ok=True)


@app.route("/wifi/use", methods=["POST"])
def wifi_use():
    return jsonify(ok=True, started=True)


@app.route("/wifi/forget", methods=["POST"])
def wifi_forget():
    state["kinds"].pop((request.get_json() or {}).get("ssid", ""), None)
    return jsonify(ok=True)


@app.route("/ask", methods=["POST"])
def ask():
    state["asked"].append((request.get_json() or {}).get("text", ""))
    return jsonify(ok=True)


@app.route("/stop", methods=["POST"])
def stop():
    state["dance"] = ""
    return jsonify(ok=True)


@app.route("/shutdown", methods=["POST"])
def shutdown():
    """Pretends to shut down: walks through the same kind of steps, then this fake exits."""
    def run():
        for text in ["Shutdown requested (asked from the app)", "Motion stopped, standing still",
                     "Said goodbye", "Memory and files saved to disk",
                     "Sending the power-off command. The robot stops answering in a few seconds"]:
            state["steps"].append(text)
            time.sleep(2.5)
        time.sleep(0.5)
        os._exit(0)
    threading.Thread(target=run, daemon=True).start()
    return jsonify(ok=True, started=True)


if __name__ == "__main__":
    app.run("127.0.0.1", 9040)
