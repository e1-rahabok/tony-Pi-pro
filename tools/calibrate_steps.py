"""Measure how far ONE run of each walking action moves the robot, so the happy dance can stay inside its limit.

The robot WILL MOVE. Do this only with you standing next to it, on a flat floor with free space of half a metre all round,
never on a table. Mark where the front of its feet is (masking tape), run one direction, measure with a ruler, run the next.

    python tools/calibrate_steps.py --host 192.168.1.40 --direction forward --yes
    python tools/calibrate_steps.py --host 192.168.1.40 --direction back --yes      (and left, right)

Each run sends the walking action a fixed number of times (--times, 1 to 10, never 0, never a loop), waits for it to finish, and
prints the tilt reading. Several runs in a row (--times 10) give a more accurate figure: divide the distance by the number of runs.
Then set the four numbers you measured, in centimetres, on the robot, for example in robot/tony.service:
    Environment=TONY_STEP_CM=forward=2.5,back=2.5,left=2.0,right=2.0
    Environment=TONY_DANCE=1
Without --yes it only checks that the robot answers and that it stands upright, and moves nothing.
"""
import argparse
import json
import sys
import time
import urllib.request

ACTIONS = {"forward": "1", "back": "2", "left": "3", "right": "4"}     # the vendor's numbers for the four walking actions


def rpc(host, method, *params, timeout=8):
    body = json.dumps({"jsonrpc": "2.0", "method": method, "params": list(params), "id": 1}).encode()
    req = urllib.request.Request("http://%s:9030/" % host, body, {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get("result")


def upright(host):
    r = rpc(host, "TonyImu")
    if not r or not r[0]:
        return None, None
    ax, ay, az = r[1][:3]
    return abs(ax) > 0.7 and abs(ay) < 0.5, [round(v, 2) for v in (ax, ay, az)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", required=True)
    ap.add_argument("--direction", choices=sorted(ACTIONS), required=True)
    ap.add_argument("--times", type=int, default=1, help="how many runs in a row, 1 to 10 (default 1). Leave a clear runway ahead.")
    ap.add_argument("--yes", action="store_true", help="I am next to the robot, on a flat floor, and I accept that it will move")
    a = ap.parse_args()
    if not 1 <= a.times <= 10:
        print("--times must be from 1 to 10 (never 0: that would loop forever)."); return 2
    print("echo:", rpc(a.host, "echo", "ping"))
    ok, g = upright(a.host)
    print("standing upright:", ok, "gravity", g)
    if not ok:
        print("Not upright (or no tilt reading). Nothing was moved."); return 1
    if not a.yes:
        print("Dry run: nothing moved. Add --yes to run %d x %s." % (a.times, a.direction)); return 0
    print("Running '%s' x %d in 3 seconds. Keep a hand ready." % (a.direction, a.times))
    time.sleep(3)
    print("RunAction ->", rpc(a.host, "RunAction", ACTIONS[a.direction], a.times))
    time.sleep(6 + 3 * a.times)                                            # long enough for the runs to end
    ok, g = upright(a.host)
    print("after: upright", ok, "gravity", g)
    print("Now measure how far the robot moved, in cm. Divide by %d and write that down for '%s'." % (a.times, a.direction))
    return 0


if __name__ == "__main__":
    sys.exit(main())
