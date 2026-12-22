"""Tony's movement. All commands go to the robot's own service (TonyPose/TonyNeutral/TonyImu), which clamps every
value again. He does not walk: the only leg moves are a small sway, one little step forward and back, and the dances."""
import itertools
import json
import random
import threading
import time
import requests
from . import choreography, config

# Small gestures, as deltas from the stand pose (bus servo ids: right arm 6-8, left arm 14-16; legs 1-5 and 9-13).
# Mirrored pairs (6/14, 7/15, 8/16) take opposite deltas so both arms do the same thing.
GESTURES = {
    "glance_left":  {"head": {"yaw": 250, "pitch": 100}},    # he is short: he looks up as he looks round
    "glance_right": {"head": {"yaw": -250, "pitch": 100}},
    "look_up":      {"head": {"pitch": 150}},
    "look_down":    {"head": {"pitch": -150}},
    "tilt_curious": {"head": {"yaw": 140, "pitch": 120}},
    "arm_swing":    {"arms": {"6": 55, "14": -55}},
    "arm_swing_2":  {"arms": {"6": -55, "14": 55}},
    "shrug":        {"arms": {"7": -45, "15": 45}},
    "elbow_flick":  {"arms": {"8": 50, "16": -50}},
    "right_hand_up": {"arms": {"7": -90, "8": 60}},
}
# Poses for moving while he talks: (head pitch (positive is up), head yaw (positive is his left), arm deltas, side to sway). Arms not named go back to the stand pose.
# Servos 7 and 15 only ever move outwards (7 negative, 15 positive), so a hand never presses into the body.
TALK_POSES = (
    (130, 0, {"7": -60, "15": 60}, 0),                      # both hands out
    (90, 180, {"8": 70, "16": -70}, 1),                    # elbows up, head to one side
    (140, -180, {"6": 60, "14": -60}, -1),
    (60, 100, {"6": -60, "14": 60}, 1),
    (150, -90, {"7": -110, "8": 80}, -1),                   # one hand up
    (150, 90, {"15": 110, "16": -80}, 1),                   # the other hand up
    (20, 0, {}, 0),                                          # a little nod
)
WAVE_HEADS = ((150, 0),)          # he looks up at who he waves to
NOD = 120                         # how far his head dips for "your turn"
ARM_IDS, SWAY_IDS = ("6", "7", "8", "14", "15", "16"), ("1", "5", "9", "13")
SWAY = 14                       # the most the robot accepts for a leg
STEP_HEADS = ((150, 150), (60, -150), (150, 0))   # (pitch, yaw) while he steps


def frame(pose, ms):
    """A whole TonyPose request: every arm servo and sway servo is named, so nothing is left behind by the pose before."""
    pitch, yaw, arms, sway = pose
    spec = {"head": {"pitch": pitch, "yaw": yaw}, "ms": ms}
    if config.ARMS_ENABLED:
        spec["arms"] = {i: arms.get(i, 0) for i in ARM_IDS}
    if config.LEGS_ENABLED:
        spec["legs"] = {i: sway * SWAY for i in SWAY_IDS}
    return spec
# While a full-body action runs, the head sways (head servos are separate from the action files).
LEG_GESTURES = {   # only used when config.LEGS_ENABLED (calibrated against the IMU first)
    "weight_shift_left":  {"legs": {"1": 10, "5": 10, "9": 10, "13": 10}},
    "weight_shift_right": {"legs": {"1": -10, "5": -10, "9": -10, "13": -10}},
}

class RpcError(Exception):
    pass


class Motion:
    def __init__(self, rpc_url=None):
        self.url = rpc_url or config.VENDOR_RPC
        self.lock = threading.Lock()
        self.baseline = None            # gravity vector at rest
        self.disabled_until = 0.0
        self.last_gesture = ""
        self.last_cue = ""               # the last small conversation sign: "your turn" or "thinking"
        self.last_error = ""
        self.body_moved = False         # True once an arm or leg gesture has been sent since the last full neutral
        self.cancel = threading.Event()  # set by stop(): a dance in progress ends at once
        self.dancing = False
        self.singing = False
        self.stepping = False              # one of the short action files is running
        self.last_step = -1e9
        self.last_move = -1e9              # when arms or legs were last told to move (for reading the voltage at rest)

    def _rpc(self, method, *params):
        if (method in ("RunAction", "SingAndDance")
                or (method == "TonyNeutral" and not (len(params) > 1 and params[1]))
                or (method == "TonyPose" and params and (params[0].get("arms") or params[0].get("legs")))):
            self.last_move = time.monotonic()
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
    def volts(self):
        """The voltage one motor gets from the battery, or None. A failed read is not a movement error."""
        before = self.last_error
        try:
            res = self._rpc("TonyVolts")
            v = res[1] / 1000.0 if res and res[0] else None
        except (RpcError, TypeError, IndexError):
            v = None
        self.last_error = before
        return v if v is not None and 5.0 <= v <= 16.0 else None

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
        spread = max(max(c) - min(c) for c in zip(*vecs)) if vecs else None
        mean = [sum(c) / len(c) for c in zip(*vecs)] if vecs else None
        result = "other" if (len(seen) != 1 or len(vecs) < 3 or spread > config.GETUP_STILL_SPREAD_G) else next(iter(seen))
        # what the decision was based on, for the log: a wrong reading at power-on needs the numbers to be understood
        self.last_reading = {"posture": result, "seen": sorted(seen), "mean": mean, "spread": spread, "samples": len(vecs),
                             "identical": len(vecs) > 1 and spread == 0.0}
        return result

    def reading_text(self):
        """The last steady_posture reading in one line: "x=-0.97 y=-0.01 z=0.01, spread 0.02 g, 8 samples"."""
        r = getattr(self, "last_reading", None)
        if not r or not r["samples"]:
            return "no tilt reading"
        x, y, z = r["mean"]
        text = "x=%.2f y=%.2f z=%.2f, spread %.2f g, %d samples" % (x, y, z, r["spread"], r["samples"])
        if r["identical"]:
            text += ", exactly the same every time"
        if len(r["seen"]) > 1:
            text += ", it changed between %s" % "/".join(r["seen"])
        return text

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

    def _hold_still(self):
        self.disabled_until = time.time() + config.TILT_PAUSE_SECONDS
        print("[motion] he leaned or was picked up while moving: holding still for %d s" % config.TILT_PAUSE_SECONDS, flush=True)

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
        if self.dancing or self.stepping:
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
            self._hold_still()
            return False
        return True

    def sequence(self, poses, stop=None, ms=550, hold=0.15, loop=False):
        """Poses one after another, then the stand pose. With loop=True they repeat until `stop` is set (speech is over), but
        never for more than TALK_MAX_SECONDS. A tilt or emergency_stop ends it. Returns False if it could not move."""
        stop = stop or threading.Event()
        if time.time() < self.disabled_until or self.posture() not in ("upright", "other"):
            return False
        end, moved, poses = time.monotonic() + config.TALK_MAX_SECONDS, False, list(poses)
        try:
            while True:
                for pose in poses:
                    spec = frame(pose, ms)
                    with self.lock:
                        if stop.is_set() or time.time() < self.disabled_until or time.monotonic() > end:
                            return moved
                        if "arms" in spec or "legs" in spec:
                            self.body_moved = True
                        self._rpc("TonyPose", spec)
                    moved = True
                    stop.wait(ms / 1000.0 + hold)
                    if not self.tilt_ok():
                        self._hold_still()
                        return False
                if not loop:
                    return moved
        finally:
            if moved:
                self.neutral(600)

    def step(self):
        """One little step forward and one back, each once, arms swinging and head turning. True if he did it."""
        if not (config.STEPS_ENABLED and config.LEGS_ENABLED) or time.time() < self.disabled_until:
            return False
        if self.posture() != "upright":
            return False
        try:
            name, seconds = choreography.build_step()
        except Exception as e:
            self.last_error = "step: could not build it (%s)" % e
            return False
        self.last_step = time.monotonic()
        return self._run_once(name, seconds + config.STEP_SETTLE_SECONDS, STEP_HEADS, "little step")

    def wave(self):
        """The robot's own wave, run once: his hand goes right up in the air. True if he did it."""
        if not config.ARMS_ENABLED or time.time() < self.disabled_until or self.posture() not in ("upright", "other"):
            return False
        return self._run_once("wave", config.WAVE_SECONDS, WAVE_HEADS, "wave")

    def _run_once(self, action, seconds, heads, gesture):
        """One of the robot's action files, never looped, with his head moving meanwhile. Nothing else moves him until it
        ends; stop() ends it at once."""
        with self.lock:
            self.cancel.clear()
            self.stepping, self.body_moved = True, True
            try:
                self._rpc("RunAction", action, 1)
                end, turns = time.monotonic() + seconds, itertools.cycle(heads)
                while time.monotonic() < end:
                    pitch, yaw = next(turns)
                    self._rpc("TonyPose", {"head": {"pitch": pitch, "yaw": yaw}, "ms": 600})
                    if self.cancel.wait(min(0.8, max(0.0, end - time.monotonic()))):
                        return False
            finally:
                self.stepping = False
        self.last_gesture = gesture
        ok = self.tilt_ok()
        self.neutral(600)
        if not ok:
            self._hold_still()
        return ok

    # --- small signs a person gives in a conversation: the head only, and never waiting for another movement ---
    def glance(self, pitch, yaw, ms=300):
        """Point his head. Does nothing while something else is moving him, or after a stop."""
        if time.time() < self.disabled_until or not self.lock.acquire(blocking=False):
            return False
        try:
            self._rpc("TonyPose", {"head": {"pitch": max(-150, min(150, int(pitch))), "yaw": max(-250, min(250, int(yaw)))}, "ms": ms})
            return True
        except RpcError:
            return False
        finally:
            self.lock.release()

    def your_turn(self, at):
        """A small nod that ends with his face up at the person: now he is listening. at: (pitch, yaw) of the person."""
        pitch, yaw = at
        if self.glance(pitch - NOD, yaw, 250):
            self.last_cue = "your turn"
            time.sleep(0.3)
            self.glance(pitch, yaw, 250)

    def thinking(self, side):
        """Head up and to one side, as people do while they work something out. side: 1 or -1."""
        if not self.glance(150, 180 * side, 700):
            return False
        self.last_cue = "thinking"
        return True

    def talk(self, stop, calm=False, steps=False):
        """Hands, head and a little sway for as long as he is speaking, and now and then a little step: a small child
        cannot stand still. calm (presenting): only the head."""
        self.last_gesture = "talking"
        poses = random.sample(TALK_POSES, len(TALK_POSES))
        if calm:
            poses = [(pitch, yaw // 2, {}, 0) for pitch, yaw, _, _ in poses]
        elif steps and time.monotonic() - self.last_step >= config.STEP_EVERY_SECONDS:
            if self.sequence(poses[:2], stop) and not stop.is_set():    # he starts talking, then steps if there is more to say
                self.step()
        return self.sequence(poses, stop, loop=True)

    def fidget(self):
        names = [n for n, g in GESTURES.items() if config.ARMS_ENABLED or "arms" not in g]
        names += list(LEG_GESTURES) if config.LEGS_ENABLED else []
        name = random.choice(names)
        return self.do(name)

    def look_around(self, during=None):
        """Wake-up: left, right, then up at whoever is there. `during` is called while the head is turned each way."""
        for g in ("glance_left", "glance_right", "look_up"):
            self.do(g, hold=0.5, ms=900, during=during)

    def happy_dance(self, battery_percent=None):
        """The break dance at wake-up (see choreography.py): fast whole-body passages, then the floor. Each part runs ONCE.
        It refuses unless it is switched on, the battery is fine and he is standing still. A fall or stop() ends it; the floor
        part starts only if he is still on his feet. Returns True if it finished."""
        if not config.DANCE_ENABLED:
            return False
        if battery_percent is not None and battery_percent < config.DANCE_MIN_BATTERY:
            self.last_error = "dance: battery too low"
            return False
        if time.time() < self.disabled_until:
            return False
        try:
            parts = choreography.build()
        except Exception as e:
            self.last_error = "dance: could not build the routine (%s)" % e
            return False
        if self.steady_posture(1.5) != "upright":
            self.last_error = "dance: not standing still and upright"
            return False
        self.cancel.clear()
        self.dancing = True
        try:
            for i, (name, seconds) in enumerate(parts):
                if i and not self._settled():
                    self.last_error = "dance: not on his feet, so no floor moves"
                    return False
                if self.cancel.is_set():
                    return False
                with self.lock:
                    self.body_moved = True
                    self._rpc("RunAction", name, 1)
                self.last_gesture = "break dance"
                end, lying = time.monotonic() + seconds, 0
                while time.monotonic() < end:
                    if self.cancel.wait(min(0.6, max(0.0, end - time.monotonic()))):
                        return False
                    if i == 0:                                  # the floor part lies down on purpose
                        lying = lying + 1 if self.posture() in ("front", "back", "side") else 0
                        if lying >= 2:
                            self.last_error = "dance: he fell, stopped"
                            self._rpc("StopActionGroup", "stopActionGroup")
                            return False
            return True
        finally:
            self.dancing = False
            if not self.cancel.is_set():
                try:
                    self.neutral(700)
                except RpcError:
                    pass

    def _settled(self):
        """Between the parts: let the last move finish (the robot plays a file a little slower than its frame times), stand
        straight, then look up to three times whether he is standing still."""
        if self.cancel.wait(config.DANCE_SETTLE_SECONDS):
            return False
        try:
            self.neutral(600)
        except RpcError:
            return False
        for _ in range(3):
            if self.cancel.wait(0.7):
                return False
            if self.steady_posture(1.0) == "upright":
                return True
        return False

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
