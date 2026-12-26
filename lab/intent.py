"""V29. Keep model access to event queries separate from the event records."""

import hashlib
import json
import random
import time
from pathlib import Path

from . import chronology, evidence, qualification

BANKS = (*evidence.BANKS, "E", "F")
MODES = ("evidence", "intent")


def bank(name):
    if name not in BANKS:
        raise ValueError("Serie desconocida")
    return qualification.bank(name) if name in ("E", "F") else evidence.bank(name)


def fingerprint():
    digest = hashlib.sha256(evidence.fingerprint().encode())
    for module in ("qualification.py", "chronology.py", "intent.py"):
        digest.update(Path(__file__).with_name(module).read_bytes())
    for name in BANKS:
        digest.update(json.dumps(bank(name), ensure_ascii=False, sort_keys=True).encode())
    return digest.hexdigest()


def schedule(names=BANKS, engines=2, limit=100, *, only_events=False):
    if (
        not names
        or len(set(names)) != len(names)
        or not set(names) <= set(BANKS)
        or not 1 <= engines <= 2
        or not 1 <= limit <= 100
    ):
        raise ValueError("Selección inválida")
    arms = [(node, mode) for mode in MODES for node in range(engines)]
    random.Random(29).shuffle(arms)
    order = [0, 1, 3, 2] if engines == 2 else [0, 1]
    for name in names:
        batch = bank(name)
        random.Random("v29/" + name).shuffle(batch)
        if only_events:
            batch = [x for x in batch if x[0] == "log"]
        for pos, item in enumerate(batch[:limit]):
            for offset in order:
                node, mode = arms[(pos + offset) % len(arms)]
                yield name, item, node, mode


def evaluate(name, case, mode, model, send):
    if name not in BANKS or mode not in MODES:
        raise ValueError("Condición desconocida")
    kind, i, text, expected = case
    if mode != "intent" or kind != "log":
        # The two additional forms use B's inert balance series, as C and D do.
        base = "B" if name in ("E", "F") else name
        row = evidence.evaluate(base, case, "evidence", model, send)
        return dict(row, bank=name, mode=mode, split=False)
    row = dict(
        bank=name,
        kind=kind,
        i=i,
        mode=mode,
        typed=True,
        evidence=False,
        split=True,
        ok=False,
        calls=0,
        reads=0,
    )
    start = time.monotonic()
    stage = "source"
    try:
        records, question = chronology.partition(text)
        stage = "classification"

        def request(body):
            row["calls"] += 1
            return send(body)

        state, order = chronology.intent(question, model, request)
        # Only the two enum values can enter the synthetic journal.
        row.update(category=state, order=order)
        stage = "matching"
        selected = chronology.select(records, state, order)
        stage = "result"
        row["ok"] = selected.code == expected
    except (OSError, TimeoutError):
        stage = "transport"
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        pass
    if not row["ok"]:
        row["error"] = stage
    row["seconds"] = round(time.monotonic() - start, 6)
    return row
