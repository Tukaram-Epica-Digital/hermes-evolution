"""Verify the catalogue experiments, then render the self-contained timeline."""

import argparse
import base64
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/referencias.json"
DIRECT = ROOT / "data/referencias-locales.json"
LITERAL = "c7a4cd0413d82b7b655a6388dd373b58fec46251ac10d54504e8e6c2d5507fb2"
PHASES = ("control", "lookup", "literal")
CHECKS = ("diagnostic", "diagnostic_local")
PAGE = ROOT / "docs/pausas.html"
PARSER = "577e8dacec8b2d51a38dc905e38e88da094c8dc8fd941958475a704960e6e30f"
TRIAL = "7cd91669f598201d792bd3dc542035fb76f8771a5dc486757a2ae4d7bb05648a"
FIELDS = "phase route run seconds exact summary lookup_ms summary_s calls other_tools ok".split()


def require(condition):
    if not condition:
        raise ValueError("Registro de memoria incoherente")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate(rows):
    require(type(rows) is list and len(rows) == 20)
    expected = {
        (phase, route, i) for phase in PHASES for route in ("widepeer", "wide") for i in range(1, 4)
    }
    expected.add(("diagnostic", "widepeer", 1))
    expected.add(("diagnostic_local", "wide", 1))
    for row in rows:
        require(isinstance(row, dict))
        direct = row.get("phase") in ("literal", "diagnostic_local")
        require(set(row) == set(FIELDS) | ({"stable", "stored"} if direct else set()))
        if direct:
            for field in ("stable", "stored"):
                require(
                    type(row[field]) is list
                    and len(row[field]) == 3
                    and all(type(n) is int and n in (0, 1) for n in row[field])
                )
        require(all(type(row[k]) is str for k in ("route", "phase")))
        require(
            all(type(row[k]) is int and 0 <= row[k] <= 100 for k in ("run", "calls", "other_tools"))
        )
        key = (row["phase"], row["route"], row["run"])
        require(key in expected)
        expected.remove(key)
        for k in ("summary", "exact", "seconds", "lookup_ms"):
            count = (
                16 if k == "seconds" else 0 if k == "lookup_ms" and row["phase"] == "control" else 3
            )
            require(isinstance(row[k], list) and len(row[k]) == count)
        require(all(type(t) is int and t in (0, 1) for t in row["summary"] + row["exact"]))
        require(
            all(
                type(t) in (float, int) and 0 < t < 240
                for t in row["seconds"] + row["lookup_ms"] + [row["summary_s"]]
            )
        )
        require(row["calls"] >= 1)
        require(
            row["ok"]
            is (
                max(row["seconds"]) < 30
                and all(row["exact"])
                and row["other_tools"] == 0
                and (not direct or all(row["stored"] + row["stable"]))
            )
        )
    require(not expected)
    return rows


def stats(rows):
    report = []
    for route in ("widepeer", "wide"):
        for phase in (*PHASES, *CHECKS):
            batch = [r for r in rows if r["route"] == route and r["phase"] == phase]
            if not batch:
                continue
            waits = [max(r["seconds"]) for r in batch]
            db = [t for r in batch for t in r["lookup_ms"]]
            absent = [
                correct
                for r in batch
                for kept, correct in zip(r["summary"], r["exact"], strict=True)
                if not kept
            ]
            report.append(
                dict(
                    route=route,
                    phase=phase,
                    sessions=len(batch),
                    accepted=sum(r["ok"] for r in batch),
                    questions=len(batch) * 3,
                    recalled=sum(sum(r["exact"]) for r in batch),
                    absent=len(absent),
                    recalled_absent=sum(absent),
                    median_query_s=statistics.median(t for r in batch for t in r["seconds"][13:]),
                    stable=sum(sum(r["stable"]) for r in batch) if "stable" in batch[0] else None,
                    stored=sum(sum(r["stored"]) for r in batch) if "stored" in batch[0] else None,
                    peak_s=max(waits),
                    median_peak_s=statistics.median(waits),
                    median_lookup_ms=statistics.median(db) if db else None,
                    max_lookup_ms=max(db, default=None),
                )
            )
    return report


def integrity(raw):
    return "sha256-" + base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode("ascii")


def render(rows):
    validate(rows)
    # Let the published evidence determine the y axis, including waits over 30 s.
    peak = max(max(r["seconds"]) for r in rows if r["phase"] in PHASES)
    upper = 30 * math.ceil(peak / 30)
    total = sum(sum(r["exact"]) for r in rows if r["phase"] == "literal")
    require(
        [
            sum(sum(r["exact"]) for r in rows if r["phase"] == phase)
            for phase in ("control", "lookup")
        ]
        == [13, 17]
    )
    base = Path(__file__).parent
    template = (base / "pausas.html").read_text()
    style = (base / "pausas.css").read_text().strip()
    js = (base / "pausas.js").read_text().strip()
    data = json.dumps(rows, separators=(",", ":"), sort_keys=True, allow_nan=False)
    require("<" not in data and ">" not in data)
    require("</script" not in js.lower() and "</style" not in style.lower())
    for name, value in (
        ("@DIRECT@", str(total)),
        ("@TOP@", str(upper)),
        ("@HIGH@", str(upper * 2 // 3)),
        ("@LOW@", str(upper // 3)),
        ("@CSS_SHA@", integrity(style)),
        ("@JS_SHA@", integrity(js)),
        ("@CSS@", style),
        ("@ROWS@", data),
        ("@JS@", js),
    ):
        require(template.count(name) == 1)
        template = template.replace(name, value)
    return template


def current():
    # The measurements predate changes to plural revocations in the live reader.
    require(sha((ROOT / "lab/archive/references_v59.py").read_bytes()) == PARSER)
    raw = DATA.read_bytes()
    require(sha(raw) == TRIAL)
    more = DIRECT.read_bytes()
    require(sha(more) == LITERAL)
    return validate(json.loads(raw) + json.loads(more))


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verificar los veinte diálogos y el informe portátil."
    )
    opts = cli.add_mutually_exclusive_group()
    opts.add_argument("--json", action="store_true", help="Recalcular las cifras por perfil")
    opts.add_argument("--write", action="store_true", help="Reconstruir docs/pausas.html")
    args = cli.parse_args(args)
    try:
        rows = current()
        if args.json:
            print(json.dumps(stats(rows), indent=2, ensure_ascii=False))
            return 0
        page = render(rows).encode("utf-8")
        if args.write:
            PAGE.write_bytes(page)
        require(PAGE.read_bytes() == page)
    except (OSError, ValueError) as exc:
        print(
            "Revisa la versión de la prueba y la página generada.",
            type(exc).__name__,
            file=sys.stderr,
        )
        return 2
    print(len(rows), "sesiones verificadas ·", len(page), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
