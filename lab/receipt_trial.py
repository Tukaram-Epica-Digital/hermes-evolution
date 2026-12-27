"""V64. Compare two real routes on synthetic tasks after freezing the offline reader."""

import argparse
import collections
import hashlib
import json
import random
import sys
import time
from functools import lru_cache
from pathlib import Path

from . import contracts, evidence, intent, measure, positions, receipt_cases, receipts
from .evaluate import LocalEngine

BANKS = ("K", "L")
MODES = ("intent", "receipts")
NUMERIC = ("inventario", "nvme")
READER_SHA = "705d00769a2d7e65513b9d22b32c47e6c8b1f5ee789e76c1f550f8017ad16b19"


def bank(name):
    return receipt_cases.make(name)[0]


@lru_cache(maxsize=2)
def references(name):
    """For grading only."""
    return receipt_cases.make(name)[1]


def fingerprint():
    digest = hashlib.sha256(positions.fingerprint().encode())
    for module in ("receipt_cases", "receipts", "receipt_trial"):
        digest.update(Path(__file__).with_name(module + ".py").read_bytes())
    for name in BANKS:
        digest.update(json.dumps(bank(name), ensure_ascii=False, sort_keys=True).encode())
        for key, values in sorted(references(name).items()):
            digest.update(json.dumps([key, values], ensure_ascii=False, sort_keys=True).encode())
    return digest.hexdigest()


def check():
    if hashlib.sha256(Path(receipts.__file__).read_bytes()).hexdigest() != READER_SHA:
        raise ValueError("Ha cambiado el lector")
    positions.check()
    texts = {c[2] for key in positions.BANKS for c in positions.bank(key)}
    total = 0
    for name in BANKS:
        cases = bank(name)
        summary = collections.Counter(kind for kind, *_ in cases)
        keys = {(kind, i) for kind, i, *_ in cases}
        if len(summary) != 10 or set(summary.values()) != {10} or len(keys) != 100:
            raise ValueError("Banco incompleto")
        for kind, i, text, want in cases:
            if text in texts:
                raise ValueError("Preguntas repetidas")
            texts.add(text)
            total += 1
            if kind in NUMERIC:
                shape, _ = evidence.fields(kind, text)
                if evidence.checked(kind, text, references(name)[kind, i], shape) != want:
                    raise ValueError("Campos incoherentes")
            if kind == "prioridad":
                label = references(name)[kind, i]["estado"]
                if text.partition(". ")[0].split(" / ").count(f"{want} {label}") != 1:
                    raise ValueError("Etiqueta incoherente")
    return total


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
    random.Random(64).shuffle(arms)
    order = [0, 1, 3, 2] if engines == 2 else [0, 1]
    for name in names:
        batch = bank(name)
        random.Random("v64/" + name).shuffle(batch)
        for pos, case in enumerate(batch[:limit]):
            for offset in order:
                node, mode = arms[(pos + offset) % len(arms)]
                yield name, case, node, mode


def try_local(kind, text):
    if kind in receipts.TYPES:
        try:
            return receipts.resolve(kind, text)
        except ValueError:
            pass
    return None


def fields(answer):
    row = answer.campos
    if answer.tipo == "nvme":
        return dict(archivo=row["archivo"], lectura_final=row["final"], leido_ahora=row["muestra"])
    if answer.tipo == "inventario":
        return {key: row[key] for key in ("inicial", "salidas", "reservadas", "medida")}
    if answer.tipo == "prioridad":
        return dict(estado=row["estado"])
    raise ValueError("Tipo de respuesta desconocido")


def evaluate(name, case, mode, model, send):
    if name not in BANKS or mode not in MODES:
        raise ValueError("Condición desconocida")
    kind, i, text, want = case
    replies = []

    def capture(body):
        reply = send(body)
        replies.append(reply)
        return reply

    # Route selection has only the family and text. It cannot consult the answer key.
    start = time.monotonic_ns()
    result = try_local(kind, text) if mode == "receipts" else None
    if result is None:
        # F selects the same inert balance series as V52 for synthetic tool requests.
        row = intent.evaluate("F", case, "intent", model, capture)
    else:
        row = dict(kind=kind, i=i, calls=0, reads=0, ok=result.resultado == want)
        if not row["ok"]:
            row["error"] = "result"
    row.update(
        seconds=round((time.monotonic_ns() - start) / 1e9, 9),
        bank=name,
        mode=mode,
        local=result is not None,
    )
    if row["ok"] and (kind in NUMERIC or result is not None):
        got = (
            fields(result)
            if result is not None
            else contracts.parse(measure.answer(replies[0]["choices"][0]))
        )
        if got != references(name)[kind, i]:
            row.update(ok=False, error="coincidence")
    return row


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verifica las series de V64 sin red o compara rutas en uno o dos motores de prueba locales."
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
