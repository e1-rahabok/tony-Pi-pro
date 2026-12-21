"""Tony owns the camera while his service runs: one capture thread, newest frame kept in memory."""
import threading
import time

class Camera:
    def __init__(self, width=640, height=480):
        self.width, self.height = width, height
        self.frame_bgr = None
        self.jpeg_bytes = None
        self.frame_time = 0.0
        self.lock = threading.Lock()
        self.stop_flag = threading.Event()
        self.thread = None
        self.cv2 = None

    def start(self):
        """Start capturing. Safe to call again after stop() (waking from sleep)."""
        import cv2
        self.cv2 = cv2
        if self.thread is not None and self.thread.is_alive():
            return
        self.stop_flag = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _open(self):
        cv2 = self.cv2
        cap = cv2.VideoCapture(-1)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"YUYV"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, 15)
        return cap

    def _run(self):
        cv2 = self.cv2
        cap = None
        while not self.stop_flag.is_set():
            if cap is None or not cap.isOpened():
                cap = self._open()
                if not cap.isOpened():
                    time.sleep(2.0)
                    continue
            ok, frame = cap.read()
            if not ok:
                cap.release(); cap = None; time.sleep(1.0)
                continue
            ok2, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            with self.lock:
                self.frame_bgr = frame
                self.jpeg_bytes = buf.tobytes() if ok2 else None
                self.frame_time = time.time()
            time.sleep(0.05)          # about 15 frames a second is plenty and keeps the CPU free
        if cap is not None:
            cap.release()

    def frame(self, max_age=3.0):
        with self.lock:
            if self.frame_bgr is None or time.time() - self.frame_time > max_age:
                return None
            return self.frame_bgr.copy()

    def sharpness(self):
        """How sharp the middle of the newest picture is (variance of its Laplacian; higher is sharper), or None. Used to set the
        lens by hand: the lens has no software focus. The same measure is in tools/focus_meter.py."""
        f = self.frame()
        if f is None or self.cv2 is None:
            return None
        g = self.cv2.cvtColor(f, self.cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        g = self.cv2.GaussianBlur(g[h // 6: 5 * h // 6, w // 6: 5 * w // 6], (5, 5), 0)     # sensor noise is fine detail too: smooth it away first
        return float(self.cv2.Laplacian(g, self.cv2.CV_64F).var())

    def jpeg(self, max_age=3.0):
        with self.lock:
            if self.jpeg_bytes is None or time.time() - self.frame_time > max_age:
                return None
            return self.jpeg_bytes

    def stop(self):
        """Stop capturing and let go of the camera, so it is really off (and no old frame lingers)."""
        self.stop_flag.set()
        if self.thread is not None:
            self.thread.join(timeout=3.0)
        with self.lock:
            self.frame_bgr = None; self.jpeg_bytes = None
