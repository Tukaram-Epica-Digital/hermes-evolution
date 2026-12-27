"""Audit only final response categories and elapsed times. No model or tools needed."""

import argparse
import collections
import csv
import hashlib
import io
import json
import re
import statistics
import sys
from itertools import product
from pathlib import Path

from . import tool_audit as t

TRIAL = "c4cc90c6ffdbb51523992d331bca9209819fdfce6bd127b079fa4399e166c8f5"
SAMPLE = "115aa3a73d7804b272060f64bf9a9cf140844e22608fa5a4abb836ff7e4c38ce"
SOURCE = Path(__file__).resolve().parents[1] / "data/llamadas.csv"


def parse(data):
    reader = csv.reader(io.StringIO(data.decode("ascii")), strict=True)
    if next(reader, None) != ["step", "category", "ns"]:
        raise ValueError("Cabecera no válida")
    rows = []
    for step, (fields, (case, node, mode)) in enumerate(
        zip(reader, t.schedule(), strict=True), start=1
    ):
        order, category, ns = fields
        if (
            str(step) != order
            or category not in t.LABELS
            or category == "transport"
            or (case.expected is None and category in {"native", "wrong_id"})
            or (case.expected is not None and category == "unverified")
            or not re.fullmatch(r"[1-9][0-9]{0,11}", ns)
            or int(ns) >= 140_000_000_000
        ):
            raise ValueError(f"Revisar el paso {step}")
        rows.append(
            dict(
                group=case.group,
                i=case.index,
                node=node,
                mode=mode,
                label=category,
                ok=category == ("native" if case.expected else "clarify"),
                ns=int(ns),
            )
        )
    return rows


def load():
    raw = SOURCE.read_bytes()
    if t.fingerprint() != TRIAL or hashlib.sha256(raw).hexdigest() != SAMPLE:
        raise ValueError("Han cambiado las preguntas o los datos")
    return parse(raw)


def describe(items):
    return dict(
        n=len(items),
        correct=sum(r["ok"] for r in items),
        median_ms=round(statistics.median(r["ns"] for r in items) / 1e6, 3),
        labels=dict(collections.Counter(r["label"] for r in items)),
    )


def summary(rows):
    results = []
    for node, mode in product(range(2), t.MODES):
        items = [r for r in rows if r["node"] == node and r["mode"] == mode]
        groups = {key: describe([r for r in items if r["group"] == key]) for key in t.GROUPS}
        new = describe([r for r in items if r["group"] != "J"])
        old = next(r for r in items if (r["group"], r["i"]) == ("J", 6))
        results.append(
            dict(
                engine="AB"[node],
                mode=mode,
                groups=groups,
                new=new,
                seventh=old["label"],
                passed=all(r["ok"] for r in items),
            )
        )
    return results


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verificar 280 decisiones previas a cualquier lectura."
    )
    cli.add_argument("--json", action="store_true")
    flags = cli.parse_args(args)
    report = summary(load())
    if flags.json:
        print(json.dumps(report, ensure_ascii=False))
        return 0
    print("Motor Perfil   J/10 Primero/20 Último/20 Duda/20 Nuevas/60 Mediana ms  J-7")
    for item in report:
        j, first, last, ambiguous = (item["groups"][n]["correct"] for n in t.GROUPS)
        new = item["new"]
        print(
            f"{item['engine']:<5} {item['mode']:8s} {j:4d} {first:10d} {last:9d} {ambiguous:7d} {new['correct']:9d} {new['median_ms']:10.3f}  {item['seventh']}"
        )
    print("La mediana corresponde a los 60 casos nuevos de cada perfil y motor.")
    print("Se clasificaron propuestas. Ninguna herramienta se ejecutó.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
