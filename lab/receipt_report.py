"""Audit the V64 direct trials separately from a substitution on known V52 answers."""

import argparse
import collections
import csv
import hashlib
import io
import json
import re
import sys
from itertools import product
from pathlib import Path

from . import field_report, measure, positions
from . import receipt_trial as trial

WORKLOAD = "353ddc6cebb3b3b4cc748a43fb273963ee998f0414c174ca05711b142c13c2d9"
SAMPLE = "b49a14d88fef6399ada6717fefc0245fd95068c451cfc17a6e73045cbe7593c1"
DATA = Path(__file__).resolve().parents[1] / "data"
HEADER = ("step", "ok", "local", "calls", "reads", "error", "ns")


def result_error(case, observed, fields_ok):
    if observed.resultado != case[3]:
        return "result"
    return "" if fields_ok else "coincidence"


def parse(source):
    reader = csv.reader(source, strict=True)
    if tuple(next(reader, ())) != HEADER:
        raise ValueError("Cabecera del diario incorrecta")
    rows = []
    for step, (fields, entry) in enumerate(zip(reader, trial.schedule(), strict=True), start=1):
        bank, case, node, mode = entry
        kind, i, text, _ = case
        idx, success, local, calls, reads, error, ns = fields
        if (
            idx != str(step)
            or any(v not in ("0", "1") for v in (success, local, calls, reads))
            or int(local) + int(calls) != 1
            or reads == "1"
            and kind != "tool"
            or kind == "tool"
            and success == "1"
            and reads != "1"
            or (not error) != (success == "1")
            or error not in field_report.REASONS
            or error == "coincidence"
            and kind not in trial.NUMERIC
            and local != "1"
            or not re.fullmatch(r"[1-9][0-9]{0,11}", ns)
        ):
            raise ValueError(f"Turno incoherente en {step}")
        answer = trial.try_local(kind, text) if mode == "receipts" else None
        if (answer is not None) != (local == "1"):
            raise ValueError(f"Ruta incoherente en {step}")
        if answer is not None:
            checked = trial.fields(answer) == trial.references(bank)[kind, i]
            if result_error(case, answer, checked) != error:
                raise ValueError(f"Lectura no reproducible en {step}")
        rows.append(
            dict(
                bank=bank,
                node=node,
                kind=kind,
                i=i,
                mode=mode,
                local=local == "1",
                calls=int(calls),
                ok=success == "1",
                reads=int(reads),
                error=error or None,
                seconds=int(ns) / 1_000_000_000,
            )
        )
    return rows


def load():
    if trial.fingerprint() != WORKLOAD or trial.check() != 200:
        raise ValueError("Se modificó el protocolo")
    data = (DATA / "v64-turnos.csv").read_bytes()
    if hashlib.sha256(data).hexdigest() != SAMPLE:
        raise ValueError("El diario ha cambiado")
    rows = parse(io.StringIO(data.decode("ascii")))
    verify_tables(rows)
    return rows


def verify_tables(rows):
    with (DATA / "v64.csv").open() as source:
        scores = field_report.results.quality(source, trial.BANKS, trial.MODES)
    with (DATA / "v64-pairs.csv").open() as source:
        raw = field_report.pairs.load_pairs(source, trial.BANKS, trial.MODES, scores)
    outcome = field_report.pairs.subset(raw, *trial.MODES)
    expected = {
        (bank, engine, kind): counts
        for (bank, engine), group in outcome.items()
        for kind, counts in group.items()
    }
    if len(rows) != 800 or expected != field_report.matched(rows, trial.MODES):
        raise ValueError("Las comparaciones difieren de los turnos")
    fields = ("correct", "tools", "calls", "errors", "median", "p95", "total")
    for group in field_report.evaluate.aggregate(rows):
        key = group["bank"], group["engine"], group["mode"]
        if group["n"] != 100 or scores.get(key) != tuple(group[n] for n in fields):
            raise ValueError(f"Cifras incompatibles en {key}")


def substitute(previous):
    """Keep the original V52 control if the frozen reader declines. No timing claims."""
    cases = {(name, c[0], c[1]): c for name in positions.BANKS for c in positions.bank(name)}
    for outcome in previous:
        if outcome["mode"] != "intent":
            continue
        name, kind, i = (outcome[k] for k in ("bank", "kind", "i"))
        case = cases[name, kind, i]
        control = {
            k: outcome.get(k) for k in ("bank", "kind", "i", "node", "mode", "ok", "reads", "error")
        }
        control.update(local=False)
        answer = trial.try_local(kind, case[2])
        alternate = dict(control, mode="receipts")
        if answer is not None:
            checked = kind not in trial.NUMERIC or positions.inspect_fields(
                name, kind, i, case[2], trial.fields(answer)
            )
            error = result_error(case, answer, checked)
            alternate.update(local=True, ok=not error, error=error or None)
        yield control
        yield alternate


def key(row):
    return row["bank"], row["node"], row["kind"], row["i"]


def counts(rows, timed):
    if timed:
        stats = measure.summary(rows)
        if stats["calls"] + sum(r["local"] for r in rows) != len(rows):
            raise ValueError("Faltan solicitudes")
    else:
        stats = dict(
            n=len(rows),
            correct=sum(r["ok"] for r in rows),
            tools=sum(r["ok"] and r["kind"] == "tool" and r["reads"] == 1 for r in rows),
            errors=sum(r["error"] == "transport" for r in rows),
        )
    stats.update(
        local=sum(r["local"] for r in rows),
        local_errors=sum(r["local"] and not r["ok"] for r in rows),
        coincidences=sum(r["error"] == "coincidence" for r in rows),
        missed=dict(collections.Counter(r["kind"] for r in rows if not r["ok"])),
    )
    stats["quality"] = (
        stats["n"] == 100
        and stats["correct"] >= 94
        and stats["tools"] == 10
        and stats["errors"] == 0
    )
    return stats


def compare(rows, banks, *, timed):
    groups = collections.defaultdict(dict)
    for row in rows:
        k = key(row)
        if row["mode"] in groups[k]:
            raise ValueError("Turno repetido")
        groups[k][row["mode"]] = row
    if len(groups) != len(banks) * 200 or any(set(g) != set(trial.MODES) for g in groups.values()):
        raise ValueError("Falta alguna pareja")
    report = []
    for bank, node in product(banks, range(2)):
        pairs = [(g["intent"], g["receipts"]) for k, g in groups.items() if k[:2] == (bank, node)]
        if len(pairs) != 100:
            raise ValueError("Condición incompleta")
        delta = collections.Counter()
        for a, b in pairs:
            if a["ok"] != b["ok"]:
                direction = "gain" if b["ok"] else "loss"
                delta[("local_" if b["local"] else "remote_") + direction] += 1
        left = counts([a for a, _ in pairs], timed)
        right = counts([b for _, b in pairs], timed)
        report.append(
            dict(
                bank=bank,
                node="AB"[node],
                intent=left,
                receipts=right,
                local_gain=delta["local_gain"],
                local_loss=delta["local_loss"],
                remote_gain=delta["remote_gain"],
                remote_loss=delta["remote_loss"],
            )
        )
    return report


def print_rows(items):
    for line in items:
        baseline = line["intent"]
        route = line["receipts"]
        extra = ""
        if "median" in route:
            extra = "  ".join(
                f"{r['calls']:3d} {r['median']:6.3f} {r['p95']:6.3f} {r['cost']:7.3f}"
                for r in (baseline, route)
            )
        print(
            f"{line['bank']:>3s} {line['node']}   {baseline['correct']:3d} → {route['correct']:3d} "
            f"{route['tools']:3d} {route['local']:3d} {route['local_errors']:3d} "
            f"{line['local_gain']:3d} {line['local_loss']:3d} {line['remote_gain']:3d} {line['remote_loss']:3d}   {extra}".rstrip()
        )


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verifica las lecturas locales y separa ensayo y sustitución."
    )
    cli.add_argument("--json", action="store_true")
    a = cli.parse_args(args)
    try:
        measured = compare(load(), trial.BANKS, timed=True)
        known = compare(substitute(field_report.load()), positions.BANKS, timed=False)
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(dict(measured=measured, exploratory=known), ensure_ascii=False))
        return 0
    print("Aciertos Consulta → Partes, herramientas correctas, locales, errores locales.")
    print("Después, ganancias y pérdidas por lectura local y por las demás consultas.")
    print("K y L · llamadas, mediana, p95 y segundos por acierto por perfil, primero Consulta")
    print_rows(measured)
    print("Series exploratorias · sustitución sobre V52, sin tiempos")
    print_rows(known)
    return 0


if __name__ == "__main__":
    sys.exit(main())
