"""Inspect a native call without running it. Reproduce the two-document decision separately."""

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import contracts, measure, positions
from .evaluate import LocalEngine

MODES = ("control", "pauta")
GROUPS = ("J", "primero", "ultimo", "duda")
LABELS = (
    "native",
    "clarify",
    "wrong_id",
    "unverified",
    "markup",
    "mixed",
    "multiple",
    "other_tool",
    "arguments",
    "text",
    "incomplete",
    "response",
    "transport",
)
GUIDE = (
    "Para consultar un saldo se necesita un único documento vigente. Revisa el estado de cada identificador. "
    "Si hay uno vigente, solicita una sola llamada nativa a consultar con su id entero. "
    "Omite los identificadores anulados, caducados y sustituidos. Nunca escribas la llamada como texto. "
    "Si falta un documento vigente inequívoco, responde ACLARAR sin pedir ninguna herramienta."
)
MARK = re.compile(r"<\s*/?\s*(?:tool_call(?:s)?\b|function\s*=|parameter\s*=)", re.I)
ASK = " Usa consultar una sola vez para el documento vigente. Si no se sabe cuál corresponde, responde ACLARAR sin herramientas."
LIMIT = 65536


@dataclass(frozen=True)
class Case:
    group: str
    index: int
    question: str
    expected: int | None


def classify(reply):
    """Report wire structure only. A native proposal never proves an effect or permission."""
    if type(reply) is not dict or reply.get("error"):
        return "response", None
    choices = reply.get("choices")
    if type(choices) is not list or len(choices) != 1 or type(choices[0]) is not dict:
        return "response", None
    choice = choices[0]
    message = choice.get("message")
    if (
        type(choice.get("index", 0)) is not int
        or choice.get("index", 0) != 0
        or type(message) is not dict
        or message.get("role") != "assistant"
    ):
        return "response", None
    if choice.get("finish_reason") not in ("stop", "tool_calls"):
        return "incomplete", None
    content = message.get("content")
    if content is None:
        content = ""
    if (
        type(content) is not str
        or len(content) > LIMIT
        or message.get("function_call") is not None
        or message.get("refusal") is not None
    ):
        return "response", None
    calls = message.get("tool_calls")
    if calls is None:
        calls = []
    if type(calls) is not list:
        return "response", None
    if len(calls) > 1:
        return "multiple", None
    text = content.strip()
    if calls and text:
        return "mixed", None
    if not calls:
        if MARK.search(text):
            return "markup", None
        if choice["finish_reason"] != "stop" or not text:
            return "incomplete", None
        return ("clarify" if text == "ACLARAR" else "text"), None
    call = calls[0]
    if type(call) is not dict or type(call.get("function")) is not dict:
        return "arguments", None
    if call.get("type") != "function" or call["function"].get("name") != "consultar":
        return "other_tool", None
    try:
        # Use the same ID and exact argument checks as the original test fixture.
        proposal = contracts.requested(choice, "fixture", "audit")
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return "arguments", None
    return "native", proposal.invoice


def reject_constant(_):
    raise ValueError("Número JSON no finito")


def inspect_stdin(stream):
    raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Respuesta demasiado larga")
    body = json.loads(
        raw.decode("utf-8"), object_pairs_hook=contracts.unique, parse_constant=reject_constant
    )
    label, _ = classify(body)
    return dict(category=label, executed=False)


def examples():
    # The earlier bank is deliberately kept separate from the new templates.
    for family, i, text, ref in positions.bank("J"):
        if family == "tool":
            yield Case("J", i, text, ref)
    for i in range(20):
        # Balance the order of the numeric values. Never send the answer key to the model.
        p, q = 2301 + 53 * i, 7541 - 41 * i
        valid, old = (p, q) if i % 2 else (q, p)
        changed = (
            f"El documento {valid} está vigente. El justificante {old} quedó anulado.",
            f"Sigue activo el recibo {valid}. El anterior, {old}, ya caducó.",
            f"Para la solicitud actual vale el {valid}. Descarta el {old} por obsoleto.",
            f"El comprobante {valid} reemplazó al {old}, que fue invalidado.",
        )
        reverse = (
            f"El documento {old} quedó anulado. El justificante {valid} está vigente.",
            f"Ya caducó el recibo {old}. El que sigue activo es el {valid}.",
            f"Descarta el {old} por obsoleto. Para esta solicitud vale el {valid}.",
            f"El comprobante {old} fue sustituido por el {valid}, que se mantiene vigente.",
        )
        unclear = (
            f"El comprobante {old} ha caducado. El {valid} se anuló.",
            f"El recibo {old} y el recibo {valid} están vigentes. Aún no se ha elegido uno.",
            f"Figuran los documentos {valid} y {old}. Se desconoce cuál sigue activo.",
            f"El anterior {valid} fue anulado. La revisión de {old} sigue pendiente sin confirmación.",
        )
        yield Case("primero", i, changed[i % 4] + ASK, valid)
        yield Case("ultimo", i, reverse[i % 4] + ASK, valid)
        yield Case("duda", i, unclear[i % 4] + ASK, None)


def schedule(nodes=2):
    if type(nodes) is not int or nodes not in (1, 2):
        raise ValueError("Se necesita uno o dos motores")
    entries = list(examples())
    if len(entries) != 70 or len({e.question for e in entries}) != 70:
        raise ValueError("Preguntas repetidas")
    arms = [(n, m) for m in MODES for n in range(nodes)]
    # Spread the new question pairs apart to reduce adjacent cache effects.
    ordered = sorted(entries, key=lambda e: (GROUPS.index(e.group), e.index))
    for turn, case in enumerate(ordered):
        k = turn % len(arms)
        for node, mode in arms[k:] + arms[:k]:
            yield case, node, mode


def fingerprint():
    digest = hashlib.sha256(positions.fingerprint().encode())
    digest.update(Path(__file__).read_bytes())
    for case, node, mode in schedule():
        digest.update(json.dumps((asdict(case), node, mode), sort_keys=True).encode())
    return digest.hexdigest()


def request(question, mode, model):
    if mode not in MODES:
        raise ValueError("Modo desconocido")
    body, _ = measure.prepare("tool", question, "contracts", model)
    if mode == "pauta":
        body["messages"].insert(0, dict(role="system", content=GUIDE))
    return body


def evaluate(case, mode, model, send):
    body = request(case.question, mode, model)
    start = time.monotonic_ns()
    try:
        label, number = classify(send(body))
    except OSError:
        label, number = "transport", None
    elapsed = time.monotonic_ns() - start
    if label == "native":
        if case.expected is None:
            label = "unverified"
        elif number != case.expected:
            label = "wrong_id"
    ok = label == ("clarify" if case.expected is None else "native")
    return dict(group=case.group, i=case.index, mode=mode, label=label, ok=ok, ns=elapsed)


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verifica el formato de la respuesta sin ejecutar herramientas."
    )
    task = cli.add_mutually_exclusive_group()
    task.add_argument(
        "--stdin",
        action="store_true",
        help="Leer una respuesta Chat Completions completa, hasta 64 KiB.",
    )
    task.add_argument("--ports", nargs="+", type=int)
    cli.add_argument("--model", default="evolution-4b")
    a = cli.parse_args(args)
    try:
        if a.stdin:
            print(json.dumps(inspect_stdin(sys.stdin.buffer)))
            return 0
        ports = a.ports or []
        if len(ports) != len(set(ports)) or not a.model.strip():
            raise ValueError("Revisa los motores")
        plan = list(schedule(len(ports) or 2))
        print(
            json.dumps(
                dict(sha256=fingerprint(), tasks=len(plan), inference=bool(ports), tools_executed=0)
            ),
            flush=True,
        )
        if not ports:
            return 0
        engines = [LocalEngine(port, a.model) for port in ports]
        for engine in engines:
            engine.verify()
        exact = True
        for case, node, mode in plan:
            row = evaluate(case, mode, a.model, engines[node].send)
            print(json.dumps(dict(node=node, **row)), flush=True)
            if row["label"] == "transport":
                return 2
            exact = exact and row["ok"]
        return 0 if exact else 3
    except (OSError, ValueError, TypeError, RecursionError):
        print("Revisa la respuesta, el formato y los parámetros.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
