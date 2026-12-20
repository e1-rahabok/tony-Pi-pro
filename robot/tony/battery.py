"""Battery maths, the same curve and limits as the phone app (see docs/design.md, Battery)."""
import json
import os
import threading
import time
from . import config

CURVE = [(10.0, 0), (10.4, 5), (10.8, 12), (11.1, 25), (11.4, 40), (12.0, 75), (12.6, 100)]

def volts_from_raw(raw):
    """Board number to volts, or None when it is not plausible for a 3S pack."""
    try:
        v = float(raw) / config.BATTERY_RAW_PER_VOLT if float(raw) > 100 else float(raw)
    except (TypeError, ValueError):
        return None
    return v if 5.0 <= v <= 16.0 else None

def percent(volts):
    if volts is None:
        return None
    if volts <= CURVE[0][0]:
        return 0
    if volts >= CURVE[-1][0]:
        return 100
    for (v0, p0), (v1, p1) in zip(CURVE, CURVE[1:]):
        if v0 <= volts <= v1:
            return round(p0 + (p1 - p0) * (volts - v0) / (v1 - v0))
    return None

def percent_exact(volts):
    """Same curve as percent() but without rounding, for working out the discharge rate."""
    if volts is None:
        return None
    if volts <= CURVE[0][0]:
        return 0.0
    if volts >= CURVE[-1][0]:
        return 100.0
    for (v0, p0), (v1, p1) in zip(CURVE, CURVE[1:]):
        if v0 <= volts <= v1:
            return p0 + (p1 - p0) * (volts - v0) / (v1 - v0)
    return None

def percent_from_uptime(uptime_s):
    """Stop-gap while the board's number is not trusted: assume a full pack at switch-on and run down in a straight
    line to the shutdown percent after RUN_SHUTDOWN_MINUTES. An estimate, never a measurement."""
    span = 100.0 - config.BATTERY_SHUTDOWN_PERCENT
    return max(0.0, 100.0 - span * (uptime_s / 60.0) / config.RUN_SHUTDOWN_MINUTES)

def level_from_percent(pct):
    if pct is None:
        return "unknown"
    if pct <= config.BATTERY_SHUTDOWN_PERCENT:
        return "stop"
    if pct <= config.BATTERY_CRITICAL_PERCENT:
        return "critical"
    if pct <= config.BATTERY_LOW_PERCENT:
        return "low"
    return "ok"

def level(volts):
    return level_from_percent(percent_exact(volts))


class Tracker:
    """Remembers recent percentages and works out how many minutes are left before the clean shutdown."""

    def __init__(self):
        self.samples = []            # (seconds, percent)
        self.measured = False
        self.charging = False

    def add(self, now, pct):
        if pct is None:
            return
        if not self.samples or now - self.samples[-1][0] >= 20:
            self.samples.append((now, pct))
        keep = now - config.BATTERY_RATE_WINDOW_MINUTES * 60
        self.samples = [x for x in self.samples if x[0] >= keep]

    def minutes_left(self, now, pct):
        """Minutes until the shutdown percent, or None when charging or unknown. Sets .measured and .charging."""
        self.measured = False
        self.charging = False
        if pct is None:
            return None
        usable = pct - config.BATTERY_SHUTDOWN_PERCENT
        if usable <= 0:
            return 0
        rate = None                  # percentage points per minute, positive while draining
        if len(self.samples) >= 2:
            t0, p0 = self.samples[0]
            t1, p1 = self.samples[-1]
            mins = (t1 - t0) / 60.0
            if mins >= config.BATTERY_RATE_MIN_MINUTES:
                drop = p0 - p1
                if drop <= -config.BATTERY_RATE_MIN_DROP:
                    self.charging = True
                    return None
                if drop >= config.BATTERY_RATE_MIN_DROP:
                    rate = drop / mins
                    self.measured = True
        if rate is None:
            rate = (100.0 - config.BATTERY_SHUTDOWN_PERCENT) / config.BATTERY_NOMINAL_MINUTES
        return int(usable / max(rate, 0.02))


class Ledger:
    """Run time since the last full charge, kept in a file so a restart or a reboot never resets it.
    The robot's battery sensor is wrong (docs/issues.md, B1), so this is an ESTIMATE: 100 % after a charge, down to the shutdown
    percent after RUN_SHUTDOWN_MINUTES of running. Only a person can say it was charged (voice, app, or a display voltage); nothing
    resets it by itself. A restart of E2's service used to reset the estimate to full, and a pack that was already low ran flat
    (2026-12-17). The file is written in a way that survives a power cut: write a new file, flush it, then rename it over the old one."""

    def __init__(self, path=None, budget_minutes=None):
        self.path = path or os.path.join(config.DATA_DIR, "battery_state.json")
        self.budget_s = (budget_minutes or config.RUN_SHUTDOWN_MINUTES) * 60.0
        self.lock = threading.Lock()
        self.run_seconds = 0.0
        self.known = False           # False when there was no file: we do not know how full the pack was
        self.confirmed = True        # True once someone has said it was charged (or no check is needed)
        self.needs_check = False     # the last run ended flat or without a clean stop, and nobody has confirmed a charge
        self.persisted = True
        self.last_save = 0.0
        prev = self._read()
        if prev is None:
            self.known = False
        else:
            self.known = True
            self.run_seconds = max(0.0, float(prev.get("run_seconds", 0.0)))
            clean = bool(prev.get("clean", True)); low = bool(prev.get("ended_low", False))
            was_confirmed = bool(prev.get("confirmed", True))
            # ask again when the last run ended flat, ended without a clean stop while the estimate was already under 70 %, or
            # an earlier question was never answered
            self.needs_check = low or (not was_confirmed) or (not clean and self.percent() < 70.0)
            self.confirmed = not self.needs_check
        self.mark_running()

    # ---------- the numbers ----------
    def percent(self):
        span = 100.0 - config.BATTERY_SHUTDOWN_PERCENT
        return max(0.0, 100.0 - span * self.run_seconds / self.budget_s)

    def minutes_left(self):
        span = 100.0 - config.BATTERY_SHUTDOWN_PERCENT
        return max(0, int((self.percent() - config.BATTERY_SHUTDOWN_PERCENT) / span * self.budget_s / 60.0))

    def run_minutes(self):
        return int(self.run_seconds / 60.0)

    def estimates(self):
        """Minutes left to the shutdown line if the robot only did one kind of thing from now on."""
        left = self.minutes_left()
        def at(weight):
            return int(left / weight) if weight > 0 else None
        return {"asleep": at(config.BATTERY_WEIGHT_ASLEEP), "waiting": at(config.BATTERY_WEIGHT_WAITING),
                "active": at(config.BATTERY_WEIGHT_ACTIVE), "moving": at(config.BATTERY_WEIGHT_MOVING)}

    # ---------- changes ----------
    def add(self, seconds, weight=1.0):
        """Count running time. Call about once a second with the time since the last call. `weight` is how much the pack
        is used compared with chatting (1.0): less when asleep, more when dancing."""
        if 0 < seconds < 30:
            with self.lock:
                self.run_seconds += seconds * max(0.0, weight)
            if time.monotonic() - self.last_save >= 30:
                self.save(clean=False)

    def recharge(self, seconds, credit):
        """He is on the charger: give run time back, slowly. How fast he charges is not measured, so this is a guess too."""
        if 0 < seconds < 30:
            with self.lock:
                self.run_seconds = max(0.0, self.run_seconds - seconds * credit)
            if time.monotonic() - self.last_save >= 30:
                self.save(clean=False)

    def charged(self):
        """Somebody says the pack was fully charged."""
        with self.lock:
            self.run_seconds = 0.0; self.known = True; self.confirmed = True; self.needs_check = False
        self.save(clean=False)

    def set_from_volts(self, volts):
        """Somebody reads the robot's display. Use the same curve as the app to set where we are."""
        p = percent_exact(volts)
        if p is None:
            return None
        span = 100.0 - config.BATTERY_SHUTDOWN_PERCENT
        with self.lock:
            self.run_seconds = max(0.0, (100.0 - p) / span * self.budget_s) if p < 100.0 else 0.0
            self.known = True; self.confirmed = True; self.needs_check = False
        self.save(clean=False)
        return p

    def raise_from_volts(self, volts, gap=None, margin=None):
        """At start-up: when the board's voltage says the pack is at least `gap` points fuller than the count, trust the voltage.
        It only ever raises the count, so it cannot make E2 run flat. Returns the new percent, or None when nothing changed."""
        gap = config.BATTERY_ANCHOR_GAP_PERCENT if gap is None else gap
        p = percent_exact(volts - (config.BATTERY_ANCHOR_MARGIN_VOLTS if margin is None else margin))
        if p is None or p < self.percent() + gap:
            return None
        span = 100.0 - config.BATTERY_SHUTDOWN_PERCENT
        with self.lock:
            self.run_seconds = max(0.0, (100.0 - min(p, 100.0)) / span * self.budget_s)
            self.known = True; self.needs_check = False; self.confirmed = True       # the voltage answers the question
        self.save(clean=False)
        return p

    def mark_running(self):
        self.save(clean=False)

    def mark_clean(self, low=False):
        """The service is stopping in order. `low` means it stopped because the battery was nearly empty."""
        self.save(clean=True, low=low)

    # ---------- the file ----------
    def _read(self):
        try:
            with open(self.path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def save(self, clean, low=False):
        data = {"run_seconds": round(self.run_seconds, 1), "clean": clean, "ended_low": bool(low),
                "confirmed": self.confirmed, "saved": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.last_save = time.monotonic()
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".new"
            with open(tmp, "w") as f:
                json.dump(data, f); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.persisted = True
        except OSError:
            self.persisted = False
