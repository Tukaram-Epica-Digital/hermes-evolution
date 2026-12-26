"""Compare a private Open WebUI function export to the tested Pipe. Never import it."""

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

EXPECTED = "6242d1f41aeebdaaa626d8d3bdc0639e8f771c992e4fb312f342c7f96f1f5d28"
VERSION = "1.5.0"
LIMIT = 2 * 1024 * 1024


def read_source(path):
    if path == "-":
        data = sys.stdin.buffer.read(LIMIT + 1)
    else:
        if not stat.S_ISREG(Path(path).lstat().st_mode):
            raise ValueError()
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError()
            data = stream.read(LIMIT + 1)
    if not 0 < len(data) <= LIMIT:
        raise ValueError()
    return data


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError()
        result[key] = value
    return result


def invalid(*_):
    raise ValueError()


def extract(data, identifier=None):
    text = data.decode("utf-8-sig")
    if not text.lstrip().startswith(("[", "{")):
        if identifier is not None:
            raise ValueError()
        return data, None
    content = json.loads(text, object_pairs_hook=unique, parse_constant=invalid)
    items = content if type(content) is list else [content]
    if not items or not all(type(item) is dict for item in items):
        raise ValueError()
    if identifier is not None:
        items = [item for item in items if item.get("id") == identifier]
    if len(items) != 1:
        raise ValueError()
    selected = items[0]
    code = selected.get("content")
    if type(code) is not str or not code.strip() or selected.get("type", "pipe") != "pipe":
        raise ValueError()
    active = selected.get("is_active")
    if active is not None and type(active) is not bool:
        raise ValueError()
    return code.encode("utf-8"), active


def compare(data, identifier=None):
    if not 0 < len(data) <= LIMIT:
        raise ValueError()
    code, active = extract(data, identifier)
    if not code.strip() or b"\0" in code:
        raise ValueError()
    if hashlib.sha256(code).hexdigest() == EXPECTED:
        match = "exact"
    elif (
        hashlib.sha256(code.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")).hexdigest()
        == EXPECTED
    ):
        match = "format"
    else:
        match = "different"
    return dict(code=match, verified_version=VERSION if match == "exact" else None, active=active)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verifica el código del Pipe de forma local y sin ejecutarlo."
    )
    parser.add_argument(
        "export", help="Archivo Python o JSON privado. Usa - para leer de la entrada estándar."
    )
    parser.add_argument("--id", help="Selecciona una única función en una colección JSON.")
    parser.add_argument(
        "--require-active",
        action="store_true",
        help="Exige is_active verdadero en el objeto exportado.",
    )
    args = parser.parse_args(argv)
    try:
        if args.id is not None and not args.id.strip():
            raise ValueError()
        info = compare(read_source(args.export), args.id)
    except (ValueError, TypeError, OSError, RecursionError, OverflowError):
        print(json.dumps(dict(code="invalid", verified_version=None, active=None)))
        return 2
    print(json.dumps(info))
    if info["code"] != "exact":
        return 1
    if args.require_active and info["active"] is not True:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
