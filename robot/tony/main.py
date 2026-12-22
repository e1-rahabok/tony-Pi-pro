"""Tony's service: wakes up, looks around, talks when spoken to, fidgets a little, and reports his health."""
import datetime
import os
import random
import re
import statistics
import sys
import threading
import time
import requests
from . import battery, bluetooth, charger, config, gemini, history as hist, settings, wifi
from .live import Live
from .brain import Brain, time_of_day, trim_words, written
from .camera import Camera
from .memory import Memory, Faces
from .motion import Motion
from .photos import Photos
from .voice import Voice
from .where import Where

VERSION = "0.1.0"

class Tony:
    def __init__(self):
        self.started = time.monotonic()
        self.state = "starting"
        self.memory = Memory()
        self.motion = Motion()
        self.getup_times = []; self.fallen = False; self.lying_since = None; self.woke = False; self.asleep = False; self.last_activity = time.monotonic(); self.shutdown_steps = []; self.shutting_down = False
        self.network_trouble_at = self.told_no_network_at = -1e9
        self.performing = ""; self.dance_lock = threading.Lock()
        self.voice = Voice()
        self.voice.on_play = self.move_with_speech
        self.attention = (150, 0)            # where the person is: (head pitch, yaw). He is short, so up.
        self._thinking, self._side = None, 1
        self._talk = None               # (stop event, thread) while he moves with his speech
        self.camera = Camera()
        self.photos = Photos()
        self.wifi = wifi.Wifi()
        self.bluetooth = bluetooth.Bluetooth(self.wifi)
        self.brain = Brain(self.memory)
        self.brain.where = Where()
        self.default_character = self.brain.character
        self.apply_settings(settings.apply())
        self.faces = None
        self.publish = lambda e: None
        self.quit = threading.Event()
        self.last_heard = ""
        self.last_said = ""
        self.listen_asked = threading.Event()    # POST /listen: start a conversation as the wake word would
        self.last_wake = 0.0
        self.reply_window_pending = False        # set after the hello: the main loop then listens for a reply
        self.volts = None
        self.volt_history = []
        self.tracker = battery.Tracker()
        self.charger = charger.Charger(os.path.join(config.DATA_DIR, "charger.json"))
        self.charge_news = None             # "in" or "out": the cable moved and he has not said so yet
        self.talk_mode = ""                 # "real time" or "turn by turn" while he is in a conversation, else empty
        self.live_failed = False            # the last try at a real time conversation did not connect
        self.ledger = battery.Ledger()      # run time since the last charge, kept in a file across restarts
        try:
            self.history = hist.History()   # samples, events and runs, kept on the robot for the app's charts
            self.history.begin_session(self.ledger.percent())
        except Exception as ex:
            print("[history] off: %s" % ex, flush=True); self.history = None
        self._clock_offset = time.time() - time.monotonic()
        self._cpu_counters = None
        self.ask_lock = threading.Lock()
        self.stop_since = None
        self.battery_notice = ""
        self.fidget_count = 0
        self.errors = []

    # ---------- reporting ----------
    def event(self, kind, text):
        e = {"at": time.time(), "kind": kind, "text": text}
        print("[%s] %s" % (kind, text), flush=True)
        try:
            self.memory.log(kind, text)
        except Exception as ex:
            print("[memory] %s" % ex, flush=True)
        try:
            if self.history:
                self.history.event(kind, text)
        except Exception as ex:
            print("[history] %s" % ex, flush=True)
        self.publish(e)

    def snapshot(self):
        g = gemini.STATS
        return {
            "version": VERSION, "state": "sleeping" if (self.asleep and self.state == "idle") else self.state, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "uptime_s": int(time.monotonic() - self.started), "muted": self.voice.muted, "speaking": self.voice.speaking,
            "who": self.brain.who, "last_heard": self.last_heard, "last_said": self.last_said,
            "hey_e2": {"on": config.HEY_E2_ENABLED, "problem": self.voice.phrase.problem},
            "last_wake_s_ago": int(time.monotonic() - self.last_wake) if self.last_wake else None,
            "battery": self.battery_info(),
            "talk_mode": self.talk_mode, "real_time": config.LIVE_ENABLED and not self.live_failed,
            "gemini": {"calls": g.calls, "errors": g.errors, "last_error": g.last_error,
                       "last_error_s_ago": int(time.time() - g.last_error_at) if g.last_error_at else None, "quota_blocked": g.quota_blocked, "credit_gone": g.credit_gone,
                       "voice_back_at": gemini.voice_back_at()},
            "camera_ok": (not self.asleep) and self.camera.frame() is not None, "asleep": self.asleep,
            "faces_ready": self.faces is not None,
            "photos_signed_in": self.photos.configured(),
            "motion": {"last_gesture": self.motion.last_gesture, "last_cue": str(getattr(self.motion, "last_cue", "")), "paused_s": max(0, int(self.motion.disabled_until - time.time())),
                       "last_error": self.motion.last_error, "legs_enabled": config.LEGS_ENABLED, "posture": self.motion.posture() if self.state != "getting up" else "getting up", "fallen": self.fallen, "fidgets": self.fidget_count},
            "health": self.health(),
            "shutdown": {"active": self.shutting_down, "steps": list(self.shutdown_steps)},
            "dance": {"now": self.performing, "list": [{"id": d["id"], "label": d["label"], "seconds": int(round(d["seconds"]))} for d in config.DANCES]},
        }

    def health(self):
        out = {}
        try:
            out["cpu_temp_c"] = round(int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000.0, 1)
        except Exception:
            out["cpu_temp_c"] = None
        try:
            for line in open("/proc/net/wireless"):
                if "wlan0" in line:
                    out["wifi_dbm"] = int(float(line.split()[3]))
        except Exception:
            out["wifi_dbm"] = None
        try:
            out["load1"] = os.getloadavg()[0]
        except Exception:
            out["load1"] = None
        return out

    # ---------- battery ----------
    def read_battery(self):
        try:
            r = requests.post(config.VENDOR_RPC, json={"jsonrpc": "2.0", "method": "GetBattery", "params": [], "id": 1},
                              timeout=5, headers={"Connection": "close"}).json().get("result")
            if r and r[0]:
                v = battery.volts_from_raw(r[1])
                if v:
                    self.volt_history = (self.volt_history + [v])[-5:]
                    self.volts = statistics.median(self.volt_history)
                    if config.BATTERY_SENSOR_TRUSTED:
                        self.tracker.add(time.monotonic(), battery.percent_exact(self.volts))
        except Exception:
            pass

    def anchor_battery(self):
        """At start-up, trust the board's voltage when it says the pack is much fuller than the run-time count (never the other way)."""
        if not config.BATTERY_ANCHOR_ENABLED or config.BATTERY_SENSOR_TRUSTED or not self.volts:
            return None
        before = self.ledger.percent()
        raised = self.ledger.raise_from_volts(self.volts)
        if raised is not None:
            self.event("battery", "count said %d%%, the board's %.2f V says about %d%%: using the voltage" % (round(before), self.volts, round(raised)))
        return raised

    def use_motor_volts(self):
        """The motors' voltage is a real reading of the pack; the count is only running time. When the voltage says the pack
        is much fuller than the count (he was charged while off, say), believe the voltage. It never lowers the count."""
        volts = self.charger.volts
        if not volts or self.charger.charging or config.BATTERY_SENSOR_TRUSTED:
            return None
        before = self.ledger.percent()
        raised = self.ledger.raise_from_volts(volts, margin=config.MOTOR_VOLTS_MARGIN)
        if raised is not None:
            self.battery_notice = ""; self.stop_since = None
            self.event("battery", "the count said %d%%, but the motors get %.2f V, about %d%%: using the voltage"
                       % (round(before), volts, round(raised)))
        return raised

    def measure_battery_at_start(self):
        """Before he moves or says anything about his battery. The maker's program may still be starting, so try a while."""
        for _ in range(30):
            volts = self.motion.volts()
            self.charger.add(time.monotonic(), volts, volts is not None)
            if self.charger.volts:
                break
            time.sleep(0.5)
        self.use_motor_volts()

    def watch_charger(self):
        """Read the motors' supply voltage while he is still and quiet, and notice the cable going in or out."""
        last_move = getattr(self.motion, "last_move", 0.0)
        quiet = (self.state == "idle" and not self.performing and
                 time.monotonic() - last_move >= config.CHARGE_SETTLE_SECONDS)
        volts = self.motion.volts() if quiet else None
        now = time.monotonic()
        news = self.charger.add(now, volts, quiet)
        if self.charger.level_at == now:          # a fresh steady reading
            self.use_motor_volts()
        if not news:
            return
        words = {"in": "the charger cable went in", "out": "the charger cable came out",
                 "faded": "the voltage has fallen, so he is not being charged"}[news]
        self.event("battery", "%s (%.2f V at the motors)" % (words, self.charger.volts))
        if news == "in":
            self.battery_notice = ""; self.stop_since = None
        self.charge_news = news if news in ("in", "out") else None

    def tell_charger_news(self):
        news, self.charge_news = self.charge_news, None
        if news and not self.presenting:          # asleep too: whoever moved the cable is right there
            self.say({"in": "Yum! I am charging now.", "out": "Okay, my cable is out."}[news])

    def pct(self):
        """Battery percent: from the board only when its sensor is trusted, otherwise the run-time estimate."""
        if config.BATTERY_SENSOR_TRUSTED:
            return battery.percent_exact(self.volts)
        return self.ledger.percent()

    def level(self):
        if self.charger.charging:            # on the cable he has nothing to warn about
            return "ok"
        return battery.level_from_percent(self.pct())

    def pct_text(self):
        p = self.pct()
        return "?" if p is None else str(int(round(p)))

    def battery_weight(self):
        """How much the pack is used right now, compared with chatting (1.0)."""
        if self.state in ("dancing", "getting up", "waking"):
            return config.BATTERY_WEIGHT_MOVING
        if self.state in ("idle", "starting"):
            return config.BATTERY_WEIGHT_ASLEEP if self.asleep else config.BATTERY_WEIGHT_WAITING
        return config.BATTERY_WEIGHT_ACTIVE

    def battery_info(self):
        pct = self.pct()
        if config.BATTERY_SENSOR_TRUSTED:
            minutes = self.tracker.minutes_left(time.monotonic(), pct)
            measured, charging = self.tracker.measured, self.tracker.charging
        else:
            minutes = self.ledger.minutes_left()
            measured, charging = False, self.charger.charging
            if charging:
                minutes = None
        return {"percent": None if pct is None else int(round(pct)), "minutes_left": minutes,
                "minutes_measured": measured, "charging": charging,
                "motor_volts": round(self.charger.volts, 2) if self.charger.volts else None,
                "level": self.level(),
                "source": "board" if config.BATTERY_SENSOR_TRUSTED else "run-time estimate",
                "confirmed": self.ledger.confirmed, "needs_check": self.ledger.needs_check, "run_minutes": self.ledger.run_minutes(),
                "record_saved": self.ledger.persisted,
                "estimates": None if config.BATTERY_SENSOR_TRUSTED else self.ledger.estimates(),
                "volts": round(self.volts, 2) if self.volts else None}   # board volts, debugging only: NOT trusted unless source is "board"

    def battery_gate(self):
        """Returns 'ok', 'low', 'critical' or 'stop' and speaks a warning the first time a level is reached."""
        lvl = self.level()
        if lvl != self.battery_notice and lvl in ("low", "critical", "stop"):
            self.battery_notice = lvl
            # the number is a count of running time, not a measurement: he cannot tell that he was charged, so he says so
            told = "If you charged me, say Hey E two, and then: I am charged."
            msg = {"low": "I think my battery is getting low.", "critical": "I think my battery is very low, so I will stay still now. " + told,
                   "stop": "I think my battery is nearly empty. I will shut down in %d minutes. %s" % (config.SHUTDOWN_HOLD_SECONDS // 60, told)}[lvl]
            self.event("battery", "%s (%s%%)" % (lvl, self.pct_text()))
            self.say(msg, quiet_ok=True)
        elif lvl == "ok":
            self.battery_notice = ""
        return lvl

    def maybe_shutdown_empty(self, lvl):
        """Clean shutdown once the battery has stayed at or under the shutdown percent for SHUTDOWN_HOLD_SECONDS.
        That keeps a dying pack from cutting power in the middle of a disk write (what corrupts an SD card)."""
        now = time.monotonic()
        if lvl != "stop" or (config.BATTERY_SENSOR_TRUSTED and self.tracker.charging):
            self.stop_since = None
            return False
        if self.stop_since is None:
            self.stop_since = now
        if not config.SHUTDOWN_ON_EMPTY or now - self.stop_since < config.SHUTDOWN_HOLD_SECONDS:
            return False
        if now - self.started < config.SHUTDOWN_MIN_UPTIME_SECONDS:
            return False
        self.event("battery", "at %s%%, shutting down cleanly" % self.pct_text())
        self.run_shutdown("battery at %s%%" % self.pct_text(), goodbye="By my count, my battery is at %s percent. I am going to sleep now. Please charge me." % self.pct_text())
        return True

    def shutdown_step(self, text):
        self.shutdown_steps.append({"t": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "text": text})
        self.event("shutdown", text)

    def stop_vendor_service(self):
        """Stop the factory services ourselves, with a short limit. Left to systemd at power-off each one that ignores the first
        stop signal holds the shutdown for up to 90 s (tonypi.service was still answering 34 s after the power-off command on
        2026-12-16, and joystick.service held it for 89 s on 2026-12-17). Returns a short description for the shutdown log."""
        import subprocess
        names = list(config.VENDOR_SERVICES)
        def running(name):
            r = subprocess.run(["systemctl", "is-active", name], capture_output=True, text=True, timeout=5)
            return r.stdout.strip() in ("active", "activating", "deactivating", "reloading")
        try:
            for name in names:
                subprocess.run(["sudo", "-n", "systemctl", "stop", "--no-block", name], timeout=10)
            t0 = time.monotonic()
            while time.monotonic() - t0 < config.VENDOR_STOP_SECONDS:
                if not any(running(n) for n in names):
                    return "stopped"
                time.sleep(0.5)
            for name in [n for n in names if running(n)]:
                subprocess.run(["sudo", "-n", "systemctl", "kill", "--signal=SIGKILL", name], timeout=10)
            time.sleep(2)
            return "stopped after a forced kill" if not any(running(n) for n in names) else "still running"
        except Exception as e:
            return "could not be stopped (%s)" % e

    def run_shutdown(self, why="", goodbye=None):
        """A clean power-off in visible steps. Each step is written to the log and to /status (shutdown.steps), so a
        viewer sees what really happened instead of assuming it. The last step is the poweroff command itself; after
        that the robot stops answering, which is the only proof of the end and is checked by the viewer, not claimed here."""
        import subprocess
        if self.shutting_down:
            return
        self.shutting_down = True; self.state = "shutting down"
        self.shutdown_steps = []
        self.shutdown_step("Shutdown requested" + (" (%s)" % why if why else ""))
        try:
            self.motion.stop(); self.shutdown_step("Motion stopped, standing still")
        except Exception as e:
            self.shutdown_step("Could not stop motion (%s); continuing" % e)
        if goodbye:
            try:
                if self.say(goodbye, quiet_ok=True):
                    self.shutdown_step("Said goodbye")
                else:
                    self.shutdown_step("Goodbye not spoken (muted or the voice service failed); continuing")
            except Exception as e:
                self.shutdown_step("Could not speak (%s); continuing" % e)
        self.shutdown_step("Robot's own service: " + self.stop_vendor_service())
        try:
            self.memory.checkpoint(); getattr(os, "sync", lambda: None)(); self.shutdown_step("Memory and files saved to disk")
        except Exception as e:
            self.shutdown_step("Saving to disk reported a problem (%s)" % e)
        try:
            self.ledger.mark_clean(low=str(why).startswith("battery"))      # tell the next start how this run ended
        except Exception:
            pass
        self.end_history("low battery, clean shutdown" if str(why).startswith("battery") else "clean shutdown")
        self.shutdown_step("Sending the power-off command. The robot stops answering in a few seconds")
        self.quit.set()
        subprocess.Popen(["sudo", "-n", "systemctl", "poweroff"])

    def monitor_loop(self):
        last, n = time.monotonic(), 0
        while not self.quit.is_set():
            now = time.monotonic()
            if self.charger.charging:
                self.ledger.recharge(now - last, config.CHARGE_CREDIT)
            else:
                self.ledger.add(now - last, self.battery_weight())          # run time since the last charge, saved to a file every 30 s
            last = now
            if n % config.CHARGE_SAMPLE_SECONDS == 0:
                self.watch_charger()
            self.check_clock()
            if n % config.HISTORY_SAMPLE_SECONDS == 0:
                self.record_sample()
            if n % 21600 == 0:
                self.prune_history()
            if n % 15 == 0:
                self.read_battery()
                try:
                    self.photos.clean_old()
                except Exception:
                    pass
            n += 1
            self.quit.wait(1)

    # ---------- history ----------
    def check_clock(self):
        """The robot has no clock chip. When the network sets the time, move this run's history by the same jump."""
        off = time.time() - time.monotonic()
        if abs(off - self._clock_offset) > 30:
            delta = off - self._clock_offset
            self._clock_offset = off
            try:
                if self.history:
                    self.history.shift_session(delta)
                self.event("clock", "the clock moved by %d seconds (set by the network); history times corrected" % int(delta))
            except Exception as ex:
                print("[history] %s" % ex, flush=True)

    def record_sample(self):
        if not self.history:
            return
        try:
            sysv, self._cpu_counters = hist.read_system(self._cpu_counters)
            h = self.health()
            g = gemini.STATS
            failed = ""
            try:
                ls = self.wifi.last_steps
                failed = ls["failed"] if ls else ""
            except Exception:
                pass
            info = self.battery_info()
            self.history.sample(pct=info["percent"], run_min=round(self.ledger.run_seconds / 60.0, 1) if hasattr(self.ledger, "run_seconds") else None,
                                minutes_left=info["minutes_left"], cpu_pct=sysv["cpu_pct"], load1=sysv["load1"], temp_c=h.get("cpu_temp_c"),
                                mem_pct=sysv["mem_pct"], disk_free_mb=sysv["disk_free_mb"], wifi_dbm=h.get("wifi_dbm"), wifi_failed=failed,
                                state=self.state, gemini_calls=g.calls, gemini_errors=g.errors)
        except Exception as ex:
            print("[history] sample failed: %s" % ex, flush=True)

    def mark(self, kind, text):
        """A note only for the history (a chart marker), not for the chat or the log."""
        try:
            if self.history:
                self.history.event(kind, text)
        except Exception:
            pass

    def prune_history(self):
        try:
            if self.history:
                self.history.prune()
        except Exception as ex:
            print("[history] prune failed: %s" % ex, flush=True)

    def end_history(self, reason):
        try:
            if self.history:
                self.history.end_session(reason, self.pct())
        except Exception:
            pass

    # ---------- speaking ----------
    def say(self, text, quiet_ok=False):
        text = trim_words(text)
        if not text:
            return
        self.last_said = written(text)
        self.event("said", self.last_said if not self.voice.muted else "(muted) " + self.last_said)
        prev, self.state = self.state, "speaking"
        try:
            spoken = self.voice.speak(text)
        finally:
            self.state = prev
        if spoken is False and not self.voice.muted:
            if not wifi.reachable():
                self.tell_no_network()
            elif gemini.STATS.credit_gone:
                self.tell_offline(wifi.SAY_NO_CREDIT)
            elif gemini.voice_used_up:
                self.tell_offline(wifi.SAY_NO_VOICE)
        return spoken

    def tell_no_network(self):
        """He cannot think or talk without the network. He says that much from a saved sound, so people know he is working."""
        failed = (self.wifi.last_steps or {}).get("failed")
        self.tell_offline(wifi.SAY_NO_WIFI if failed in wifi.Watch.LINK_FAILS else wifi.SAY_NO_INTERNET)

    def tell_offline(self, text):
        """A sentence that needs no new speech: saved on the robot, else two beeps. Not over and over."""
        if time.monotonic() - self.told_no_network_at < 15:
            return
        self.told_no_network_at = time.monotonic()
        self.event("said", text)
        try:
            self.voice.speak_offline(text)
        except Exception as e:
            self.event("error", "could not play a saved sentence: %s" % e)

    def move_with_speech(self, playing):
        """Called by the voice as a sentence starts and ends: hands, head and a sway while he talks."""
        if playing:
            self.stop_thinking()
        if not playing:
            if self._talk:
                stop, thread = self._talk
                stop.set(); thread.join(timeout=10); self._talk = None
            return
        if (self._talk or self.shutting_down or self.performing or self.fallen
                or self.level() in ("critical", "stop")):
            return
        stop = threading.Event()

        calm = self.presenting
        steps = self.may_step()

        def job():
            try:
                self.motion.talk(stop, calm, steps)
            except Exception as e:
                self.event("error", "movement while talking failed: %s" % e)
        thread = threading.Thread(target=job, daemon=True)
        self._talk = (stop, thread)
        thread.start()

    # ---------- the small signs of a conversation ----------
    def your_turn(self):
        """A nod towards the person: he is ready to listen."""
        self.stop_thinking()
        if not (self.performing or self.fallen or self.shutting_down):
            threading.Thread(target=self.motion.your_turn, args=(self.attention,), daemon=True).start()

    def start_thinking(self):
        """If no answer comes soon, tilt the head, so the person sees he is working on it."""
        if self._thinking is None:
            self._side = -self._side
            self._thinking = threading.Timer(config.THINK_AFTER_SECONDS, self.motion.thinking, args=(self._side,))
            self._thinking.daemon = True
            self._thinking.start()

    def stop_thinking(self):
        if self._thinking is not None:
            self._thinking.cancel()
            self._thinking = None

    def look_at_person(self):
        """One small turn of the head towards the face he can see: eye contact."""
        if not (config.ATTEND_ENABLED and self.faces):
            return
        try:
            frame = self.camera.frame()
            off = None if frame is None else self.faces.offset(frame)
        except Exception as e:
            self.event("error", "looking for your face failed: %s" % e)
            return
        if off is None or max(abs(off[0]), abs(off[1])) < config.ATTEND_DEADBAND:
            return
        pitch, yaw = self.attention                       # positive is up, and his left
        self.attention = (int(max(-150, min(150, pitch - off[1] * config.ATTEND_GAIN))),
                          int(max(-250, min(250, yaw - off[0] * config.ATTEND_GAIN))))
        self.motion.glance(*self.attention)

    def find_person(self):
        """Called by voice with no face in view: look a little left and right for one (the head only), and stay turned to
        the first face he finds. If there is none he looks back to where he was."""
        if not (config.ATTEND_ENABLED and self.faces):
            return
        home = self.attention
        try:
            for yaw in (home[1], 150, -150):
                if yaw != home[1]:
                    self.motion.glance(home[0], yaw, 500)
                    time.sleep(0.8)                    # the head turns, then the camera needs a moment
                frame = self.camera.frame()
                if frame is not None and self.faces.offset(frame) is not None:
                    self.attention = (home[0], yaw)
                    self.look_at_person()
                    self.event("see", "turned towards a face")
                    return
            self.motion.glance(*home)
        except Exception as e:
            self.event("error", "looking for a face failed: %s" % e)

    def attend_until(self, done):
        """While the conversation goes on and he is not talking, keep his face towards yours. done: a threading.Event."""
        self.find_person()
        while not done.wait(config.ATTEND_SECONDS):
            if not (self.voice.speaking or self.performing or self.quit.is_set()):
                self.look_at_person()

    def may_step(self):
        battery_percent = self.pct()
        return battery_percent is None or battery_percent >= config.STEP_MIN_BATTERY

    # ---------- settings ----------
    def apply_settings(self, data):
        self.presenting = bool(data.get("presenting"))
        self.brain.presenting = self.presenting
        self.brain.character = data.get("character") or self.default_character

    def change_settings(self, changes):
        data = settings.save(changes)
        self.apply_settings(data)
        self.event("settings", "changed: %s" % ", ".join(sorted(changes)))
        return data

    def set_presenting(self, on):
        if on != self.presenting:
            self.change_settings({"presenting": bool(on)})

    # ---------- things a conversation can ask for ----------
    def photo(self):
        j = self.camera.jpeg()
        if not j:
            return "Your camera is not giving a picture right now."
        path, uploaded = self.photos.take_and_back_up(j, "Photo taken by E2")
        self.event("photo", ("uploaded " if uploaded else "saved on the robot ") + os.path.basename(path))
        return "You took the photo." if uploaded else "You took the photo. It is only saved on you, not in Google Photos."

    def keep_fact(self, fact):
        if fact and self.brain.who and self.memory.may_remember(self.brain.who):
            self.memory.add_fact(self.brain.who, fact)
            return "You will remember it."
        return "You only keep notes for Iwan, and you have not been told this is him."

    def gestures(self, what):
        """Looks and waves. Returns False if the body would not."""
        if self.level() in ("critical", "stop"):
            return False
        try:
            if what == ["wave"]:
                return self.motion.wave()
            if what == ["step"]:
                return self.may_step() and self.motion.step()
            return all([self.motion.do(g, hold=0.4, ms=700) for g in what])
        except Exception as e:
            self.event("error", "movement failed: %s" % e)
            return False

    def local_command(self, text):
        """The few spoken commands E2 acts on himself in a live conversation; the rest is Gemini's job."""
        kind, arg = self.brain.classify(text)
        if kind == "charged":
            self.ledger.charged(); self.battery_notice = ""
            self.event("battery", "charge confirmed by voice; run time since charge set to 0")
        elif kind == "quiet":
            self.voice.muted = True
        elif kind == "talk":
            self.voice.muted = False
        elif kind == "presenting":
            self.set_presenting(arg)
        elif kind == "name":
            self.brain.who = self.memory.canonical(arg)
        elif kind == "enrol" and self.brain.who and self.memory.may_remember(self.brain.who):
            threading.Thread(target=self.enrol_face, args=(self.brain.who,), daemon=True).start()

    def remember_later(self, lines):
        def job():
            try:
                self.brain.remember_chat(lines)
            except Exception as e:
                self.event("error", "could not remember the chat: %s" % e)
        if lines:
            threading.Thread(target=job, daemon=True).start()

    def move(self, what):
        """A movement asked for by voice. It says it first, then moves, so the two never fight over the body."""
        if self.level() in ("critical", "stop"):
            self.say("I am too sleepy to move. My battery is tiny."); return
        if what == ["step"]:
            self.motion.last_step = time.monotonic()          # so he does not also step while saying this
        self.say(random.choice(("Okay! Watch me!", "Ooh, yes! Look!", "Here I go!")))
        if not self.gestures(what):
            self.say("Uh oh. My body will not do that right now.")

    def emergency_stop(self, why):
        self.event("stop", why)
        self.voice.shut_up()
        self.motion.stop()

    # ---------- dances the app asks for ----------
    def dance(self, name):
        """Starts a dance from config.DANCES in the background. Returns None, or a sentence saying why E2 will not."""
        d = next((x for x in config.DANCES if x["id"] == name), None)
        if d is None:
            return "I do not know that dance."
        with self.dance_lock:
            if self.performing or self.shutting_down or self.state not in ("idle",):
                return "I am busy. Try again when I am idle."
            pct = self.pct()
            if pct is not None and pct < config.DANCE_MIN_BATTERY:
                return "My battery is too low to dance."
            self.wake_from_sleep()
            if self.motion.steady_posture(1.0) != "upright":
                return "I am not standing still and upright."
            self.performing = d["id"]
            self.state = "dancing"

        def job():
            try:
                self.event("dance", d["label"])
                why = self.motion.perform(d)
                if why:
                    self.event("dance", "%s stopped: %s" % (d["label"], why))
            except Exception as e:
                self.event("error", "dance failed: %s" % e)
            finally:
                self.last_activity = time.monotonic()
                self.performing = ""
                if self.state == "dancing":
                    self.state = "idle"
        threading.Thread(target=job, daemon=True).start()
        return None

    # ---------- people ----------
    def identify(self):
        if not self.faces:
            return
        frame = self.camera.frame()
        for _ in range(30):                         # just woken: the camera needs a moment for its first picture
            if frame is not None:
                break
            time.sleep(0.1); frame = self.camera.frame()
        if frame is None:
            return
        try:
            name, score = self.faces.identify(frame)
        except Exception as e:
            self.event("error", "face check failed: %s" % e)
            return
        if name:
            if self.brain.who != name:
                self.event("see", "recognised %s (%.2f)" % (name, score))
            self.brain.who = name

    def enrol_face(self, name):
        if not self.faces:
            return False, "my face recognition is not ready"
        frames = []
        for _ in range(8):
            f = self.camera.frame()
            if f is not None:
                frames.append(f)
            time.sleep(0.4)
        return self.faces.enrol(name, frames)

    # ---------- sleep ----------
    def go_to_sleep(self):
        self.asleep = True
        self.event("sleep", "quiet for %d s: camera off, no fidgets; the wake word wakes me" % int(config.SLEEP_AFTER_SECONDS))
        try:
            self.camera.stop()
        except Exception as e:
            self.event("error", "could not turn the camera off: %s" % e)

    def wake_from_sleep(self):
        """Camera back on, and the quiet timer restarted. Safe to call when already awake."""
        self.last_activity = time.monotonic()
        if not self.asleep:
            return
        self.asleep = False
        self.event("sleep", "waking up: camera on")
        try:
            self.camera.start()
        except Exception as e:
            self.event("error", "could not turn the camera on: %s" % e)

    # ---------- getting up ----------
    def evidence_photo(self, tag):
        """One picture for later, taken when he decides to get up, so it can be seen whether he really was lying down. It is the
        picture the camera already makes (nothing is switched on or off, and nobody is told). It stays on the robot, the newest few only."""
        try:
            j = self.camera.jpeg()
            if not j:
                return
            os.makedirs(config.EVIDENCE_DIR, exist_ok=True)
            path = os.path.join(config.EVIDENCE_DIR, "%s_%s.jpg" % (tag, time.strftime("%Y%m%d_%H%M%S")))
            with open(path, "wb") as f:
                f.write(j)
            old = sorted(n for n in os.listdir(config.EVIDENCE_DIR) if n.endswith(".jpg"))
            for n in old[:-config.EVIDENCE_KEEP]:
                os.remove(os.path.join(config.EVIDENCE_DIR, n))
            self.event("getup", "kept a picture of this moment: %s" % os.path.basename(path))
        except Exception as e:
            print("[getup] could not keep a picture: %s" % e, flush=True)

    def trace_imu(self, seconds):
        """The first seconds after start: his tilt reading once a second, as the posture check sees it. Written to the log only."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.quit.is_set():
            v = self.motion.imu()
            if v:
                print("[imu] x=%.2f y=%.2f z=%.2f -> %s" % (v[0], v[1], v[2], self.motion.posture(v)), flush=True)
            else:
                print("[imu] no reading", flush=True)
            time.sleep(1.0)

    def try_get_up(self, why):
        """One guarded attempt. Limited to GETUP_MAX_ATTEMPTS per GETUP_WINDOW_SECONDS so it can never loop."""
        now = time.monotonic()
        self.getup_times = [t for t in self.getup_times if now - t < config.GETUP_WINDOW_SECONDS]
        if len(self.getup_times) >= config.GETUP_MAX_ATTEMPTS:
            if not self.fallen:
                self.fallen = True
                self.event("error", "fallen and out of get-up attempts; waiting for help")
                self.say("I have fallen and I could not get up. Could someone help me, please?", quiet_ok=True)
            return False
        posture = self.motion.steady_posture(1.5)
        if posture in ("upright",):
            self.fallen = False
            return True
        if posture == "other":
            # moving (carried, held) or not clearly lying: never a fall, never a get-up, and no call for help
            self.event("getup", "%s: not lying still, so not trying to get up" % why)
            return False
        if posture != "front" and posture != "back":
            if not self.fallen:
                self.fallen = True
                self.event("error", "lying on my side, which I cannot get up from; waiting for help")
                self.say("I am lying on my side. Could someone help me, please?", quiet_ok=True)
            return False
        self.getup_times.append(now)
        self.state = "getting up"
        self.event("getup", "%s: lying %s, getting up (%s)" % (why, "face down" if posture == "front" else "on my back", self.motion.reading_text()))
        self.evidence_photo("getup")
        self.voice.shut_up()
        ok = False
        try:
            ok = self.motion.get_up(posture)
        except Exception as e:
            self.event("error", "get-up failed: %s" % e)
        self.state = "idle"
        self.fallen = not ok
        self.event("getup", "standing again" if ok else "get-up did not work (%s)" % self.motion.last_error)
        return ok

    def watch_for_fall(self):
        """Called about once a second from the main loop. Lying down steadily for GETUP_LYING_SECONDS counts as fallen."""
        p = self.motion.posture()
        if p in ("front", "back", "side"):
            if self.lying_since is None:
                self.lying_since = time.monotonic()
            elif time.monotonic() - self.lying_since >= config.GETUP_LYING_SECONDS and config.AUTO_GET_UP:
                self.lying_since = None
                self.say("Oops. I have fallen. Getting up.", quiet_ok=True)
                if self.try_get_up("fall detected") and not self.woke:
                    self.wake_up()          # the power-on get-up needed a retry: still say hello once he is standing
        else:
            self.lying_since = None
            if p == "upright":
                self.fallen = False

    # ---------- the day ----------
    def start_greeting(self, frames):
        """Ask Gemini for the wake-up hello in the background and return at once. The caller waves meanwhile, then calls the
        returned function for the line ("" when Gemini gave none)."""
        who = self.brain.who
        topic = random.choice(("something you can see in the pictures", "what the people or the person in front of you might be doing",
                               "how you feel after your nap", "something you want to do today", "a little question for whoever is there"))
        ask = ("You have just woken up from a nap. You looked left, right and up; the pictures are in that order. "
               "Say hello in one short sentence, at most 15 words, about %s." % topic)
        old = [r["text"] for r in self.memory.recent(300) if r["kind"] == "greeting"][-5:]
        if old:
            ask += " Say something quite different from these earlier hellos: " + " / ".join(old)
        if who:
            ask += " Start by greeting %s by first name." % who.split()[0]
        else:
            ask += " Start with a short good-%s greeting, and do not use anyone's name." % time_of_day()
        system = self.brain.system_prompt()

        box = {"line": ""}

        def job():
            try:
                box["line"] = trim_words(gemini.chat(system, [("user", ask)], image_jpeg=frames or None), config.WAKE_UP_MAX_WORDS)
            except gemini.GeminiError:
                pass
            except Exception as e:
                self.event("error", "the hello could not be written: %s" % e)
        worker = threading.Thread(target=job, daemon=True)
        worker.start()

        def result():
            worker.join(60)
            return box["line"]
        return result

    def wake_up(self):
        self.woke = True; self.last_activity = time.monotonic()
        self.state = "waking"
        self.event("state", "waking up")
        seen = []
        try:
            self.motion.neutral()
            time.sleep(1.5)
            self.motion.calibrate_rest()
            self.motion.look_around(during=lambda: seen.append(self.camera.jpeg()))
        except Exception as e:
            self.event("error", "wake-up movement failed: %s" % e)
        time.sleep(0.5)
        self.identify()
        seen.append(self.camera.jpeg())                      # and one straight ahead
        frames = [f for f in seen if f]
        greeting = self.start_greeting(frames)                    # Gemini writes the hello while he waves
        try:
            self.motion.wave()                                    # hello!
        except Exception as e:
            self.event("error", "wave failed: %s" % e)
        dance = None
        if config.DANCE_ENABLED:
            def dance_job():
                try:
                    self.event("state", "break dance")
                    self.motion.happy_dance(self.pct())
                except Exception as e:
                    self.event("error", "dance failed: %s" % e)
            dance = threading.Thread(target=dance_job, daemon=True); dance.start()       # he dances while he talks
            self.state = "dancing"
        line = greeting()
        line = line or "Yaaawn! Good %s! I am up, I am up!" % time_of_day()
        self.memory.log("greeting", written(line))
        self.say(line)
        if dance is not None:
            dance.join(timeout=30)
        if self.ledger.needs_check:
            self.event("battery", "last run ended low or without a clean stop; asking if he was charged")
            self.say("My battery was low when I last slept. Did you charge me? Please say: I am charged.", quiet_ok=True)
        self.last_wake = time.monotonic()
        self.state = "idle"
        self.reply_window_pending = config.GREETING_REPLY_SECONDS > 0

    def converse(self, reply_window=False):
        try:
            self._converse(reply_window)
        finally:
            self.talk_mode = ""

    def _converse(self, reply_window=False):
        """reply_window: he has just said hello and listens for GREETING_REPLY_SECONDS without a wake word. Only the room's
        loudness is watched until someone speaks, so nothing leaves the robot before that. It is turn by turn: the
        real-time call would need the first words, and those are gone while it opens."""
        self.wake_from_sleep()
        self.state = "listening"
        self.last_wake = time.monotonic()
        lead = []
        if reply_window:
            self.event("listen", "listening for a reply to my hello (%d s)" % config.GREETING_REPLY_SECONDS)
        else:
            self.event("wake", "wake word heard")
            self.voice.shut_up()
        self.voice.phrase.close()             # the conversation needs the microphone
        if not reply_window:
            self.voice.chime()
        if reply_window:
            self.brain.reset()                # so that his answer knows what he just said
            self.brain.history = [("user", "(You have just woken up and said hello.)"), ("model", self.last_said or "Hello!")]
            lead = list(self.brain.history)       # the history is cut to its newest turns, so he is told apart by identity
        if config.LIVE_ENABLED and not reply_window:
            threading.Thread(target=self.identify, daemon=True).start()
            live = Live(self)
            self.state = "listening"
            started = time.monotonic()
            self.talk_mode = "real time"
            connected = live.run()
            self.live_failed = not connected
            # a bad link lets the call open and then nothing arrives: never just go quiet
            if not self.quit.is_set() and not self.shutting_down and (
                    (connected and not live.lines and self.network_trouble_at >= started) or not wifi.reachable()):
                self.tell_no_network()
                self.state = "idle"
                if not connected:
                    return
            if connected:
                self.remember_later(live.lines)
                self.last_activity = time.monotonic()
                self.state = "idle"
                return
        self.talk_mode = "turn by turn"
        # Start listening at once. Face recognition takes seconds, and doing it first made Tony deaf to the first words.
        if not reply_window:
            threading.Thread(target=self.identify, daemon=True).start()
            self.brain.reset()
        attending = threading.Event()
        threading.Thread(target=self.attend_until, args=(attending,), daemon=True).start()
        try:
            self._turns(reply_window, lead)
        finally:
            attending.set()

    def _turns(self, reply_window, lead):
        first = True
        asked_again = reply_window          # he asks once to hear it again, never twice in a row. Not after his hello: a noise there is not a reply
        while not self.quit.is_set():
            self.state = "listening"
            # the first turn: be quick to give up (someone set off the wake word by accident); follow-ups: stay open longer
            if not (first and reply_window):
                self.your_turn()
            wait = None if first else config.CONVERSATION_FOLLOWUP_SECONDS
            if first and reply_window:
                wait = config.GREETING_REPLY_SECONDS
            text = self.voice.listen(wait)
            first = False
            if not text:
                if not wifi.reachable():
                    self.tell_no_network(); break
                info = self.voice.last_info
                if gemini.STATS.credit_gone:
                    self.tell_offline(wifi.SAY_NO_CREDIT); break
                if info.get("result") != "no speech started" and not asked_again and not self.quit.is_set():
                    asked_again = True          # something was said, but it did not come out as words
                    self.event("listen", "I did not catch that (%s); asking again" % info.get("result", "?"))
                    self.say("Sorry, I did not catch that. Can you say it again?")
                    continue
                if info.get("result") == "no speech started":
                    self.event("listen", "Quiet, so I closed the conversation. Say the wake word to start again.")
                else:
                    self.event("listen", "I did not catch anything (%s; loudest %s, needs %s)"
                               % (info.get("result", "?"), info.get("loudest", "?"), info.get("threshold", "?")))
                break
            asked_again = False
            self.last_heard = text
            self.event("heard", text)
            self.state = "thinking"
            self.start_thinking()
            more = self.handle(text)
            self.stop_thinking()
            if not more:
                break
        self.remember_later([("grown-up" if role == "user" else "E2", t) for role, t in self.brain.history if (role, t) not in lead])
        self.state = "idle"

    def handle(self, text):
        """One thing Iwan said. Returns False when the conversation is over."""
        self.wake_from_sleep()
        kind, arg = self.brain.classify(text)
        if kind == "stop":
            self.emergency_stop("said stop"); self.say("Okay! Still as a statue."); return False
        if kind == "quiet":
            self.say("Okay, I will be quiet. Say, you can talk, when you want me back."); self.voice.muted = True; return False
        if kind == "charged":
            self.ledger.charged(); self.battery_notice = ""
            self.event("battery", "charge confirmed by voice; run time since charge set to 0")
            self.say("Yay! Thank you! I am full of energy!"); return True
        if kind == "talk":
            self.voice.muted = False; self.say("Peekaboo! I am back!"); return True
        if kind == "bye":
            self.say("Okay, bye bye!")
            if not self.presenting:
                self.gestures(["wave"])
            return False
        if kind == "presenting":
            self.set_presenting(arg)
            self.say("Okay. I will be very good." if arg else "Yay! Playtime!"); return True
        if kind == "photo":
            j = self.camera.jpeg()
            if not j:
                self.say("My camera is not giving me a picture right now."); return True
            path, uploaded = self.photos.take_and_back_up(j, "Photo taken by E2")
            self.event("photo", ("uploaded " if uploaded else "saved on the robot ") + os.path.basename(path))
            self.say("Cheese! Got it!" if uploaded else "I took it, but I am not signed in to Google Photos yet, so it is only on me."); return True
        if kind == "name":
            canon = self.memory.canonical(arg)
            if canon:
                self.brain.who = canon
                self.say("Hello %s!" % canon.split()[0])
            else:
                self.brain.who = None
                self.say("Nice to meet you, %s. I only remember Iwan for now, so I will not keep your face or your name." % arg.split()[0])
            return True
        if kind == "enrol":
            if not self.brain.who or not self.memory.may_remember(self.brain.who):
                self.say("Tell me who you are first. I only remember Iwan for now."); return True
            self.say("Hold still and look at me.")
            ok, why = self.enrol_face(self.brain.who)
            self.say("Now I will know you by sight." if ok else "That did not work: %s." % why); return True
        if kind == "remember":
            if self.brain.who and self.memory.may_remember(self.brain.who):
                self.memory.add_fact(self.brain.who, arg)
                self.say("I will remember that.")
            else:
                self.say("I only keep notes for Iwan. Tell me who you are first.")
            return True
        if kind == "move":
            self.move(arg); return True
        image = self.camera.jpeg()                # he always has his eyes: no special words are needed to make him look
        if kind == "see":
            self.identify()
        try:
            reply = self.brain.reply(text, image_jpeg=image)
        except gemini.GeminiError as e:
            self.event("error", "Gemini: %s" % e)
            if gemini.STATS.credit_gone:
                self.tell_offline(wifi.SAY_NO_CREDIT); return False
            self.say("Sorry! My thinking got all muddled. Say it again?"); return True
        self.say(reply)
        return True

    def run(self):
        self.camera.start()
        threading.Thread(target=self.trace_imu, args=(config.IMU_TRACE_SECONDS,), daemon=True).start()
        self.brain.where.sentence()          # start finding out where he is
        try:
            self.faces = Faces(self.memory)
        except Exception as e:
            self.event("error", "face recognition off: %s" % e)
        threading.Thread(target=self.monitor_loop, daemon=True).start()
        wifi.Watch(self, self.wifi, self.bluetooth).start()
        from .status import serve
        threading.Thread(target=serve, args=(self,), daemon=True).start()
        time.sleep(3)
        for _ in range(3):
            self.read_battery()
            time.sleep(0.5)
        self.anchor_battery()
        self.measure_battery_at_start()
        if self.level() in ("critical", "stop"):
            self.event("battery", "too low to wake up (%s%%)" % self.pct_text())
        else:
            # Powered on lying down (fell over, or put down on its back): get up first, then wake up.
            standing = True
            first = self.motion.steady_posture(2.0) if config.AUTO_GET_UP else "other"
            self.event("getup", "power-on reading: %s (%s)" % (first, self.motion.reading_text()))
            if first in ("front", "back", "side"):
                standing = self.try_get_up("at power-on")
            if standing:
                self.wake_up()
        next_fidget = time.monotonic() + random.uniform(config.FIDGET_MIN_SECONDS, config.FIDGET_MAX_SECONDS)
        while not self.quit.is_set():
            lvl = self.battery_gate()
            self.tell_charger_news()
            if self.performing:                     # dancing: the music would set off the wake word, and a lean is not a fall
                time.sleep(0.5)
                continue
            self.watch_for_fall()
            if self.maybe_shutdown_empty(lvl):
                break
            if (config.SLEEP_ENABLED and not self.asleep and self.state == "idle"
                    and time.monotonic() - self.last_activity > config.SLEEP_AFTER_SECONDS):
                self.go_to_sleep()
            if self.reply_window_pending:
                self.reply_window_pending = False
                if not (self.asleep or self.fallen or self.voice.muted or self.shutting_down):
                    self.converse(reply_window=True)
                    next_fidget = time.monotonic() + random.uniform(config.FIDGET_MIN_SECONDS, config.FIDGET_MAX_SECONDS)
                continue
            if self.voice.wait_for_wake(1.0) or self.listen_asked.is_set():
                self.listen_asked.clear()
                self.converse()
                next_fidget = time.monotonic() + random.uniform(config.FIDGET_MIN_SECONDS, config.FIDGET_MAX_SECONDS)
            elif time.monotonic() >= next_fidget and not self.asleep and not self.presenting:
                if lvl in ("ok", "low", "unknown"):
                    try:
                        if self.motion.fidget():
                            self.fidget_count += 1
                    except Exception as e:
                        self.event("error", "fidget failed: %s" % e)
                        self.motion.stop()
                next_fidget = time.monotonic() + random.uniform(config.FIDGET_MIN_SECONDS, config.FIDGET_MAX_SECONDS)

def main():
    import faulthandler, signal
    faulthandler.enable()          # if a native library crashes the program (issue E23), the log shows which thread and line
    t = Tony()
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))        # a normal stop (systemctl stop or restart) must reach the finally below
    try:
        t.run()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        t.quit.set()
        try:
            if not t.shutting_down:
                t.ledger.mark_clean(low=False)
                t.end_history("E2 stopped (service stop or restart)")
        except Exception:
            pass
        try:
            t.motion.stop()
        except Exception:
            pass

if __name__ == "__main__":
    main()
