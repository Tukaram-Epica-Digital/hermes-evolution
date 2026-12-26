"""Opt-in local timings and token counts. Never persist text or session IDs here."""

import math
import os
import sqlite3
import struct
import time
from contextlib import closing, contextmanager, suppress
from pathlib import Path
from statistics import median

DB = Path(__file__).resolve().parents[1] / ".runtime" / "usage.sqlite3"
KINDS = ("agent", "ask", "api", "replay")
CAP = 128


def counts(usage):
    if not isinstance(usage, dict):
        return None
    pair = usage.get("prompt_tokens"), usage.get("completion_tokens")
    # Hermes' session counters both start at zero even if no usage was reported.
    if all(type(n) is int and 0 <= n < 2**31 for n in pair) and any(pair):
        return pair
    return None


def record(kind, elapsed, success, usage=None):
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
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS samples(kind TEXT, at REAL, elapsed REAL, ok INTEGER)"
            )
            # Preserve the original four-column table even for older writers.
            db.execute(
                "CREATE TABLE IF NOT EXISTS token_counts("
                "sample INTEGER PRIMARY KEY, at REAL, kind TEXT, prompt INTEGER, completion INTEGER)"
            )
            stamp = time.time()
            row = db.execute(
                "INSERT INTO samples VALUES(?,?,?,?)", (kind, stamp, elapsed, int(success))
            )
            pair = counts(usage)
            if success and kind != "replay" and pair:
                db.execute(
                    "INSERT OR REPLACE INTO token_counts VALUES(?,?,?,?,?)",
                    (row.lastrowid, stamp, kind, *pair),
                )
            db.execute(
                "DELETE FROM samples WHERE rowid <= (SELECT max(rowid) FROM samples) - ?", (CAP,)
            )
            db.execute(
                "DELETE FROM token_counts WHERE NOT EXISTS (SELECT 1 FROM samples s WHERE "
                "s.rowid=token_counts.sample AND s.at=token_counts.at AND s.kind=token_counts.kind)"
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
        record(kind, time.monotonic() - start, status["ok"], status.get("usage"))


@contextmanager
def counter_pipe(stats):
    """Pass only a write descriptor to the isolated agent. No log or stdout parsing."""
    if os.environ.get("EVOLUTION_STATS") != "1":
        yield ()
        return
    try:
        reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    except (OSError, AttributeError):
        yield ()
        return
    try:
        yield (writer,)
    finally:
        with suppress(OSError):
            os.close(writer)
        with suppress(OSError, struct.error):
            prompt, completion = struct.unpack("!II", os.read(reader, 9))
            stats["usage"] = dict(prompt_tokens=prompt, completion_tokens=completion)
        with suppress(OSError):
            os.close(reader)


def channels(rows, now):
    result = {}
    for kind in KINDS[:-1]:
        subset = [r for r in rows if r[0] == kind]
        if not subset:
            continue
        pairs = [
            counts(dict(prompt_tokens=r[4], completion_tokens=r[5])) if r[3] else None
            for r in subset
        ]
        known = [pair for pair in pairs if pair]
        result[kind] = dict(
            n=len(subset),
            measured=len(known),
            age=max(0, round(now - subset[0][1])),
            latest=list(pairs[0]) if pairs[0] else None,
            total=[sum(vals) for vals in zip(*known, strict=True)] if known else None,
        )
    return result


def report():
    if not DB.is_file() or DB.is_symlink():
        return None
    try:
        with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True, timeout=0.075)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            has_tokens = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='token_counts'"
            ).fetchone()
            columns = "t.prompt,t.completion" if has_tokens else "NULL,NULL"
            join = (
                " LEFT JOIN token_counts t ON s.rowid=t.sample AND s.at=t.at AND s.kind=t.kind"
                if has_tokens
                else ""
            )
            rows = db.execute(
                f"SELECT s.kind,s.at,s.elapsed,s.ok,{columns} FROM samples s{join} "
                "ORDER BY s.rowid DESC LIMIT ?",
                (CAP,),
            ).fetchall()
        if not rows:
            return None
        now = time.time()
        values = sorted(r[2] for r in rows if r[0] in KINDS and r[0] != "replay")
        return dict(
            n=len(values),
            agents=sum(r[0] == "agent" for r in rows),
            replays=sum(r[0] == "replay" for r in rows),
            failures=sum(not r[3] for r in rows),
            age=max(0, round(now - rows[0][1])),
            median=round(median(values), 3) if values else None,
            p95=round(values[math.ceil(0.95 * len(values)) - 1], 3) if values else None,
            channels=channels(rows, now),
        )
    except (OSError, sqlite3.Error, TypeError, ValueError, OverflowError):
        return None
