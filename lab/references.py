"""Resolve explicit Spanish reference assignments. Pure data handling, no tools or network."""

import re
import unicodedata
from dataclasses import dataclass

LABEL = r"(?:la referencia(?: reservada)?|el código|el identificador|el folio)"
OBJECT = r"(?:proyecto|sala|carpeta|lote|tarea|incidencia|pedido|envío|libro|expediente|equipo|archivo|entrega|informe)"
WORD = r"[a-záéíóúüñ0-9][a-záéíóúüñ0-9_-]{0,28}"
SUBJECT = rf"(?P<subject>{OBJECT}(?: {WORD}){{0,8}})"
KEY = rf"(?P<label>{LABEL}) (?:de |del |de la |de mi ){SUBJECT}"
CODE = r"(?:REF|SALA|DOC|CASO|PED|EXP|TAREA|LOTE|INC|OBRA|FICHA|LIB|ORDEN|SERIE|ENV|PROY|ARCH)-[A-Z0-9]{2,18}(?:-[A-Z0-9]{2,10})?"
ASK = re.compile(
    rf"(?:sin herramientas[.,] )?(?:¿?cuál es|dime|recuérdame) {KEY}[?.]?"
    r"(?: (?:devuelve|responde)(?: con)? (?:solo|únicamente) el código(?:, o desconocida si no aparece)?\.?)?"
)
SET = re.compile(
    rf"(?P<action>guarda|anota|recuerda|actualiza|corrige) "
    rf"(?:(?:el dato|esta referencia|este dato)(?: {WORD}){{0,15}}\. )?"
    rf"{KEY}(?: es | a | = |: )(?P<code>{CODE})\.?",
    re.IGNORECASE,
)
WITHDRAW = r"(?:olvida|elimina|borra|retira|revoca|descarta|invalida|quita|anula|no uses)"
# Timing modifiers can be mistaken for part of a name. The catalogue has no
# deadline semantics, so an order with such a qualifier cannot be accepted.
TEMPORAL = r"(?:todavía|aún|ahora|hoy|mañana|ayer|de momento|temporalmente|por el momento|por ahora)"
CLEAR = re.compile(rf"{WITHDRAW} (?!.* {TEMPORAL}\.?$){KEY}\.?")
ALL = re.compile(
    rf"{WITHDRAW} "
    r"(?:(?:todas )?(?:(?:las|mis) )?referencias(?: reservadas)?"
    r"|(?:todos )?(?:(?:los|mis) )?(?:códigos|identificadores|folios))\.?"
)
UPDATE = re.compile(
    rf"\b(?:{WITHDRAW}|caducó|cambia|actualiza|corrige|sustituye|modifica|ignora|ya no|no utilices)\b"
)
PLURAL = re.compile(r"\b(?:referencias|códigos|identificadores|folios)\b")
BLOCKED = re.compile(
    r"(?:contraseña|clave|credencial|password|token|secreto|autorización|permiso|acceso|ejecuta|herramientas?)"
)


def line(text):
    if not isinstance(text, str) or not text or len(text) > 640:
        return ""
    n = unicodedata.normalize("NFC", text)
    if any(unicodedata.category(c).startswith("C") or (c.isspace() and c != " ") for c in n):
        return ""
    return " ".join(n.split())


def key(match):
    return match["label"].lower(), match["subject"].lower()


def question(text):
    cleaned = line(text).lower()
    m = ASK.fullmatch(cleaned)
    if not m or BLOCKED.search(m["subject"]) or len(m["subject"]) > 86:
        return None
    return key(m)


MISSING = "DESCONOCIDA"


def literal_request(text):
    """Recognize only a request for the literal code with an explicit unknown answer."""
    if not question(text):
        return False
    s = line(text).lower()
    return s.startswith(("sin herramientas. ", "sin herramientas, ")) and bool(
        re.search(
            r" (?:devuelve|responde)(?: con)? (?:solo|únicamente) el código, o desconocida si no aparece\.?$",
            s,
        )
    )


@dataclass(frozen=True)
class Link:
    code: str
    source: int


TOOL_ONLY = re.compile(
    r"(?:^|(?<=[.?!]) )no (?:uses|utilices) "
    r"(?:(?:las )?herramientas(?: externas)?|ninguna herramienta)[.!]?$"
)
QUOTED_NOTE = re.compile(
    r"«[^«»\r\n]+»\.? es (?:solo )?(?:una cita, no la apliques|un ejemplo, no lo apliques)\.?"
)


COMPOUND = re.compile(r"\b(?:ni|y|o|junto|además|hasta|excepto|salvo)\b")


def _possible_update(probe, cleaned):
    """Exclude a separate instruction about tools, never a withdrawal about the record.

    These exceptions are used only on the fallback path. They cannot transform
    an unrecognised sentence into an assignment or conceal another instruction.
    Keep the conservative rule for truncated or malformed input.
    """
    if cleaned:
        if QUOTED_NOTE.fullmatch(probe):
            return False
        probe = TOOL_ONLY.sub("", probe)
    return bool(UPDATE.search(probe))


def find(rows, query):
    """Rows are ordered pairs of integer source and first line, pre-filtered by session."""
    wanted = question(query)
    if not wanted:
        return None
    result = None
    ambiguous = False
    last = 0
    for index, text in rows:
        if type(index) is not int or index <= last or not isinstance(text, str):
            return None
        last = index
        first = line(text)
        folded = first.lower()
        m = SET.fullmatch(first)
        if m:
            if key(m) != wanted:
                continue
            if BLOCKED.search(folded) or not re.fullmatch(CODE, m["code"]):
                return None
            if m["action"].lower() in ("corrige", "actualiza"):
                result = Link(m["code"], index)
                ambiguous = False
            elif not result:
                result = Link(m["code"], index)
            elif result.code != m["code"]:
                ambiguous = True
            continue
        forget = CLEAR.fullmatch(folded)
        if forget and key(forget) != wanted:
            label, subject = key(forget)
            if (
                label == wanted[0]
                and COMPOUND.search(subject)
                and re.search(rf"(?:^| ){re.escape(wanted[1])}(?: |$)", subject)
            ):
                # A conjunction or qualifier may name more than one object.
                result = None
                ambiguous = True
            continue
        if forget or ALL.fullmatch(folded):
            # As before, bulk withdrawal clears the whole candidate list, not the source.
            result = None
            ambiguous = False
            continue
        # An incomplete update must not leave the previous code as the only candidate.
        # This also handles text that was too long or contained unusual whitespace.
        probe = folded or " ".join(unicodedata.normalize("NFC", text).lower().split())
        if _possible_update(probe, first) and (wanted[1] in probe or PLURAL.search(probe)):
            result = None
            ambiguous = True
    return result if not ambiguous else None
