"""Check and compare complete two-engine stock trials without contacting a model."""

import argparse
import collections
import json
import math
import statistics
import sys
from pathlib import Path

from . import stock_trial as trial

DATA = Path(__file__).resolve().parents[1] / "data/inventario.jsonl"
FIELDS = {"node", "group", "i", "mode", "ok", "number", "calls", "seconds"}
FAILURES = {"source", "fields", "decision", "response", "roles", "measure", "reuse", "number"}


def require(condition):
    if not condition:
        raise ValueError("Registro de inventario incoherente")


def unique(pairs):
    record = dict(pairs)
    require(len(pairs) == len(record))
    return record


def verify(row, entry):
    case, node, mode = entry
    require(
        isinstance(row, dict) and type(row.get("ok")) is bool and type(row.get("number")) is bool
    )
    require(set(row) == (FIELDS if row["ok"] else FIELDS | {"error"}))
    require(all(type(row[k]) is int for k in ("node", "calls", "i")) and row["calls"] == 1)
    require((row["group"], row["i"], row["node"], row["mode"]) == (case.group, case.i, node, mode))
    t = row["seconds"]
    require(type(t) in (float, int) and 0 < t < 180)
    if row["ok"]:
        require(row["number"])
    else:
        reason = row["error"]
        require(type(reason) is str and reason in FAILURES)
        require(not row["number"] or reason in ("roles", "measure"))
        require(reason not in ("response", "reuse") or mode == "evidence")
        require(reason != "decision" or mode == "positions")
    return row


def read(path=DATA):
    with path.open(encoding="utf-8") as f:

        def line():
            src = f.readline(2049)
            require(0 < len(src) <= 2048)
            return json.loads(src, object_pairs_hook=unique)

        head = line()
        require(isinstance(head, dict) and head.get("ejecutar") is True)
        require(type(head.get("casos")) is int and type(head.get("solicitudes")) is int)
        require(head == dict(sha256=trial.fingerprint(), casos=118, solicitudes=472, ejecutar=True))
        rows = [verify(line(), entry) for entry in trial.schedule()]
        require(len(rows) == 472 and not f.read(1))
    return rows


def metrics(data):
    times = sorted(r["seconds"] for r in data)
    hits = sum(r["ok"] for r in data)
    return dict(
        n=len(data),
        hits=hits,
        accidental=sum(r["number"] and not r["ok"] for r in data),
        p50=round(statistics.median(times), 4),
        p95=times[math.ceil(0.95 * len(times)) - 1],
        cost=round(sum(times) / hits, 4) if hits else None,
        seconds=round(sum(times), 6),
        errors=dict(collections.Counter(r["error"] for r in data if not r["ok"])),
    )


def comparison(rows):
    parts = []
    pairs = []
    for node in range(2):
        for label in ("previous", "new"):
            subset = [
                r
                for r in rows
                if r["node"] == node and (r["group"] in ("G", "H")) == (label == "new")
            ]
            by_mode = {}
            for mode in trial.MODES:
                data = [r for r in subset if r["mode"] == mode]
                lookup = {(r["group"], r["i"]): r["ok"] for r in data}
                require(len(data) == len(lookup) == (48 if label == "new" else 70))
                parts.append(dict(node=node, group=label, mode=mode, **metrics(data)))
                by_mode[mode] = lookup
            a, b = by_mode["evidence"], by_mode["positions"]
            require(a.keys() == b.keys())
            pairs.append(
                dict(
                    node=node,
                    group=label,
                    wins=sum(b[k] and not a[k] for k in a),
                    losses=sum(a[k] and not b[k] for k in a),
                )
            )
    return dict(parts=parts, pairs=pairs)


def eligible(report):
    result = []
    for node in range(2):
        choices = {
            p["mode"]: p for p in report["parts"] if p["group"] == "new" and p["node"] == node
        }
        pos = choices["positions"]
        result.append(pos["hits"] >= max(46, choices["evidence"]["hits"]) and not pos["accidental"])
    return all(result)


def main(args=None):
    cli = argparse.ArgumentParser(description="Revisar el ensayo V44 en los dos motores.")
    cli.add_argument(
        "archivo",
        type=Path,
        nargs="?",
        default=DATA,
        help="Salida completa de lab.stock_trial con dos motores",
    )
    cli.add_argument(
        "--json", action="store_true", help="Incluir los motivos de rechazo por perfil"
    )
    opts = cli.parse_args(args)
    try:
        report = comparison(read(opts.archivo))
    except (ValueError, OSError, RecursionError) as exc:
        print("No se pudo validar la serie completa.", type(exc).__name__, file=sys.stderr)
        return 2
    passes = eligible(report)
    if opts.json:
        print(
            json.dumps(
                {**report, "eligible": passes}, indent=2, ensure_ascii=False, allow_nan=False
            )
        )
        return 0
    print("Motor Casos      Método          Aciertos  Solo cifra     p50     p95  s/acierto")
    for p in report["parts"]:
        group = "Nuevos" if p["group"] == "new" else "Previos"
        method = "Posiciones" if p["mode"] == "positions" else "Cifras"
        cost = f"{p['cost']:.3f}" if p["cost"] is not None else "—"
        print(
            f"  {'AB'[p['node']]}   {group:<10} {method:<13} {p['hits']:>4}/{p['n']}  {p['accidental']:>9}   {p['p50']:>6.3f}  {p['p95']:>6.3f}   {cost:>8}"
        )
    for p in report["pairs"]:
        group = "nuevos" if p["group"] == "new" else "previos"
        print(
            f"Motor {'AB'[p['node']]} · {group} · posiciones gana {p['wins']} y pierde {p['losses']}"
        )
    print(
        "p50 y p95 en segundos. La columna «Solo cifra» cuenta coincidencias con campos erróneos."
    )
    print(
        "Criterio para seguir ensayando posiciones en ambos motores",
        "cumplido" if passes else "pendiente",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
