"""Read explicit, unique code fields locally. Synthetic vision mode sends only an image and a color question."""

import argparse
import hashlib
import json
import re
import sys
import time

from lab import vision_context as v
from lab import vision_sections as s

MAX = 4 * 1024**2
LABEL = re.compile(r"[A-Z][A-Z0-9_-]{0,47}")
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,95}")


def find_fields(text, labels):
    if type(text) is not str or len(text) > MAX or len(text.encode("utf-8")) > MAX:
        raise ValueError("Tamaño")
    if (
        type(labels) not in (tuple, list)
        or not 1 <= len(labels) <= 64
        or not all(type(k) is str and LABEL.fullmatch(k) for k in labels)
    ):
        raise ValueError("Etiquetas")
    if len(set(labels)) != len(labels):
        raise ValueError("Etiquetas repetidas")
    requested = set(labels)
    found = {}
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^[ \t]*CLAVE[ \t]+([A-Za-z0-9_-]+)(.*)$", line)
        if not m or m[1].upper() not in requested:
            continue
        label = m[1]
        match = re.fullmatch(r"[ \t]*=[ \t]*([^ \t]+)[ \t]*", m[2])
        if label not in requested or label in found or not match or not CODE.fullmatch(match[1]):
            raise ValueError("Campo inválido o repetido")
        found[label] = dict(line=n, value=match[1])
    if len(found) != len(labels):
        raise ValueError("Falta un campo")
    return {k: found[k] for k in labels}


def trial(port, model, gpu=False, measure=v.measure):
    doc = s.document()
    start = time.monotonic()
    fields = find_fields(doc, s.LABELS)
    local = time.monotonic() - start
    # Document contents never enter the visual prompt.
    result = measure(v.TESTS[0], port, model, generate=True, gpu=gpu)
    exact = tuple(r["value"] for r in fields.values()) == s.EXPECTED
    return dict(
        document=hashlib.sha256(doc.encode()).hexdigest(),
        lines=[r["line"] for r in fields.values()],
        fields_match=exact,
        lookup_ms=round(local * 1000, 3),
        vision=result,
        correct=bool(exact and result["matched"] and result["correct"]),
        elapsed_s=round(time.monotonic() - start, 3),
    )


def main(args=None):
    cli = argparse.ArgumentParser(description="Lee campos CLAVE del registro por entrada estándar.")
    cli.add_argument("labels", nargs="*")
    cli.add_argument(
        "--demo-image", action="store_true", help="Solo prueba sintética sin documentos externos"
    )
    cli.add_argument("--model")
    cli.add_argument("--port", type=int)
    cli.add_argument("--require-gpu", action="store_true")
    a = cli.parse_args(args)
    if a.demo_image:
        if (
            a.labels
            or not a.model
            or not a.model.strip()
            or a.port is None
            or not 1024 <= a.port <= 65535
        ):
            cli.error("La prueba sintética requiere --port y --model, sin etiquetas")
        try:
            report = trial(a.port, a.model, a.require_gpu)
        except (
            OSError,
            ValueError,
            TypeError,
            AttributeError,
            IndexError,
            KeyError,
            RuntimeError,
            RecursionError,
        ):
            print("No se pudo completar la comprobación visual", file=sys.stderr)
            return 2
        print(json.dumps(report))
        return 0 if report["correct"] else 3
    if not a.labels or a.port is not None or a.require_gpu or a.model is not None:
        cli.error("Para la lectura local indica únicamente las etiquetas")
    try:
        values = find_fields(sys.stdin.buffer.read(MAX + 1).decode("utf-8"), a.labels)
    except (OSError, ValueError):
        print(
            "Revisa el tamaño, las etiquetas y la existencia de un solo valor por campo.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
