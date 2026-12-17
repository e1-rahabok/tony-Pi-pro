"""One-time Google sign-in for Tony's photo backup. Run this on the laptop, in a browser signed in as Tony's account.
It never sees a password: Google shows its own sign-in page, and this script only receives a revocable refresh token.

Before running it, in the Google Cloud project that has Photos Library API enabled:
  APIs and Services > Credentials > Create credentials > OAuth client ID > Desktop app, then download the JSON.
Usage:  python tools/google_signin.py path\\to\\client_secret.json  [output token file]  [--no-browser]
--no-browser prints the sign-in link instead of opening the default browser (use it when the account you want is signed in to a different browser profile).
Then copy the token file to the robot (the deploy script does this) and delete it from the laptop."""
import http.server
import json
import sys
import threading
import urllib.parse
import webbrowser
import requests

SCOPE = "https://www.googleapis.com/auth/photoslibrary.appendonly"

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    no_browser = "--no-browser" in sys.argv
    if not args:
        print(__doc__); return 1
    secret = json.load(open(args[0], encoding="utf-8"))
    c = secret.get("installed") or secret.get("web")
    out = args[1] if len(args) > 1 else "google_token.json"
    got = {}
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got["code"] = (q.get("code") or [None])[0]
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(b"Signed in. You can close this tab and return to the terminal.")
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = "http://127.0.0.1:%d" % srv.server_address[1]
    url = c["auth_uri"] + "?" + urllib.parse.urlencode({"client_id": c["client_id"], "redirect_uri": redirect,
        "response_type": "code", "scope": SCOPE, "access_type": "offline", "prompt": "consent"})
    if no_browser:
        print("Open this link in a browser signed in as the robot's account and allow 'Add to Google Photos':")
        print(url, flush=True)
    else:
        print("Opening your browser. Sign in as the robot's account and allow 'Add to Google Photos'.")
        webbrowser.open(url)
    t = threading.Thread(target=srv.handle_request); t.start(); t.join(300)
    if not got.get("code"):
        print("No sign-in received."); return 2
    r = requests.post(c["token_uri"], data={"code": got["code"], "client_id": c["client_id"], "client_secret": c["client_secret"],
                                            "redirect_uri": redirect, "grant_type": "authorization_code"}, timeout=30)
    if r.status_code != 200 or "refresh_token" not in r.json():
        print("Google refused: HTTP %d %s" % (r.status_code, r.text[:200])); return 3
    json.dump({"client_id": c["client_id"], "client_secret": c["client_secret"], "refresh_token": r.json()["refresh_token"],
               "scope": SCOPE}, open(out, "w", encoding="utf-8"))
    print("Saved %s. Keep it private; it is revocable from Tony's Google account security page." % out)
    return 0

if __name__ == "__main__":
    sys.exit(main())
