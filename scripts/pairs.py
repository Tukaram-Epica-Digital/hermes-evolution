"""Read the four possible outcomes for identical exercises in two profiles."""

import csv
from collections import defaultdict
from itertools import combinations, product
from typing import NamedTuple

BASE = {"estado", "recuerdo", "log", "json", "prioridad", "tool"}
FAMILIES = {
    "v4": BASE | {"es", "python", "orden", "factura"},
    "other": BASE | {"inventario", "nvme", "capacidad", "continuidad"},
}
FIELDS = ("bank", "engine", "before", "after", "family", "both", "gain", "loss", "miss")


class Counts(NamedTuple):
    both: int
    gain: int
    loss: int
    miss: int

    @property
    def before(self):
        return self.both + self.loss

    @property
    def after(self):
        return self.both + self.gain


def combine(values):
    counts = [0] * 4
    for row in values:
        for i, n in enumerate(row):
            counts[i] += n
    return Counts(*counts)


def load_pairs(source, banks, methods, scores):
    """Check all margins, including families shared by three or more profiles."""
    expected = set(product(banks, ("A", "B"), combinations(methods, 2)))
    grouped = defaultdict(dict)
    margins = {}
    reader = csv.DictReader(source)
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("Cabecera de parejas incorrecta")
    for row in reader:
        key = bank, engine, pair = row["bank"], row["engine"], (row["before"], row["after"])
        family = row["family"]
        if key not in expected or family in grouped[key] or None in row or None in row.values():
            raise ValueError("Comparación desconocida, incompleta o duplicada")
        values = Counts(*(int(row[label]) for label in FIELDS[-4:]))
        if min(values) < 0 or sum(values) != 10:
            raise ValueError("Se requieren diez ejercicios emparejados")
        for method, hits in zip(pair, (values.before, values.after), strict=True):
            if margins.setdefault((bank, engine, method, family), hits) != hits:
                raise ValueError("Los aciertos por familia cambian al cambiar el rival")
        grouped[key][family] = values
    if set(grouped) != expected:
        raise ValueError("Falta alguna comparación")
    for (bank, engine, pair), group in grouped.items():
        if set(group) != FAMILIES.get(bank, FAMILIES["other"]):
            raise ValueError("Familias incompletas")
        sums = combine(group.values())
        for method, hits, tools in zip(
            pair,
            (sums.before, sums.after),
            (group["tool"].before, group["tool"].after),
            strict=True,
        ):
            if scores[bank, engine, method][:2] != (hits, tools):
                raise ValueError("Las parejas discrepan del resultado publicado")
    return dict(grouped)


def subset(grouped, before, after):
    return {
        (bank, engine): group
        for (bank, engine, pair), group in grouped.items()
        if pair == (before, after)
    }


def by_family(selected):
    buckets = defaultdict(list)
    for group in selected.values():
        for family, counts in group.items():
            buckets[family].append(counts)
    return {family: combine(rows) for family, rows in buckets.items()}
