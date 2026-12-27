"""Read at most 500 explicit catalogue notes and a final question from a single source."""

import argparse
import json
import re
import sys

from . import references

LIMIT = 500
EXAMPLE = """Recuerda el folio del proyecto azul es DOC-74.
Anota la referencia de la sala de arcilla es SALA-A3.
Actualiza el folio del proyecto azul a DOC-91.
¿Cuál es el folio del proyecto azul?
""".encode()


def answer(raw, *, literal=False):
    if not isinstance(raw, bytes) or len(raw) > 131072:
        raise ValueError("Revisa el tamaño de las notas")
    text = raw.decode("utf-8").replace("\r\n", "\n").removesuffix("\n")
    lines = text.split("\n")
    if not 2 <= len(lines) <= LIMIT + 1 or not all(references.line(s) for s in lines):
        raise ValueError("Introduce entre una y 500 notas y una pregunta final")
    *notes, query = lines
    # The source contains only explicit notes. Unknown input could be a correction.
    for note in notes:
        plain = references.line(note)
        if not (
            references.CLEAR.fullmatch(plain.lower()) or references.ALL.fullmatch(plain.lower())
        ):
            match = references.SET.fullmatch(plain)
            if (
                not match
                or not re.fullmatch(references.CODE, match["code"])
                or references.BLOCKED.search(plain.lower())
            ):
                raise ValueError("Formato de nota fuera del catálogo")
    if literal and not references.literal_request(query):
        raise ValueError(
            "La salida literal requiere una pregunta con respuesta alternativa explícita"
        )
    if not references.question(query):
        raise ValueError("La pregunta debe identificar una sola referencia")
    return references.find(enumerate(notes, 1), query)


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Consultar notas de catálogo de una sola conversación sin abrir su historial."
    )
    modes = cli.add_mutually_exclusive_group(required=True)
    modes.add_argument("--demo", action="store_true", help="Ejemplo de actualización y consulta")
    modes.add_argument(
        "--stdin", action="store_true", help="Notas y pregunta en UTF-8, una por línea"
    )
    cli.add_argument(
        "--literal",
        action="store_true",
        help="Solo con --stdin y una pregunta que pida el código o DESCONOCIDA sin herramientas",
    )
    options = cli.parse_args(args)
    try:
        if options.demo and options.literal:
            raise ValueError("Usa --literal con --stdin")
        hit = answer(
            EXAMPLE if options.demo else sys.stdin.buffer.read(131073), literal=options.literal
        )
    except (ValueError, OSError) as exc:
        print("Revisa el formato y el tamaño de las notas.", type(exc).__name__, file=sys.stderr)
        return 2
    if options.literal:
        print(hit.code if hit is not None else references.MISSING)
        return 0 if hit is not None else 1
    if hit is None:
        print("Sin referencia inequívoca.")
        return 1
    print(json.dumps({"codigo": hit.code, "linea": hit.source}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
