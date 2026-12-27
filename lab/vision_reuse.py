"""Follow the same visual input across adjacent turns and across a different task."""

import argparse
import hashlib
import http.client
import json
import sys
import time

import routing

from . import vision_context as vision
from . import vision_sections as source

PLAN = ("largo", "medio", "corto")
STEPS = ("leer", "repetir", "centro", "cambiar", "volver")
ASK_ONE = "Busca la línea CLAVE CENTRO en la parte central del registro. Copia solo el código que aparece después del signo igual en esa línea, sin la etiqueta ni comentarios."
CHAT = "/v1/chat/completions"
MAX_LINE = 1024 * 1024
MAX_STREAM = 16 * MAX_LINE


def document(size):
    if size not in PLAN:
        raise ValueError("Serie desconocida")
    if size == "largo":
        return source.document()
    base = source.document()
    lines = [line for line in base.splitlines(keepends=True) if line.startswith("Ficha ")]
    rows = 1624 if size == "corto" else 6000
    pre = "" if size == "corto" else "Serie intermedia de prueba.\n"
    pad = " x" * 140 if size == "corto" else ""
    return "".join(
        (
            pre,
            source.BEGIN,
            *lines[: rows // 2],
            source.MID,
            *lines[rows // 2 : rows],
            pad,
            source.END,
        )
    )


def turn(size, step, model):
    """Fixed synthetic documents and solid color images. Never use a user's conversation."""
    if size not in PLAN or step not in STEPS:
        raise ValueError("Serie o turno desconocido")
    if step == "cambiar":
        case = vision.TESTS[1]
        req = vision.payload(case, model)
        req.update(stream=True, return_progress=True, stream_options=dict(include_usage=True))
        return req, case.colors[-1]
    req = source.payload(model, document(size), whole=True)
    if step in ("centro", "volver"):
        req["messages"][0]["content"][-1]["text"] = ASK_ONE
        return req, source.EXPECTED[1]
    return req, "|".join((*source.EXPECTED, vision.TESTS[0].colors[-1]))


def fingerprint(size):
    digest = hashlib.sha256()
    for step in STEPS:
        data = json.dumps(turn(size, step, "demo"), sort_keys=True, ensure_ascii=False)
        digest.update(data.encode("utf-8"))
    return digest.hexdigest()


def read(stream, model, guard):
    start_guard = time.monotonic()
    size = 0
    answer = []
    usage = finish = first = progress = None
    while True:
        line = stream.readline(MAX_LINE + 1)
        size += len(line)
        if not line or len(line) > MAX_LINE or size > MAX_STREAM:
            raise ConnectionError("Flujo incompleto o demasiado grande")
        now = time.monotonic()
        if now - start_guard > 3:
            guard()
            start_guard = now
        if not line.strip() or line.startswith(b":"):
            continue
        if not line.startswith(b"data:"):
            raise ValueError("Formato de evento no reconocido")
        data = line[5:].strip()
        if data == b"[DONE]":
            break
        item = json.loads(data)
        if item.get("model", model) != model or item.get("error"):
            raise ValueError("Respuesta de modelo no válida")
        marker = item.get("prompt_progress")
        if marker:
            progress = marker["cache"]
        if item.get("usage") is not None:
            if usage is not None:
                raise ValueError("Recuento duplicado")
            usage = item["usage"]
        choices = item.get("choices", [])
        if not isinstance(choices, list) or len(choices) > 1:
            raise ValueError("Se necesita una sola respuesta")
        for choice in choices:
            part = choice.get("delta") or {}
            if choice.get("index", 0) != 0 or part.get("tool_calls") or part.get("function_call"):
                raise ValueError("Respuesta inesperada")
            content = part.get("content")
            if content:
                if type(content) is not str or finish is not None:
                    raise ValueError("Tramo inesperado")
                first = now if first is None else first
                answer.append(content)
            if choice.get("finish_reason"):
                if finish is not None:
                    raise ValueError("Cierre duplicado")
                finish = choice["finish_reason"]
    if not usage or finish not in ("stop", "length") or first is None:
        raise ValueError("Falta la respuesta, el recuento o el cierre")
    return usage, progress, first, finish, "".join(answer).strip()


def usage_counts(usage, progress, expected, reserve):
    total = usage["prompt_tokens"]
    reply = usage["completion_tokens"]
    cached = usage["prompt_tokens_details"]["cached_tokens"]
    if (
        any(type(n) is not int for n in (total, reply, cached, usage["total_tokens"]))
        or total != expected
        or total < 1
        or not 1 <= reply <= reserve
        or usage["total_tokens"] != total + reply
        or not 0 <= cached <= total
        or progress is not None
        and (type(progress) is not int or progress != cached)
    ):
        raise ValueError("Contadores incompatibles")
    return dict(input_tokens=total, cached=cached, new=total - cached, output=reply)


def generate(port, request, want, n, guard):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=900)
    start = time.monotonic()
    try:
        conn.request(
            "POST",
            CHAT,
            json.dumps(request, ensure_ascii=False).encode(),
            {"Content-Type": "application/json"},
        )
        with conn.getresponse() as response:
            if response.status != 200 or response.headers.get_content_type() != "text/event-stream":
                raise ConnectionError("Respuesta local inesperada")
            usage, cached, first, finish, text = read(response, request["model"], guard)
    finally:
        conn.close()
    duration = time.monotonic() - start
    counts = usage_counts(usage, cached, n, request["max_tokens"])
    return dict(
        **counts,
        first_s=round(first - start, 6),
        seconds=round(duration, 6),
        stopped=finish == "stop",
        correct=finish == "stop" and text == want,
    )


def evaluate(port, model, size, *, gpu=False, guard=lambda: None, after=lambda row: None):
    """Five serial measurements. Count the exact input again before each turn."""
    if (
        type(port) is not int
        or not 1024 <= port <= 65535
        or not isinstance(model, str)
        or not model.strip()
        or size not in PLAN
    ):
        raise ValueError("Parámetros de serie no válidos")
    policy = routing.Policy(gpu=gpu, idle=True, budget=True)
    guard()
    engine = routing.inspect(port, model, policy)
    if engine.sequences != 1:
        raise ValueError("El ensayo requiere una sola secuencia")
    results = []
    for step in STEPS:
        body, want = turn(size, step, model)
        guard()
        budget = routing.check_budget(engine, body, policy)
        guard()
        data = generate(port, body, want, budget["input_tokens"], guard)
        row = dict(
            series=size, step=step, capacity=engine.capacity, reserve=body["max_tokens"], **data
        )
        results.append(row)
        after(dict(row))
    if (
        results[0]["input_tokens"] != results[1]["input_tokens"]
        or results[2]["input_tokens"] != results[4]["input_tokens"]
    ):
        raise ValueError("El mismo texto dejó de tener el mismo número de tokens")
    return results


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Mide la reutilización real al repetir una consulta y tras cambiar de tarea. Sin red por defecto."
    )
    cli.add_argument("--size", choices=PLAN, default="corto")
    cli.add_argument("--port", type=int, default=18233)
    cli.add_argument("--model")
    cli.add_argument("--require-gpu", action="store_true")
    cli.add_argument("--run", action="store_true")
    a = cli.parse_args(args)
    meta = dict(series=a.size, steps=STEPS, offline=not a.run, sha256=fingerprint(a.size))
    print(json.dumps(meta), flush=True)
    if not a.run:
        return 0
    try:
        results = evaluate(
            a.port,
            a.model,
            a.size,
            gpu=a.require_gpu,
            after=lambda row: print(json.dumps(row), flush=True),
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        RuntimeError,
        OSError,
        http.client.HTTPException,
    ):
        print("No se pudo completar la comprobación en el motor local.", file=sys.stderr)
        return 2
    return 0 if all(row["correct"] for row in results) else 3


if __name__ == "__main__":
    sys.exit(main())
