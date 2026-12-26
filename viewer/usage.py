"""Opt-in local timings. Store only a kind, completion time, elapsed seconds and success."""

import math
import os
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from statistics import median

DB = Path(__file__).resolve().parents[1] / ".runtime" / "usage.sqlite3"
KINDS = ("agent", "ask", "api", "replay")
CAP = 128


def record(kind, elapsed, success):
    if os.environ.get("EVOLUTION_STATS") != "1" or kind not in KINDS:
        return
    try:
        DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if DB.is_symlink():
            return
        if not DB.exists():
            try:
                DB.touch(mode=0o600, exist_ok=False)
            except FileExistsError:
                pass
        with closing(sqlite3.connect(DB, timeout=0.075)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS samples(kind TEXT, at REAL, elapsed REAL, ok INTEGER)"
            )
            db.execute(
                "INSERT INTO samples VALUES(?,?,?,?)", (kind, time.time(), elapsed, int(success))
            )
            db.execute(
                "DELETE FROM samples WHERE rowid <= (SELECT max(rowid) FROM samples) - ?", (CAP,)
            )
    except (OSError, sqlite3.Error):
        # A missing optional metric cannot turn a completed operation into a retry.
        pass


@contextmanager
def timing(kind):
    start = time.monotonic()
    status = {"ok": True}
    try:
        yield status
    except BaseException:
        status["ok"] = False
        raise
    finally:
        record(kind, time.monotonic() - start, status["ok"])


def report():
    if not DB.is_file() or DB.is_symlink():
        return None
    try:
        with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=0.075)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            rows = db.execute(
                "SELECT kind, at, elapsed, ok FROM samples ORDER BY rowid DESC LIMIT ?", (CAP,)
            ).fetchall()
        if not rows:
            return None
        values = sorted(r[2] for r in rows if r[0] in KINDS and r[0] != "replay")
        return dict(
            n=len(values),
            agents=sum(r[0] == "agent" for r in rows),
            replays=sum(r[0] == "replay" for r in rows),
            failures=sum(not r[3] for r in rows),
            age=max(0, round(time.time() - rows[0][1])),
            median=round(median(values), 3) if values else None,
            p95=round(values[math.ceil(0.95 * len(values)) - 1], 3) if values else None,
        )
    except (OSError, sqlite3.Error, TypeError, ValueError, OverflowError):
        return None
