"""What Tony remembers: people and facts in a small local database, and faces recognised on the robot itself.
Photos are never sent to Gemini for recognising anyone. Only people listed in config.MAY_REMEMBER are stored."""
import os
import sqlite3
import time
import threading
from . import config

SCHEMA = """
create table if not exists people(id integer primary key, name text unique, embedding blob, created real);
create table if not exists facts(id integer primary key, person text, fact text, created real);
create table if not exists log(id integer primary key, at real, kind text, text text);
create table if not exists chats(id integer primary key, at real, summary text);
"""

class Memory:
    def __init__(self, path=None):
        os.makedirs(config.DATA_DIR, exist_ok=True)
        self.path = path or os.path.join(config.DATA_DIR, "tony.db")
        self.lock = threading.Lock()
        with self._db() as db:
            db.executescript(SCHEMA)

    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")      # a power cut mid-write cannot corrupt the file
        db.execute("PRAGMA synchronous=FULL")      # every commit is flushed to the card
        return db

    def checkpoint(self):
        """Fold the write-ahead log into the main database file, so a power-off leaves one complete file."""
        with self.lock:
            db = self._db()
            try:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                db.close()

    # people
    def may_remember(self, name):
        n = name.strip().lower()
        return any(n == a.lower() or n == a.split()[0].lower() for a in config.MAY_REMEMBER)

    def canonical(self, name):
        n = name.strip().lower()
        for a in config.MAY_REMEMBER:
            if n == a.lower() or n == a.split()[0].lower():
                return a
        return None

    def save_person(self, name, embedding_bytes):
        with self.lock, self._db() as db:
            db.execute("insert into people(name,embedding,created) values(?,?,?) "
                       "on conflict(name) do update set embedding=excluded.embedding, created=excluded.created",
                       (name, embedding_bytes, time.time()))

    def people(self):
        with self.lock, self._db() as db:
            return [(r["name"], r["embedding"]) for r in db.execute("select name, embedding from people")]

    # facts
    def add_fact(self, person, fact):
        with self.lock, self._db() as db:
            db.execute("insert into facts(person,fact,created) values(?,?,?)", (person, fact.strip(), time.time()))

    def facts(self, person=None, limit=20):
        with self.lock, self._db() as db:
            q, a = "select person, fact from facts", []
            if person:
                q += " where person=?"; a.append(person)
            q += " order by created desc limit ?"; a.append(limit)
            return [(r["person"], r["fact"]) for r in db.execute(q, a)]

    # what was talked about, so a new conversation does not start blank
    def add_chat(self, summary):
        with self.lock, self._db() as db:
            db.execute("insert into chats(at,summary) values(?,?)", (time.time(), summary[:300]))
            db.execute("delete from chats where id < (select max(id) - 30 from chats)")

    def recent_chats(self, n=5):
        with self.lock, self._db() as db:
            rows = db.execute("select at, summary from chats order by id desc limit ?", (n,)).fetchall()
        return [(r["at"], r["summary"]) for r in reversed(rows)]

    # transcript for the dashboard
    def log(self, kind, text):
        with self.lock, self._db() as db:
            db.execute("insert into log(at,kind,text) values(?,?,?)", (time.time(), kind, text))
            db.execute("delete from log where id < (select max(id) - 500 from log)")

    def recent(self, n=40):
        with self.lock, self._db() as db:
            rows = db.execute("select at, kind, text from log order by id desc limit ?", (n,)).fetchall()
        return [{"at": r["at"], "kind": r["kind"], "text": r["text"]} for r in reversed(rows)]


class Faces:
    """OpenCV YuNet (detector) and SFace (recogniser). The two small model files are downloaded once by the deploy script."""
    DETECTOR = "face_detection_yunet_2023mar.onnx"
    RECOGNISER = "face_recognition_sface_2021dec.onnx"

    def __init__(self, memory):
        import cv2
        import numpy as np
        self.cv2, self.np, self.memory = cv2, np, memory
        self.lock = threading.Lock()
        d = os.path.join(config.MODELS_DIR, self.DETECTOR)
        r = os.path.join(config.MODELS_DIR, self.RECOGNISER)
        if not (os.path.exists(d) and os.path.exists(r)):
            raise FileNotFoundError("face models missing in %s (run the deploy script)" % config.MODELS_DIR)
        self.det = cv2.FaceDetectorYN_create(d, "", (320, 320), 0.8, 0.3, 5000)
        self.rec = cv2.FaceRecognizerSF_create(r, "")

    def _faces(self, frame):
        h, w = frame.shape[:2]
        with self.lock:                                   # one picture at a time: recognising and looking share it
            self.det.setInputSize((w, h))
            _, faces = self.det.detect(frame)
        return [] if faces is None else faces

    def offset(self, frame):
        """How far the largest face is from the middle of the picture, in pixels (right, down), or None."""
        faces = self._faces(frame)
        if len(faces) == 0:
            return None
        f = max(faces, key=lambda r: r[2] * r[3])
        h, w = frame.shape[:2]
        return float(f[0] + f[2] / 2 - w / 2), float(f[1] + f[3] / 2 - h / 2)

    def embed_largest(self, frame):
        faces = self._faces(frame)
        if len(faces) == 0:
            return None
        f = max(faces, key=lambda r: r[2] * r[3])
        aligned = self.rec.alignCrop(frame, f)
        return self.rec.feature(aligned)

    def identify(self, frame):
        """Returns (name or None, score). Scores at or above config.FACE_MATCH count as the same person."""
        emb = self.embed_largest(frame)
        if emb is None:
            return None, 0.0
        best, best_score = None, 0.0
        for name, blob in self.memory.people():
            ref = self.np.frombuffer(blob, dtype=self.np.float32).reshape(1, -1)
            s = float(self.rec.match(emb, ref, self.cv2.FaceRecognizerSF_FR_COSINE))
            if s > best_score:
                best, best_score = name, s
        return (best, best_score) if best_score >= config.FACE_MATCH else (None, best_score)

    def enrol(self, name, frames):
        embs = [e for e in (self.embed_largest(f) for f in frames) if e is not None]
        if len(embs) < 3:
            return False, "I could only see your face in %d pictures" % len(embs)
        mean = self.np.mean(self.np.vstack(embs), axis=0).astype(self.np.float32)
        self.memory.save_person(name, mean.tobytes())
        return True, "ok"
