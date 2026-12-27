"""V44. Compare extracting literal counts and assigning roles to their positions."""

import argparse
import hashlib
import json
import random
import re
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from . import contracts, evidence, intent, inventory, measure
from .evaluate import LocalEngine

MODES = ("evidence", "positions")
SETS = ("v25", "A", "B", "C", "D", "E", "F", "G", "H")
KNOWN = {
    # Textual order of the three counts in the previously published tests.
    "v25": ("inicial salidas reservadas", None),
    "A": ("inicial salidas reservadas", 0),
    "B": ("reservadas inicial salidas", 1),
    "C": ("salidas inicial reservadas", 1),
    "D": ("inicial reservadas salidas", 0),
    "E": ("inicial salidas reservadas", 0),
    "F": ("reservadas inicial salidas", 1),
}


@dataclass(frozen=True)
class Case:
    group: str
    i: int
    text: str
    order: str
    measure: str
    roles: tuple[int, int, int]
    expected: str


def known(group):
    order, free = KNOWN[group]
    for kind, i, text, answer in intent.bank(group):
        if kind != "inventario":
            continue
        take = "disponible" if i % 2 == free else "fisico"
        # Separate reference parsing for these seven fixed series.
        raw = re.findall(r"\b\d+\b", text)
        if len(raw) != 5:
            raise ValueError("Revisar el parte original")
        pos = {"v25": 0, "A": 1, "B": 2, "C": 3, "D": 0, "E": 1, "F": 3}[group]
        pair = raw[pos : pos + 2]
        facts = dict(zip(order.split(), map(int, raw[:pos] + raw[pos + 2 :]), strict=True))
        init, loss, held = roles = tuple(facts[k] for k in inventory.ROLES)
        total = init + sum([int(pair[1])] * int(pair[0])) - loss
        if str(total - (held if take == "disponible" else 0)) != answer:
            raise ValueError("Revisar la referencia anterior")
        yield Case(group, i, text, order, take, roles, answer)


def new(group):
    if group not in ("G", "H"):
        raise ValueError("Serie desconocida")
    rng = random.Random("almacen/44/" + group)
    for k, order in enumerate(inventory.ORDERS):
        for slot in range(4):
            i = k * 4 + slot
            initial, lots, per = rng.randrange(45, 180), rng.randrange(2, 17), rng.randrange(6, 23)
            returned = 0 if i % 8 == 0 else rng.randrange(1, initial // 2)
            held = returned if i % 4 == 1 else rng.randrange(0, 20)
            available = (i + k + (group == "G")) % 2 == 0
            if group == "G":
                paragraphs = dict(
                    inicial=f"Al abrir se contaron {initial} unidades.",
                    salidas=f"Por defectos, {returned} unidades salieron del almacén de vuelta al proveedor.",
                    reservadas=f"Quedaron {held} unidades apartadas en los estantes para pedidos pendientes.",
                )
                pack = f"Recepción de {lots} cajas con {per} unidades por caja."
                question = (
                    "¿Cuántas quedan disponibles para otros pedidos?"
                    if available
                    else "¿Qué cantidad física hay al cierre, sumando también lo apartado?"
                )
            else:
                paragraphs = dict(
                    inicial=f"El recuento al empezar el día fue de {initial} tornillos.",
                    salidas=f"Se devolvieron al fabricante {returned} tornillos.",
                    reservadas=f"Tenemos una reserva de {held} tornillos que aún no han salido.",
                )
                pack = f"Se incorporaron {lots} lotes de {per} tornillos."
                question = (
                    "Calcula las existencias que se pueden vender sin usar las reservas."
                    if available
                    else "Cuenta lo presente en el almacén, hasta lo reservado."
                )
            data = [paragraphs[r] for r in order.split()]
            data.insert(slot, pack)
            fact = initial + sum(per for _ in range(lots)) - returned - (held if available else 0)
            yield Case(
                group,
                i,
                " ".join([*data, question]),
                order,
                "disponible" if available else "fisico",
                (initial, returned, held),
                str(fact),
            )


def cases():
    rows = [case for group in SETS for case in (known(group) if group in KNOWN else new(group))]
    if len(rows) != 118 or len({c.text for c in rows}) != 118:
        raise ValueError("Faltan casos distintos")
    for case in rows:
        stmt = inventory.parse(case.text)
        values = inventory.values(stmt, case.order, case.measure)
        if (
            tuple(values[k] for k in inventory.ROLES) != case.roles
            or contracts.resolve("inventario", values) != case.expected
        ):
            raise ValueError("La lectura de origen difiere de la referencia")
    return rows


def fingerprint():
    digest = hashlib.sha256(intent.fingerprint().encode())
    for module in ("inventory.py", "stock_trial.py"):
        digest.update(Path(__file__).with_name(module).read_bytes())
    digest.update(json.dumps([asdict(r) for r in cases()], sort_keys=True).encode())
    return digest.hexdigest()


def schedule(engines=2):
    if engines not in (1, 2):
        raise ValueError("Se necesita uno o dos motores")
    rows = cases()
    random.Random(44).shuffle(rows)
    arms = [(n, m) for n in range(engines) for m in MODES]
    order = (0, 1, 3, 2) if engines == 2 else (0, 1)
    for i, case in enumerate(rows):
        for j in order:
            node, mode = arms[(i + j) % len(arms)]
            yield case, node, mode


def evaluate(case, mode, model, send):
    if mode not in MODES:
        raise ValueError("Perfil desconocido")
    row = dict(group=case.group, i=case.i, mode=mode, ok=False, number=False, calls=0)
    saved = None

    def capture(body):
        nonlocal saved
        if row["calls"]:
            raise ValueError("Petición duplicada")
        row["calls"] += 1
        saved = send(body)
        return saved

    stage = "source"
    started = time.monotonic()
    try:
        if mode == "evidence":
            # Use the frozen V27 code verbatim. It needs one supported group name.
            raw = ("inventario", case.i, case.text, case.expected)
            base = evidence.evaluate("C", raw, "evidence", model, capture)
            row["seconds"] = base["seconds"]
            if base.get("error") == "transport":
                raise OSError("Transporte")
            stage = "response"
            if saved is None or len(saved["choices"]) != 1:
                raise ValueError("Sin opción única")
            decision = contracts.parse(measure.answer(saved["choices"][0]))
            stage = "fields"
            shape, _ = evidence.fields("inventario", case.text)
            props = shape["properties"]
            if (
                isinstance(decision, dict)
                and set(decision) == set(props)
                and all(
                    type(decision[k]) is int and decision[k] in props[k]["enum"]
                    for k in inventory.ROLES
                )
                and decision["medida"] in inventory.MEASURES
            ):
                if Counter(decision[k] for k in inventory.ROLES) != Counter(
                    evidence.stock(case.text)[2]
                ):
                    stage = "reuse"
            actual = evidence.checked("inventario", case.text, decision, shape)
            if bool(base["ok"]) != (actual == case.expected):
                raise RuntimeError("Medición de control inconsistente")
        else:
            statement = inventory.parse(case.text)
            stage = "decision"
            order, unit = inventory.propose(statement, model, capture)
            decision = inventory.values(statement, order, unit)
            stage = "fields"
            actual = contracts.resolve("inventario", decision)
        row["number"] = actual == case.expected
        fields = tuple(decision[k] for k in inventory.ROLES)
        row["ok"] = row["number"] and fields == case.roles and decision["medida"] == case.measure
        if not row["ok"]:
            stage = (
                "roles"
                if fields != case.roles
                else "measure"
                if decision["medida"] != case.measure
                else "number"
            )
    except (OSError, TimeoutError):
        stage = "transport"
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        pass
    if not row["ok"]:
        row["error"] = stage
    if "seconds" not in row:
        row["seconds"] = round(time.monotonic() - started, 6)
    return row


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Ensayo de inventario sin herramientas ni acceso a datos de negocio."
    )
    cli.add_argument("--ports", nargs="+", type=int)
    cli.add_argument("--model")
    cli.add_argument("--limit", type=int, default=118, help="Partes para cada método y motor")
    a = cli.parse_args(args)
    ports = a.ports or []
    if (
        not 1 <= a.limit <= 118
        or bool(ports) != bool(a.model)
        or len(ports) > 2
        or len(set(ports)) != len(ports)
    ):
        cli.error("Revisa --limit, --model y los puertos locales")
    plan = list(schedule(len(ports) or 2))
    about = dict(
        sha256=fingerprint(),
        casos=a.limit,
        solicitudes=a.limit * 2 * (len(ports) or 2),
        ejecutar=bool(ports),
    )
    print(json.dumps(about), flush=True)
    if not ports:
        return 0
    try:
        engines = [LocalEngine(p, a.model) for p in ports]
        for engine in engines:
            engine.verify()
        for case, node, mode in plan[: about["solicitudes"]]:
            row = evaluate(case, mode, a.model, engines[node].send)
            print(json.dumps(dict(node=node, **row)), flush=True)
            if row.get("error") == "transport":
                return 2
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
