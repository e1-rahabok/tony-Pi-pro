"""Wi-Fi for E2 at different venues (hotels, offices, home).

NetworkManager already keeps every saved network and joins whichever one is in range. This module only ADDS networks, switches
between them with a safe way back, and makes E2's own hotspot when he has no network at all. Rules that keep the robot reachable:
- It never deletes the network that is in use, and never deletes the last saved network.
- Switching to a new network goes back to the old one if the new one does not connect.
- A password is only passed to nmcli. It is never logged, never kept in a variable longer than the call, and never sent back.
NetworkManager stores the password in a file that only root can read.
The robot's vendor service wifi.service deletes ALL saved networks at every boot. tools/deploy_tony.sh turns it off (see the guide).
"""
import os
import random
import re
import subprocess
import threading
import time
from . import config

HOTSPOT_NAME = "E2-hotspot"
_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no look-alike letters

class WifiError(Exception):
    pass

def split_terse(line):
    """Split one line of `nmcli -t` output on ':' (nmcli writes a literal colon as '\\:' and a backslash as '\\\\')."""
    out, cur, i = [], "", 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            cur += line[i + 1]; i += 2; continue
        if ch == ":":
            out.append(cur); cur = ""
        else:
            cur += ch
        i += 1
    out.append(cur)
    return out

def check_ssid(ssid):
    if not isinstance(ssid, str) or not ssid.strip():
        raise WifiError("The network name is empty.")
    if len(ssid.encode("utf-8")) > 32:
        raise WifiError("A network name can have at most 32 characters.")
    if any(c in ssid for c in "\n\r\x00"):
        raise WifiError("The network name has a character that is not allowed.")
    if ssid == HOTSPOT_NAME:
        raise WifiError("That name is used for E2's own network.")
    return ssid

def check_password(password):
    if password is None or password == "":
        return ""
    if not isinstance(password, str) or any(c in password for c in "\n\r\x00"):
        raise WifiError("The password has a character that is not allowed.")
    if not 8 <= len(password) <= 63:
        raise WifiError("A Wi-Fi password has 8 to 63 characters.")
    return password

class Probe:
    """The real checks for the last two Wi-Fi steps. Kept apart so tests can use a fake one."""
    def gateway(self):
        try:
            out = subprocess.run(["ip", "-4", "route", "show", "dev", config.WIFI_IFACE], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""
        for line in out.splitlines():
            if line.startswith("default via "):
                return line.split()[2]
        return ""

    def gateway_answers(self, gw):
        """The router answers a ping, or at least its hardware address is known (some networks block ping)."""
        try:
            if subprocess.run(["ping", "-c", "1", "-W", "2", "-I", config.WIFI_IFACE, gw], capture_output=True, timeout=6).returncode == 0:
                return True
            out = subprocess.run(["ip", "neigh", "show", gw, "dev", config.WIFI_IFACE], capture_output=True, text=True, timeout=5).stdout
            return "lladdr" in out and "FAILED" not in out and "INCOMPLETE" not in out
        except (OSError, subprocess.TimeoutExpired):
            return False

    def internet(self, source_ip):
        """A real connection to the internet, made from the Wi-Fi address (so a cable cannot hide a Wi-Fi fault)."""
        import socket
        s = socket.socket()
        try:
            s.settimeout(3); s.bind((source_ip, 0)); s.connect(("1.1.1.1", 443)); return True
        except OSError:
            return False
        finally:
            s.close()

class NullProbe:
    """Used when nmcli is faked in tests: no real network checks."""
    def gateway(self): return ""
    def gateway_answers(self, gw): return False
    def internet(self, source_ip): return False

STEP_ORDER = [("seen", "Seen"), ("joined", "Joined"), ("address_given", "Address given"),
              ("gateway_reached", "Gateway reached"), ("internet_reached", "Internet reached")]

class Wifi:
    def __init__(self, run=None, probe=None):
        self._run_fn = run
        self.probe = probe or (Probe() if run is None else NullProbe())
        self.last_steps = None
        self._steps_lock = threading.Lock()
        self.switch_lock = threading.Lock()
        self.switching = False
        self.last_switch = ""        # a plain sentence about the last switch, for the app

    # ---------- nmcli ----------
    def nm(self, *args, timeout=20):
        if self._run_fn:
            return self._run_fn(list(args), timeout)
        try:
            p = subprocess.run(config.WIFI_NMCLI + list(args), capture_output=True, text=True, timeout=timeout)
            return p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            return 124, "", "timed out"
        except OSError as e:
            return 127, "", str(e)

    def _rows(self, *args, timeout=20):
        rc, out, _ = self.nm("-t", *args, timeout=timeout)
        return [split_terse(l) for l in out.splitlines() if l.strip()] if rc == 0 else []

    # ---------- reading ----------
    def saved(self):
        """Saved Wi-Fi networks, not counting E2's own hotspot."""
        rows = self._rows("-f", "NAME,TYPE,ACTIVE", "con", "show")
        return [{"name": r[0], "active": r[2] == "yes"} for r in rows
                if len(r) >= 3 and r[1] == "802-11-wireless" and r[0] != HOTSPOT_NAME]

    def hotspot_active(self):
        rows = self._rows("-f", "NAME,TYPE,ACTIVE", "con", "show")
        return any(len(r) >= 3 and r[0] == HOTSPOT_NAME and r[2] == "yes" for r in rows)

    def wlan_state(self):
        """(connected, connection name) of the Wi-Fi device."""
        for r in self._rows("-f", "DEVICE,STATE,CONNECTION", "dev"):
            if len(r) >= 3 and r[0] == config.WIFI_IFACE:
                return r[1].startswith("connected"), r[2]
        return False, ""

    def wired_up(self):
        return any(len(r) >= 2 and r[0].startswith("eth") and r[1].startswith("connected") for r in self._rows("-f", "DEVICE,STATE", "dev"))

    def ip(self):
        rc, out, _ = self.nm("-g", "IP4.ADDRESS", "dev", "show", config.WIFI_IFACE)
        return out.strip().split("/")[0].splitlines()[0] if rc == 0 and out.strip() else ""

    def hotspot_ssid(self):
        try:
            tail = open("/sys/class/net/%s/address" % config.WIFI_IFACE).read().strip().replace(":", "")[-4:].upper()
        except OSError:
            tail = "0000"
        return "E2-" + tail

    def hotspot_password(self):
        """A password made once and kept in E2's own data folder. The app shows it so the owner can write it down."""
        path = os.path.join(config.DATA_DIR, "hotspot_password")
        try:
            with open(path) as f:
                pw = f.read().strip()
            if len(pw) >= 8:
                return pw
        except OSError:
            pass
        pw = "".join(random.SystemRandom().choice(_ALPHABET) for _ in range(10))
        try:
            os.makedirs(config.DATA_DIR, exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(pw)
        except OSError:
            pass
        return pw

    # ---------- the five steps (see docs/glossary.md) ----------
    def _in_scan_list(self):
        names = {s["name"] for s in self.saved()}
        have = {r[0] for r in self._rows("-f", "SSID", "dev", "wifi", "list", "--rescan", "no") if r}
        return bool(names & have)

    def steps(self, deep=True):
        """Seen, Joined, Address given, Gateway reached, Internet reached. Each step is only checked if the one before worked.
        deep=False skips the gateway and internet checks (they cost a few seconds) and keeps the last answer for them."""
        with self._steps_lock:
            connected, conn = self.wlan_state()
            hot = self.hotspot_active()
            if hot:
                res = {"steps": [], "failed": "", "mode": "hotspot", "at": time.time(),
                       "summary": "E2's own network is on. Join it from the phone to set up Wi-Fi."}
                self.last_steps = res
                return res
            joined = connected
            seen = joined or self._in_scan_list()
            ip = self.ip() if joined else ""
            gw_ok = inet_ok = None
            old = {s["key"]: s for s in (self.last_steps or {}).get("steps", [])}
            if ip:
                if deep:
                    gw = self.probe.gateway()
                    inet_ok = self.probe.internet(ip)
                    gw_ok = bool(inet_ok or (gw and self.probe.gateway_answers(gw)))
                else:
                    gw_ok = old.get("gateway_reached", {}).get("ok") if old.get("gateway_reached", {}).get("checked") else None
                    inet_ok = old.get("internet_reached", {}).get("ok") if old.get("internet_reached", {}).get("checked") else None
            good = {"seen": ("The network name is in the scan list.", "The network name is not in the scan list. The router may be off or too far away."),
                    "joined": ("Joined %s." % (conn or "the network"), "Not joined to any saved network."),
                    "address_given": ("Address given: %s." % ip, "The router gave no IPv4 address."),
                    "gateway_reached": ("The router answers.", "The router does not answer."),
                    "internet_reached": ("The internet answers.", "The internet does not answer. A hotel page may need a login.")}
            result = {"seen": seen, "joined": joined, "address_given": bool(ip), "gateway_reached": gw_ok, "internet_reached": inet_ok}
            out, failed, blocked = [], "", False
            for key, label in STEP_ORDER:
                v = result[key]
                if blocked or v is None:
                    out.append({"key": key, "label": label, "ok": False, "checked": False, "text": "Not checked yet."}); continue
                out.append({"key": key, "label": label, "ok": bool(v), "checked": True, "text": good[key][0 if v else 1]})
                if not v:
                    failed = failed or key; blocked = True
            ok_labels = [x["label"] for x in out if x["ok"]]
            if failed:
                names = dict(STEP_ORDER)
                summary = "Last step that worked: %s. Failed: %s." % (ok_labels[-1] if ok_labels else "none", names[failed])
            else:
                summary = "All five steps work." if all(x["ok"] for x in out) else "Checking the last steps."
            res = {"steps": out, "failed": failed, "mode": "client" if joined else "none", "summary": summary, "at": time.time()}
            self.last_steps = res
            return res

    def current_steps(self, max_age=30):
        s = self.last_steps
        if s is not None and time.time() - s["at"] <= max_age:
            return s
        return self.steps(deep=True)

    def kind_of(self, name):
        rc, out, _ = self.nm("-g", "connection.autoconnect-priority", "con", "show", "id", name)
        try:
            pr = int(out.strip().splitlines()[0]) if rc == 0 and out.strip() else 0
        except ValueError:
            pr = 0
        return "home" if pr >= config.WIFI_PRIORITY["home"] else "phone" if pr >= config.WIFI_PRIORITY["phone"] else "other"

    def set_kind(self, ssid, kind):
        """Home (100), phone hotspot (50) or other places (10). NetworkManager joins the highest one that is in range."""
        ssid = check_ssid(ssid)
        if kind not in config.WIFI_PRIORITY:
            raise WifiError("The kind must be home, phone or other.")
        if ssid not in {s["name"] for s in self.saved()}:
            raise WifiError("That network is not saved.")
        rc, _, err = self.nm("con", "modify", "id", ssid, "connection.autoconnect-priority", str(config.WIFI_PRIORITY[kind]))
        if rc != 0:
            raise WifiError("The robot could not change that. " + _tidy(err, ""))
        return True

    def snapshot(self):
        connected, conn = self.wlan_state()
        hot = self.hotspot_active()
        ssid, signal = "", None
        if connected and not hot:
            for r in self._rows("-f", "IN-USE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"):
                if len(r) >= 3 and r[0] == "*":
                    ssid = r[1]
                    try: signal = int(r[2])
                    except ValueError: pass
                    break
            ssid = ssid or conn
        return {
            "connected": connected, "ssid": ssid, "signal": signal, "ip": self.ip() if connected else "",
            "mode": "hotspot" if hot else ("client" if connected else "none"),
            "hotspot": {"active": hot, "ssid": self.hotspot_ssid(), "password": self.hotspot_password()},
            "saved": [dict(x, kind=self.kind_of(x["name"])) for x in self.saved()],
            "switching": self.switching, "last_switch": self.last_switch,
            "link": self.current_steps(),
        }

    def scan(self):
        rows = self._rows("-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes", timeout=25)
        saved = {s["name"] for s in self.saved()}
        best = {}
        for r in rows:
            if len(r) < 4 or not r[1]:
                continue
            try: sig = int(r[2])
            except ValueError: sig = 0
            cur = best.get(r[1])
            if cur is None or sig > cur["signal"]:
                best[r[1]] = {"ssid": r[1], "signal": sig, "secured": r[3].strip() not in ("", "--"), "saved": r[1] in saved, "active": r[0] == "*"}
        return sorted(best.values(), key=lambda n: -n["signal"])

    # ---------- changing ----------
    def add(self, ssid, password, kind="other"):
        """Save a network. Does NOT switch to it, so the robot stays reachable while you set things up."""
        ssid = check_ssid(ssid); password = check_password(password)
        if kind not in config.WIFI_PRIORITY:
            raise WifiError("The kind must be home, phone or other.")
        names = {s["name"] for s in self.saved()}
        if ssid in names:
            args = ["con", "modify", "id", ssid]
            args += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password] if password else ["wifi-sec.key-mgmt", ""]
        else:
            args = ["con", "add", "type", "wifi", "ifname", config.WIFI_IFACE, "con-name", ssid, "ssid", ssid,
                    "connection.autoconnect", "yes", "connection.autoconnect-priority", str(config.WIFI_PRIORITY[kind]),
                    "ipv4.may-fail", "no", "ipv4.dhcp-timeout", "20", "802-11-wireless.powersave", "2"]
            if password:
                args += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password]
        rc, _, err = self.nm(*args)
        if rc != 0:
            raise WifiError("The robot could not save the network. " + _tidy(err, password))
        return True

    def forget(self, ssid):
        ssid = check_ssid(ssid)
        saved = self.saved()
        if ssid not in {s["name"] for s in saved}:
            raise WifiError("That network is not saved.")
        if any(s["name"] == ssid and s["active"] for s in saved):
            raise WifiError("That network is in use now. Switch to another one first.")
        if len(saved) <= 1:
            raise WifiError("It is the only saved network. Add another one first, so the robot can always reconnect.")
        rc, _, err = self.nm("con", "delete", "id", ssid)
        if rc != 0:
            raise WifiError("The robot could not forget the network. " + _tidy(err, ""))
        return True

    def use(self, ssid):
        """Switch to a saved network in the background. The robot may drop off the network for up to about 30 seconds.
        If the new network does not connect, the old one is brought back."""
        ssid = check_ssid(ssid)
        saved = self.saved()
        if ssid not in {s["name"] for s in saved}:
            raise WifiError("That network is not saved yet. Save it first.")
        if not self.switch_lock.acquire(blocking=False):
            raise WifiError("The robot is already switching networks.")
        previous = next((s["name"] for s in saved if s["active"]), "")
        self.switching = True
        self.last_switch = "Switching to %s." % ssid
        def job():
            try:
                if self.hotspot_active():
                    self.nm("con", "down", "id", HOTSPOT_NAME)
                rc, _, _ = self.nm("con", "up", "id", ssid, timeout=45)
                ok = rc == 0 and self.wlan_state() == (True, ssid)
                if ok:
                    self.last_switch = "Connected to %s." % ssid
                else:
                    self.last_switch = "Could not connect to %s." % ssid
                    if previous and previous != ssid:
                        self.nm("con", "up", "id", previous, timeout=45)
                        self.last_switch += " Went back to %s." % previous
            finally:
                self.switching = False
                self.switch_lock.release()
        threading.Thread(target=job, daemon=True).start()
        return True

    # ---------- E2's own network ----------
    def hotspot_start(self):
        pw = self.hotspot_password()
        self.nm("con", "delete", "id", HOTSPOT_NAME)
        rc, _, err = self.nm("con", "add", "type", "wifi", "ifname", config.WIFI_IFACE, "con-name", HOTSPOT_NAME, "autoconnect", "no",
                             "ssid", self.hotspot_ssid(), "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg",
                             "ipv4.method", "shared", "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", pw)
        if rc != 0:
            raise WifiError("Could not set up the hotspot. " + _tidy(err, pw))
        rc, _, err = self.nm("con", "up", "id", HOTSPOT_NAME, timeout=40)
        if rc != 0:
            raise WifiError("Could not start the hotspot. " + _tidy(err, pw))
        return True

    def hotspot_stop(self):
        self.nm("con", "down", "id", HOTSPOT_NAME)
        return True

def _tidy(text, secret):
    t = (text or "").strip().splitlines()[-1:] or [""]
    t = t[0]
    if secret:
        t = t.replace(secret, "***")
    return t[:160]

class Watch(threading.Thread):
    """Looks at the five Wi-Fi steps and acts, in this order:
    1. It says which step failed, once per change (so the log and the app name the real problem).
    2. If a step stays failed for WIFI_REPAIR_AFTER_SECONDS, it asks Linux to join again. At most once a minute and three times in ten minutes,
       so it can never make a bad link worse by hammering it.
    3. If the link is still unusable after WIFI_FALLBACK_SECONDS and there is no cable, it makes E2's own network once, and says so.
    "Internet reached" failing alone is only reported: a hotel may need a web-page login, and joining again would not help."""
    LINK_FAILS = ("seen", "joined", "address_given", "gateway_reached")

    def __init__(self, tony, wifi):
        super().__init__(daemon=True)
        self.tony, self.wifi = tony, wifi
        self.down_since = None
        self.bad_since = None          # (failed step, since when)
        self.started_hotspot = False
        self.next_probe = 0.0
        self.repairs = []
        self.last_repair = -1e9
        self.last_failed = None
        self.gave_up_said = False

    def _say(self, text):
        self.tony.event("wifi", text)

    def step(self, now):
        w = self.wifi
        if w.switching or w.hotspot_active():
            self.down_since = self.bad_since = None
            return
        deep = now >= self.next_probe
        if deep:
            self.next_probe = now + config.WIFI_PROBE_SECONDS
        s = w.steps(deep=deep)
        failed = s["failed"]
        if failed != self.last_failed:
            if failed or self.last_failed:
                self._say(s["summary"])
            self.last_failed = failed
        if failed not in self.LINK_FAILS:
            self.down_since = self.bad_since = None
            self.gave_up_said = False
            return
        wired = w.wired_up()
        if self.bad_since is None or self.bad_since[0] != failed:
            self.bad_since = (failed, now)
        if now - self.bad_since[1] >= config.WIFI_REPAIR_AFTER_SECONDS:
            self._repair(now, s)
        if wired:
            self.down_since = None          # a cable gives access, so E2's own network is not needed
            return
        if self.down_since is None:
            self.down_since = now
        if (now - self.down_since >= config.WIFI_FALLBACK_SECONDS and not self.started_hotspot
                and config.WIFI_HOTSPOT_ENABLED and not w.hotspot_active()):
            self.started_hotspot = True
            try:
                w.hotspot_start()
                name = w.hotspot_ssid()
                self._say("no usable Wi-Fi (%s): made my own network %s" % (s["summary"], name))
                try:
                    self.tony.voice.speak("I cannot find a Wi-Fi I know. Join my network, %s, to set me up." % name.replace("-", " "))
                except Exception:
                    pass
            except WifiError as e:
                self.tony.event("error", "hotspot failed: %s" % e)

    def _repair(self, now, s):
        w = self.wifi
        recent = [t for t in self.repairs if now - t < 600]
        if len(recent) >= config.WIFI_REPAIR_MAX:
            if not self.gave_up_said:
                self.gave_up_said = True
                self._say("I joined again %d times and it did not help. I will wait and not try again for a while." % len(recent))
            return
        if now - self.last_repair < config.WIFI_REPAIR_GAP_SECONDS:
            return
        self.last_repair = now
        self.repairs = recent + [now]
        n = len(self.repairs)
        _, conn = w.wlan_state()
        if s["failed"] in ("address_given", "gateway_reached") and conn:
            self._say("%s Joining %s again (try %d of %d)." % (s["summary"], conn, n, config.WIFI_REPAIR_MAX))
            w.nm("con", "up", "id", conn, timeout=45)
        else:
            self._say("%s Asking Linux to join the best saved network (try %d of %d)." % (s["summary"], n, config.WIFI_REPAIR_MAX))
            w.nm("dev", "connect", config.WIFI_IFACE, timeout=45)

    def run(self):
        while not self.tony.quit.is_set():
            try:
                self.step(time.monotonic())
            except Exception as e:
                print("[wifi] watch error: %s" % e, flush=True)
            time.sleep(5)
