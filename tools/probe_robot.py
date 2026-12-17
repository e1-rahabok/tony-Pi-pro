#!/usr/bin/env python3
"""Milestone 0: probe the TonyPi Pro's network interfaces. Read-only: nothing here moves the robot.

Usage:  python3 tools/probe_robot.py --discover
        Finds robots on the local network (UDP broadcast) and prints their addresses. Nothing else.

        python3 tools/probe_robot.py [robot_ip] [--mode N]
        robot_ip defaults to 127.0.0.1 (for running on the robot itself).
        --mode N loads AI mode N (13 = chat, which only recentres the head) for the video checks,
        keeps it alive with heartbeats, and always stops and unloads it at the end.

The camera only runs while a mode is loaded. Without --mode the video checks may report
"503 No frame available" (fresh service) or pass with a frozen last frame (a mode ran earlier).
Neither is a robot fault, and a passing video check without --mode does not mean the camera is live.

Checks: UDP discovery, JSON-RPC echo, loaded function, video snapshot, video stream frame.
Standard library only.
"""
import json
import socket
import sys
import threading
import time
import urllib.request

_args = [a for a in sys.argv[1:]]
DISCOVER = '--discover' in _args
if DISCOVER:
    _args.remove('--discover')
MODE = None
if '--mode' in _args:
    i = _args.index('--mode')
    MODE = int(_args[i + 1])
    del _args[i:i + 2]
HOST = _args[0] if _args else '127.0.0.1'
RPC_PORT, VIDEO_PORT, DISCOVERY_PORT = 9030, 8080, 9027

results = []


def check(name, fn):
    try:
        detail = fn()
        results.append((name, True, detail))
    except Exception as exc:  # noqa: BLE001 - a probe reports everything
        results.append((name, False, f'{type(exc).__name__}: {exc}'))


def discovery():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3)
    try:
        s.sendto(b'LOBOT_NET_DISCOVER', (HOST, DISCOVERY_PORT))
        data, _ = s.recvfrom(256)
    finally:
        s.close()
    text = data.decode('utf-8').strip()
    if ':' not in text:
        raise ValueError(f'unexpected reply {text!r}')
    return f'reply {text!r}'


def rpc(method, *params):
    body = json.dumps({'jsonrpc': '2.0', 'method': method, 'params': list(params), 'id': 1}).encode()
    req = urllib.request.Request(f'http://{HOST}:{RPC_PORT}/', body, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=5) as r:
        reply = json.loads(r.read())
    if 'error' in reply:
        raise RuntimeError(reply['error'])
    return reply['result']


def rpc_echo():
    got = rpc('echo', 'ping')
    if got != 'ping':
        raise ValueError(f'echo returned {got!r}')
    return 'echo ok'


def running_func():
    # (ok, (function_id,)). Read only: asks which function is loaded.
    return f'GetRunningFunc -> {rpc("GetRunningFunc")}'


def snapshot():
    with urllib.request.urlopen(f'http://{HOST}:{VIDEO_PORT}/?action=snapshot', timeout=8) as r:
        data = r.read()
    if data[:2] != b'\xff\xd8':
        raise ValueError('not a JPEG (no FFD8 marker)')
    return f'JPEG, {len(data)} bytes'


def stream_frame():
    # Read the MJPEG stream until one complete JPEG (FFD8 ... FFD9) has arrived.
    with urllib.request.urlopen(f'http://{HOST}:{VIDEO_PORT}/', timeout=8) as r:
        ctype = r.headers.get('Content-Type', '')
        buf = b''
        while len(buf) < 2_000_000:
            chunk = r.read(4096)
            if not chunk:
                break
            buf += chunk
            start = buf.find(b'\xff\xd8')
            end = buf.find(b'\xff\xd9', start + 2) if start >= 0 else -1
            if start >= 0 and end > 0:
                return f'Content-Type {ctype!r}, first frame {end + 2 - start} bytes'
    raise ValueError(f'no complete frame (Content-Type {ctype!r})')


def find_robots(seconds=3.0):
    """Broadcast the discovery message and collect replies. Returns [(ip, reply_text)]."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(0.3)
    found = {}
    try:
        s.sendto(b'LOBOT_NET_DISCOVER', ('255.255.255.255', DISCOVERY_PORT))
        end = time.time() + seconds
        while time.time() < end:
            try:
                data, addr = s.recvfrom(256)
            except socket.timeout:
                continue
            found[addr[0]] = data.decode('utf-8', 'replace').strip()
    finally:
        s.close()
    return sorted(found.items())


if DISCOVER:
    robots = find_robots()
    if not robots:
        print('No robot answered. Check that this computer is on the same Wi-Fi as the robot,')
        print('that the robot is on, and that Windows Firewall allows Python on private networks.')
        sys.exit(1)
    for ip, reply in robots:
        print(f'{ip}  {reply}')
    sys.exit(0)


def wait_for_frames(seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(f'http://{HOST}:{VIDEO_PORT}/?action=snapshot', timeout=5) as r:
                if r.read(2) == b'\xff\xd8':
                    return
        except Exception:  # noqa: BLE001 - still starting up
            pass
        time.sleep(1)


check('discovery (UDP 9027)', discovery)
check('JSON-RPC echo (9030)', rpc_echo)
check('JSON-RPC GetRunningFunc', running_func)

stop_beat = threading.Event()
if MODE is not None:
    def beat():
        while not stop_beat.is_set():
            try:
                rpc('Heartbeat')
            except Exception:  # noqa: BLE001
                pass
            stop_beat.wait(2)

    try:
        check(f'LoadFunc({MODE})', lambda: f'{rpc("LoadFunc", MODE)}')
        check('StartFunc', lambda: f'{rpc("StartFunc")}')
        threading.Thread(target=beat, daemon=True).start()
        wait_for_frames()
        check('video snapshot (8080)', snapshot)
        check('video stream frame (8080)', stream_frame)
    finally:
        stop_beat.set()
        for m in ('StopFunc', 'UnloadFunc'):
            check(m, lambda m=m: f'{rpc(m)}')
else:
    check('video snapshot (8080)', snapshot)
    check('video stream frame (8080)', stream_frame)

print(f'Probe of {HOST}')
for name, ok, detail in results:
    print(f'  [{"PASS" if ok else "FAIL"}] {name}: {detail}')
failed = [n for n, ok, _ in results if not ok]
print('ALL PASSED' if not failed else f'{len(failed)} FAILED: ' + ', '.join(failed))
sys.exit(1 if failed else 0)
