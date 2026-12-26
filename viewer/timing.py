"""Opt-in completed timings for the exact local llama-server process, plus load progress."""

import http.client
import json
import os
import re
import stat
import subprocess as sp
import time
from pathlib import Path

# Only numeric fields from these three matching llama.cpp lines can leave this file.
ROW = re.compile(
    rb"(?m)^(\d{1,8})\.([0-5]\d)\.(\d{3})\.(\d{3}) I slot\s+print_timing: id\s+(\d{1,8})"
    rb"\s+\|\s*task\s+(\d{1,14})\s+\|\s*(prompt eval time|eval time|total time)"
    rb"\s*=\s*(\d{1,12}(?:\.\d{1,8})?) ms /\s*(\d{1,9}) tokens\b([^\r\n]{0,156})\r?$"
)


def latest(raw, age, ceiling):
    if ceiling is None:
        return {}
    rows = {}
    for m in ROW.finditer(raw):
        stamp = int(m[1]) * 60 + int(m[2]) + int(m[3]) * 1e-3 + int(m[4]) * 1e-6
        if stamp > age + 1 or int(m[6]) > ceiling:
            continue
        row = rows.setdefault((m[5], m[6]), {})
        rate = re.search(rb",\s*(\d{1,10}(?:\.\d{1,6})?) tokens per second", m[10])
        row[m[7]] = (int(m[9]), float(m[8]), stamp, float(rate[1]) if rate else None)
    newest = -1
    summary = {}
    for row in rows.values():
        if len(row) != 3:
            continue
        incoming, pre, t0, _ = row[b"prompt eval time"]
        n, dec, t1, tps = row[b"eval time"]
        total, duration, t2, _ = row[b"total time"]
        if (
            n > 0
            and incoming + n == total
            and abs(pre + dec - duration) < 0.031
            and t0 <= t1 <= t2 <= t0 + 1
            and t2 > newest
        ):
            newest = t2
            summary = dict(
                last_n=n,
                last_tps=tps if n > 1 else None,
                last_seconds=round(duration / 1000, 4),
                last_age=max(0, round(age - t2, 1)),
            )
    return summary


def completed(proc, ceiling):
    if not proc.get("pid") or ceiling is None:
        return {}
    folder = Path("/proc") / str(proc["pid"])
    try:
        boot = float(Path("/proc/uptime").read_text().split()[0])
        age = boot - int(proc["start"]) / os.sysconf("SC_CLK_TCK")
        dest = folder / "fd/2"
        if os.readlink(dest).startswith("socket:"):
            raw = sp.check_output(
                [
                    "journalctl",
                    "--user",
                    "-b",
                    "_PID=" + folder.name,
                    "--no-pager",
                    "--reverse",
                    "-o",
                    "cat",
                    "--grep=print_timing:",
                    "-n",
                    "20",
                ],
                timeout=0.42,
                stderr=sp.DEVNULL,
            )
        else:
            info = dest.stat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or not os.readlink(dest).endswith(".log")
                or info.st_mtime < time.time() - age - 1
            ):
                return {}
            # Open the verified descriptor, not a path supplied in a model name.
            with dest.open("rb") as stream:
                opened = os.fstat(stream.fileno())
                if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                    return {}
                stream.seek(max(0, opened.st_size - 65536))
                raw = stream.read(65536)
        if (folder / "stat").read_text().rsplit(")", 1)[1].split()[19] != proc["start"]:
            return {}
        return latest(raw[-65536:], age, ceiling)
    except (OSError, ValueError, IndexError, sp.SubprocessError, UnicodeError):
        return {}


def parse_progress(event):
    if not isinstance(event, dict) or event.get("event") != "status_change":
        return None
    data = event.get("data")
    if not isinstance(data, dict) or data.get("status") != "loading":
        return None
    p = data.get("progress")
    if not isinstance(p, dict) or p.get("current") != "text_model":
        return None
    value = p.get("value")
    if type(value) in (float, int) and 0 <= value <= 1:
        return value
    return None


def progress(host, port):
    """Use only the first replayed event while the local engine reports loading."""
    conn = http.client.HTTPConnection(host, port, timeout=0.18)
    try:
        conn.request(
            "GET", "/models/sse", headers={"Accept": "text/event-stream", "Connection": "close"}
        )
        with conn.getresponse() as r:
            if r.status != 200 or r.headers.get_content_type() != "text/event-stream":
                return None
            for _ in range(4):
                line = r.readline(65536)
                if line.startswith(b"data:"):
                    return parse_progress(json.loads(line[5:]))
                if not line:
                    break
    except (OSError, ValueError, RecursionError, http.client.HTTPException):
        pass
    finally:
        conn.close()
    return None
