"""Wi-Fi for E2 at different venues (hotels, offices, home).

NetworkManager already keeps every saved network and joins whichever one is in range. This module only ADDS networks, switches
between them with a safe way back, and keeps looking for a saved network (above all the phone hotspot) when he has none. Rules that keep the robot reachable:
- It never deletes the network that is in use, and never deletes the last saved network.
- Switching to a new network goes back to the old one if the new one does not connect.
- A password is only passed to nmcli. It is never logged, never kept in a variable longer than the call, and never sent back.
NetworkManager stores the password in a file that only root can read.
The robot's vendor service wifi.service deletes ALL saved networks at every boot. tools/deploy_tony.sh turns it off (see the guide).
"""
import os
import re
import socket
import subprocess
import threading
import time
from . import config

LEGACY_HOTSPOT = "E2-hotspot"   # a leftover profile from an old build; prepare() removes it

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
        """A real connection to the internet, made from the Wi-Fi address (so a cable cannot hide a Wi-Fi fault).
        One address is not enough: some countries, hotels and mobile networks block 1.1.1.1 while everything else works."""
        return any(self._connects(source_ip, target) for target in config.INTERNET_TARGETS)

    def _connects(self, source_ip, target):
        s = socket.socket()
        try:
            s.settimeout(3)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, config.WIFI_IFACE.encode())   # use the Wi-Fi route even when the phone's Bluetooth is the default
            except (OSError, AttributeError):
                pass
            s.bind((source_ip, 0)); s.connect((target, 443)); return True
        except OSError:
            return False
        finally:
            s.close()

    def _iw(self, *args):
        try:
            return subprocess.run(["/usr/sbin/iw", "dev", config.WIFI_IFACE] + list(args), capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def link(self):
        """(access point, network name, signal in dBm) he is on now, or None."""
        out = self._iw("link")
        ap, name, dbm = re.search(r"Connected to ([0-9a-f:]{17})", out), re.search(r"SSID: (.+)", out), re.search(r"signal: (-?\d+)", out)
        return (ap.group(1), name.group(1).strip(), int(dbm.group(1))) if ap and name and dbm else None

    def link_detail(self):
        """What the radio link is like now, for the log: {"ap", "name", "dbm", "mhz", "mbit"}, or None when he is not joined."""
        out = self._iw("link")
        ap, name, dbm = re.search(r"Connected to ([0-9a-f:]{17})", out), re.search(r"SSID: (.+)", out), re.search(r"signal: (-?\d+)", out)
        if not (ap and name and dbm):
            return None
        mhz, rate = re.search(r"freq: (\d+)", out), re.search(r"tx bitrate: ([\d.]+)", out)
        return {"ap": ap.group(1), "name": name.group(1).strip(), "dbm": int(dbm.group(1)),
                "mhz": int(mhz.group(1)) if mhz else None, "mbit": float(rate.group(1)) if rate else None}

    def scan(self):
        """Every access point of the last scan: (address, network name, signal in dBm)."""
        found = []
        for block in re.split(r"^BSS ", self._iw("scan", "dump"), flags=re.M)[1:]:
            ap, dbm, name = re.match(r"([0-9a-f:]{17})", block), re.search(r"signal: (-?[\d.]+)", block), re.search(r"^\s*SSID: (.+)$", block, re.M)
            if ap and dbm and name:
                found.append((ap.group(1), name.group(1).strip(), int(float(dbm.group(1)))))
        return found

class NullProbe:
    """Used when nmcli is faked in tests: no real network checks."""
    def link(self): return None
    def scan(self): return []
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
        """Saved Wi-Fi networks."""
        rows = self._rows("-f", "NAME,TYPE,ACTIVE", "con", "show")
        return [{"name": r[0], "active": r[2] == "yes"} for r in rows
                if len(r) >= 3 and r[1] == "802-11-wireless" and r[0] != LEGACY_HOTSPOT]

    def wlan_state(self):
        """(connected, connection name) of the Wi-Fi device."""
        for r in self._rows("-f", "DEVICE,STATE,CONNECTION", "dev"):
            if len(r) >= 3 and r[0] == config.WIFI_IFACE:
                return r[1].startswith("connected"), r[2]
        return False, ""

    def joining(self):
        """NetworkManager is in the middle of joining. Do not start a second join: that cuts the first one off."""
        return any(len(r) >= 2 and r[0] == config.WIFI_IFACE and r[1].startswith("connecting") for r in self._rows("-f", "DEVICE,STATE", "dev"))

    def wired_up(self):
        return any(len(r) >= 2 and r[0].startswith("eth") and r[1].startswith("connected") for r in self._rows("-f", "DEVICE,STATE", "dev"))

    def ip(self):
        rc, out, _ = self.nm("-g", "IP4.ADDRESS", "dev", "show", config.WIFI_IFACE)
        return out.strip().split("/")[0].splitlines()[0] if rc == 0 and out.strip() else ""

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

    def trouble_sentence(self):
        """The saved sentence that fits the step that failed last. On the phone's own hotspot, "switch on your hotspot" would mislead."""
        failed = (self.last_steps or {}).get("failed")
        if failed in Watch.LINK_FAILS:
            return SAY_NO_WIFI
        if failed == "internet_reached":
            joined, name = self.wlan_state()
            if joined and self.kind_of(name) == "phone":
                return SAY_PHONE_NO_INTERNET
        return SAY_NO_INTERNET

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
        ssid, signal = "", None
        if connected:
            for r in self._rows("-f", "IN-USE,SSID,SIGNAL", "dev", "wifi", "list", "--rescan", "no"):
                if len(r) >= 3 and r[0] == "*":
                    ssid = r[1]
                    try: signal = int(r[2])
                    except ValueError: pass
                    break
            ssid = ssid or conn
        return {
            "connected": connected, "ssid": ssid, "signal": signal, "ip": self.ip() if connected else "",
            "mode": "client" if connected else "none",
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
                    "connection.autoconnect", "yes", "connection.autoconnect-retries", "0", "connection.autoconnect-priority", str(config.WIFI_PRIORITY[kind]),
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
                rc, _, _ = self.nm("con", "up", "id", ssid, timeout=45)
                ok = rc == 0 and self.wlan_state() == (True, ssid)
                if ok:
                    self.last_switch = "Joined %s." % ssid
                else:
                    self.last_switch = "Could not join %s." % ssid
                    if previous and previous != ssid:
                        self.nm("con", "up", "id", previous, timeout=45)
                        self.last_switch += " Went back to %s." % previous
            finally:
                self.switching = False
                self.switch_lock.release()
        threading.Thread(target=job, daemon=True).start()
        return True

    # ---------- E2's own network ----------

    def visible_saved(self):
        """Saved networks that are in range right now (it asks for a new scan first), the highest priority first."""
        rows = self._rows("-f", "SSID", "dev", "wifi", "list", "--rescan", "yes", timeout=25)
        here = {r[0] for r in rows if r}
        names = [x["name"] for x in self.saved() if x["name"] in here]
        def priority(n):
            rc, out, _ = self.nm("-g", "connection.autoconnect-priority", "con", "show", "id", n)
            try:
                return int(out.strip().splitlines()[0]) if rc == 0 and out.strip() else 0
            except ValueError:
                return 0
        return sorted(names, key=lambda n: -priority(n))

    def prepare(self):
        """Once at start-up: remove the old own-network profile, and tell NetworkManager never to stop trying each saved network
        (its default is to give up after 4 failed tries)."""
        rows = self._rows("-f", "NAME,TYPE,ACTIVE", "con", "show")
        if any(len(r) >= 3 and r[0] == LEGACY_HOTSPOT for r in rows):
            self.nm("con", "down", "id", LEGACY_HOTSPOT)
            self.nm("con", "delete", "id", LEGACY_HOTSPOT)
        for x in self.saved():
            self.nm("con", "modify", "id", x["name"], "connection.autoconnect-retries", "0")


def _tidy(text, secret):
    t = (text or "").strip().splitlines()[-1:] or [""]
    t = t[0]
    if secret:
        t = t.replace(secret, "***")
    return t[:160]

SAY_NO_WIFI = "I am awake, but I cannot reach the network. Please switch on your phone hotspot."
SAY_NO_INTERNET = "I am awake, but I cannot reach the internet. Please bring me closer to the Wi-Fi, or switch on your phone hotspot."

SAY_PHONE_NO_INTERNET = "I joined your phone hotspot, but it gives me no internet. Please check mobile data and data roaming on your phone."

SAY_NO_CREDIT = "I am awake, but my Google credit has run out. Please add credit, and then we can chat."
SAY_NO_VOICE = "I am awake, but I have used up my talking for today. Say Hey E two, and we can still chat."

def reachable(timeout=4.0):
    """Can Google be reached right now? Everything he thinks and says comes from there."""
    try:
        socket.create_connection(("generativelanguage.googleapis.com", 443), timeout).close()
        return True
    except OSError:
        return False

class Watch(threading.Thread):
    """Looks at the five Wi-Fi steps and acts, in this order:
    1. It says which step failed, once per change (so the log and the app name the real problem).
    2. Not joined (the network name is not seen, or seen and not joined): every WIFI_SEEK_SECONDS it asks for a new scan and joins the
       best saved network in range. The phone hotspot is just a saved network, so it is joined as soon as it appears. No limit.
    3. Joined but no address, or the router does not answer: after WIFI_REPAIR_AFTER_SECONDS it joins again. At most once a minute
       and three times in ten minutes, so it can never make a bad link worse by hammering it.
    4. Joined to a network that does not work (no internet, no address or no router) and no cable: he tries the other saved networks
       that are in range, best first. One that reaches the internet is kept; otherwise he goes back.
    5. If he still cannot work after WIFI_HELP_SECONDS and there is no cable, he says so, and again every WIFI_HELP_REPEAT_SECONDS
       (only once while presenting).
    6. Joined, but on a weak access point while a much stronger one of the same network is in range: he joins that one, only while
       idle, at most once every WIFI_WEAK_GAP_SECONDS, and within the same limit of re-joins as step 3. Right after joining a unit
       (the first WIFI_EARLY_SECONDS) he does not wait: he looks at once, in any state except a talk.
       Speech comes from the internet, so these sentences are saved on the robot while the internet works.
    "Internet reached" failing alone never causes a re-join of the same network: a hotel may need a web-page login."""
    LINK_FAILS = ("seen", "joined", "address_given", "gateway_reached")

    def __init__(self, tony, wifi, bluetooth=None):
        super().__init__(daemon=True)
        self.tony, self.wifi, self.bluetooth = tony, wifi, bluetooth
        self.next_bt = 0.0             # the phone's Bluetooth is tried at most this often
        self.next_bt_look = 0.0
        self.bt_up = False             # the phone's Bluetooth network carries the internet now
        self.bt_said = False
        self.bt_last = ""
        self.down_since = None
        self.bad_since = None          # (failed step, since when)
        self.told = False
        self.told_at = 0.0
        self.next_probe = 0.0
        self.next_seek = 0.0
        self.last_seek = ("", -1e9)    # (network name, when we last said so)
        self.seek_failed = {}          # network name -> when a join failed: the others in range get their turn first
        self.seek_told = {}            # network name -> when we last said that a join failed
        self.repairs = []
        self.last_repair = -1e9
        self.last_failed = None
        self.gave_up_said = False
        self.tried = {}                # network name -> when he last tried it as "another network"
        self.next_other = 0.0
        self.next_keep = 0.0
        self.weak_since = None
        self.next_weak = 0.0
        self.last_link = None          # (when, link_detail()): the last look at the radio link, written next to every Wi-Fi event
        self.next_sample = 0.0
        self.next_good = 0.0
        self.cur_ap = None             # the unit he was on at the last look, and since when
        self.joined_at = None
        self.early_tries = {}          # unit -> how many times he looked for a stronger one right after joining it
        self.next_early = 0.0
        self.early_weak = 0            # weak readings in a row, early on
        self.now = 0.0

    @staticmethod
    def describe(d):
        """"unit ...aa:01, 2.4 GHz, -45 dBm, 72 Mbit/s": the end of the access point's address names the mesh unit."""
        band = "" if not d.get("mhz") else ", 2.4 GHz" if d["mhz"] < 3000 else ", 5 GHz"
        rate = "" if not d.get("mbit") else ", %g Mbit/s" % d["mbit"]
        return "unit ...%s%s, %d dBm%s" % (d["ap"][-5:], band, d["dbm"], rate)

    def _link_note(self):
        if not self.last_link:
            return ""
        at, d = self.last_link
        if self.now - at > 60:
            return " [no Wi-Fi link for %d s]" % (self.now - at)     # an old look would say a signal that is no longer there
        return " [last look %d s ago: %s]" % (max(0, round(self.now - at)), self.describe(d))

    def _sample_link(self, now):
        """Look at the radio link now and then (one cheap iw call), and write a "link fine" line now and then."""
        look = getattr(self.wifi.probe, "link_detail", None)
        if look is None or now < self.next_sample:
            return
        self.next_sample = now + config.WIFI_SAMPLE_SECONDS
        d = look()
        if d:
            self.last_link = (now, d)
            if d["ap"] != self.cur_ap:
                self.cur_ap, self.joined_at = d["ap"], now       # a new unit: the early look for a stronger one starts
        else:
            self.cur_ap = self.joined_at = None

    def _say(self, text):
        self.tony.event("wifi", text + self._link_note())

    def step(self, now):
        w = self.wifi
        if w.switching:
            self.down_since = self.bad_since = None
            return
        self.now = now
        deep = now >= self.next_probe
        if deep:
            self.next_probe = now + config.WIFI_PROBE_SECONDS
        s = w.steps(deep=deep)
        failed = s["failed"]
        if s["mode"] == "client":
            self._sample_link(now)
        if self._by_bluetooth(now, failed):
            return
        if self._early_window(now) and failed not in ("seen", "joined") and not w.wired_up() and self._stronger(now, early=True):
            return
        if deep and failed not in ("seen", "joined", "address_given") and not w.wired_up() and self._stronger(now):
            return
        if failed != self.last_failed:
            if failed or self.last_failed:
                self._say(s["summary"])
            self.last_failed = failed
        if not failed:
            self.down_since = self.bad_since = None
            self.gave_up_said = self.told = False
            if self.last_link and now >= self.next_good:
                self.next_good = now + config.WIFI_LOG_GOOD_SECONDS
                print("[wifi] link fine: %s" % self.describe(self.last_link[1]), flush=True)       # for comparing with the bad moments
            if s["steps"][-1]["ok"]:
                self._keep_phrases(now)
            return
        self.tony.network_trouble_at = time.monotonic()
        wired = w.wired_up()
        if self.bad_since is None or self.bad_since[0] != failed:
            self.bad_since = (failed, now)
        lasted = now - self.bad_since[1]
        if failed in ("seen", "joined"):
            self._seek(now)
        elif failed in self.LINK_FAILS and lasted >= config.WIFI_REPAIR_AFTER_SECONDS:
            self._repair(now, s)
        if wired:
            self.down_since = None          # a cable gives access, so neither another network nor voice help is needed
            return
        if self.down_since is None:
            self.down_since = now
        wait = {"address_given": config.WIFI_OTHER_AFTER_NO_LINK, "gateway_reached": config.WIFI_OTHER_AFTER_NO_LINK,
                "internet_reached": config.WIFI_OTHER_AFTER_NO_INTERNET}.get(failed)
        if wait is not None and lasted >= wait and self._try_other(now):
            return
        if self.bluetooth is not None and now - self.down_since >= config.BLUETOOTH_AFTER_SECONDS and now >= self.next_bt and self._try_bluetooth(now):
            return
        again = self.told and now - self.told_at >= config.WIFI_HELP_REPEAT_SECONDS and getattr(self.tony, "presenting", False) is not True
        if now - self.down_since >= config.WIFI_HELP_SECONDS and (not self.told or again):
            if not self.told:
                self._say("no usable Wi-Fi (%s)" % s["summary"])
            self.told, self.told_at = True, now
            try:
                self.tony.voice.speak_offline(w.trouble_sentence(), SAY_NO_INTERNET if failed == "internet_reached" else SAY_NO_WIFI)
            except Exception:
                pass

    def _by_bluetooth(self, now, failed):
        """True while the phone's Bluetooth network carries the internet. Then Wi-Fi trouble is neither repaired nor spoken about,
        a saved Wi-Fi network that appears is still joined, and when Wi-Fi works again the Bluetooth link is closed."""
        bt = self.bluetooth
        if bt is None:
            return False
        if now >= self.next_bt_look:
            self.next_bt_look = now + 10
            self.bt_up = bt.active() and reachable()
        if not self.bt_up:
            self.bt_said = False
            return False
        if not self.bt_said:
            self.bt_said = True
            self._say("Online through the phone's Bluetooth.")
        self.down_since = self.bad_since = None
        self.told = False
        if failed in ("seen", "joined"):
            self._seek(now)
        elif not failed:
            self._say("Wi-Fi works again. Closing the Bluetooth link.")
            bt.disconnect()
            self.bt_up, self.bt_said = False, False
        return True

    def _try_bluetooth(self, now):
        """No Wi-Fi works and there is no cable: join the phone's Bluetooth network, if a phone is paired. True when it is up."""
        bt = self.bluetooth
        self.next_bt = now + config.BLUETOOTH_RETRY_SECONDS
        if not bt.saved_address():
            return False
        if self.last_bt_say(now):
            self._say("No Wi-Fi works. Trying the phone's Bluetooth.")
        ok, sentence = bt.connect()
        if sentence != self.bt_last:
            self.bt_last = sentence
            self._say(sentence)
        self.next_bt_look = 0.0
        self.next_probe = 0.0
        return ok

    def last_bt_say(self, now):
        return now - getattr(self, "_bt_told", -1e9) >= 300 and not setattr(self, "_bt_told", now)

    def _keep_phrases(self, now):
        """While the internet works, save the sentences he needs when it does not."""
        if now < self.next_keep:
            return
        self.next_keep = now + 600
        def job():
            try:
                for text in (SAY_NO_WIFI, SAY_NO_INTERNET, SAY_PHONE_NO_INTERNET, SAY_NO_VOICE, SAY_NO_CREDIT):
                    self.tony.voice.keep(text)
            except Exception as e:
                print("[wifi] could not save a sentence: %s" % e, flush=True)
        threading.Thread(target=job, daemon=True).start()

    def _try_other(self, now):
        """Join a different saved network that is in range. Keep it if the internet answers there, else go back.
        Returns True when he ends up on a network that works."""
        w = self.wifi
        if now < self.next_other or w.joining():
            return False
        self.next_other = now + config.WIFI_SEEK_SECONDS
        _, current = w.wlan_state()
        names = [n for n in w.visible_saved() if n != current and now - self.tried.get(n, -1e9) >= config.WIFI_OTHER_RETRY_SECONDS]
        if not names or not w.switch_lock.acquire(blocking=False):
            return False
        name = names[0]
        self.tried[name] = now
        w.switching = True
        try:
            self._say("%s does not work. Trying %s." % (current or "This network", name))
            rc, _, _ = w.nm("con", "up", "id", name, timeout=45)
            ok = rc == 0 and w.steps(deep=True)["failed"] == ""
            if ok:
                self._say("The internet answers on %s. Staying here." % name)
            elif current:
                w.nm("con", "up", "id", current, timeout=45)
                self._say("%s does not reach the internet either. Back to %s." % (name, current))
            self.next_probe = 0.0
            return ok
        finally:
            w.switching = False
            w.switch_lock.release()

    def _early_window(self, now):
        """True in the first minutes after he joined a unit, while he has not yet looked enough times for a stronger one."""
        return (self.joined_at is not None and now - self.joined_at <= config.WIFI_EARLY_SECONDS
                and self.early_tries.get(self.cur_ap, 0) < config.WIFI_EARLY_TRIES and now >= self.next_early)

    def _stronger(self, now, early=False):
        """Move from a weak access point to a much stronger one of the same network. True when he tried.
        Early (just after joining a unit): at once, in any state except a talk, so the first words of the day go over a good link.
        Later: only after WIFI_WEAK_AFTER_SECONDS of weak signal, only while idle, at most every WIFI_WEAK_GAP_SECONDS.
        A failed join is left to the steps above, which look for a network and join again."""
        w = self.wifi
        link = w.probe.link()
        if not link or link[2] > (config.WIFI_EARLY_DBM if early else config.WIFI_WEAK_DBM):
            if early:
                self.early_weak = 0
            else:
                self.weak_since = None
            return False
        if early:
            if self.tony.state in ("listening", "thinking", "speaking") or getattr(self.tony, "presenting", False) is True or w.joining():
                return False
            self.early_weak += 1
            if self.early_weak < 2:
                return False                                     # one reading can be a dip (the same unit reads -49 and -67 within a minute): wait for a second
            self.next_early = now + 10
            self.early_tries[link[0]] = self.early_tries.get(link[0], 0) + 1
        else:
            if self.weak_since is None:
                self.weak_since = now
            if now - self.weak_since < config.WIFI_WEAK_AFTER_SECONDS or now < self.next_weak:
                return False
            if self.tony.state != "idle" or getattr(self.tony, "presenting", False) is True or w.joining():
                return False                                     # never cut a conversation or a talk
        recent = [t for t in self.repairs if now - t < 600]
        if len(recent) >= config.WIFI_REPAIR_MAX:
            return False
        if not early:
            self.next_weak = now + config.WIFI_WEAK_GAP_SECONDS
        w.nm("dev", "wifi", "list", "--rescan", "yes", timeout=30)
        better = [x for x in w.probe.scan() if x[1] == link[1] and x[0] != link[0] and x[2] >= link[2] + config.WIFI_WEAK_GAIN_DB]
        _, conn = w.wlan_state()
        if not better or not conn or not w.switch_lock.acquire(blocking=False):
            return False
        best = max(better, key=lambda x: x[2])
        w.switching = True
        try:
            self.repairs, self.last_repair = recent + [now], now
            self._say("My Wi-Fi is weak here (%d dBm). Joining a stronger access point (%d dBm)." % (link[2], best[2]))
            rc, _, _ = w.nm("con", "up", "id", conn, "ap", best[0], timeout=45)
            if rc != 0:
                self._say("I could not join the stronger access point.")
        finally:
            w.switching = False
            w.switch_lock.release()
        self.weak_since, self.next_probe = None, 0.0
        return True

    def _seek(self, now):
        if now < self.next_seek or self.wifi.joining():
            return
        self.next_seek = now + config.WIFI_SEEK_SECONDS
        names = self.wifi.visible_saved()
        if not names:
            return
        name = min(names, key=lambda n: self.seek_failed.get(n, -1e9))       # never failed: highest priority; else the one that failed longest ago
        if name != self.last_seek[0] or now - self.last_seek[1] >= 60:
            self.last_seek = (name, now)
            self._say("I can see %s. Joining it." % name)
        rc, _, err = self.wifi.nm("con", "up", "id", name, timeout=45)
        if rc == 0:
            self.seek_failed.clear()
            return
        self.seek_failed[name] = now
        if now - self.seek_told.get(name, -1e9) >= 300:
            self.seek_told[name] = now
            why = "The saved password may be wrong." if "secrets" in err.lower() else "The network did not let me in, or gave no address."
            self._say("I could not join %s. %s" % (name, why))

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
        if conn:
            self._say("%s Joining %s again (try %d of %d)." % (s["summary"], conn, n, config.WIFI_REPAIR_MAX))
            w.nm("con", "up", "id", conn, timeout=45)
        else:
            self._say("%s Asking Linux to join the best saved network (try %d of %d)." % (s["summary"], n, config.WIFI_REPAIR_MAX))
            w.nm("dev", "connect", config.WIFI_IFACE, timeout=45)

    def run(self):
        try:
            if self.bluetooth is not None:
                self.bluetooth.lock_down()
            self.wifi.prepare()
        except Exception as e:
            print("[wifi] prepare error: %s" % e, flush=True)
        while not self.tony.quit.is_set():
            try:
                self.step(time.monotonic())
            except Exception as e:
                print("[wifi] watch error: %s" % e, flush=True)
            time.sleep(5)
