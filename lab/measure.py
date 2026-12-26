"""Run one case and score the *first* response. Only synthetic records and inert tools."""

import hashlib
import json
import math
import re
import statistics
import time
from pathlib import Path

from . import cases
from .contracts import FIELDS, extraction, literal, parse, requested, resolve

MODES = ("control", "precision", "contracts")
BANKS = ("v4", "v25", "A", "B")
NUMERIC = re.compile(
    r"\b(?:python|calcula|suma|total|descuento|descuentan|multiplica|divide|promedio|porcentaje)\b",
    re.I,
)


def fingerprint():
    digest = hashlib.sha256()
    for file in ("cases.py", "contracts.py", "measure.py"):
        digest.update(Path(__file__).with_name(file).read_bytes())
    for name in BANKS:
        digest.update(json.dumps(cases.bank(name), sort_keys=True, ensure_ascii=False).encode())
    return digest.hexdigest()


def prepare(kind, prompt, mode, model):
    """Prepare a request without passing case ID, expected answer or source record."""
    if mode not in MODES:
        raise ValueError("Perfil desconocido")
    body = dict(
        model=model,
        messages=[dict(role="user", content=prompt)],
        temperature=0,
        max_tokens=160,
        chat_template_kwargs={"enable_thinking": False},
    )
    if kind == "tool":
        body.update(tools=[cases.TOOL], tool_choice="auto")
        return body, False
    typed = mode == "contracts" and kind in FIELDS and (kind != "estado" or "/slots" in prompt)
    if typed:
        schema, instruction = extraction(kind)
    else:
        schema = cases.response_schema(kind)
        instruction = "Responde en JSON. En el campo valor escribe solo el resultado como texto plano, sin Markdown ni explicación."
        if kind == "json":
            instruction = (
                "Extrae los campos del texto original. Conserva los separadores solo si forman parte del valor del campo. Respeta el tipo de cada dato y no añadas texto."
                if mode != "control"
                and re.search(r"\b(?:extrae|extract|campos|claves|fields)\b", prompt, re.I)
                else ""
            )
        if mode != "control" and NUMERIC.search(prompt):
            body.update(max_tokens=1536, chat_template_kwargs={"enable_thinking": True})
    if instruction:
        body["messages"].insert(0, dict(role="system", content=instruction))
    body["response_format"] = dict(
        type="json_schema", json_schema=dict(name="respuesta", strict=True, schema=schema)
    )
    return body, typed


def answer(choice):
    message = choice["message"]
    if (
        choice.get("finish_reason") != "stop"
        or message.get("tool_calls")
        or message.get("role") != "assistant"
        or not isinstance(message.get("content"), str)
    ):
        raise ValueError("Salida incompleta")
    return message["content"].strip()


def evaluate(name, case, mode, model, send):
    kind, i, prompt, expected = case
    row = dict(bank=name, kind=kind, i=i, mode=mode, ok=False, calls=0, reads=0)
    body, typed = prepare(kind, prompt, mode, model)
    row["typed"] = typed
    start = time.monotonic()

    def call():
        row["calls"] += 1
        return send(body)["choices"][0]

    stage = "response"
    try:
        choice = call()
        if kind == "tool":
            stage = "tool"
            key = requested(choice, "fixture", str(i))
            # The inert lookup is authorized only for this test record. A wrong ID fails.
            if key.invoice != expected:
                raise ValueError("Identificador incorrecto")
            amount = cases.balance(name, i)
            result = dict(role="tool", tool_call_id=key.call, content=json.dumps({"saldo": amount}))
            row["reads"] = 1
            if mode == "contracts":
                value = literal(key, dict(identity=key, message=result), {expected})
            else:
                body["messages"].extend((choice["message"], result))
                stage = "delivery"
                value = answer(call())
            row["ok"] = value == str(amount)
        else:
            stage = "format"
            value = parse(answer(choice))
            if typed:
                stage = "fields"
                value = resolve(kind, value)
            elif kind == "json":
                if type(value) is not dict or type(value.get("numero")) is not int:
                    raise ValueError("Se necesita un objeto con número entero")
            else:
                if (
                    type(value) is not dict
                    or set(value) != {"valor"}
                    or not isinstance(value["valor"], str)
                ):
                    raise ValueError("Respuesta inválida")
                value = value["valor"]
            stage = "result"
            row["ok"] = value == expected
    except (OSError, TimeoutError):
        stage = "transport"
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        pass
    if not row["ok"]:
        row["error"] = stage
    row["seconds"] = round(time.monotonic() - start, 6)
    return row


def summary(rows):
    if not rows:
        raise ValueError("Serie vacía")
    times = sorted(row["seconds"] for row in rows)
    if not all(math.isfinite(x) and x >= 0 for x in times):
        raise ValueError("Tiempo inválido")
    correct = sum(r["ok"] for r in rows)
    tools = sum(r["kind"] == "tool" and r["ok"] and r["reads"] == 1 for r in rows)
    return dict(
        n=len(rows),
        correct=correct,
        tools=tools,
        calls=sum(r["calls"] for r in rows),
        errors=sum(r.get("error") == "transport" for r in rows),
        median=round(statistics.median(times), 4),
        p95=round(times[math.ceil(0.95 * len(times)) - 1], 4),
        cost=round(sum(times) / correct, 4) if correct else None,
    )
