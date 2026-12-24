#!/usr/bin/env python3
"""One short greeting performance for filming: a beep, a wave, one hand up, both arms out. Head and arms only.

Usage:  python tools/greeting_moves.py ROBOT_ADDRESS [--linkedin] [--dry-run]

Stop E2's own program first, so nothing else moves him:  sudo systemctl stop tony.service
Stay next to the robot. Ctrl+C puts him back in the stand pose. It refuses to start unless the tilt sensor says he is upright.
The beep is played by this computer, so the video has a mark to line the voice up with."""
import json, sys, time, urllib.request

# When each spoken phrase starts, in seconds after the beep. greeting_videos.py uses the same numbers.
PHRASES = {"personal": (0.8, 4.2, 6.6), "linkedin": (0.8, 5.0, 8.3)}
END = {"personal": 9.0, "linkedin": 10.9}


def steps(kind):
    """(seconds after the beep, method, params). Servos 7 and 15 only move outwards, so a hand never presses into the body."""
    first, second, third = PHRASES[kind]
    return (
        (first - 0.2, "RunAction", ["wave", 1]),                                                             # hello
        (first, "TonyPose", [{"head": {"pitch": 150, "yaw": 0}, "ms": 600}]),
        (second, "TonyPose", [{"head": {"pitch": 100, "yaw": 150}, "arms": {"7": -110, "8": 80}, "ms": 600}]),   # one hand up
        (third, "TonyPose", [{"head": {"pitch": 150, "yaw": 0}, "arms": {"7": -90, "15": 90, "8": 0}, "ms": 600}]),  # both arms out
        (END[kind], "TonyNeutral", [800, False]),
    )


def rpc(host, method, *params):
    body = json.dumps({"jsonrpc": "2.0", "method": method, "params": list(params), "id": 1}).encode()
    req = urllib.request.Request("http://%s:9030/" % host, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        result = json.load(r).get("result")
    if isinstance(result, list) and result and result[0] is False:
        raise RuntimeError("%s refused: %s" % (method, result[1]))
    return result


def upright(v):
    """x runs head to toe when standing."""
    return abs(v[0]) > 0.85 and abs(v[1]) < 0.35 and abs(v[2]) < 0.35


def beep():
    try:
        import winsound
        winsound.Beep(1200, 250)
    except ImportError:
        print("\a", end="", flush=True)


def main(args):
    kind = "linkedin" if "--linkedin" in args else "personal"
    args = [a for a in args if a != "--linkedin"]
    if "--dry-run" in args:
        for at, method, params in steps(kind):
            print("%4.1f s  %s %s" % (at, method, json.dumps(params)))
        return 0
    if len(args) != 1:
        print(__doc__)
        return 2
    host = args[0]
    tilt = rpc(host, "TonyImu")[1]
    if not upright(tilt):
        print("Not upright. Nothing moved.")
        return 1
    start = time.monotonic()
    beep()
    try:
        for at, method, params in steps(kind):
            time.sleep(max(0.0, start + at - time.monotonic()))
            tilt = rpc(host, "TonyImu")[1]
            print("%4.1f s  %-11s tilt x=%.2f y=%.2f z=%.2f" % (time.monotonic() - start, method, tilt[0], tilt[1], tilt[2]))
            if not upright(tilt) and method != "TonyNeutral":
                raise RuntimeError("he is no longer upright: stopping")
            rpc(host, method, *params)
        time.sleep(1.0)
    except BaseException:
        rpc(host, "TonyNeutral", 800, False)
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
