"""The status feed the phone app reads (and a browser can too). Read-mostly: the only writes are Stop and Mute."""
import json
import os
import queue
import threading
import time
from flask import Flask, Response, jsonify, request
from . import config, gemini, history as hist, settings, volume

def build_app(tony):
    app = Flask("tony-status")
    subscribers = []
    sub_lock = threading.Lock()

    def publish(event):
        with sub_lock:
            for q in list(subscribers):
                try:
                    q.put_nowait(event)
                except queue.Full:
                    pass
    tony.publish = publish

    @app.after_request
    def cors(resp):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/status")
    def status():
        return jsonify(tony.snapshot())

    @app.route("/transcript")
    def transcript():
        return jsonify(tony.memory.recent(int(request.args.get("n", 40))))

    @app.route("/events")
    def events():
        q = queue.Queue(maxsize=100)
        with sub_lock:
            subscribers.append(q)
        def gen():
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        e = q.get(timeout=15)
                        yield "data: %s\n\n" % json.dumps(e)
                    except queue.Empty:
                        yield ": keep-alive\n\n"
            finally:
                with sub_lock:
                    if q in subscribers:
                        subscribers.remove(q)
        return Response(gen(), mimetype="text/event-stream")

    @app.route("/sharpness")
    def sharpness():
        """For setting the lens by hand: a number that rises as the picture gets sharper. Opening it counts as activity, so
        he does not fall asleep (and switch the camera off) while someone turns the lens."""
        if tony.asleep:
            tony.wake_from_sleep()
        s = tony.camera.sharpness() if tony.camera else None
        return jsonify({"sharpness": None if s is None else round(s, 1)})

    @app.route("/snapshot.jpg")
    def snapshot():
        j = tony.camera.jpeg() if tony.camera else None
        if not j:
            return Response("no camera frame", status=503)
        return Response(j, mimetype="image/jpeg")

    @app.route("/video")
    def video():
        def gen():
            last = 0.0
            while True:
                j = tony.camera.jpeg() if tony.camera else None
                if j and tony.camera.frame_time != last:
                    last = tony.camera.frame_time
                    yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j) + j + b"\r\n"
                time.sleep(0.1)
        return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.route("/stop", methods=["POST"])
    def stop():
        tony.emergency_stop("stop from the app")
        return jsonify(ok=True)

    @app.route("/shutdown", methods=["POST"])
    def shutdown():
        """Clean power-off in logged steps (see Tony.run_shutdown). Returns at once; progress is in /status."""
        import threading
        if tony.shutting_down:
            return jsonify(ok=True, already=True)
        threading.Thread(target=tony.run_shutdown, args=("asked from the app", "Shutting down now. Goodbye."), daemon=True).start()
        return jsonify(ok=True, started=True)

    @app.route("/getup", methods=["POST"])
    def getup():
        """A manual get-up, for when E2 is in a strange position. Same guarded routine as the automatic one."""
        if tony.state in ("getting up",):
            return jsonify(ok=False, error="already getting up"), 409
        import threading
        threading.Thread(target=tony.try_get_up, args=("asked from the app",), daemon=True).start()
        return jsonify(ok=True, started=True)      # takes up to ~30 s; watch state "getting up" in /status

    @app.route("/dance", methods=["POST"])
    def dance():
        """Run one dance from the list in /status, once. POST /stop ends it."""
        why = tony.dance(str((request.get_json(silent=True) or {}).get("name", "")))
        return jsonify(ok=why is None, error=why)

    @app.route("/listen", methods=["POST"])
    def listen():
        """Start a conversation, the same as saying the wake word."""
        if tony.state != "idle" or tony.shutting_down:
            return jsonify(ok=False, error="He is busy."), 409
        tony.listen_asked.set()
        return jsonify(ok=True)

    @app.route("/wake", methods=["POST"])
    def wake():
        tony.wake_from_sleep()
        return jsonify(ok=True, asleep=tony.asleep)

    # ---- What the owner can change from the app (settings.py). Like every route here it has no password: home network only. ----
    def settings_view():
        data = settings.load()
        return {"presenting": tony.presenting, "live": config.LIVE_ENABLED, "steps": config.STEPS_ENABLED, "hey_e2": config.HEY_E2_ENABLED, "voice": config.TTS_VOICE, "pitch": config.TTS_PITCH,
                "style": config.TTS_STYLE, "voices": list(settings.VOICES), "character": data.get("character") or tony.default_character,
                "character_changed": "character" in data, "max_character": settings.MAX_CHARACTER,
                "volume": volume.get() or 0, "volume_min": volume.MIN, "volume_max": volume.MAX}

    loud = {"waiting": False}

    def say_loud_enough():
        """A short sentence, so the person hears the new level. If he is busy (a talk, a dance) he waits until he is idle, up to
        VOLUME_SAY_WAIT_SECONDS. Several changes in a row give one sentence."""
        if loud["waiting"] or tony.asleep or tony.voice.muted:
            return
        loud["waiting"] = True

        def job():
            try:
                time.sleep(config.VOLUME_SAY_SETTLE_SECONDS)
                end = time.monotonic() + config.VOLUME_SAY_WAIT_SECONDS
                while time.monotonic() < end and not tony.quit.is_set():
                    if tony.asleep or tony.voice.muted:
                        return
                    if tony.state == "idle":
                        tony.say("Is this loud enough?")
                        return
                    time.sleep(0.25)
            finally:
                loud["waiting"] = False
        threading.Thread(target=job, daemon=True).start()

    @app.route("/settings", methods=["GET"])
    def get_settings():
        return jsonify(settings_view())

    @app.route("/settings", methods=["POST"])
    def set_settings():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not body:
            return jsonify(ok=False, error="Send the settings to change."), 400
        try:
            tony.change_settings(body)
        except ValueError as e:
            return jsonify(ok=False, error=str(e)), 400
        if "volume" in body:
            say_loud_enough()
        return jsonify(ok=True, **settings_view())

    # ---- Wi-Fi at different venues (see wifi.py). A password is passed to nmcli and never logged or sent back. ----
    def wifi_reply(fn, what):
        from .wifi import WifiError
        try:
            fn()
            tony.event("wifi", what)          # the network NAME only, never a password
            return jsonify(ok=True)
        except WifiError as e:
            return jsonify(ok=False, error=str(e))

    # ---- Battery record: only a person can say the pack was charged (see battery.Ledger) ----
    @app.route("/battery/charged", methods=["POST"])
    def battery_charged():
        tony.ledger.charged(); tony.battery_notice = ""
        tony.event("battery", "charge confirmed from the app; run time since charge set to 0")
        tony.mark("charged", "charge confirmed")
        return jsonify(ok=True, percent=int(round(tony.pct())))

    @app.route("/battery/volts", methods=["POST"])
    def battery_volts():
        try:
            v = float((request.get_json(silent=True) or {}).get("volts"))
        except (TypeError, ValueError):
            return jsonify(ok=False, error="Send the voltage as a number, for example 11.5.")
        if not 9.0 <= v <= 12.7:
            return jsonify(ok=False, error="The voltage should be between 9.0 and 12.7.")
        p = tony.ledger.set_from_volts(v)
        tony.battery_notice = ""
        tony.event("battery", "display voltage %.2f V given from the app; estimate set to %d %%" % (v, int(round(p))))
        tony.mark("volts", "display %.1f V, estimate set to %d %%" % (v, int(round(p))))
        return jsonify(ok=True, percent=int(round(p)))

    # ---- History: charts, runs, old chats, services. Kept on the robot (see history.py) ----
    def need_history():
        if not tony.history:
            return None, (jsonify(ok=False, error="history is off on this robot"), 503)
        return tony.history, None

    @app.route("/history")
    def history_series():
        h, err = need_history()
        if err:
            return err
        metric = request.args.get("metric", "pct")
        rng = request.args.get("range", "session")
        if rng not in ("session", "24h", "7d", "30d"):
            return jsonify(ok=False, error="range must be session, 24h, 7d or 30d"), 400
        try:
            out = h.series(metric, rng, int(request.args.get("points", 120)))
        except ValueError as e:
            return jsonify(ok=False, error=str(e)), 400
        out["markers"] = h.markers(rng)
        return jsonify(out)

    @app.route("/sessions")
    def history_sessions():
        h, err = need_history()
        if err:
            return err
        return jsonify({"sessions": h.sessions(int(request.args.get("n", 20))), "db_bytes": h.size_bytes(),
                        "detail_days": config.HISTORY_DETAIL_DAYS, "chat_days": config.HISTORY_CHAT_DAYS})

    @app.route("/sessions/<int:sid>/chat")
    def history_chat(sid):
        h, err = need_history()
        if err:
            return err
        return jsonify({"session": sid, "lines": h.chat(sid)})

    @app.route("/history/clear", methods=["POST"])
    def history_clear():
        h, err = need_history()
        if err:
            return err
        h.clear()
        tony.event("state", "history cleared from the app")
        return jsonify(ok=True)

    @app.route("/services")
    def services():
        sysv, _ = hist.read_system(getattr(tony, "_cpu_counters", None))   # CPU since the last sample; the counters are not advanced here
        return jsonify({"services": hist.read_services(), "others": hist.read_other_services(), "system": sysv,
                        "history": {"db_bytes": tony.history.size_bytes() if tony.history else 0, "on": tony.history is not None}})

    @app.route("/wifi")
    def wifi_status():
        return jsonify(tony.wifi.snapshot())

    @app.route("/wifi/scan")
    def wifi_scan():
        return jsonify(networks=tony.wifi.scan())

    @app.route("/wifi/add", methods=["POST"])
    def wifi_add():
        b = request.get_json(silent=True) or {}
        kind = b.get("kind", "other")
        return wifi_reply(lambda: tony.wifi.add(b.get("ssid", ""), b.get("password", ""), kind), "saved Wi-Fi network %s (%s)" % (str(b.get("ssid", ""))[:32], str(kind)[:8]))

    @app.route("/wifi/kind", methods=["POST"])
    def wifi_kind():
        b = request.get_json(silent=True) or {}
        return wifi_reply(lambda: tony.wifi.set_kind(b.get("ssid", ""), b.get("kind", "")), "Wi-Fi network %s is now %s" % (str(b.get("ssid", ""))[:32], str(b.get("kind", ""))[:8]))

    @app.route("/wifi/use", methods=["POST"])
    def wifi_use():
        b = request.get_json(silent=True) or {}
        r = wifi_reply(lambda: tony.wifi.use(b.get("ssid", "")), "switching to Wi-Fi network %s" % str(b.get("ssid", ""))[:32])
        return r

    @app.route("/wifi/forget", methods=["POST"])
    def wifi_forget():
        b = request.get_json(silent=True) or {}
        return wifi_reply(lambda: tony.wifi.forget(b.get("ssid", "")), "forgot Wi-Fi network %s" % str(b.get("ssid", ""))[:32])

    # ---- Internet from the phone over Bluetooth (see bluetooth.py). The phone's address is never sent. ----
    @app.route("/bluetooth")
    def bluetooth_status():
        return jsonify(tony.bluetooth.status())

    @app.route("/bluetooth/pair", methods=["POST"])
    def bluetooth_pair():
        try:
            tony.bluetooth.start_pairing()
        except ValueError as e:
            return jsonify(ok=False, error=str(e))
        tony.event("bluetooth", "pairing window opened from the app")
        return jsonify(tony.bluetooth.status())

    @app.route("/bluetooth/stop", methods=["POST"])
    def bluetooth_stop():
        tony.bluetooth.stop_pairing()
        return jsonify(tony.bluetooth.status())

    @app.route("/bluetooth/connect", methods=["POST"])
    def bluetooth_connect():
        import threading
        if tony.bluetooth.saved_address() and not tony.bluetooth.connecting:
            tony.event("bluetooth", "connecting from the app")
            threading.Thread(target=tony.bluetooth.connect, daemon=True).start()   # it can take 45 seconds
        return jsonify(tony.bluetooth.status())

    @app.route("/bluetooth/forget", methods=["POST"])
    def bluetooth_forget():
        tony.bluetooth.forget()
        tony.event("bluetooth", "the phone was forgotten")
        return jsonify(tony.bluetooth.status())

    @app.route("/mute", methods=["POST"])
    def mute():
        on = bool((request.get_json(silent=True) or {}).get("muted", True))
        tony.voice.muted = on
        tony.event("mute", "muted from the app" if on else "unmuted from the app")
        return jsonify(ok=True, muted=on)

    @app.route("/ask", methods=["POST"])
    def ask():
        """Typed text goes through exactly the same path as speech (Tony.handle), so it gets the same safety limits:
        in place, small motions only. One at a time; a second request while Tony is busy gets 409."""
        text = str((request.get_json(silent=True) or {}).get("text", "")).strip()[:300]
        if not text:
            return jsonify(ok=False, error="empty"), 400
        if not tony.ask_lock.acquire(blocking=False):
            return jsonify(ok=False, error="busy"), 409
        def run():
            try:
                tony.event("heard", text + " (typed)")
                tony.talk_mode = "turn by turn"
                tony.handle(text)
            except Exception as e:
                tony.event("error", "typed message failed: %s" % e)
            finally:
                tony.talk_mode = ""
                tony.ask_lock.release()
        threading.Thread(target=run, daemon=True).start()
        return jsonify(ok=True)

    return app

def serve(tony):
    app = build_app(tony)
    app.run(host="0.0.0.0", port=config.STATUS_PORT, threaded=True, use_reloader=False)
