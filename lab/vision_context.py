"""Measure synthetic visual inputs on a local llama.cpp server. Offline by default."""

import argparse
import base64
import hashlib
import json
import struct
import sys
import time
import zlib
from dataclasses import dataclass

import routing

PALETTE = {
    "rojo": (241, 24, 24),
    "verde": (30, 230, 28),
    "azul": (21, 39, 242),
}
QUESTION = "¿De qué color es la última imagen? Devuelve solo rojo, verde o azul."


@dataclass(frozen=True)
class Case:
    width: int
    height: int
    colors: tuple[str, ...]

    def __post_init__(self):
        if (
            type(self.width) is not int
            or type(self.height) is not int
            or not 1 <= self.width <= 2048
            or not 1 <= self.height <= 2048
            or type(self.colors) is not tuple
            or not 1 <= len(self.colors) <= 3
            or self.width * self.height * len(self.colors) > 3_000_000
            or not all(isinstance(v, str) and v in PALETTE for v in self.colors)
        ):
            raise ValueError("Fuera del conjunto de prueba")

    def dimensions(self):
        return dict(width=self.width, height=self.height, images=len(self.colors))


TESTS = (
    Case(112, 112, ("verde",)),
    Case(224, 224, ("azul",)),
    Case(336, 336, ("rojo",)),
    Case(448, 448, ("verde",)),
    Case(512, 512, ("rojo",)),
    Case(672, 672, ("azul",)),
    Case(896, 896, ("verde",)),
    Case(1024, 1024, ("azul",)),
    Case(1280, 720, ("rojo",)),
    Case(720, 1280, ("verde",)),
    Case(1920, 1080, ("azul",)),
    Case(1080, 1920, ("rojo",)),
    Case(224, 224, ("rojo", "verde")),
    Case(448, 448, ("verde", "azul")),
    Case(672, 672, ("azul", "rojo")),
    Case(896, 896, ("rojo", "azul", "verde")),
)


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def fixture(case, color):
    """Bounded raw RGB fixtures. Never access external URLs, image libraries or files."""
    if type(case) is not Case or color not in case.colors:
        raise ValueError("Color no válido")
    row = b"\0" + bytes(PALETTE[color]) * case.width
    header = struct.pack(">2I5B", case.width, case.height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(row * case.height, 1))
        + chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def payload(case, model):
    content = [dict(type="image_url", image_url=dict(url=fixture(case, c))) for c in case.colors]
    content.append(dict(type="text", text=QUESTION))
    return dict(
        model=model,
        messages=[dict(role="user", content=content)],
        stream=False,
        max_tokens=24,
        temperature=0,
        chat_template_kwargs={"enable_thinking": False},
    )


def fingerprint():
    digest = hashlib.sha256()
    for case in TESTS:
        item = [case.dimensions(), list(case.colors), QUESTION]
        digest.update(json.dumps(item, ensure_ascii=True, sort_keys=True).encode() + b"\n")
    return digest.hexdigest()


def measure(case, port, model, *, generate=False, gpu=False, send=routing.request):
    policy = routing.Policy(1, gpu, True, True)
    route = routing.inspect(port, model, policy, send)
    body = payload(case, model)
    begin = time.monotonic()
    counts = routing.check_budget(route, body, policy, send)
    result = dict(
        **case.dimensions(),
        capacity=counts["per_sequence"],
        tokens=counts["input_tokens"],
        free=counts["remaining"],
        count_ms=round(1000 * (time.monotonic() - begin), 2),
    )
    if generate:
        begin = time.monotonic()
        answer = send(port, "/v1/chat/completions", body)
        text = routing.text_reply(answer, model)
        usage = answer.get("usage")
        reported = usage.get("prompt_tokens") if type(usage) is dict else None
        if type(reported) is not int or reported < 1:
            reported = None
        result.update(
            reported=reported,
            matched=reported == result["tokens"],
            correct=text.casefold() == case.colors[-1],
            reply_ms=round(1000 * (time.monotonic() - begin), 2),
        )
    return result


def main(args=None):
    cli = argparse.ArgumentParser(description="Ensayo visual con figuras de prueba en memoria.")
    cli.add_argument(
        "--run", action="store_true", help="Enviar las entradas sintéticas al contador local."
    )
    cli.add_argument("--verify", action="store_true", help="Pedir además una respuesta por caso.")
    cli.add_argument("--port", type=int, default=18231)
    cli.add_argument("--model")
    cli.add_argument("--require-gpu", action="store_true")
    cli.add_argument("--limit", type=int, default=len(TESTS))
    a = cli.parse_args(args)
    if not 1024 <= a.port <= 65535 or not 1 <= a.limit <= len(TESTS):
        cli.error("Puerto o límite incorrecto")
    if a.verify and not a.run:
        cli.error("--verify necesita --run")
    if a.run and not (a.model and a.model.strip()):
        cli.error("Se necesita el alias del motor visual")
    batch = TESTS[: a.limit]
    head = dict(offline=not a.run, cases=len(batch), workload=fingerprint())
    if not a.run:
        print(json.dumps(dict(**head, inputs=[c.dimensions() for c in batch])))
        return 0
    results = []
    for i, case in enumerate(batch):
        try:
            row = measure(case, a.port, a.model, generate=a.verify, gpu=a.require_gpu)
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
            print(json.dumps(dict(**head, completed=results, stopped_at=i + 1)))
            print(
                "No se pudo verificar el caso. Comprueba el motor, la ventana y el proyector.",
                file=sys.stderr,
            )
            return 2
        results.append(row)
    print(json.dumps(dict(**head, completed=results)))
    return 3 if a.verify and not all(r["matched"] and r["correct"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
