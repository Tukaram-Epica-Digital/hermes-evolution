"""Interpret a text describing a past NVMe transfer using three unsigned GiB values."""

import argparse
import json
import re
import sys
from dataclasses import dataclass
from itertools import permutations

from . import contracts, measure
from .evaluate import LocalEngine

MAX_CHARS = 2048
ROLES = ("archivo", "muestra", "final")
ORDERS = tuple(" ".join(seq) for seq in permutations(ROLES))
NUMBER = re.compile(r"(?<![\w.,])[0-9]{1,9}(?=\s+GiB\b)")
UNKNOWN = "indeterminado"


@dataclass(frozen=True)
class Sample:
    masked: str
    amounts: tuple[int, int, int]

    def __post_init__(self):
        if (
            type(self.masked) is not str
            or len(self.masked) > MAX_CHARS + 6
            or any(c.isnumeric() for c in self.masked)
            or re.findall(r"\[([A-Z])\]", self.masked) != list("ABC")
            or type(self.amounts) is not tuple
            or len(self.amounts) != 3
            or any(type(n) is not int or not 0 <= n <= 999_999_999 for n in self.amounts)
        ):
            raise ValueError("Se necesitan tres cantidades enteras")


def parse(text):
    if (
        type(text) is not str
        or len(text) > MAX_CHARS
        or any(c not in "0123456789 .,¿?¡!:;\n\t\r" and not c.isalpha() for c in text)
        or re.search(r"\b(?:[GMK]B|[KMT]iB|bytes?|octetos?)\b", text, re.I)
        or re.search(r"\b(?:menos|menos\s+de|negativo|coma|aproximadamente)\s+[0-9]", text, re.I)
    ):
        raise ValueError("Revisa las unidades y el formato")
    numbers = []

    def label(match):
        if len(numbers) >= 3:
            raise ValueError("Demasiadas cifras")
        key = "ABC"[len(numbers)]
        numbers.append(int(match[0]))
        return "[" + key + "]"

    masked = NUMBER.sub(label, text)
    return Sample(masked, tuple(numbers))


def delta(sample, order):
    if type(sample) is not Sample or order not in ORDERS:
        raise ValueError("Indica el orden de los campos")
    fields = dict(zip(order.split(), sample.amounts, strict=True))
    if fields["final"] < fields["muestra"]:
        raise ValueError("Contador decreciente, reinicio o cifras de procesos distintos")
    return dict(**fields, restante=fields["final"] - fields["muestra"])


def select(question, guide, key, choices, model, send):
    """Ask only for a finite set of labels, with an explicit way to abstain."""
    schema = dict(
        type="object",
        required=[key],
        additionalProperties=False,
        properties={key: dict(type="string", enum=[*choices, UNKNOWN])},
    )
    raw = send(
        dict(
            model=model,
            temperature=0,
            max_tokens=64,
            chat_template_kwargs={"enable_thinking": False},
            messages=[dict(role="system", content=guide), dict(role="user", content=question)],
            response_format=dict(
                type="json_schema", json_schema=dict(name="lectura", strict=True, schema=schema)
            ),
        )
    )
    results = raw.get("choices") if type(raw) is dict else None
    if type(results) is not list or len(results) != 1 or type(results[0]) is not dict:
        raise ValueError("Se necesita una sola respuesta")
    answer = results[0]
    message = answer.get("message")
    if (
        type(message) is not dict
        or message.get("refusal")
        or message.get("function_call")
        or type(answer.get("index", 0)) is not int
        or answer.get("index", 0) != 0
    ):
        raise ValueError("La respuesta no corresponde a una clasificación")
    parsed = contracts.parse(measure.answer(answer))
    if type(parsed) is not dict or set(parsed) != {key} or parsed[key] not in choices:
        raise ValueError("Clasificación incompleta o desconocida")
    return parsed[key]


def propose(sample, model, send):
    if type(sample) is not Sample:
        raise ValueError("Muestra no validada")
    guide = (
        "Clasifica los tres valores de un informe de carga ya terminado. Devuelve tres palabras en el orden de los huecos [A], [B], [C]. "
        "Cada palabra se usa una vez. archivo es el tamaño del fichero, GGUF o imagen en disco. "
        "muestra es la lectura acumulada en el instante de la captura o mientras aún se cargaba. "
        "final es la lectura total medida al terminar la carga. Si se dice desde un valor hasta otro, corresponden a muestra y final respectivamente. "
        "Si falta información, es ambigua o se pide otra tarea, usa indeterminado."
    )
    return select(sample.masked, guide, "orden", ORDERS, model, send)


def main(args=None, stdin=None):
    cli = argparse.ArgumentParser(
        description="Calcula los GiB leídos desde una muestra hasta el final de la misma carga."
    )
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--orden", choices=ORDERS, help="Significado de las cifras en orden de aparición"
    )
    mode.add_argument(
        "--mostrar",
        action="store_true",
        help="Mostrar el texto con los huecos de las tres lecturas",
    )
    mode.add_argument(
        "--proponer",
        action="store_true",
        help="Pedir una interpretación al modelo local usando el texto con huecos",
    )
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--port", default=18231, type=int)
    flags = cli.parse_args(args)
    try:
        sample = parse((stdin or sys.stdin).read(MAX_CHARS + 1))
        if flags.mostrar:
            print(sample.masked)
            return 0
        order = flags.orden
        if flags.proponer:
            engine = LocalEngine(flags.port, flags.model)
            engine.verify()
            order = propose(sample, flags.model, engine.send)
        print(
            json.dumps(
                dict(
                    unidad="GiB",
                    orden=order,
                    propuesto_por_modelo=flags.proponer,
                    **delta(sample, order),
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    except (ValueError, OSError, RecursionError):
        print(
            "Revisa las tres cantidades en GiB, su orden y la continuidad del contador.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
