"""Replay a fixed multimodal document in contiguous sections using one local motor."""

import argparse
import hashlib
import json
import re
import sys
import time

import routing
from lab import vision_context as vision

ROWS = 12053
PAD = 146
PARTS = 9
LIMIT = 96
LABELS = ("NORTE", "CENTRO", "SUR")
EXPECTED = ("ORBE742", "CEDRO951", "VELA608")
PLACES = ("taller", "almacén", "puesto", "parque", "garaje", "edificio", "patio", "pabellón")
ITEMS = ("material", "cargamento", "suministro", "inventario", "pedido", "paquete", "equipo")
BEGIN = """Este es el registro de un almacén. En el registro hay exactamente tres líneas especiales. Cada línea especial comienza con CLAVE y contiene un código. Conserva los tres códigos para la pregunta final.

CLAVE NORTE = ORBE742
"""
MID = "\nCLAVE CENTRO = CEDRO951\n\n"
END = "\nCLAVE SUR = VELA608\n\n"
ASK = """Copia las tres claves del registro y añade el color de la imagen. Devuelve únicamente cuatro valores separados por barras verticales en este orden: código NORTE, código CENTRO, código SUR, color. En el último campo usa rojo, verde o azul. Omite las etiquetas y cualquier comentario."""
LOCAL = """Solo ves una parte de un registro mayor. Copia únicamente las claves visibles en esta sección. Una clave ausente se escribe como un solo guion (-). Respeta el orden NORTE, CENTRO, SUR y añade el color de la imagen al final, rojo, verde o azul. Devuelve exactamente cuatro campos separados por | sin explicaciones. Si no hay claves los tres primeros campos son -|-|-."""


def document():
    rows = [
        f"Ficha {i:06d}. El {PLACES[i % len(PLACES)]} recibe el {ITEMS[i % len(ITEMS)]} de la semana.\n"
        for i in range(ROWS)
    ]
    half = ROWS // 2
    return BEGIN + "".join(rows[:half]) + MID + "".join(rows[half:]) + " x" * PAD + END


def sections(text):
    """Preserve each line exactly once. Never cut a label in two."""
    lines = text.splitlines(keepends=True)
    if len(lines) < PARTS:
        raise ValueError("Registro incompleto")
    return [
        "".join(lines[i * len(lines) // PARTS : (i + 1) * len(lines) // PARTS])
        for i in range(PARTS)
    ]


def payload(model, text, *, whole=False):
    image = vision.payload(vision.TESTS[0], model)["messages"][0]["content"][0]
    content = [dict(type="text", text=text), image, dict(type="text", text=ASK if whole else LOCAL)]
    request = dict(
        model=model,
        max_tokens=LIMIT,
        temperature=0,
        stream=whole,
        chat_template_kwargs={"enable_thinking": False},
        messages=[dict(role="user", content=content)],
    )
    if whole:
        request.update(return_progress=True, stream_options=dict(include_usage=True))
    return request


def check_fields(answer, source):
    """Accept only literal evidence in the stated field. A missing key stays missing."""
    row = answer.split("|")
    if len(row) != 4 or row[-1] not in vision.PALETTE:
        raise ValueError("Formato o color incorrecto")
    for label, value in zip(LABELS, row[:3], strict=True):
        if value == "-":
            continue
        if not re.fullmatch(r"[A-Z]{3,8}[0-9]{3}", value):
            raise ValueError("Código incorrecto")
        if source.splitlines().count(f"CLAVE {label} = {value}") != 1:
            raise ValueError("Referencia ausente o ambigua")
    return tuple(row)


def combine(rows):
    if len(rows) != PARTS or any(len(row) != 4 for row in rows):
        raise ValueError("Faltan secciones")
    out = []
    for field in range(3):
        values = [r[field] for r in rows if r[field] != "-"]
        if len(values) != 1:
            raise ValueError("Un campo carece de respuesta única")
        out.append(values[0])
    colors = set(r[-1] for r in rows)
    if len(colors) != 1:
        raise ValueError("El color cambió entre secciones")
    return (*out, colors.pop())


def evaluate(port, model, *, gpu=False, send=routing.request, before=None, after=None):
    text = document()
    batch = sections(text)
    policy = routing.Policy(1, gpu, True, True)
    answers = []
    evidence = []
    initial = None
    for i, part in enumerate(batch):
        if before:
            before()
        route = routing.inspect(port, model, policy, send)
        if initial is None:
            initial = route
        if (route.identity, route.capacity, route.sequences) != (
            initial.identity,
            initial.capacity,
            initial.sequences,
        ):
            raise RuntimeError("Cambió el motor durante la prueba")
        body = payload(model, part)
        begin = time.monotonic()
        count = routing.check_budget(route, body, policy, send)
        response = send(port, "/v1/chat/completions", body)
        answer = routing.text_reply(response, model)
        usage = response.get("usage")
        actual = usage.get("prompt_tokens") if type(usage) is dict else None
        matched = type(actual) is int and actual == count["input_tokens"]
        if not matched:
            raise RuntimeError("Consumo de entrada diferente del previsto")
        try:
            fields = check_fields(answer, part)
        except ValueError:
            fields = None
        if fields is not None:
            answers.append(fields)
        row = dict(
            section=i + 1,
            tokens=actual,
            seconds=round(time.monotonic() - begin, 3),
            valid=fields is not None,
            present=[v != "-" for v in fields[:3]] if fields else None,
            color=fields is not None and fields[-1] == vision.TESTS[0].colors[-1],
        )
        evidence.append(row)
        if after:
            after(row)
    try:
        result = combine(answers)
    except ValueError:
        result = None
    return dict(
        blocks=evidence,
        combined=result is not None,
        correct=result == (*EXPECTED, vision.TESTS[0].colors[-1]),
        total_tokens=sum(x["tokens"] for x in evidence),
        seconds=round(sum(x["seconds"] for x in evidence), 3),
    )


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Prueba de localización de referencias en nueve secciones."
    )
    cli.add_argument("--run", action="store_true")
    cli.add_argument("--model")
    cli.add_argument("--port", default=18231, type=int)
    cli.add_argument("--require-gpu", action="store_true")
    a = cli.parse_args(args)
    if not 1024 <= a.port <= 65535 or (a.run and not (a.model and a.model.strip())):
        cli.error("Puerto o modelo incorrecto")
    doc = document()
    meta = dict(
        offline=not a.run,
        sections=PARTS,
        records=ROWS,
        document=hashlib.sha256(doc.encode()).hexdigest(),
    )
    if not a.run:
        print(json.dumps(meta))
        return 0
    try:
        data = evaluate(a.port, a.model, gpu=a.require_gpu)
    except (
        OSError,
        ValueError,
        TypeError,
        AttributeError,
        IndexError,
        KeyError,
        RuntimeError,
        RecursionError,
    ):
        print("No se pudo completar la comprobación en el motor local.", file=sys.stderr)
        return 2
    print(json.dumps({**meta, **data}))
    return 0 if data["correct"] else 3


if __name__ == "__main__":
    sys.exit(main())
