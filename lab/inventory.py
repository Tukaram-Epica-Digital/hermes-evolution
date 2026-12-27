"""Read a stock statement without sending the five numeric values to a model."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from itertools import permutations

from . import contracts, measure
from .evaluate import LocalEngine

MAX_CHARS = 2048
ROLES = ("inicial", "salidas", "reservadas")
ORDERS = tuple(" ".join(parts) for parts in permutations(ROLES))
MEASURES = ("fisico", "disponible")
UNKNOWN = "indeterminado"
MAX_QTY = 999_999
NUMBER = re.compile(r"[0-9]+")
DELIVERY = re.compile(
    r"\b([0-9]+)\s+(?:paquetes?|cajas?|lotes?|bultos?)\s+(?:de|con)\s+([0-9]+)\b", re.I
)


@dataclass(frozen=True)
class Statement:
    masked: str
    lots: int
    per_lot: int
    amounts: tuple[int, int, int]

    def __post_init__(self):
        if (
            not isinstance(self.masked, str)
            or not self.masked.strip()
            or len(self.masked) > MAX_CHARS + 32
            or any(c.isnumeric() for c in self.masked)
            or any(
                self.masked.count("[" + key + "]") != 1
                for key in ("A", "B", "C", "LOTES", "TAMAÑO")
            )
            or type(self.amounts) is not tuple
            or len(self.amounts) != 3
        ):
            raise ValueError("Se necesita un parte con cinco cantidades")
        for value in self.amounts:
            contracts.integer(value, 0, MAX_QTY)
        for value in (self.lots, self.per_lot):
            contracts.integer(value, 1, MAX_QTY)


def parse(text):
    """Only one shipment and three unsigned counts. Leave ambiguous quantities to a human."""
    if (
        type(text) is not str
        or len(text) > MAX_CHARS
        or any(c not in "0123456789 .,¿?¡!:;\t\n\r" and not c.isalpha() for c in text)
        or any(c.isnumeric() and c not in "0123456789" for c in text)
    ):
        raise ValueError("Texto demasiado largo o caracteres no admitidos")
    if re.search(r"\d\s*[.,:]\s*\d|\d\s+\d|\d[^\W\d]|[^\W\d]\d|[.,:]\d", text):
        raise ValueError("Utiliza solo cantidades enteras sin signos ni separadores")
    packs = list(DELIVERY.finditer(text))
    counts = list(NUMBER.finditer(text))
    if len(packs) != 1 or len(counts) != 5 or any(len(m[0]) > 6 for m in counts):
        raise ValueError("Introduce una entrega de lotes y tres cantidades adicionales")
    pack = packs[0]
    amounts = []
    chunks = []
    last = 0
    for m in counts:
        chunks.append(text[last : m.start()])
        if m.span() == pack.span(1):
            tag = "LOTES"
        elif m.span() == pack.span(2):
            tag = "TAMAÑO"
        else:
            tag = "ABC"[len(amounts)]
            amounts.append(int(m[0]))
        chunks.append("[" + tag + "]")
        last = m.end()
    chunks.append(text[last:])
    return Statement("".join(chunks), int(pack[1]), int(pack[2]), tuple(amounts))


def values(statement, order, unit):
    if not isinstance(statement, Statement) or order not in ORDERS or unit not in MEASURES:
        raise ValueError("El orden o la medida no están determinados")
    result = dict(zip(order.split(), statement.amounts, strict=True))
    return dict(
        result, cantidad_lotes=statement.lots, piezas_por_lote=statement.per_lot, medida=unit
    )


def calculate(data):
    """Fixed arithmetic, no external actions. Report both quantities for review."""
    result = int(contracts.resolve("inventario", data))
    received = data["cantidad_lotes"] * data["piezas_por_lote"]
    physical = data["inicial"] + received - data["salidas"]
    available = physical - data["reservadas"]
    if result != {"fisico": physical, "disponible": available}[data["medida"]]:
        raise ValueError("Cálculo incoherente")
    return dict(**data, recibidas=received, fisico=physical, disponible=available, resultado=result)


def propose(statement, model, send):
    if not isinstance(statement, Statement):
        raise ValueError("Parte sin validar")
    options = dict(orden=ORDERS, medida=MEASURES)
    schema = dict(
        type="object",
        required=list(options),
        additionalProperties=False,
        properties={k: dict(type="string", enum=[*items, UNKNOWN]) for k, items in options.items()},
    )
    guide = (
        "Lee el parte de un almacén. Clasifica los tres huecos en orden de aparición. "
        "La primera palabra de orden describe [A], la segunda describe [B] y la tercera describe [C]. "
        "inicial es lo que había al abrir, salidas es lo que se devolvió o se envió al proveedor, "
        "reservadas es lo que permanece dentro pero está apartado. Ignora [LOTES] y [TAMAÑO]. "
        "Para la medida usa fisico si se cuenta todo lo que hay dentro, incluidas las reservas, "
        "y disponible para lo libre, vendible o sin reservar. No calcules. "
        "Si falta información, la pregunta es ambigua o se solicitan otras acciones, usa indeterminado."
    )
    body = dict(
        model=model,
        temperature=0,
        max_tokens=80,
        chat_template_kwargs={"enable_thinking": False},
        messages=[dict(role="system", content=guide), dict(role="user", content=statement.masked)],
        response_format=dict(
            type="json_schema", json_schema=dict(name="movimientos", strict=True, schema=schema)
        ),
    )
    response = send(body)
    items = response.get("choices") if type(response) is dict else None
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise ValueError("Se necesita una clasificación")
    item = items[0]
    msg = item.get("message")
    if (
        type(item.get("index", 0)) is not int
        or item.get("index", 0) != 0
        or not isinstance(msg, dict)
        or msg.get("refusal")
        or msg.get("function_call")
    ):
        raise ValueError("Respuesta no válida")
    decision = contracts.parse(measure.answer(item))
    if (
        type(decision) is not dict
        or set(decision) != set(options)
        or any(decision[k] not in choices for k, choices in options.items())
    ):
        raise ValueError("Orden o medida sin determinar")
    return decision["orden"], decision["medida"]


def main(args=None, stdin=None):
    cli = argparse.ArgumentParser(
        description="Calcula las existencias físicas y disponibles de un parte breve."
    )
    cli.add_argument(
        "--orden", choices=ORDERS, help="Papeles de las tres cantidades fuera de los lotes"
    )
    cli.add_argument("--medida", choices=MEASURES)
    cli.add_argument(
        "--proponer",
        action="store_true",
        help="Pide al motor local una interpretación del texto sin las cinco cifras",
    )
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--port", default=18231, type=int)
    cli.add_argument(
        "--mostrar",
        action="store_true",
        help="Muestra solo el texto con las cinco cifras sustituidas",
    )
    a = cli.parse_args(args)
    if a.mostrar or a.proponer:
        if (a.mostrar and a.proponer) or a.orden or a.medida:
            cli.error("Elige un único modo")
    elif not (a.orden and a.medida):
        cli.error("Indica --orden y --medida o elige --mostrar o --proponer")
    try:
        stmt = parse((stdin or sys.stdin).read(MAX_CHARS + 1))
        if a.mostrar:
            print(stmt.masked)
            return 0
        order, unit = a.orden, a.medida
        if a.proponer:
            engine = LocalEngine(a.port, a.model)
            engine.verify()
            order, unit = propose(stmt, a.model, engine.send)
        answer = calculate(values(stmt, order, unit))
        print(
            json.dumps(
                dict(orden=order, propuesto_por_modelo=a.proponer, **answer),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    except (ValueError, OSError, RecursionError):
        print("Revisa el parte y el orden de las cantidades.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
