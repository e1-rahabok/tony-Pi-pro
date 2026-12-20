"""Is the charger cable in? The motors report the voltage they get from the battery. That number jumps up the moment the cable
goes in and down the moment it comes out (0.29 V when measured). The level alone does not say which, so only a jump between two
quiet, steady readings counts. "Quiet" means E2 is not moving or talking: load pulls the voltage down too."""
import json
import os
import statistics
import time
from . import config


class Charger:
    def __init__(self, path=None):
        self.path = path
        self.charging = False
        self.volts = None            # the last steady reading
        self.peak = 0.0              # the highest steady reading since the cable went in
        self.level_at = None
        self.samples = []            # (seconds, volts) of the last quiet readings
        self.restored = self._read()

    def add(self, now, volts, quiet=True):
        """Take one reading. Returns "in" or "out" when the cable was just seen to move, "faded" when the voltage has fallen
        so far that the cable cannot still be charging him, else None."""
        if not quiet or volts is None:
            self.samples = []
            return None
        self.samples = [s for s in self.samples if now - s[0] <= 10][-2:] + [(now, volts)]
        values = [v for _, v in self.samples]
        if len(values) < 3 or max(values) - min(values) > config.CHARGE_STEADY_VOLTS:
            return None
        level = statistics.median(values)
        before, before_at = self.volts, self.level_at
        self.volts, self.level_at = level, now
        news = None
        if self.restored is not None:            # restarted while on the cable: still there if the voltage is still up
            if level >= self.restored - config.CHARGE_STEP_VOLTS / 2:
                self.charging, self.peak = True, level
            self.restored = None
        elif before is not None and now - before_at <= config.CHARGE_GAP_SECONDS:
            jump = level - before
            if jump >= config.CHARGE_STEP_VOLTS and not self.charging:
                self.charging, self.peak, news = True, level, "in"
            elif jump <= -config.CHARGE_STEP_VOLTS:
                self.charging, news = False, "out"
        if self.charging:
            self.peak = max(self.peak, level)
            if self.peak - level >= config.CHARGE_FALL_VOLTS:          # a full pack makes only a small jump when unplugged
                self.charging, news = False, "faded"
        self._save()
        return news

    # ---------- the file: only so that a restart does not forget the cable ----------
    def _read(self):
        try:
            with open(self.path) as f:
                saved = json.load(f)
            # the robot's clock is wrong for a while after a power cut, so an age far either way means "do not use it"
            if abs(time.time() - saved["saved"]) <= config.CHARGE_REMEMBER_SECONDS:
                return float(saved["volts"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _save(self):
        if not self.path:
            return
        try:
            if self.charging:
                with open(self.path + ".new", "w") as f:
                    json.dump({"volts": self.volts, "saved": time.time()}, f)
                os.replace(self.path + ".new", self.path)
            elif os.path.exists(self.path):
                os.remove(self.path)
        except OSError:
            pass
