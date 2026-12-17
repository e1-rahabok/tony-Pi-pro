"""History kept on the robot: a sample every minute, events (including what E2 heard and said), and one row per run.

The robot works without the phone, so the history is kept here and the app only reads it. The file is small:
one row a minute for 30 days is about 43 000 rows. Older samples become one summary row per day.
The robot has no clock chip. If the clock jumps while E2 runs (the network sets the time), `shift_session` moves
the rows of the current run by the same amount, so the times in the charts are right.
"""
import os
import sqlite3
import threading
import time
from . import config

SCHEMA = """
create table if not exists sessions(id integer primary key, start_ts real, end_ts real, end_reason text, start_pct real, end_pct real);
create table if not exists samples(ts real, session_id integer, pct real, run_min real, minutes_left real, cpu_pct real, load1 real,
    temp_c real, mem_pct real, disk_free_mb real, wifi_dbm real, wifi_failed text, state text, gemini_calls integer, gemini_errors integer);
create index if not exists samples_ts on samples(ts);
create table if not exists events(id integer primary key, ts real, session_id integer, kind text, text text);
create index if not exists events_ts on events(ts);
create index if not exists events_session on events(session_id, kind);
create table if not exists daily(day text primary key, n integer, pct_min real, pct_max real, temp_max real, load_avg real, wifi_min real, gemini_errors integer);
"""

METRICS = {"pct", "run_min", "minutes_left", "cpu_pct", "load1", "temp_c", "mem_pct", "disk_free_mb", "wifi_dbm", "gemini_calls", "gemini_errors"}
RANGES = {"24h": 24 * 3600, "7d": 7 * 24 * 3600, "30d": 30 * 24 * 3600}
MARKER_KINDS = ("volts", "charged", "wifi", "getup", "shutdown", "battery", "state")


class History:
    def __init__(self, path=None):
        self.path = path or config.HISTORY_DB
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.lock:
            self.db.execute("pragma journal_mode=wal")
            self.db.execute("pragma synchronous=normal")
            self.db.executescript(SCHEMA)
            self.db.commit()
        self.session_id = None

    # ---------- runs ----------
    def begin_session(self, pct=None):
        """Close any run that did not end cleanly, then open a new one."""
        with self.lock:
            for r in self.db.execute("select id, start_ts from sessions where end_ts is null").fetchall():
                last = self.db.execute("select max(ts) m from samples where session_id=?", (r["id"],)).fetchone()["m"]
                self.db.execute("update sessions set end_ts=?, end_reason=? where id=?",
                                (last or r["start_ts"], "no clean stop (power cut or crash)", r["id"]))
            cur = self.db.execute("insert into sessions(start_ts, start_pct) values(?,?)", (time.time(), pct))
            self.db.commit()
            self.session_id = cur.lastrowid
        return self.session_id

    def end_session(self, reason, pct=None):
        with self.lock:
            if self.session_id is None:
                return
            self.db.execute("update sessions set end_ts=?, end_reason=?, end_pct=? where id=? and end_ts is null",
                            (time.time(), reason, pct, self.session_id))
            self.db.commit()

    def shift_session(self, delta):
        """The clock moved by `delta` seconds while this run was going. Move this run's rows by the same amount."""
        with self.lock:
            sid = self.session_id
            if sid is None:
                return
            self.db.execute("update sessions set start_ts=start_ts+? where id=?", (delta, sid))
            self.db.execute("update samples set ts=ts+? where session_id=?", (delta, sid))
            self.db.execute("update events set ts=ts+? where session_id=?", (delta, sid))
            self.db.commit()

    # ---------- writing ----------
    def sample(self, **v):
        cols = ["pct", "run_min", "minutes_left", "cpu_pct", "load1", "temp_c", "mem_pct", "disk_free_mb", "wifi_dbm",
                "wifi_failed", "state", "gemini_calls", "gemini_errors"]
        with self.lock:
            self.db.execute("insert into samples(ts, session_id, %s) values(?,?,%s)" % (",".join(cols), ",".join("?" * len(cols))),
                            [time.time(), self.session_id] + [v.get(c) for c in cols])
            self.db.commit()

    def event(self, kind, text):
        with self.lock:
            self.db.execute("insert into events(ts, session_id, kind, text) values(?,?,?,?)", (time.time(), self.session_id, kind, str(text)[:600]))
            self.db.commit()

    # ---------- reading ----------
    def _since(self, range_name):
        """The start time for a range: "session" is this run, the others are the last 24 hours, 7 days or 30 days."""
        if range_name == "session":
            with self.lock:
                r = self.db.execute("select start_ts from sessions where id=?", (self.session_id,)).fetchone()
            return r["start_ts"] if r else time.time() - 3600
        return time.time() - RANGES.get(range_name, RANGES["24h"])

    def series(self, metric, range_name="session", points=120):
        """[[time, value], ...], averaged into at most `points` buckets. Gaps (nothing recorded) stay gaps."""
        if metric not in METRICS:
            raise ValueError("unknown metric: %s" % metric)
        since = self._since(range_name)
        now = time.time()
        points = max(10, min(int(points), 600))
        bucket = max(1.0, (now - since) / points)
        with self.lock:
            rows = self.db.execute(
                "select cast((ts-?)/? as integer) b, avg(ts) t, avg(%s) v from samples where ts>=? and %s is not null group by b order by b" % (metric, metric),
                (since, bucket, since)).fetchall()
            lim = self.db.execute("select min(%s) lo, max(%s) hi from samples where ts>=?" % (metric, metric), (since,)).fetchone()
        # "min" and "max" are exact. The points are averages, so a short dip can be hidden in them.
        return {"metric": metric, "range": range_name, "since": since, "until": now, "min": lim["lo"], "max": lim["hi"],
                "points": [[round(r["t"], 1), round(r["v"], 2)] for r in rows]}

    def markers(self, range_name="session", limit=80):
        since = self._since(range_name)
        q = "select ts, kind, text from events where ts>=? and kind in (%s) order by ts desc limit ?" % ",".join("?" * len(MARKER_KINDS))
        with self.lock:
            rows = self.db.execute(q, [since] + list(MARKER_KINDS) + [limit]).fetchall()
        return [{"at": r["ts"], "kind": r["kind"], "text": r["text"]} for r in reversed(rows)]

    def sessions(self, n=20):
        with self.lock:
            rows = self.db.execute("select * from sessions order by id desc limit ?", (max(1, min(int(n), 200)),)).fetchall()
            out = []
            for r in rows:
                end = r["end_ts"]
                last = self.db.execute("select max(ts) m, max(gemini_calls) c, max(gemini_errors) e, max(temp_c) tmax, min(pct) pmin from samples where session_id=?", (r["id"],)).fetchone()
                lines = self.db.execute("select count(*) n from events where session_id=? and kind in ('heard','said')", (r["id"],)).fetchone()["n"]
                end_pct = r["end_pct"]
                if end_pct is None:
                    p = self.db.execute("select pct from samples where session_id=? and pct is not null order by ts desc limit 1", (r["id"],)).fetchone()
                    end_pct = p["pct"] if p else None
                running = end is None and r["id"] == self.session_id
                stop = time.time() if running else (end or last["m"] or r["start_ts"])
                out.append({"id": r["id"], "start": r["start_ts"], "end": None if running else (end or last["m"]), "running": running,
                            "duration_s": int(max(0, stop - r["start_ts"])), "start_pct": r["start_pct"], "end_pct": end_pct,
                            "reason": "running now" if running else (r["end_reason"] or "no clean stop (power cut or crash)"),
                            "lines": lines, "gemini_calls": last["c"] or 0, "gemini_errors": last["e"] or 0, "temp_max": last["tmax"]})
        return out

    def chat(self, session_id, limit=500):
        with self.lock:
            rows = self.db.execute("select ts, kind, text from events where session_id=? and kind in ('heard','said') order by id limit ?",
                                   (int(session_id), limit)).fetchall()
        return [{"at": r["ts"], "kind": r["kind"], "text": r["text"]} for r in rows]

    # ---------- keeping it small ----------
    def prune(self):
        """Old samples become one summary row per day. Old events are deleted. Then the file is checked for size."""
        cut = time.time() - config.HISTORY_DETAIL_DAYS * 86400
        chat_cut = time.time() - config.HISTORY_CHAT_DAYS * 86400
        with self.lock:
            self.db.execute("""insert or replace into daily(day, n, pct_min, pct_max, temp_max, load_avg, wifi_min, gemini_errors)
                select strftime('%Y-%m-%d', ts, 'unixepoch') d, count(*), min(pct), max(pct), max(temp_c), avg(load1), min(wifi_dbm), max(gemini_errors)
                from samples where ts<? group by d""", (cut,))
            self.db.execute("delete from samples where ts<?", (cut,))
            self.db.execute("delete from events where ts<?", (chat_cut,))
            self.db.execute("delete from sessions where end_ts is not null and end_ts<? and id!=?", (chat_cut, self.session_id or -1))
            self.db.commit()

    def clear(self):
        """Delete everything except the run that is going now."""
        with self.lock:
            sid = self.session_id or -1
            self.db.execute("delete from samples where session_id is not ?", (sid,))
            self.db.execute("delete from events where session_id is not ?", (sid,))
            self.db.execute("delete from sessions where id!=?", (sid,))
            self.db.execute("delete from daily")
            self.db.commit()
            self.db.execute("vacuum")

    def size_bytes(self):
        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0


def read_system(prev=None):
    """CPU, memory and disk of the robot. `prev` is the last (idle, total) CPU counters, so the CPU percent covers the time between two reads."""
    out = {"cpu_pct": None, "mem_pct": None, "disk_free_mb": None, "load1": None, "uptime_s": None, "cpus": os.cpu_count()}
    counters = prev
    try:
        if prev is None:                      # no earlier read to compare with: take one now and compare after a short wait
            f0 = [int(x) for x in open("/proc/stat").readline().split()[1:]]
            prev = (f0[3] + f0[4], sum(f0))
            time.sleep(0.25)
        f = open("/proc/stat").readline().split()[1:]
        v = [int(x) for x in f]
        idle, total = v[3] + v[4], sum(v)
        if prev and total > prev[1]:
            out["cpu_pct"] = round(100.0 * (1 - (idle - prev[0]) / (total - prev[1])), 1)
        counters = (idle, total)
    except Exception:
        pass
    try:
        m = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
        out["mem_pct"] = round(100.0 * (1 - m["MemAvailable"] / m["MemTotal"]), 1)
        out["mem_total_mb"] = m["MemTotal"] // 1024
    except Exception:
        pass
    try:
        st = os.statvfs(config.DATA_DIR)
        out["disk_free_mb"] = int(st.f_bavail * st.f_frsize / 1048576)
        out["disk_total_mb"] = int(st.f_blocks * st.f_frsize / 1048576)
    except Exception:
        pass
    try:
        out["load1"] = round(os.getloadavg()[0], 2)
    except Exception:
        pass
    try:
        out["uptime_s"] = int(float(open("/proc/uptime").read().split()[0]))
    except Exception:
        pass
    return out, counters


# (unit, group, where it runs). "e2" is our program and the factory software, "network" keeps the robot reachable and its clock right,
# "sound" is the audio server that runs for the pi user.
UNITS = (
    ("tony.service", "e2", "system"), ("tonypi.service", "e2", "system"), ("wifi.service", "e2", "system"), ("joystick.service", "e2", "system"),
    ("remote.service", "e2", "system"), ("button_scan.service", "e2", "system"), ("find_device.service", "e2", "system"),
    ("multi_control_server.service", "e2", "system"), ("multi_control_client.service", "e2", "system"),
    ("NetworkManager.service", "network", "system"), ("wpa_supplicant.service", "network", "system"), ("systemd-timesyncd.service", "network", "system"),
    ("fake-hwclock.service", "network", "system"), ("ssh.service", "network", "system"), ("avahi-daemon.service", "network", "system"),
    ("wayvnc.service", "network", "system"),
    ("pipewire.service", "sound", "user"), ("pipewire-pulse.service", "sound", "user"), ("wireplumber.service", "sound", "user"),
)


def read_other_services(run=None):
    """Names of the other system services that are running: everything we do not list above, without the plumbing of systemd itself."""
    import subprocess
    known = {u for u, _, _ in UNITS}
    try:
        text = run() if run else subprocess.run(["systemctl", "list-units", "--type=service", "--state=running", "--plain", "--no-legend"],
                                                capture_output=True, text=True, timeout=4).stdout
    except Exception:
        return []
    names = []
    for line in text.splitlines():
        unit = line.split()[0] if line.split() else ""
        if not unit.endswith(".service") or unit in known:
            continue
        if unit.startswith(("systemd-", "getty@", "user@", "dbus")):
            continue
        names.append(unit[:-len(".service")])
    return sorted(names)


def read_services(run=None):
    """State of the services that matter. `run(args)` returns the text of `systemctl show`; tests give a fake one."""
    import subprocess
    def default_run(unit, scope="system"):
        cmd = ["systemctl"] + (["--user"] if scope == "user" else []) + ["show", unit, "-p", "ActiveState,SubState,UnitFileState,NRestarts,ActiveEnterTimestampMonotonic"]
        env = dict(os.environ, XDG_RUNTIME_DIR=os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid())) if scope == "user" else None
        return subprocess.run(cmd, capture_output=True, text=True, timeout=4, env=env).stdout
    run = run or default_run
    try:
        up = float(open("/proc/uptime").read().split()[0])
    except Exception:
        up = None
    out = []
    for u, group, scope in UNITS:
        d = {}
        try:
            for line in run(u, scope).splitlines():
                if "=" in line:
                    k, v = line.split("=", 1); d[k] = v
        except Exception:
            pass
        since = None
        try:
            mono = int(d.get("ActiveEnterTimestampMonotonic", "0")) / 1e6
            if up is not None and mono > 0 and d.get("ActiveState") == "active":
                since = int(up - mono)
        except ValueError:
            pass
        try:
            restarts = int(d.get("NRestarts", "0"))
        except ValueError:
            restarts = 0
        out.append({"name": u.replace(".service", ""), "unit": u, "group": group, "state": d.get("ActiveState", "unknown"), "detail": d.get("SubState", ""),
                    "enabled": d.get("UnitFileState", ""), "since_s": since, "restarts": restarts})
    return out
