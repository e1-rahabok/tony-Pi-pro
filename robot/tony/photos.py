"""Backing up Tony's photos to his own Google Photos account.
No password is ever stored: only a revocable refresh token, made once by tools/google_signin.py.
Uses the append-only Photos permission, so Tony can add photos but not read or delete anything."""
import json
import os
import time
import requests
from . import config

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://photoslibrary.googleapis.com/v1/uploads"
CREATE_URL = "https://photoslibrary.googleapis.com/v1/mediaItems:batchCreate"

class PhotoError(Exception):
    pass

class Photos:
    def __init__(self, token_file=None, photo_dir=None):
        self.token_file = token_file or config.PHOTOS_TOKEN
        self.dir = photo_dir or os.path.join(config.DATA_DIR, "photos")
        os.makedirs(self.dir, exist_ok=True)
        self._access, self._expires = None, 0.0

    def configured(self):
        return os.path.exists(self.token_file)

    def _access_token(self):
        if self._access and time.time() < self._expires - 60:
            return self._access
        with open(self.token_file, encoding="utf-8") as f:
            t = json.load(f)
        r = requests.post(TOKEN_URL, data={"client_id": t["client_id"], "client_secret": t["client_secret"],
                                           "refresh_token": t["refresh_token"], "grant_type": "refresh_token"}, timeout=20)
        if r.status_code != 200:
            raise PhotoError("could not refresh the Google sign-in (HTTP %d)" % r.status_code)
        d = r.json()
        self._access, self._expires = d["access_token"], time.time() + int(d.get("expires_in", 3600))
        return self._access

    def save_local(self, jpeg, stamp=None):
        name = time.strftime("e2_%Y%m%d_%H%M%S.jpg", time.localtime(stamp or time.time()))
        path = os.path.join(self.dir, name)
        tmp = path + ".part"                       # write whole, flush, then rename: never a half-written photo
        with open(tmp, "wb") as f:
            f.write(jpeg); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
        return path

    def upload(self, path, description=""):
        if not self.configured():
            raise PhotoError("Google Photos is not signed in yet")
        tok = self._access_token()
        with open(path, "rb") as f:
            data = f.read()
        r = requests.post(UPLOAD_URL, data=data, timeout=60, headers={
            "Authorization": "Bearer " + tok, "Content-type": "application/octet-stream",
            "X-Goog-Upload-Content-Type": "image/jpeg", "X-Goog-Upload-Protocol": "raw",
            "X-Goog-Upload-File-Name": os.path.basename(path)})
        if r.status_code != 200 or not r.text:
            raise PhotoError("upload failed (HTTP %d)" % r.status_code)
        body = {"newMediaItems": [{"description": description[:900], "simpleMediaItem": {"uploadToken": r.text, "fileName": os.path.basename(path)}}]}
        r2 = requests.post(CREATE_URL, json=body, timeout=60, headers={"Authorization": "Bearer " + tok})
        if r2.status_code != 200:
            raise PhotoError("creating the photo failed (HTTP %d)" % r2.status_code)
        status = (r2.json().get("newMediaItemResults") or [{}])[0].get("status", {})
        if status.get("code", 0) not in (0, None) and status.get("message", "") not in ("Success", "OK"):
            raise PhotoError("Google said: %s" % status.get("message", "unknown"))
        return True

    def take_and_back_up(self, jpeg, description=""):
        """Save locally, upload if signed in, delete the local copy after a successful upload. Returns (path, uploaded)."""
        path = self.save_local(jpeg)
        if not self.configured():
            return path, False
        try:
            self.upload(path, description)
            os.remove(path)
            return path, True
        except (PhotoError, requests.RequestException) as e:
            print("[photos] %s" % e, flush=True)
            return path, False

    def clean_old(self):
        cutoff = time.time() - config.PHOTO_KEEP_HOURS * 3600
        for n in os.listdir(self.dir):
            p = os.path.join(self.dir, n)
            if os.path.isfile(p) and os.path.getmtime(p) < cutoff:
                os.remove(p)
