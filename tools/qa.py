#!/usr/bin/env python3
"""One command that tests E2 from end to end. See docs/testing.md, "Automated end to end".

    python tools/qa.py                the laptop checks: E2's tests, the app's tests and build, the pretend robot, private details
    python tools/qa.py --robot        ... and the checks on the real robot (E2 moves a little, on the spot)
    python tools/qa.py --release      ... first install this code on E2, undo that if it breaks him, and push main if all passed

--quick leaves out the app. --host gives the robot's address if discovery does not find it. A report goes to qa-reports/,
which git ignores because it holds what was said and a camera picture. Exit code 0 means no check failed.
"""
import argparse
import concurrent.futures as cf
import datetime
import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = os.environ.get("TONY_SSH_KEY", os.path.expanduser("~/.ssh/tonypi_ed25519"))
# The robot's address changes. One fixed name for its identity key lets SSH check it at any address (docs/testing.md).
SSH_OPTS = "-o HostKeyAlias=%s -o IdentitiesOnly=yes" % os.environ.get("TONY_HOST_ALIAS", "e2-robot")
RESULTS = []                                                        # {"stage", "name", "status", "detail", "critical"}


def add(stage, name, status, detail="", critical=False):
    RESULTS.append({"stage": stage, "name": name, "status": status, "detail": detail, "critical": critical})
    print("%-4s %-7s %s%s" % (status.upper(), stage, name, "" if status == "pass" else ": " + detail[:300]), flush=True)


def run(cmd, timeout, env=None):
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, **(env or {})), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except (subprocess.TimeoutExpired, OSError) as e:
        return 1, str(e)


def check(stage, name, cmd, timeout=300, env=None, detail=lambda out: ""):
    code, out = run(cmd, timeout, env)
    add(stage, name, "pass" if code == 0 else "fail", detail(out) if code == 0 else "\n".join(out.strip().splitlines()[-25:]))
    return code == 0


def bash():
    """Git's bash. On Windows a plain "bash" can be the Linux subsystem, which has other paths and keys."""
    git = shutil.which("git")
    if os.name == "nt" and git:
        up = os.path.dirname(git)
        for _ in range(3):                                  # git.exe is in cmd/, bin/ or mingw64/bin/
            exe = os.path.join(up, "bin", "bash.exe")
            if os.path.exists(exe):
                return exe
            up = os.path.dirname(up)
    return "bash"


# ---------- the laptop ----------
def robot_tests():
    """E2's tests, split into four processes so they finish sooner. Each has its own temporary data folder."""
    text = open(os.path.join(ROOT, "robot", "tests", "test_tony.py"), encoding="utf-8").read()
    classes = re.findall(r"^class (\w+Tests)\b", text, re.M)
    with cf.ThreadPoolExecutor(4) as ex:
        done = list(ex.map(lambda g: run([sys.executable, "robot/tests/test_tony.py"] + g, 300), [classes[i::4] for i in range(4)]))
    bad = [out for code, out in done if code]
    total = sum(int(n) for _, out in done for n in re.findall(r"^Ran (\d+) tests?", out, re.M))
    add("laptop", "E2's program: %d tests" % total, "fail" if bad else "pass", "\n".join(bad)[-3000:])


PRETEND = """
import sys; sys.path.insert(0, "tools")
import fake_e2
c = fake_e2.app.test_client()
for path in ("/status", "/transcript", "/history?metric=pct&range=session", "/sessions", "/services", "/wifi"):
    r = c.get(path); assert r.status_code == 200, (path, r.status_code); r.get_json()
"""


def app_build():
    env = {}
    studio = r"C:\Program Files\Android\Android Studio\jbr"
    if not os.environ.get("JAVA_HOME") and os.path.isdir(studio):
        env["JAVA_HOME"] = studio
    gradle = [os.path.join(ROOT, "gradlew.bat")] if os.name == "nt" else ["bash", "gradlew"]
    check("laptop", "the app: tests and build", gradle + [":core:test", ":app:assembleDebug", "-q"], 900, env)


def laptop(quick):
    jobs = [robot_tests,
            lambda: check("laptop", "no private details", [bash(), "tools/check_private.sh", "--all"], 120),
            lambda: check("laptop", "the pretend robot answers", [sys.executable, "-c", PRETEND], 120),
            lambda: check("laptop", "tools and robot code compile", [sys.executable, "-m", "py_compile"] + glob.glob(os.path.join(ROOT, "tools", "*.py")) + glob.glob(os.path.join(ROOT, "robot", "tony", "*.py")), 120)]
    if not quick:
        jobs.append(app_build)
    with cf.ThreadPoolExecutor(len(jobs)) as ex:
        for f in [ex.submit(j) for j in jobs]:
            f.result()


# ---------- the robot ----------
def discover():
    """Ask on every network of this computer (UDP 9027). Returns the robot's address or None."""
    for ip in {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.settimeout(3); s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1); s.bind((ip, 0))
            for to in ("255.255.255.255", ip.rsplit(".", 1)[0] + ".255"):
                s.sendto(b"LOBOT_NET_DISCOVER", (to, 9027))
            return s.recvfrom(512)[1][0]
        except OSError:
            pass
        finally:
            s.close()
    return None


class Robot:
    def __init__(self, host):
        self.host = host
        self.opts = ["-i", KEY] + SSH_OPTS.split() + ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]

    def ssh(self, command, timeout=120):
        return run(["ssh"] + self.opts + ["pi@" + self.host, command], timeout)

    def scp(self, src, dst, timeout=60):
        return run(["scp", "-q"] + self.opts + [src, dst], timeout)

    def restart(self):
        """Restart E2 and wait until he has woken up and greeted."""
        self.ssh("sudo -n systemctl restart tony.service")
        code, out = self.ssh("for i in $(seq 1 45); do sleep 3; curl -s -m 3 localhost:9040/status | grep -q '\"state\":\"idle\"' && exit 0; done; exit 1", 200)
        return code == 0

    def deploy(self):
        if not check("robot", "install the code on E2", [bash(), "tools/deploy_tony.sh", "--host", "pi@" + self.host], 240, {"TONY_SSH_OPTS": SSH_OPTS, "TONY_SSH_KEY": KEY.replace("\\", "/")}):
            return False
        ok = self.restart()
        add("robot", "E2 starts and wakes up", "pass" if ok else "fail", "not idle 2 minutes after the restart", critical=not ok)
        return True

    def checks(self, out_dir):
        code, out = self.scp(os.path.join("tools", "qa_robot.py"), "pi@%s:/tmp/e2_qa_robot.py" % self.host)
        if code:
            return add("robot", "reach E2", "fail", out)
        # The Gemini key is readable by root only. It is given to this one run the same way tony.service gets it.
        code, out = self.ssh("sudo -n systemd-run --quiet --wait --pipe --collect -p EnvironmentFile=/etc/tonypi/gemini.env -p User=pi timeout 420 python3 -u /tmp/e2_qa_robot.py", 440)
        lines = [json.loads(l[3:]) for l in out.splitlines() if l.startswith("QA {")]
        for r in lines:
            add("robot", r["name"], r["status"], r["detail"], r["critical"])
        if code or not lines:
            add("robot", "the checks on the robot ran to the end", "fail", out[-2000:])
        self.scp("pi@%s:/tmp/e2_qa.jpg" % self.host, os.path.join(out_dir, "camera.jpg").replace("\\", "/"))
        self.ssh("rm -f /tmp/e2_qa_robot.py /tmp/e2_qa.jpg")

    def roll_back(self):
        """Back to the copy the deploy script keeps (tony_app.old), then restart."""
        code, out = self.ssh("cd /home/pi && test -d tony_app.old && rm -rf tony_app.bad && mv tony_app tony_app.bad && mv tony_app.old tony_app && sync")
        ok = code == 0 and self.restart()
        add("robot", "rolled back to the code he had before", "warn" if ok else "fail", "the new code is kept in /home/pi/tony_app.bad" if ok else out)


def robot(args, out_dir):
    host = args.host or discover()
    if not host:
        return add("robot", "find E2", "fail", "no answer to discovery. Is he on, on this network? Or give --host")
    e2 = Robot(host)
    code, out = e2.ssh("true", 30)
    if code:
        return add("robot", "reach E2 over SSH", "fail", out.strip() + " (first time: see docs/testing.md)")
    deployed = False
    if args.release:
        deployed = e2.deploy()
        if not deployed:
            return
    e2.checks(out_dir)
    if deployed and any(r["critical"] for r in RESULTS):
        e2.roll_back()


# ---------- release and report ----------
def push():
    branch = run(["git", "branch", "--show-current"], 30)[1].strip()
    dirty = run(["git", "status", "--porcelain"], 30)[1].strip()
    if branch != "main" or dirty:
        return add("release", "push main", "fail", "commit everything to main first (on branch %s)\n%s" % (branch, dirty))
    check("release", "push main", ["git", "push", "origin", "main"], 120)


def report(out_dir, took):
    failed = [r for r in RESULTS if r["status"] == "fail"]
    warned = [r for r in RESULTS if r["status"] == "warn"]
    head = "%d passed, %d warnings, %d failed, in %.0f s" % (len(RESULTS) - len(failed) - len(warned), len(warned), len(failed), took)
    commit = run(["git", "log", "--oneline", "-1"], 30)[1].strip()
    body = ["# E2 QA report", "", head, "", "Code: %s" % commit, "", "| Result | Where | Check | Detail |", "|---|---|---|---|"]
    body += ["| %s | %s | %s | %s |" % (r["status"].upper(), r["stage"], r["name"], r["detail"].replace("|", "/").replace("\n", "<br>")) for r in RESULTS]
    open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8").write("\n".join(body) + "\n")
    json.dump(RESULTS, open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8"), indent=1)
    print("\n%s\nReport: %s" % (head, os.path.join(out_dir, "report.md")))
    return 1 if failed else 0


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--robot", action="store_true", help="also check the real robot")
    a.add_argument("--release", action="store_true", help="install on E2, check him, roll back or push")
    a.add_argument("--quick", action="store_true", help="leave out the app's tests and build")
    a.add_argument("--host", help="the robot's address, if discovery does not find it")
    args = a.parse_args()
    started = time.time()
    out_dir = os.path.join(ROOT, "qa-reports", datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S"))
    os.makedirs(out_dir)
    laptop(args.quick)
    if args.robot or args.release:
        if any(r["status"] == "fail" for r in RESULTS):
            add("robot", "checks on E2", "fail", "not started: the laptop checks failed")
        else:
            robot(args, out_dir)
    if args.release and not any(r["status"] == "fail" for r in RESULTS):
        push()
    sys.exit(report(out_dir, time.time() - started))


if __name__ == "__main__":
    main()
