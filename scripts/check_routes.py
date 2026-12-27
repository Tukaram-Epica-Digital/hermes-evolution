"""Describe the session format in recent API turn starts. No network or log output."""

import argparse
import collections
import json
import os
from pathlib import Path
import re
import stat
import time

# Only read a local, regular file. Report partial coverage even when an event
# is present. The operator need not export a database or paste a transcript.
MAX_BYTES = 8 * 1024**2
_HEAD = re.compile(
    rb"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3}) (?:INFO|WARNING|ERROR) "
    rb"\[([^\]\r\n]{1,160})\] agent\.turn_context: conversation turn: "
    rb"[^\r\n]{0,800}?\bplatform=api_server(?:\s|$)"
)


def session_style(sid):
    """A shape, never a proof of client identity, a Pipe version or isolation."""
    if isinstance(sid, str):
        if re.fullmatch(r"api-[0-9a-f]{16}", sid):
            return "initial"
        if re.fullmatch(r"owui-[0-9a-f]{64}", sid):
            return "chat"
    return "other"


def scan(path, seconds, now):
    if not (1 <= seconds <= 86400):
        raise ValueError("interval")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("regular file")
        start = max(0, info.st_size - MAX_BYTES)
        f.seek(start)
        tail = f.read(info.st_size - start)
        moved = os.stat(path, follow_symlinks=False)
        if (info.st_dev, info.st_ino) != (moved.st_dev, moved.st_ino) or moved.st_size < info.st_size:
            raise OSError("rotation")
    if start:
        tail = tail.partition(b"\n")[2]
    incomplete = bool(tail and not tail.endswith(b"\n"))
    counts = collections.Counter()
    invalid = 0
    pos = 0
    while (end := tail.find(b"\n", pos)) >= 0:
        match = _HEAD.match(tail[pos : min(pos + 1152, end)])
        pos = end + 1
        if not match:
            continue
        try:
            stamp = time.mktime(time.strptime(match[1].decode("ascii"), "%Y-%m-%d %H:%M:%S"))
            stamp += int(match[2]) / 1000
        except (ValueError, OverflowError, OSError):
            invalid += 1
            continue
        if now - seconds < stamp <= now:
            counts[session_style(match[3].decode("ascii", "replace"))] += 1
    return {
        "seconds": seconds,
        "starts": sum(counts.values()),
        "initial": counts["initial"],
        "chat": counts["chat"],
        "other": counts["other"],
        "byte_limit": bool(start),
        "unfinished_line": incomplete,
        "invalid_time": invalid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="registro local del agente")
    parser.add_argument("--seconds", type=int, default=90, help="últimos 1 a 86400 segundos")
    args = parser.parse_args()
    try:
        result = scan(args.log, args.seconds, time.time())
    except (OSError, ValueError):
        parser.exit(2, "No se pudo completar la lectura. Revisa archivo, rotación e intervalo.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
