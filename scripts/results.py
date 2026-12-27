"""Recalculate the public speed and quality tables using only the CSV files."""

import csv
import math
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parents[1] / "data"


def throughput():
    groups = defaultdict(list)
    total = 0
    with (DATA / "v22.csv").open() as source:
        for row in csv.DictReader(source):
            key = tuple(int(row[x]) for x in ("slots", "draft", "clients"))
            if int(row["failures"]):
                raise ValueError(f"Fallos en {key}")
            groups[key].append(int(row["tokens"]) / float(row["seconds"]))
            total += key[-1]
    if total != 117 or len(groups) != 9 or any(len(v) != 3 for v in groups.values()):
        raise ValueError("Muestra incompleta")
    print("V22 · velocidad agregada\nslots  draft  clientes  tok/s")
    for (slots, draft, clients), rates in sorted(groups.items()):
        print(f"{slots:5} {draft:6} {clients:9} {median(rates):6.2f}")


def valid_calls(key, n, calls):
    bank, _, mode = key
    if mode == "receipts":
        # Only V64 includes local answers. Its frozen reader handles 30 and 17 cases.
        expected = {"K": 30, "L": 17}
        return bank in expected and calls == n - expected[bank]
    return n <= calls <= n + 10


def quality(source, banks, modes):
    """Validate dimensions, ranges and coverage before printing any results."""
    expected = set(product(banks, ("A", "B"), modes))
    records = {}
    for row in csv.DictReader(source):
        key = row["bank"], row["engine"], row["mode"]
        if key not in expected or key in records:
            raise ValueError(f"Condición desconocida o duplicada {key}")
        n, correct, tools, calls, errors = (
            int(row[k]) for k in ("n", "correct", "tools", "calls", "errors")
        )
        p50, p95, total = (float(row[k]) for k in ("median_s", "p95_s", "total_s"))
        if not (
            n == 100
            and 0 <= tools <= 10
            and tools <= correct <= n - 10 + tools
            and 0 <= errors <= n - correct
            and valid_calls(key, n, calls)
            and 0 < p50 <= p95 <= total
            and math.isfinite(total)
        ):
            raise ValueError(f"Muestra inválida {key}")
        records[key] = (correct, tools, calls, errors, p50, p95, total)
    if expected != set(records):
        raise ValueError("Muestra incompleta")
    return records


def print_quality(name, banks, modes):
    with (DATA / name).open() as source:
        records = quality(source, banks, modes)
    print(f"\n{name} · objetivo por serie de 100 tareas, con tiempos en segundos")
    print("banco motor modo       aciertos herr.   pet  err  mediana   p95  s/acierto  cumple")
    for key in product(banks, ("A", "B"), modes):
        bank, engine, mode = key
        hits, tools, calls, errors, p50, p95, seconds = records[key]
        cost = f"{seconds / hits:.3f}" if hits else "—"
        passed = "sí" if hits >= 94 and tools == 10 and not errors else "no"
        print(
            f"{bank:5} {engine:^5} {mode:11} {hits:7} {tools:5} {calls:4} {errors:4} "
            f"{p50:8.3f} {p95:5.2f} {cost:10} {passed}"
        )


if __name__ == "__main__":
    throughput()
    print_quality("v25.csv", ("v4", "v25"), ("control", "precision"))
    print_quality("v26.csv", ("v4", "v25", "A", "B"), ("control", "precision", "contracts"))
    print_quality("v27.csv", ("v4", "v25", "A", "B", "C", "D"), ("contracts", "evidence"))
    print_quality("v29.csv", ("v4", "v25", "A", "B", "C", "D", "E", "F"), ("evidence", "intent"))
    print_quality(
        "v52.csv", ("v4", "v25", "A", "B", "C", "D", "E", "F", "I", "J"), ("intent", "positions")
    )
    print_quality("v64.csv", ("K", "L"), ("intent", "receipts"))
