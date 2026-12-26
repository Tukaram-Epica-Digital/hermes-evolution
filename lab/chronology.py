"""Read a single day's events. The optional model sees only the question, never the rows."""

import argparse
import json
import re
import sys
from dataclasses import dataclass

from . import contracts
from .evaluate import LocalEngine
from .measure import answer

STATES = ("OK", "ERROR", "WARN", "INFO", "TODOS")
ORDERS = ("primero", "ultimo")
MAX_CHARS = 65536
MAX_ROWS = 1024
EVENT = re.compile(
    r"(?<![\w:.-])((?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?)[ \t]+"
    r"(OK|ERROR|WARN|INFO)[ \t]+([a-zA-Z0-9_-]{1,100})(?=$|[\s,;]|\.(?:\s|$))"
)
QUESTION_LIMIT = 800


@dataclass(frozen=True)
class Event:
    time: str
    state: str
    code: str

    def __post_init__(self):
        if not all(type(v) is str for v in (self.time, self.state, self.code)):
            raise ValueError("Campos no válidos")
        match = EVENT.fullmatch(f"{self.time} {self.state} {self.code}")
        if not match or match.groups() != (self.time, self.state, self.code):
            raise ValueError("El evento debe indicar hora, estado e identificador")


def validated(rows):
    if not 1 <= len(rows) <= MAX_ROWS or not all(type(row) is Event for row in rows):
        raise ValueError("Se necesita entre 1 y 1.024 eventos de un solo día")
    if len({len(e.time) for e in rows}) != 1:
        raise ValueError("Usa la misma precisión en todas las horas")
    return tuple(rows)


def parse(text):
    """External input is one strictly shaped row per line. Reject a partial read."""
    if type(text) is not str or len(text) > MAX_CHARS:
        raise ValueError("Entrada demasiado larga")
    rows = []
    for i, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r").strip(" \t")
        if not line:
            continue
        match = EVENT.fullmatch(line)
        if not match:
            raise ValueError(f"Formato incorrecto en la línea {i}")
        rows.append(Event(*match.groups()))
    return validated(rows)


def partition(text):
    """Adapter for the synthetic prose format. The CLI only accepts parse() input."""
    if type(text) is not str or len(text) > MAX_CHARS:
        raise ValueError("Entrada inválida")
    matches = list(EVENT.finditer(text))
    if not matches:
        raise ValueError("Faltan eventos")
    for left, right in zip(matches[:-1], matches[1:], strict=True):
        if not re.fullmatch(r"[\s,;]+", text[left.end() : right.start()]):
            raise ValueError("Se esperaba un solo bloque de eventos")
    question = (
        text[: matches[0].start()].strip(" \t\n,:;.")
        + " "
        + text[matches[-1].end() :].strip(" \t\n,:;.")
    ).strip()
    if not question or any(ch.isdigit() for ch in question):
        raise ValueError("Existe otra hora, fecha o condición numérica")
    return validated([Event(*m.groups()) for m in matches]), question


def select(rows, state, order):
    """Fixed-width 24-hour times compare lexicographically within a single day."""
    if state not in STATES or order not in ORDERS:
        raise ValueError("Falta un criterio válido")
    data = [e for e in validated(rows) if state == "TODOS" or e.state == state]
    if not data:
        raise ValueError("No hay eventos con ese estado")
    point = (min if order == "primero" else max)(e.time for e in data)
    picked = {e for e in data if e.time == point}
    if len(picked) != 1:
        raise ValueError("Empate en la hora elegida")
    return picked.pop()


def intent(question, model, send):
    """One bounded request, no row values, tool names or expected answer."""
    if not isinstance(question, str) or not question.strip() or len(question) > QUESTION_LIMIT:
        raise ValueError("Se requiere una pregunta breve")
    if EVENT.search(question) or re.search(r"\d|[\x00-\x08\x0b-\x1f]", question):
        raise ValueError("Se necesitan estado y orden sin fechas, intervalos o filas")
    choices = {"estado": STATES, "orden": ORDERS}
    schema = dict(
        type="object",
        required=list(choices),
        additionalProperties=False,
        properties={
            k: dict(type="string", enum=[*vs, "indeterminado"]) for k, vs in choices.items()
        },
    )
    guide = (
        "Clasifica esta consulta de un registro diario. Identifica el estado al que se refiere la pregunta. "
        "OK es un éxito o una operación válida, ERROR es un fallo, WARN es una advertencia, INFO es un aviso informativo. "
        "TODOS solo si se admite cualquier estado. Para lo más reciente o final usa ultimo. "
        "Para lo más antiguo, inicial o temprano usa primero. "
        "Si hay ambigüedad, negación o una condición distinta elige indeterminado. Devuelve únicamente los dos campos JSON."
    )
    body = dict(
        model=model,
        temperature=0,
        max_tokens=80,
        chat_template_kwargs={"enable_thinking": False},
        messages=[dict(role="system", content=guide), dict(role="user", content=question)],
        response_format=dict(
            type="json_schema", json_schema=dict(name="consulta", strict=True, schema=schema)
        ),
    )
    raw = send(body)
    items = raw.get("choices") if type(raw) is dict else None
    if not isinstance(items, list) or len(items) != 1 or not isinstance(items[0], dict):
        raise ValueError("La respuesta debe tener una sola opción")
    item = items[0]
    message = item.get("message")
    if (
        type(item.get("index", 0)) is not int
        or item.get("index", 0) != 0
        or not isinstance(message, dict)
        or message.get("function_call")
        or message.get("refusal")
    ):
        raise ValueError("No se recibió una clasificación")
    values = contracts.parse(answer(item))
    if (
        type(values) is not dict
        or set(values) != set(choices)
        or any(values[k] not in allowed for k, allowed in choices.items())
    ):
        raise ValueError("Estado u orden ambiguo")
    return values["estado"], values["orden"]


def main(args=None, stdin=None):
    cli = argparse.ArgumentParser(description="Filtra las filas de un día por estado y hora.")
    cli.add_argument("--estado", choices=STATES)
    cli.add_argument("--orden", choices=ORDERS)
    cli.add_argument(
        "--pregunta", help="El motor local propone el estado y el orden a partir de este texto."
    )
    cli.add_argument("--port", default=18231, type=int)
    cli.add_argument("--model", default="evolution-4b")
    a = cli.parse_args(args)
    automatic = a.pregunta is not None
    if automatic and (a.estado or a.orden) or not automatic and not (a.estado and a.orden):
        cli.error("Elige --estado con --orden o indica solo --pregunta")
    if not 1024 <= a.port <= 65535:
        cli.error("Puerto local fuera de rango")
    try:
        rows = parse((stdin or sys.stdin).read(MAX_CHARS + 1))
        if automatic:
            local = LocalEngine(a.port, a.model)
            local.verify()
            state, order = intent(a.pregunta, a.model, local.send)
        else:
            state, order = a.estado, a.orden
        chosen = select(rows, state, order)
        result = dict(
            criterio=state,
            orden=order,
            propuesto_por_modelo=automatic,
            evento=dict(hora=chosen.time, estado=chosen.state, codigo=chosen.code),
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, RecursionError) as err:
        print(f"No se pudo seleccionar un evento. {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
