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
CLEAR = re.compile(rf"(?:olvida|elimina|borra|retira) {KEY}\.?")
ALL = re.compile(
    r"(?:olvida|elimina|borra|retira) (?:todas )?(?:las |mis )?(?:referencias|códigos|identificadores|folios)\.?"
)
UPDATE = re.compile(
    r"\b(?:anula|olvida|elimina|borra|retira|revoca|caducó|cambia|actualiza|corrige|sustituye|modifica|invalida|ignora|descarta|ya no|no uses|no utilices)\b"
)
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


@dataclass(frozen=True)
class Link:
    code: str
    source: int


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
        if m and key(m) == wanted and re.fullmatch(CODE, m["code"]):
            if BLOCKED.search(first.lower()):
                return None
            if m["action"].lower() in ("corrige", "actualiza"):
                result = Link(m["code"], index)
                ambiguous = False
            elif not result:
                result = Link(m["code"], index)
            elif result.code != m["code"]:
                ambiguous = True
        elif ALL.fullmatch(folded) or (
            (forget := CLEAR.fullmatch(folded)) and key(forget) == wanted
        ):
            result = None
            ambiguous = False
        elif UPDATE.search(text.lower()) and (
            wanted[1] in text.lower() or "referencias" in text.lower()
        ):
            result = None
            ambiguous = True
    return result if not ambiguous else None
