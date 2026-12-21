"""Run by tony.service before E2 starts: wait until the factory software answers on its control port, then return at once.
It replaces a fixed 20 second sleep, which was too long when the factory software starts quickly and too short when it does not.
It never fails: after the longest wait E2 starts anyway (his own checks report a factory software that is not answering).
Uses only the standard library and is run by file name, so it does not load the rest of E2's program."""
import json
import os
import sys
import time
import urllib.request

URL = os.environ.get("TONY_RPC", "http://127.0.0.1:9030/")
LONGEST = 60.0
SETTLE = 1.0          # the control port answers a moment before the servos are ready


def answers(timeout=2.0):
    body = json.dumps({"jsonrpc": "2.0", "method": "echo", "params": ["ping"], "id": 1}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return json.loads(reply.read().decode()).get("result") == "ping"
    except (OSError, ValueError):
        return False


def wait(longest=LONGEST, settle=SETTLE, check=answers, sleep=time.sleep, clock=time.monotonic):
    """True when the factory software answered, False when the longest wait ran out."""
    start = clock()
    while clock() - start < longest:
        if check():
            sleep(settle)
            return True
        sleep(0.5)
    return False


if __name__ == "__main__":
    t0 = time.monotonic()
    ok = wait(longest=float(sys.argv[1]) if len(sys.argv) > 1 else LONGEST)       # the argument is read only when run by name
    print("[start] the factory software %s after %.1f s" % ("answered" if ok else "did not answer", time.monotonic() - t0), flush=True)
