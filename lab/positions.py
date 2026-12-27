"""V52: compare the V29 control against three opt-in source-preserving lookups."""

import argparse
import collections
import hashlib
import json
import random
import sys
import time
from functools import lru_cache
from pathlib import Path

from . import (
    contracts,
    forms,
    intent,
    inventory,
    labels,
    measure,
    readings,
    stock_trial,
)
from .evaluate import LocalEngine

BANKS = (*intent.BANKS, "I", "J")
MODES = ("intent", "positions")
DISK = {
    "v25": "archivo final muestra",
    "A": "final archivo muestra",
    "B": "muestra archivo final",
    "C": "muestra final archivo",
    "D": "final archivo muestra",
    "E": "archivo muestra final",
    "F": "final muestra archivo",
}


def bank(name):
    return intent.bank(name) if name in intent.BANKS else forms.make(name)[0]


@lru_cache(maxsize=10)
def references(name):
    """For post-response grading only. Do not send these labels to a model."""
    if name not in BANKS:
        raise ValueError("Serie desconocida")
    if name in ("I", "J"):
        return forms.make(name)[1]
    if name == "v4":
        return {}
    lookup = {("nvme", i): DISK[name] for i in range(10)}
    lookup.update(
        {("inventario", item.i): (item.order, item.measure) for item in stock_trial.known(name)}
    )
    return lookup


def check():
    texts = set()
    for name in BANKS:
        batch = bank(name)
        refs = references(name)
        counts = collections.Counter(case[0] for case in batch)
        if len(counts) != 10 or set(counts.values()) != {10} or len({c[:2] for c in batch}) != 100:
            raise ValueError("Banco incompleto")
        for kind, i, text, answer in batch:
            if text in texts:
                raise ValueError("Preguntas repetidas")
            texts.add(text)
            if (kind, i) not in refs:
                continue
            ref = refs[kind, i]
            if kind == "nvme":
                expected = readings.delta(readings.parse(text), ref)["restante"]
            else:
                expected = inventory.calculate(inventory.values(inventory.parse(text), *ref))[
                    "resultado"
                ]
            if str(expected) != answer:
                raise ValueError("Referencia incoherente")
    return len(texts)


def fingerprint():
    digest = hashlib.sha256(intent.fingerprint().encode())
    for module in ("forms", "readings", "labels", "inventory", "stock_trial", "positions"):
        digest.update(Path(__file__).with_name(module + ".py").read_bytes())
    for name in ("I", "J"):
        digest.update(json.dumps(bank(name), ensure_ascii=False, sort_keys=True).encode())
    return digest.hexdigest()


def schedule(names=BANKS, engines=2, limit=100):
    if (
        not names
        or not set(names) <= set(BANKS)
        or len(set(names)) != len(names)
        or engines not in (1, 2)
        or not 1 <= limit <= 100
    ):
        raise ValueError("Selección inválida")
    arms = [(node, mode) for mode in MODES for node in range(engines)]
    random.Random(52).shuffle(arms)
    order = [0, 1, 3, 2] if engines == 2 else [0, 1]
    for name in names:
        batch = bank(name)
        random.Random("v52/" + name).shuffle(batch)
        for pos, case in enumerate(batch[:limit]):
            for offset in order:
                node, mode = arms[(pos + offset) % len(arms)]
                yield name, case, node, mode


def inspect_fields(name, kind, i, text, values):
    ref = references(name)[kind, i]
    if kind == "nvme":
        expected = readings.delta(readings.parse(text), ref)
        return values == dict(
            archivo=expected["archivo"],
            lectura_final=expected["final"],
            leido_ahora=expected["muestra"],
        )
    stmt = inventory.parse(text)
    target = inventory.values(stmt, *ref)
    return values == {k: target[k] for k in ("inicial", "salidas", "reservadas", "medida")}


def evaluate(name, case, mode, model, send):
    if name not in BANKS or mode not in MODES:
        raise ValueError("Condición desconocida")
    kind, i, text, answer = case
    table = kind == "prioridad" and " / " in text
    fields = kind in ("nvme", "inventario")
    base = name if name in intent.BANKS else "F"
    proposals = []

    def capture(body):
        reply = send(body)
        proposals.append(reply)
        return reply

    if mode == "intent" or not (fields or table):
        receipt = intent.evaluate(base, case, "intent", model, capture)
        row = dict(receipt, bank=name, mode=mode, changed=False)
    else:
        row = dict(bank=name, kind=kind, i=i, mode=mode, changed=True, calls=0, reads=0, ok=False)

        def request(body):
            row["calls"] += 1
            return capture(body)

        start = time.monotonic()
        stage = "fields"
        try:
            if kind == "nvme":
                stmt = readings.parse(text)
                order = readings.propose(stmt, model, request)
                data = readings.delta(stmt, order)
                values = dict(
                    archivo=data["archivo"],
                    lectura_final=data["final"],
                    leido_ahora=data["muestra"],
                )
                result = str(data["restante"])
            elif kind == "inventario":
                stmt = inventory.parse(text)
                order, measure_name = inventory.propose(stmt, model, request)
                input_data = inventory.values(stmt, order, measure_name)
                values = {k: input_data[k] for k in ("inicial", "salidas", "reservadas", "medida")}
                result = str(inventory.calculate(input_data)["resultado"])
            else:
                result = labels.lookup(text, model, request)
            stage = "result"
            row["ok"] = result == answer
        except (OSError, TimeoutError):
            stage = "transport"
        except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
            pass
        if not row["ok"]:
            row["error"] = stage
        row["seconds"] = round(time.monotonic() - start, 6)
    if fields:
        # Keep the V29 final-answer metric and audit every numeric success on both routes.
        row["number"] = row["ok"]
        if row["ok"]:
            if mode == "intent":
                values = contracts.parse(measure.answer(proposals[0]["choices"][0]))
            if not inspect_fields(name, kind, i, text, values):
                row.update(ok=False, error="coincidence")
    return row


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verifica las series de V52. La ejecución requiere puertos de prueba locales."
    )
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--ports", nargs="+", type=int)
    cli.add_argument("--banks", nargs="+", choices=BANKS, default=BANKS)
    cli.add_argument("--limit", type=int, default=100)
    a = cli.parse_args(args)
    ports = a.ports or []
    if len(ports) != len(set(ports)) or not a.model.strip():
        cli.error("Revisa el modelo y los puertos")
    try:
        plan = list(schedule(a.banks, len(ports) or 2, a.limit))
        print(
            json.dumps(
                dict(
                    huella=fingerprint(),
                    banco_completo=check(),
                    tareas=len(plan),
                    ejecutar=bool(ports),
                )
            ),
            flush=True,
        )
        if not ports:
            return 0
        engines = [LocalEngine(port, a.model) for port in ports]
        for engine in engines:
            engine.verify()
        for name, case, node, mode in plan:
            row = evaluate(name, case, mode, a.model, engines[node].send)
            print(json.dumps(dict(node=node, **row)), flush=True)
            if row.get("error") == "transport":
                return 2
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
