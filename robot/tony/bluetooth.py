"""Internet from the owner's phone over Bluetooth, for places with no Wi-Fi he knows (see docs/design.md).

The phone shares its mobile data with "Bluetooth tethering". E2 joins it as a Bluetooth network client (a "PAN user").
- Pairing is done once, from the app, while the phone is near E2: for a short time he is visible and accepts one pairing.
- The pairing is kept by Linux (BlueZ). The network side is a saved NetworkManager profile, so the same tool that manages his Wi-Fi manages this.
- wifi.py asks to connect only when no saved Wi-Fi network works and there is no cable. Wi-Fi and the phone hotspot always come first.
The phone's Bluetooth address stays on the robot: it is never logged and never sent to the app."""
import math
import queue
import re
import subprocess
import threading
import time

from . import config

PROFILE = "Phone_Bluetooth"
ADDRESS = re.compile(r"((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2})")
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\r")


def _ctl(args, timeout=10):
    """One bluetoothctl command: (return code, text)."""
    try:
        p = subprocess.run(["bluetoothctl"] + list(args), capture_output=True, text=True, timeout=timeout)
        return p.returncode, ANSI.sub("", p.stdout)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def _spawn():
    return subprocess.Popen(["bluetoothctl"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)


class Bluetooth:
    def __init__(self, wifi, ctl=None, spawn=None):
        self.wifi, self._ctl, self._spawn = wifi, ctl or _ctl, spawn or _spawn
        self.note = ""                    # one plain sentence about the last thing that happened, for the app
        self.pairing_until = 0.0          # time.monotonic() when the pairing window ends, or 0
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.connecting = False
        self.settle = 1.0                 # seconds to wait for bluetoothctl (tests make it 0)

    def lock_down(self):
        """At start: nobody can pair with him until the owner opens the window from the app."""
        self._ctl(["pairable", "off"])

    # ---------- reading ----------
    def adapter_ready(self):
        rc, out = self._ctl(["show"])
        return rc == 0 and "Powered: yes" in out

    def saved_address(self):
        """The phone's address from the saved profile, or "" when no phone is set up."""
        rows = self.wifi._rows("-f", "NAME,TYPE", "con", "show")
        if not any(len(r) >= 2 and r[0] == PROFILE and r[1] == "bluetooth" for r in rows):
            return ""
        rc, out, _ = self.wifi.nm("-g", "bluetooth.bdaddr", "con", "show", "id", PROFILE)
        m = ADDRESS.search(out.replace("\\:", ":")) if rc == 0 else None
        return m.group(1) if m else ""

    def phone_name(self):
        addr = self.saved_address()
        if not addr:
            return ""
        rc, out = self._ctl(["info", addr])
        m = re.search(r"^\s*Alias: (.+)$", out, re.M) if rc == 0 else None
        return m.group(1).strip() if m else "your phone"

    def active(self):
        """The Bluetooth connection is up now."""
        return any(len(r) >= 3 and r[0] == PROFILE and r[2] == "yes" for r in self.wifi._rows("-f", "NAME,TYPE,ACTIVE", "con", "show"))

    def pairing_left(self):
        return max(1, math.ceil(self.pairing_until - time.monotonic())) if self.pairing_until else 0   # 1 until the work has really ended

    def status(self):
        saved = bool(self.saved_address())
        return {"ok": True, "adapter": self.adapter_ready(), "saved": saved, "phone": self.phone_name() if saved else "",
                "active": self.active() if saved else False, "pairing_seconds": self.pairing_left(),
                "connecting": self.connecting, "note": self.note}

    # ---------- pairing ----------
    def start_pairing(self, seconds=None):
        """Opens a short window in which the phone can pair. Returns at once; the work runs in a thread."""
        seconds = int(seconds or config.BLUETOOTH_PAIR_SECONDS)
        if not self.adapter_ready():
            raise ValueError("Bluetooth is not ready on the robot.")
        with self._lock:
            if self.pairing_left():
                return
            self.pairing_until = time.monotonic() + seconds
        self._stop.clear()
        self.note = "Waiting for your phone. On the phone, open Bluetooth settings and tap E2."
        threading.Thread(target=self._pair_job, args=(seconds,), daemon=True).start()

    def stop_pairing(self):
        self._stop.set()

    def _pair_job(self, seconds):
        found = ""
        p = None
        try:
            p = self._spawn()
            lines = queue.Queue()
            def reader():
                for line in p.stdout:
                    lines.put(ANSI.sub("", line))
            threading.Thread(target=reader, daemon=True).start()
            def send(text):
                try:
                    p.stdin.write(text + "\n"); p.stdin.flush()
                except (OSError, ValueError):
                    pass
            time.sleep(self.settle)                   # bluetoothctl needs a moment to reach the Bluetooth service; commands sent too early are lost
            for c in ("power on", "system-alias E2", "agent off", "agent NoInputNoOutput", "default-agent", "pairable on", "discoverable on"):
                send(c)
                time.sleep(self.settle / 2)
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline and not self._stop.is_set():
                try:
                    line = lines.get(timeout=0.3)
                except queue.Empty:
                    continue
                if "(yes/no)" in line:
                    send("yes")                       # the phone started this pairing: say yes to it
                m = re.search(r"Device " + ADDRESS.pattern + r" Paired: yes", line)
                if m:
                    found = m.group(1); break
            send("discoverable off"); send("pairable off")
            if found:
                send("trust " + found)
                self._keep(found)
            else:
                self.note = "No phone paired. Tap Pair my phone to try again."
            send("quit")
        except Exception as e:
            self.note = "Pairing did not work: %s" % type(e).__name__
        finally:
            self.pairing_until = 0.0
            if p is not None:
                try:
                    p.terminate()
                except OSError:
                    pass

    def _keep(self, address):
        """Saves the network profile for a phone that just paired."""
        self.wifi.nm("con", "delete", "id", PROFILE, timeout=20)
        rc, _, err = self.wifi.nm("con", "add", "type", "bluetooth", "con-name", PROFILE, "bt-type", "panu",
                                  "bluetooth.bdaddr", address, "connection.autoconnect", "no",
                                  "ipv4.route-metric", str(config.BLUETOOTH_ROUTE_METRIC), timeout=20)
        if rc != 0:
            self.note = "The phone paired, but I could not save it: %s" % (err.strip()[:80] or "unknown error")
        else:
            self.note = "Paired with %s. Turn on Bluetooth tethering on the phone when you need it." % self.phone_name()

    # ---------- using it ----------
    def connect(self):
        """Joins the phone's Bluetooth network. Returns (ok, one plain sentence). Takes up to 45 seconds."""
        if not self.saved_address():
            return False, "No phone is paired yet."
        if self.connecting:
            return False, "Already trying."
        self.connecting = True
        try:
            rc, _, err = self.wifi.nm("con", "up", "id", PROFILE, timeout=45)
        finally:
            self.connecting = False
        if rc == 0:
            self.note = "Connected to %s over Bluetooth." % self.phone_name()
            return True, self.note
        self.note = "Could not connect. Check that the phone is near, Bluetooth is on and Bluetooth tethering is on."
        return False, self.note

    def disconnect(self):
        self.wifi.nm("con", "down", "id", PROFILE, timeout=20)

    def forget(self):
        addr = self.saved_address()
        self.disconnect()
        self.wifi.nm("con", "delete", "id", PROFILE, timeout=20)
        if addr:
            self._ctl(["remove", addr])
        self.note = "The phone is forgotten."
