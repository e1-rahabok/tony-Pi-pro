"""The wake-up break dance and the little step. E2 cuts them, on the robot, from the robot's own action files and keeps the result in his data folder.
Only the recipes are here: the factory's files are never copied into this repository, and the factory's folders are not changed.

Each piece starts and ends with the legs close to the stand pose, so the pieces can be joined. Each part is one file, run once."""
import math, os, posixpath, sqlite3

from . import config

# (part name, pieces); a piece is (factory action, first frame, last frame + 1); None means the whole file.
RECIPE = (
    ("e2_break_a", (("dance3", 28, 39), ("dance2", 191, 224))),     # fast passages with arms and legs together
    ("e2_break_b", (("sit_ups", 0, None),)),                        # floor work: down on his back and up again
)
# One step forward, then one back. His arms swing while he does it; the factory's own step keeps them still.
STEP_RECIPE = (("e2_step", (("go_forward_one_step", 0, None), ("back_one_step", 0, None))),)
STAND_ARMS = {6: 575, 7: 800, 8: 725, 14: 425, 15: 200, 16: 275}
SWING_MS = 1600        # one full swing of the arms
JOIN_MS = 600          # the first move of a joined piece is never faster than this, so the arms do not jump


def swing_arms(rows):
    """Each row is [index, ms, servo 1, servo 2, ...]. Replaces the arm servos with a swing; the last row stands still."""
    at = 0
    for i, row in enumerate(rows):
        at += row[1]
        wave = 0.0 if i == len(rows) - 1 else math.sin(2 * math.pi * at / SWING_MS)
        out = abs(wave)        # servos 7 and 15 only move outwards, so a hand never presses into the body
        offsets = {6: 45 * wave, 14: -45 * wave, 7: -50 * out, 15: 50 * out, 8: 40 * wave, 16: -40 * wave}
        for servo, stand in STAND_ARMS.items():
            row[servo + 1] = int(round(stand + offsets[servo]))


def build_step(source=None, target=None):
    """The little step, as one file: (name for RunAction, seconds)."""
    return build(source, target, STEP_RECIPE, swing_arms if config.ARMS_ENABLED else None)[0]


def build(source=None, target=None, recipe=RECIPE, change=None):
    """Writes the part files. Returns [(name for RunAction, seconds), ...]. Raises if a factory file is missing or too short."""
    source = source or config.VENDOR_ACTIONS_DIR
    target = target or config.ROUTINE_DIR
    os.makedirs(target, exist_ok=True)
    out = []
    for name, pieces in recipe:
        rows, schema = [], None
        for action, first, last in pieces:
            path = os.path.join(source, action + ".d6a")
            if not os.path.isfile(path):
                raise FileNotFoundError(action)
            db = sqlite3.connect(path)
            try:
                schema = db.execute("select sql from sqlite_master where name='ActionGroup'").fetchone()[0]
                frames = [list(r) for r in db.execute('select * from ActionGroup order by "Index"')]
            finally:
                db.close()
            cut = frames[first:last]
            if not cut or (last is not None and len(frames) < last):
                raise ValueError("%s is not the file this recipe was made for" % action)
            cut[0][1] = max(cut[0][1], JOIN_MS)
            rows += cut
        if change:
            change(rows)
        path = os.path.join(target, name + ".d6a")
        tmp = path + ".new"
        if os.path.exists(tmp):
            os.remove(tmp)
        db = sqlite3.connect(tmp)
        try:
            db.execute(schema)
            for i, row in enumerate(rows):
                db.execute("insert into ActionGroup values (%s)" % ",".join("?" * len(row)), [i + 1] + row[1:])
            db.commit()
        finally:
            db.close()
        os.replace(tmp, path)
        # The factory loads "<its action folder>/<name>.d6a", so a relative name reaches E2's own folder.
        run_name = posixpath.join(posixpath.relpath(target.replace("\\", "/"), source.replace("\\", "/")), name)
        out.append((run_name, sum(r[1] for r in rows) / 1000.0))
    return out
