"""How loud E2 is: the sound card's own mixer control (ALSA "Speaker"), from 10 to 100 percent.
It changes every sound the speaker makes (his voice, live conversation and chimes), at once, and it is kept across restarts
by settings.py. The card number comes from AUDIODEV (hw:2,0 means card 2)."""
import os
import re
import subprocess

MIN, MAX = 10, 100
CONTROL = "Speaker"


def card():
    m = re.search(r"hw:(\d+)", os.environ.get("AUDIODEV", "hw:2,0"))
    return m.group(1) if m else "2"


def _run(args):
    try:
        p = subprocess.run(["amixer"] + args, capture_output=True, text=True, timeout=5)
        return p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def get(run=_run):
    """The level now, in percent, or None when it cannot be read."""
    rc, out = run(["-c", card(), "sget", CONTROL])
    m = re.search(r"\[(\d+)%\]", out) if rc == 0 else None
    return int(m.group(1)) if m else None


def set(percent, run=_run):
    """Sets the level. True when the mixer accepted it."""
    if isinstance(percent, bool) or not isinstance(percent, int) or not MIN <= percent <= MAX:
        raise ValueError("The volume must be a whole number from %d to %d." % (MIN, MAX))
    rc, _ = run(["-q", "-c", card(), "sset", CONTROL, "%d%%" % percent])
    return rc == 0
