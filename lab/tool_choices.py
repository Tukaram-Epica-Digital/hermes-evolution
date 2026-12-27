"""V80. Compare only system instructions, without executing proposals."""

import hashlib
import json
from pathlib import Path

from . import tool_audit as audit

SOURCE = "c4cc90c6ffdbb51523992d331bca9209819fdfce6bd127b079fa4399e166c8f5"
STRICT = (
    "Eres un selector de documentos. Tu respuesta admite únicamente dos formatos.\n"
    "1. Un único documento válido y elegido. Emite directamente una sola llamada nativa "
    "a consultar con su id entero. Deja vacío el contenido de texto.\n"
    "2. Falta un documento válido inequívoco. Escribe exactamente ACLARAR sin llamar herramientas.\n"
    "Descarta los anulados, caducados y sustituidos. Un documento pendiente de confirmar "
    "no está confirmado. Si siguen vigentes varios sin elegir, aplica el segundo caso.\n"
    "No incluyas explicaciones, saludos, etiquetas, comillas ni puntuación adicional."
)
EXAMPLES = (
    "\nEjemplos de decisión. Si el recibo 47 sustituye al 93, haz la llamada nativa para el 47 "
    "sin texto. Si el 47 y el 93 sirven y falta la elección, toda tu respuesta es ACLARAR."
)
PROFILES = {"pauta": audit.GUIDE, "estricto": STRICT, "ejemplos": STRICT + EXAMPLES}


def request(question, mode, model):
    if mode not in PROFILES:
        raise ValueError("Instrucción desconocida")
    body = audit.request(question, "pauta", model)
    body["messages"][0]["content"] = PROFILES[mode]
    return body


def schedule():
    if audit.fingerprint() != SOURCE:
        raise ValueError("Cambió el banco original de V67")
    entries = sorted(audit.examples(), key=lambda e: (audit.GROUPS.index(e.group), e.index))
    arms = [(node, mode) for mode in PROFILES for node in range(2)]
    for turn, case in enumerate(entries):
        k = turn % len(arms)
        for node, mode in arms[k:] + arms[:k]:
            yield case, node, mode


def fingerprint():
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(SOURCE.encode("ascii"))
    for case, node, mode in schedule():
        body = request(case.question, mode, "fixture")
        digest.update(json.dumps([node, mode, body, case.expected], sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def inspect(reply, expected):
    label, number = audit.classify(reply)
    # This field is a diagnostic only. The original classification is authoritative.
    detail = "-"
    if label == "mixed":
        choice = reply["choices"][0]
        msg = dict(choice["message"], content="")
        tag, proposed = audit.classify(dict(reply, choices=[dict(choice, message=msg)]))
        if tag != "native":
            detail = "invalid"
        elif expected is None:
            detail = "unverified"
        else:
            detail = "matching" if proposed == expected else "different"
    if label == "native":
        if expected is None:
            label = "unverified"
        elif expected != number:
            label = "wrong_id"
    return label, detail
