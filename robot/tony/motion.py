"""Tony's movement. All commands go to the robot's own service (TonyPose/TonyNeutral/TonyImu), which clamps every
value again. In place only: no walking, no stepping, no action group is ever started from here."""
import json
import random
import threading
import time
import requests
from . import config

# Small gestures, as deltas from the stand pose (bus servo ids: right arm 6-8, left arm 14-16; legs 1-5 and 9-13).
# Mirrored pairs (6/14, 7/15, 8/16) take opposite deltas so both arms do the same thing.
GESTURES = {
    "glance_left":  {"head": {"yaw": 130}},
    "glance_right": {"head": {"yaw": -130}},
    "look_up":      {"head": {"pitch": -70}},
    "look_down":    {"head": {"pitch": 70}},
    "tilt_curious": {"head": {"yaw": 60, "pitch": -40}},
    "arm_swing":    {"arms": {"6": 55, "14": -55}},
    "arm_swing_2":  {"arms": {"6": -55, "14": 55}},
    "shrug":        {"arms": {"7": -45, "15": 45}},
    "elbow_flick":  {"arms": {"8": 50, "16": -50}},
    "right_hand_up": {"arms": {"7": -90, "8": 60}},
}
# While a full-body action runs, the head sways (head servos are separate from the action files).
DANCE_HEAD_SWAY = ({"yaw": 110}, {"yaw": -110}, {"yaw": 0, "pitch": -50})

LEG_GESTURES = {   # only used when config.LEGS_ENABLED (calibrated against the IMU first)
    "weight_shift_left":  {"legs": {"1": 10, "5": 10, "9": 10, "13": 10}},
    "weight_shift_right": {"legs": {"1": -10, "5": -10, "9": -10, "13": -10}},
}

class RpcError(Exception):
    pass


def plan_dance(step_cm, steps=2, radius_cm=5.0, max_drift_cm=2.5):
    """The order of walking steps for the happy dance, or None if it cannot be done safely.
    step_cm: the MEASURED distance of one run of each walking action, {"forward": 2.5, "back": 2.5, "left": 2.0, "right": 2.0}.
    The plan is forward n times, back n, left n, right n. It starts with n = steps and lowers n until he never gets further than
    radius_cm from where he started and ends within max_drift_cm of it. Missing or zero measurements give None: no guessing."""
    names = ("forward", "back", "left", "right")
    if any(not (step_cm or {}).get(d) or step_cm[d] <= 0 for d in names):
        return None
    for n in range(max(1, steps), 0, -1):
        order = ["forward"] * n + ["back"] * n + ["left"] * n + ["right"] * n
        x = y = 0.0
        fits = True
        for d in order:
            if d == "forward": y += step_cm[d]
            elif d == "back": y -= step_cm[d]
            elif d == "left": x -= step_cm[d]
            else: x += step_cm[d]
            if abs(x) > radius_cm or abs(y) > radius_cm:
                fits = False
                break
        if fits and abs(x) <= max_drift_cm and abs(y) <= max_drift_cm:
            return order
    return None

class Motion:
    def __init__(self, rpc_url=None):
        self.url = rpc_url or config.VENDOR_RPC
        self.lock = threading.Lock()
        self.baseline = None            # gravity vector at rest
        self.disabled_until = 0.0
        self.last_gesture = ""
        self.last_error = ""
        self.body_moved = False         # True once an arm or leg gesture has been sent since the last full neutral
        self.cancel = threading.Event()  # set by stop(): a dance in progress ends at once
        self.dancing = False
        self.singing = False

    def _rpc(self, method, *params):
        body = {"jsonrpc": "2.0", "method": method, "params": list(params), "id": 1}
        try:
            r = requests.post(self.url, json=body, timeout=5, headers={"Connection": "close"})
            res = r.json().get("result")
        except Exception as e:
            self.last_error = str(e)
            raise RpcError("%s: %s" % (method, e))
        if isinstance(res, list) and res and res[0] is False:
            self.last_error = str(res[1])
            raise RpcError("%s refused: %s" % (method, res[1]))
        return res

    # --- state and safety ---
    def imu(self):
        try:
            res = self._rpc("TonyImu")
            return res[1] if res and res[0] else None
        except RpcError:
            return None

    def posture(self, v=None):
        """Where the body is, from gravity: 'upright', 'front' (lying face down), 'back' (lying on its back),
        'side' (on its side, which the robot has no routine for), 'other' (in between, or unknown). The angle
        and thresholds follow the robot's own fall code: x runs head to toe when standing, z runs front to back."""
        import math
        v = v or self.imu()
        if not v:
            return "other"
        ax, ay, az = v[0], v[1], v[2]
        if abs(ay) > 0.7:
            return "side"
        angle = abs(math.degrees(math.atan2(ax, az)))
        if abs(az) > 0.8 and angle < 25:
            return "front"
        if abs(az) > 0.8 and angle > 155:
            return "back"
        if abs(ax) > 0.7 and 60 < angle < 130:
            return "upright"
        return "other"

    def steady_posture(self, seconds=2.0, step=0.25):
        """The posture only if it stays the same AND the robot is lying still for the whole period; otherwise 'other'.
        Being carried or held (up the stairs, say) keeps the gravity reading moving, so it never counts as a fall."""
        seen = set(); vecs = []; end = time.time() + seconds
        while True:
            v = self.imu()
            seen.add(self.posture(v) if v else "other")
            if v:
                vecs.append(v[:3])
            if time.time() >= end:
                break
            time.sleep(step)
        if len(seen) != 1 or len(vecs) < 3:
            return "other"
        spread = max(max(c) - min(c) for c in zip(*vecs))
        return "other" if spread > config.GETUP_STILL_SPREAD_G else seen.pop()

    def get_up(self, posture=None):
        """Run the robot's own get-up routine once, for the way it is lying. Returns True if it ends up upright.
        'side' and 'other' are never attempted: there is no routine for them and the arms could be pinned."""
        with self.lock:
            p = posture or self.steady_posture(1.5)
            if p == "upright":
                return True
            name = {"front": "stand_up_front", "back": "stand_up_back"}.get(p)
            if not name:
                self.last_error = "cannot get up from posture %r" % p
                return False
            self.last_gesture = "get up (%s)" % name
            self._rpc("RunAction", name, 1)
            time.sleep(4)
            end = time.time() + config.GETUP_SETTLE_SECONDS
            while time.time() < end:
                if self.posture() == "upright":
                    time.sleep(1.0)
                    if self.posture() == "upright":
                        self.body_moved = True
                        return True
                time.sleep(0.5)
            self.last_error = "still not upright after %s" % name
            return False

    def calibrate_rest(self, samples=8):
        vals = []
        for _ in range(samples):
            v = self.imu()
            if v:
                vals.append(v[:3])
            time.sleep(0.1)
        if len(vals) >= 3:
            self.baseline = [sum(c) / len(vals) for c in zip(*vals)]
        return self.baseline

    def tilt_ok(self):
        """True while gravity still points where it did at rest. Unknown readings count as fine for head moves only."""
        if self.baseline is None:
            return True
        v = self.imu()
        if not v:
            return True
        b = self.baseline
        mag = max(1e-6, sum(x * x for x in b) ** 0.5)
        dev = sum((v[i] - b[i]) ** 2 for i in range(3)) ** 0.5 / mag
        return dev <= config.TILT_ABORT_FRACTION

    def neutral(self, ms=800):
        """Back to the stand pose. Body servos are only commanded if Tony moved them: their real positions are not
        known here, so a head-only session never sends them anywhere."""
        with self.lock:
            res = self._rpc("TonyNeutral", ms, not self.body_moved)
            self.body_moved = False
            return res

    def stop(self):
        """Used by 'stop' and by errors: back to the stand pose and no fidgets for a minute."""
        self.disabled_until = time.time() + 60
        self.cancel.set()
        if self.singing:
            try:
                self._rpc("SingAndDance", "0")                     # ends the music and the dance, then stands
            except RpcError:
                pass
        if self.dancing:
            try:
                self._rpc("StopActionGroup", "stopActionGroup")     # ends a walking step that is running
            except RpcError:
                pass
        try:
            self.neutral(600)
        except RpcError:
            pass

    # --- gestures ---
    def do(self, name, hold=0.7, ms=650, during=None):
        spec = dict(GESTURES.get(name) or LEG_GESTURES.get(name) or {})
        if not spec:
            raise ValueError("unknown gesture %s" % name)
        if "legs" in spec and not config.LEGS_ENABLED:
            return False
        if "arms" in spec and not config.ARMS_ENABLED:
            return False
        if time.time() < self.disabled_until:
            return False
        spec["ms"] = ms
        with self.lock:
            if "arms" in spec or "legs" in spec:
                self.body_moved = True
            self._rpc("TonyPose", spec)
        time.sleep(ms / 1000.0 + hold)
        if during:
            try:
                during()          # for example: take a camera picture while the head is turned
            except Exception:
                pass
        ok = self.tilt_ok()
        self.neutral(700)
        time.sleep(0.8)
        self.last_gesture = name
        if not ok:
            self.disabled_until = time.time() + 120
            return False
        return True

    def fidget(self):
        names = [n for n, g in GESTURES.items() if config.ARMS_ENABLED or "arms" not in g]
        names += list(LEG_GESTURES) if config.LEGS_ENABLED else []
        name = random.choice(names)
        return self.do(name)

    def look_around(self, during=None):
        """Wake-up: head only, left then right then centre. `during` is called while the head is turned each way."""
        for g in ("glance_left", "glance_right"):
            self.do(g, hold=0.5, ms=900, during=during)

    def happy_dance(self, battery_percent=None):
        """A dance on the spot at wake-up, made of the robot's OWN full-body action files (wave, a squat bounce, a twist), then one
        walking step forward, back, left and right, with the head swaying the whole time. Each action runs ONCE and is given its
        full time (the robot ignores a new action while one is running). It refuses unless it is switched on, the step lengths are
        measured, the plan keeps him inside the radius, the battery is fine, and he is standing still. It stops at once if the body
        tilts, or if stop() is called. Returns True if it finished."""
        if not config.DANCE_ENABLED:
            return False
        plan = plan_dance(config.STEP_CM, config.DANCE_STEPS, config.DANCE_RADIUS_CM, config.DANCE_MAX_DRIFT_CM)
        if plan is None:
            self.last_error = "dance: measure the step lengths first (TONY_STEP_CM) or they are too long for the radius"
            return False
        if battery_percent is not None and battery_percent < config.DANCE_MIN_BATTERY:
            self.last_error = "dance: battery too low"
            return False
        if time.time() < self.disabled_until:
            return False
        if self.steady_posture(1.5) != "upright":
            self.last_error = "dance: not standing still and upright"
            return False
        self.cancel.clear()
        self.dancing = True
        moves = list(config.DANCE_MOVES) + [(config.DANCE_ACTIONS[d], config.DANCE_STEP_PAUSE_SECONDS) for d in plan]
        try:
            if not self._dance_ok():                      # already tilted: do not start at all
                return False
            for name, seconds in moves:
                if self._dance_action(name, seconds) is False or not self._dance_ok():
                    return False
            self.last_gesture = "happy dance"
            return True
        finally:
            self.dancing = False
            try:
                self.neutral(700)
            except RpcError:
                pass

    def perform(self, dance):
        """One dance or move from config.DANCES, run ONCE. Returns None when it finished, or a sentence saying why it stopped.
        A dance leans far on purpose, so only a fall (lying down, seen twice a second apart) ends it early."""
        self.cancel.clear()
        sing = dance["kind"] == "sing"
        self.dancing, self.singing = True, sing
        self.last_gesture = dance["label"]
        why = None
        try:
            with self.lock:
                self.body_moved = True
                if sing:
                    self._rpc("SingAndDance", str(dance["index"]))
                else:
                    self._rpc("RunAction", dance["id"], 1)
            end, lying = time.monotonic() + float(dance["seconds"]), 0
            while time.monotonic() < end:
                if self.cancel.wait(min(1.0, max(0.0, end - time.monotonic()))):
                    return "stopped"
                lying = lying + 1 if self.posture() in ("front", "back", "side") else 0
                if lying >= 2:
                    why = "he fell over"
                    break
            return why
        finally:
            self.dancing = self.singing = False
            if not self.cancel.is_set():                            # stop() already stood him up
                try:
                    if sing:
                        self._rpc("SingAndDance", "0")
                    else:
                        self._rpc("StopActionGroup", "stopActionGroup")
                    if why is None:
                        self.neutral(700)
                except RpcError:
                    pass

    def _dance_action(self, name, seconds):
        """Run one of the robot's own actions ONCE (never 0, never a loop) and keep the head swaying until it has finished.
        The next action must wait: the robot ignores a new action while one is still running."""
        self.last_gesture = "dance " + name
        with self.lock:
            self.body_moved = True
            self._rpc("RunAction", name, 1)
        remaining, k = float(seconds), 0
        while remaining > 0:
            if self.cancel.is_set():
                return False
            with self.lock:
                self._rpc("TonyPose", {"head": DANCE_HEAD_SWAY[k % len(DANCE_HEAD_SWAY)], "ms": 550})
            k += 1
            step = min(0.6, remaining)
            time.sleep(step)
            remaining -= step
        return True

    def _dance_ok(self):
        """False if the dance was stopped or the body tilted; a tilt also stops the walking action and pauses fidgets for two minutes."""
        if self.cancel.is_set():
            return False
        if not self.tilt_ok():
            self.last_error = "dance: tilt too large, stopped"
            self.disabled_until = time.time() + 120
            try:
                self._rpc("StopActionGroup", "stopActionGroup")
            except RpcError:
                pass
            return False
        return True

