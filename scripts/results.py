"""Recalculate the median of three batch throughput measurements."""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

groups = defaultdict(list)
total = 0
with (Path(__file__).resolve().parents[1] / "data/v22.csv").open() as source:
    for row in csv.DictReader(source):
        key = tuple(int(row[x]) for x in ("slots", "draft", "clients"))
        if int(row["failures"]):
            raise ValueError(f"Fallos en {key}")
        groups[key].append(int(row["tokens"]) / float(row["seconds"]))
        total += key[-1]
if total != 117 or len(groups) != 9 or any(len(v) != 3 for v in groups.values()):
    raise ValueError("Muestra incompleta")
print("slots  draft  clientes  tok/s")
for (slots, draft, clients), rates in sorted(groups.items()):
    print(f"{slots:5} {draft:6} {clients:9} {median(rates):6.2f}")
