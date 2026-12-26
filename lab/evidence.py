"""V27. Select evidence from the source instead of transcribing or sorting free text."""

import hashlib
import json
import random
import re
import time
from collections import Counter
from pathlib import Path

from . import contracts as c
from . import measure as baseline
from . import transfer

BANKS = (*baseline.BANKS, "C", "D")
MODES = ("contracts", "evidence")
EVENT = re.compile(
    r"(?<![\d:])([01]\d|2[0-3]):([0-5]\d)\s+(OK|ERROR|WARN|INFO)\s+([A-Za-z0-9_-]{1,100})\b"
)
DOCUMENT = re.compile(r"\b([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*)/(\d{1,12})\b")
PACK = re.compile(r"\b(\d+)\s+(?:paquetes?|cajas?|lotes?|bultos?)\s+(?:de|con)\s+(\d+)\b", re.I)
AMOUNT = re.compile(r"(?<!\w)\d{1,10}(?!\w)")


def bank(name):
    return transfer.bank(name) if name in ("C", "D") else baseline.cases.bank(name)


def fingerprint():
    digest = hashlib.sha256(baseline.fingerprint().encode())
    for module in ("transfer.py", "evidence.py"):
        digest.update(Path(__file__).with_name(module).read_bytes())
    for name in BANKS:
        digest.update(json.dumps(bank(name), ensure_ascii=False, sort_keys=True).encode())
    return digest.hexdigest()


def schedule(names=BANKS, engines=2, limit=100):
    arms = [(node, mode) for mode in MODES for node in range(engines)]
    random.Random(27).shuffle(arms)
    order = [0, 1, 3, 2] if len(arms) == 4 else list(range(len(arms)))
    for name in names:
        batch = bank(name)
        random.Random("v27/" + name).shuffle(batch)
        for pos, item in enumerate(batch[:limit]):
            for k in order:
                node, mode = arms[(k + pos) % len(arms)]
                yield name, item, node, mode


def schema(options):
    fields = {}
    for name, values in options.items():
        choices = sorted(set(values))
        if not choices or len(choices) > 100:
            raise ValueError("Selección vacía o demasiado amplia")
        fields[name] = {"type": "integer" if type(choices[0]) is int else "string", "enum": choices}
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def events(text):
    return [(int(h) * 60 + int(m), kind, ref) for h, m, kind, ref in EVENT.findall(text)]


def documents(text):
    return {f"{s}/{n}": dict(serie=s, numero=int(n)) for s, n in DOCUMENT.findall(text)}


def stock(text):
    found = PACK.findall(text)
    if len(found) != 1:
        raise ValueError("Se necesita una sola entrada de lotes")
    other = [int(n) for n in AMOUNT.findall(PACK.sub(" ", text))]
    if len(other) != 3:
        raise ValueError("Se requieren tres movimientos adicionales")
    return (*map(int, found[0]), other)


def fields(kind, text):
    if kind == "log":
        opts = dict(tipo=[k for _, k, _ in events(text)], orden=["primero", "ultimo"])
        note = "Indica qué eventos solicita la pregunta y si busca el primero o el último en el tiempo. OK significa válido, ERROR significa fallido. El más reciente es el último y el más temprano el primero. El programa ordenará las horas. Ignora el orden de las filas."
    elif kind == "json":
        opts = dict(documento=documents(text).keys())
        note = "Selecciona la referencia completa del documento que sigue vigente. Rechaza los anulados o cancelados. Copia la referencia tal como aparece, incluidos ceros y guiones."
    elif kind == "inventario":
        _, _, items = stock(text)
        opts = dict(inicial=items, salidas=items, reservadas=items, medida=("fisico", "disponible"))
        note = "El programa ya sabe cuántas cajas llegaron y su contenido. Copia únicamente las otras cantidades, sin calcular. Inicial es lo que ya había, salidas son devoluciones al proveedor y reservadas son unidades apartadas que siguen dentro. Cuenta cada cantidad una vez. Si se piden todas las existencias físicas usa fisico. Si se pide el stock libre tras descontar las reservadas usa disponible."
    elif kind == "nvme":
        values = [int(n) for n in AMOUNT.findall(text)]
        if len(values) != 3:
            raise ValueError("Se necesitan tres contadores en GiB")
        opts = dict(archivo=values, lectura_final=values, leido_ahora=values)
        note = "Copia cada dato una vez. Archivo es el tamaño lógico, lectura_final son los GiB observados al terminar, leido_ahora es el contador intermedio. Conserva los números sin restar."
    else:
        raise ValueError("Operación desconocida")
    return schema(opts), "Selecciona los datos de la fuente en JSON. " + note


def checked(kind, text, values, shape):
    if type(values) is not dict or set(values) != set(shape["properties"]):
        raise ValueError("Campos ausentes o adicionales")
    for name, prop in shape["properties"].items():
        if type(values[name]) is not type(prop["enum"][0]) or values[name] not in prop["enum"]:
            raise ValueError("Valor sin respaldo en la fuente")
    if kind == "log":
        selected = [(t, ref) for t, k, ref in events(text) if k == values["tipo"]]
        bound = (min if values["orden"] == "primero" else max)(t for t, _ in selected)
        answers = {ref for t, ref in selected if t == bound}
        if len(answers) != 1:
            raise ValueError("La hora no identifica un evento único")
        return answers.pop()
    if kind == "json":
        return documents(text)[values["documento"]]
    if kind == "inventario":
        lots, pieces, extras = stock(text)
        if Counter(extras) != Counter(values[k] for k in ("inicial", "salidas", "reservadas")):
            raise ValueError("Se han reutilizado cantidades")
        return c.resolve(kind, dict(values, cantidad_lotes=lots, piezas_por_lote=pieces))
    if kind == "nvme":
        if Counter(map(int, AMOUNT.findall(text))) != Counter(values.values()):
            raise ValueError("Se han reutilizado cantidades")
        return c.resolve(kind, {k: values[k] for k in c.FIELDS["nvme"]})
    raise ValueError("Operación desconocida")


def evaluate(name, case, mode, model, send):
    if mode not in MODES or name not in BANKS:
        raise ValueError("Condición desconocida")
    kind, i, text, expected = case
    # C and D reuse the inert balance series of B. The ID still comes from a new question.
    if (
        mode == "contracts"
        or kind not in ("inventario", "log", "nvme", "json")
        or (kind == "json" and not documents(text))
    ):
        source = "B" if name in ("C", "D") else name
        row = baseline.evaluate(source, case, "contracts", model, send)
        return dict(row, bank=name, mode=mode, evidence=False)
    row = dict(
        bank=name, kind=kind, i=i, mode=mode, typed=True, evidence=True, ok=False, calls=0, reads=0
    )
    start = time.monotonic()
    stage = "source"
    try:
        shape, note = fields(kind, text)
        body = dict(
            model=model,
            temperature=0,
            max_tokens=160,
            chat_template_kwargs={"enable_thinking": False},
            messages=[dict(role="system", content=note), dict(role="user", content=text)],
            response_format=dict(
                type="json_schema", json_schema=dict(name="fuente", strict=True, schema=shape)
            ),
        )
        row["calls"] = 1
        stage = "response"
        response = send(body)
        choices = response["choices"]
        if len(choices) != 1:
            raise ValueError("Varias respuestas")
        output = baseline.answer(choices[0])
        stage = "fields"
        actual = checked(kind, text, c.parse(output), shape)
        stage = "result"
        row["ok"] = actual == expected
    except (OSError, TimeoutError):
        stage = "transport"
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        pass
    if not row["ok"]:
        row["error"] = stage
    row["seconds"] = round(time.monotonic() - start, 6)
    return row
