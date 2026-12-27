"""Read the status of an inert example entry. Never authorizes or invokes an action."""

import re

from . import readings

STATES = ("aprobado", "rechazado", "pendiente")
TOKEN = re.compile(r"([1-9][0-9]{0,8}) (aprobado|rechazado|pendiente)")


def split_table(text):
    """Only for the synthetic table format used in the lab."""
    if type(text) is not str or len(text) > 1024:
        raise ValueError("Formato de parte incorrecto")
    table, separator, query = text.partition(". ")
    if not separator or not query or any(c.isnumeric() for c in query) or "/" in query:
        raise ValueError("Se necesita una pregunta sin identificadores")
    entries = []
    for part in table.split(" / "):
        match = TOKEN.fullmatch(part)
        if not match:
            raise ValueError("Se esperaba un identificador y un estado")
        entries.append(match.groups())
    if not 2 <= len(entries) <= 12 or len({idx for idx, _ in entries}) != len(entries):
        raise ValueError("Tabla ambigua")
    return entries, query


def lookup(text, model, send):
    rows, query = split_table(text)
    guide = (
        "Lee una pregunta sobre la etiqueta de una fila ficticia, sin ejecutar acciones. "
        "Clasifica el estado consultado como aprobado si tiene autorización o permiso concedido, "
        "pendiente si aún está en espera de una decisión y rechazado si se ha denegado. "
        "Devuelve indeterminado si no hay una única categoría solicitada, si faltan datos o si se pide actuar."
    )
    state = readings.select(query, guide, "estado", STATES, model, send)
    found = [idx for idx, label in rows if label == state]
    if len(found) != 1:
        raise ValueError("Falta una coincidencia única")
    return found[0]
