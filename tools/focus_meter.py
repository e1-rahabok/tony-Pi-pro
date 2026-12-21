#!/usr/bin/env python3
"""Live sharpness meter for E2's camera, to set the lens by hand.

The camera has no focus setting in software. The focus is the lens barrel, which you turn with your fingers.
Run this, hold something with fine detail (a page of printed text) 30 to 50 cm in front of the lens, and turn the
barrel a little at a time. The number goes up when the picture gets sharper. Stop at the highest number.
Press Ctrl+C to stop. Needs Pillow and numpy.

Usage: python tools/focus_meter.py [robot_ip]     (no address: ask the network, UDP 9027)
It sends E2 the wake command once, so the camera is on. It does not move him.
"""
import io
import json
import socket
import sys
import time
import urllib.request

import numpy as np
from PIL import Image


def find_robot():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(2)
    s.sendto(b"LOBOT_NET_DISCOVER", ("255.255.255.255", 9027))
    try:
        return s.recvfrom(512)[1][0]
    except OSError:
        return None


def sharpness(jpeg):
    """Variance of the Laplacian over the middle of the picture: higher is sharper."""
    g = np.asarray(Image.open(io.BytesIO(jpeg)).convert("L"), dtype=np.float32)
    h, w = g.shape
    g = g[h // 6: 5 * h // 6, w // 6: 5 * w // 6]
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else find_robot()
    if not host:
        sys.exit("No robot found. Give its address: python tools/focus_meter.py 192.168.1.x")
    base = "http://%s:9040" % host
    urllib.request.urlopen(urllib.request.Request(base + "/wake", method="POST"), timeout=5).read()
    time.sleep(3)
    best, last_wake = 0.0, time.monotonic()
    print("Turn the lens a little at a time. Ctrl+C to stop.")
    while True:
        try:
            if time.monotonic() - last_wake > 60:          # he falls asleep when it is quiet, and the camera goes off
                urllib.request.urlopen(urllib.request.Request(base + "/wake", method="POST"), timeout=5).read()
                last_wake = time.monotonic()
            score = sharpness(urllib.request.urlopen(base + "/snapshot.jpg", timeout=5).read())
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("no picture: %s" % e); time.sleep(1); continue
        best = max(best, score)
        print("\r%7.1f  best %7.1f  %s" % (score, best, "#" * min(60, int(score / max(best, 1) * 60))), end="    ", flush=True)
        time.sleep(0.3)
    print()


if __name__ == "__main__":
    main()
