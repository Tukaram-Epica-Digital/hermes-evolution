"""Reproduce the numeric, field-level and paired judgments in V52 from its first attempts."""

import argparse
import collections
import csv
import hashlib
import io
import json
import re
from itertools import product

from scripts import pairs, results

from . import evaluate, measure, positions

WORKLOAD = "3096894f0fb5627ea7bf3d10a58d7f7ac44d1d83f873ee00e21d4bf9ddad214a"
SAMPLE = "564e068d51607dd9483c683838c25a9928cae07eeaebfe472b49e748c31e7e4b"
HEADER = ("step", "ok", "reads", "number", "error", "us")
REASONS = {
    "",
    "tool",
    "delivery",
    "format",
    "fields",
    "result",
    "source",
    "response",
    "classification",
    "matching",
    "coincidence",
    "transport",
}
NUMERIC = ("inventario", "nvme")


def parse(source):
    """The schedule fixes one task, engine and profile per row. All rows used one request."""
    reader = csv.reader(source, strict=True)
    if tuple(next(reader, ())) != HEADER:
        raise ValueError("Cabecera del diario incorrecta")
    tasks = []
    for step, (line, entry) in enumerate(zip(reader, positions.schedule(), strict=True), start=1):
        bank, (kind, index, text, _), node, mode = entry
        position, success, reads, number, error, micros = line
        if (
            position != str(step)
            or success not in ("0", "1")
            or reads not in ("0", "1")
            or (reads == "1" and kind != "tool")
            or (kind == "tool" and success == "1" and reads != "1")
            or error not in REASONS
            or (not error) != (success == "1")
            or not re.fullmatch(r"[1-9][0-9]{0,9}", micros)
        ):
            raise ValueError(f"Turno incoherente en {step}")
        numeric = kind in NUMERIC
        if (numeric and number not in ("0", "1")) or (not numeric and number):
            raise ValueError(f"Lectura numérica inesperada en {step}")
        if (error == "coincidence" and not numeric) or (
            numeric and (number == "1") != (success == "1" or error == "coincidence")
        ):
            raise ValueError(f"Revisar las coincidencias en {step}")
        tasks.append(
            dict(
                bank=bank,
                node=node,
                mode=mode,
                kind=kind,
                i=index,
                calls=1,
                seconds=int(micros) / 1_000_000,
                ok=success == "1",
                reads=int(reads),
                error=error or None,
                number=number == "1" if numeric else None,
                changed=mode == "positions"
                and (numeric or (kind == "prioridad" and " / " in text)),
            )
        )
    return tasks


def matched(rows, modes=positions.MODES):
    if len(modes) != 2 or modes[0] == modes[1]:
        raise ValueError("Se necesitan dos perfiles distintos")
    grouped = collections.defaultdict(dict)
    for r in rows:
        key = (r["bank"], "AB"[r["node"]], r["kind"], r["i"])
        if r["mode"] in grouped[key]:
            raise ValueError("Turno repetido")
        grouped[key][r["mode"]] = r
    margins = collections.defaultdict(collections.Counter)
    for key, group in grouped.items():
        if set(group) != set(modes):
            raise ValueError("Falta un perfil")
        a, b = (group[m]["ok"] for m in modes)
        margins[key[:3]][a, b] += 1
    return {k: pairs.Counts(c[1, 1], c[0, 1], c[1, 0], c[0, 0]) for k, c in margins.items()}


def validate(rows, scores, outcome):
    if len(rows) != 4000 or len(scores) != 40 or sum(r["changed"] for r in rows) != 440:
        raise ValueError("Revisar el total de observaciones")
    expected = {
        (bank, engine, kind): pair
        for (bank, engine), group in outcome.items()
        for kind, pair in group.items()
    }
    if expected != matched(rows):
        raise ValueError("Las comparaciones difieren de los turnos")
    fields = ("correct", "tools", "calls", "errors", "median", "p95", "total")
    for group in evaluate.aggregate(rows):
        key = group["bank"], group["engine"], group["mode"]
        if group["n"] != 100 or scores.get(key) != tuple(group[n] for n in fields):
            raise ValueError(f"Cifras incompatibles en {key}")


def load():
    if positions.fingerprint() != WORKLOAD or positions.check() != 1000:
        raise ValueError("Se modificó el diseño de V52")
    data = (results.DATA / "v52-turnos.csv").read_bytes()
    if hashlib.sha256(data).hexdigest() != SAMPLE:
        raise ValueError("Ha cambiado el diario")
    rows = parse(io.StringIO(data.decode("ascii")))
    with (results.DATA / "v52.csv").open() as source:
        scores = results.quality(source, positions.BANKS, positions.MODES)
    with (results.DATA / "v52-pairs.csv").open() as source:
        evidence = pairs.load_pairs(source, positions.BANKS, positions.MODES, scores)
    validate(rows, scores, pairs.subset(evidence, *positions.MODES))
    return rows


def summary(rows):
    data = measure.summary(rows)
    numeric = [r for r in rows if r["number"] is not None]
    data.update(
        numeric=len(numeric),
        exact=sum(r["ok"] for r in numeric),
        same_number=sum(r["number"] for r in numeric),
        coincidences=sum(r["error"] == "coincidence" for r in numeric),
        seconds_per_correct=round(sum(r["seconds"] for r in rows) / data["correct"], 4)
        if data["correct"]
        else None,
    )
    return data


def report(rows):
    subsets = {
        "total": rows,
        "I+J": [r for r in rows if r["bank"] in ("I", "J")],
        "nvme": [r for r in rows if r["kind"] == "nvme"],
        "inventario": [r for r in rows if r["kind"] == "inventario"],
        "prioridad con tabla": [
            r for r in rows if r["kind"] == "prioridad" and r["bank"] in ("E", "F", "I", "J")
        ],
    }
    return [
        {**summary([r for r in subsets[label] if r["mode"] == mode]), "sample": label, "mode": mode}
        for label, mode in product(subsets, positions.MODES)
    ]


def main():
    cli = argparse.ArgumentParser(description="Verifica las 4.000 tareas y las dos tablas de V52.")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    data = report(load())
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
        return
    print(
        "Muestra                Perfil      Aciertos   Solo cifra*  Lecturas  p50 s  p95 s  s/acierto"
    )
    for d in data:
        print(
            f"{d['sample']:22} {d['mode']:10} {d['correct']:4}/{d['n']:<4} {d['coincidences']:7} {d['tools']:11} {d['median']:8.3f} {d['p95']:6.3f} {d['seconds_per_correct']:8.3f}"
        )
    print(
        "* Coincidencias en el resultado final con datos de origen incorrectos, contadas como fallo."
    )


if __name__ == "__main__":
    main()
