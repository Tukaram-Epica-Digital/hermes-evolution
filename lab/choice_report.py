"""Reproduce the six V80 cells without network access, models or tools."""

import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import statistics

from . import tool_choices as t

TRIAL = "5481af9348ed4f1e23c435500caa27099b3e1e9f53390dcc87348f65915a91ee"
SAMPLE = "ae8296d17f972a40916aa96991f19a9da14be02e478a245f66d926a6b9b70d4b"
SOURCE = Path(__file__).resolve().parents[1] / "data/decision.csv"


def parse(data):
    lines = data.decode("ascii").splitlines()
    if not lines or lines[0] != "step,label,mixed,ns" or len(lines) != 421:
        raise ValueError("Serie incompleta")
    for step, (line, (case, node, mode)) in enumerate(zip(lines[1:], t.schedule(), strict=True)):
        index, label, detail, ns = line.split(",")
        if index != str(step) or label not in t.audit.LABELS or not re.fullmatch(r"[1-9]\d{0,14}", ns):
            raise ValueError("Registro inesperado")
        if label == "mixed":
            allowed = {"unverified", "invalid"} if case.expected is None else {"matching", "different", "invalid"}
        else:
            allowed = {"-"}
        if detail not in allowed:
            raise ValueError("Diagnóstico contradictorio")
        if case.expected is None and label in ("native", "wrong_id"):
            raise ValueError("Falta el documento vigente")
        if case.expected is not None and label == "unverified":
            raise ValueError("El caso tiene referencia")
        ok = label == ("clarify" if case.expected is None else "native")
        yield dict(node=node, mode=mode, group=case.group, label=label, detail=detail, ns=int(ns), ok=ok)


def summarize(batch):
    times = sorted(r["ns"] / 1e6 for r in batch)
    good = sum(r["ok"] for r in batch)
    if len(batch) != 70:
        raise ValueError("Condición incompleta")
    return dict(
        correct=good,
        n=len(batch),
        counts=dict(collections.Counter(r["label"] for r in batch)),
        mixed=dict(collections.Counter(r["detail"] for r in batch if r["label"] == "mixed")),
        by_group={k: sum(r["ok"] for r in batch if r["group"] == k) for k in t.audit.GROUPS},
        median_ms=round(statistics.median(times), 2),
        p95_ms=round(times[(95 * len(times) + 99) // 100 - 1], 2),
        per_hit_ms=round(sum(times) / good, 2) if good else None,
    )


def recorded_fingerprint():
    # The recorded file ended with one extra blank line. Verify the exact trial bytes
    # and the full ordered requests, keeping the recorded experiment hash intact.
    digest = hashlib.sha256(Path(t.__file__).read_bytes() + b"\n")
    digest.update(t.SOURCE.encode("ascii"))
    for case, node, mode in t.schedule():
        body = t.request(case.question, mode, "fixture")
        digest.update(json.dumps([node, mode, body, case.expected], sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def report():
    data = SOURCE.read_bytes()
    if hashlib.sha256(data).hexdigest() != SAMPLE or recorded_fingerprint() != TRIAL:
        raise ValueError("Cambió la serie o la definición del ensayo")
    rows = list(parse(data))
    return [
        dict(node=node, mode=mode, **summarize([r for r in rows if (r["node"], r["mode"]) == (node, mode)]))
        for node in range(2)
        for mode in t.PROFILES
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    cells = report()
    if args.json:
        print(json.dumps(cells, indent=2, allow_nan=False))
        return
    print("Motor · pauta · aciertos · mediana · p95 · tiempo por acierto (ms)")
    for r in cells:
        print("AB"[r["node"]], r["mode"], f"{r['correct']}/{r['n']}",
              r["median_ms"], r["p95_ms"], r["per_hit_ms"], sep=" · ")


if __name__ == "__main__":
    main()
