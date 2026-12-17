#!/usr/bin/env python3
"""A fake TonyPi Pro for testing the app without the robot. It moves nothing.

Speaks the documented protocol only (docs/robot-interfaces.md): UDP discovery (9027),
JSON-RPC (9030) and MJPEG video (8080). Needs Pillow for the video frames (pip install pillow).

Usage:  python tools/fake_robot.py [--battery-raw 36236 | --no-battery] [--bind 0.0.0.0]

Behaviours copied from the real robot: replies are `[ok, data]` (echo is a bare value); video is live only while a mode is loaded and a frozen
last frame afterwards; 503 before any mode has run; GetRunningFunc always says [True, [0]];
Heartbeat extends a 7 second deadline and the mode is unloaded when it lapses; Shutdown and
Reboot need the word CONFIRM (here they only log, and Reboot drops the service for 5 s).
RunAction is refused here so a test can never loop an action.
"""
import argparse
import io
import json
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket

from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument('--bind', default='0.0.0.0')
ap.add_argument('--battery-raw', type=int, default=36236)
ap.add_argument('--no-battery', action='store_true', help='GetBattery does not exist (like the robot today)')
ap.add_argument('--serial', default='FAKE0001' + '0' * 24)
args = ap.parse_args()

lock = threading.Lock()
state = {'mode': 0, 'started': False, 'deadline': 0.0, 'frame': None, 'frames': 0, 'down_until': 0.0}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def make_frame(label):
    img = Image.new('RGB', (640, 480), (20, 40, 60))
    d = ImageDraw.Draw(img)
    d.text((20, 20), 'FAKE ROBOT', fill=(255, 255, 255))
    d.text((20, 50), label, fill=(255, 220, 0))
    d.text((20, 80), time.strftime('%H:%M:%S'), fill=(180, 255, 180))
    d.rectangle((10, 10, 629, 469), outline=(90, 160, 255), width=3)
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=70)
    return buf.getvalue()


def camera_loop():
    while True:
        time.sleep(0.1)
        with lock:
            if state['mode'] and time.time() > state['deadline']:
                log('heartbeat lapsed: unloading mode', state['mode'])
                state['mode'] = 0
                state['started'] = False
            if state['mode']:
                state['frames'] += 1
                state['frame'] = make_frame(f"mode {state['mode']}  frame {state['frames']}")


def rpc(method, params):
    with lock:
        t = time.time()
        if method == 'echo':
            return params[0] if params else ''  # the real robot returns a bare value
        if method == 'GetRunningFunc':
            return [True, [0]]
        if method == 'LoadFunc':
            state.update(mode=int(params[0]), started=False, deadline=t + 7)
            return [True, [int(params[0])]]
        if method == 'StartFunc':
            state['started'] = True
            return [True, [1]]
        if method in ('StopFunc', 'FinishFunc'):
            state['started'] = False
            return [True, [1]]
        if method == 'UnloadFunc':
            state.update(mode=0, started=False)
            return [True, [0]]
        if method == 'Heartbeat':
            state['deadline'] = t + 7
            return [True, [1]]
        if method == 'StopActionGroup':
            if params != ['stopActionGroup']:
                return [False, 'argument must be stopActionGroup', method]
            return [True, [1]]
        if method == 'GetBattery' and not args.no_battery:
            return [True, args.battery_raw]
        if method in ('Shutdown', 'Reboot'):
            if not params or params[0] != 'CONFIRM':
                return [False, 'refused: first argument must be the word CONFIRM', method]
            log(f'*** {method} requested (fake: only logging) ***')
            if method == 'Reboot':
                state['down_until'] = t + 5
            return [True, 'robot will shut down in about 2 seconds', method]
        if method == 'RunAction':
            return [False, 'fake robot refuses RunAction', method]
    return None


class Rpc(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        if time.time() < state['down_until']:
            self.connection.close()
            return
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))) or b'{}')
        method, params, rid = body.get('method'), body.get('params', []), body.get('id')
        res = rpc(method, params)
        log('rpc', method, params, '->', res)
        if res is None:
            out = {'jsonrpc': '2.0', 'error': {'code': -32601, 'message': 'Method not found'}, 'id': rid}
        else:
            out = {'jsonrpc': '2.0', 'result': res, 'id': rid}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Video(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        with lock:
            frame = state['frame']
        if frame is None:
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b'No frame available')
            return
        if 'snapshot' in self.path:
            self.send_response(200)
            self.send_header('Content-Type', 'image/jpeg')
            self.send_header('Content-Length', str(len(frame)))
            self.end_headers()
            self.wfile.write(frame)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=--boundarydonotcross')
        self.end_headers()
        log('video client connected', self.client_address)
        sent = 0
        try:
            while True:
                with lock:
                    frame = state['frame']
                self.wfile.write(b'--boundarydonotcross\r\nContent-Type: image/jpeg\r\n'
                                 + f'Content-Length: {len(frame)}\r\n\r\n'.encode() + frame + b'\r\n')
                sent += 1
                time.sleep(0.1)
        except (BrokenPipeError, ConnectionError, OSError) as e:
            log('video client left after', sent, 'frames:', type(e).__name__)


def discovery():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((args.bind, 9027))
    while True:
        data, addr = s.recvfrom(256)
        if data.strip() == b'LOBOT_NET_DISCOVER':
            log('discovery from', addr)
            s.sendto(f'TONYPIPRO_2.0:{args.serial}\n'.encode(), addr)


if __name__ == '__main__':
    threading.Thread(target=camera_loop, daemon=True).start()
    threading.Thread(target=discovery, daemon=True).start()
    ThreadingHTTPServer.daemon_threads = True
    threading.Thread(target=ThreadingHTTPServer((args.bind, 8080), Video).serve_forever, daemon=True).start()
    log('fake robot up: discovery 9027, rpc 9030, video 8080; battery',
        'missing' if args.no_battery else f'{args.battery_raw} raw (3045 per volt)')
    ThreadingHTTPServer((args.bind, 9030), Rpc).serve_forever()
