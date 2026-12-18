"""The wake-up break dance. E2 cuts it, on the robot, from the robot's own action files and keeps the result in his data folder.
Only the recipe is here: the factory's files are never copied into this repository, and the factory's folders are not changed.

Each piece starts and ends with the legs close to the stand pose, so the pieces can be joined. Each part is one file, run once."""
import os, posixpath, sqlite3

from . import config

# (part name, pieces); a piece is (factory action, first frame, last frame + 1); None means the whole file.
RECIPE = (
    ("e2_break_a", (("dance3", 28, 39), ("dance2", 191, 224))),     # fast passages with arms and legs together
    ("e2_break_b", (("sit_ups", 0, None),)),                        # floor work: down on his back and up again
)
JOIN_MS = 600          # the first move of a joined piece is never faster than this, so the arms do not jump


def build(source=None, target=None):
    """Writes the part files. Returns [(name for RunAction, seconds), ...]. Raises if a factory file is missing or too short."""
    source = source or config.VENDOR_ACTIONS_DIR
    target = target or config.ROUTINE_DIR
    os.makedirs(target, exist_ok=True)
    out = []
    for name, pieces in RECIPE:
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
