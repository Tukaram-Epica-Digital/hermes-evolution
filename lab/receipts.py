"""Read the fields of a small, explicit Spanish report locally. No tools, database or inference."""

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass

from . import inventory, labels, readings

MAX = 2048
TYPES = ("nvme", "inventario", "prioridad")
EXAMPLES = {
    "nvme": "Fichero de 72 GiB. La lectura pasó de 18 GiB en la muestra a 53 GiB al finalizar. ¿Cuánto quedaba por leer?",
    "inventario": "Inicial: 32 piezas. Entraron 2 cajas de 10 piezas. Reservadas: 4 piezas. Salidas: 7 piezas. Calcula las piezas disponibles.",
    "prioridad": "916 aprobado / 322 pendiente / 780 rechazado. Indica el ID pendiente.",
}


@dataclass(frozen=True)
class Result:
    tipo: str
    resultado: str
    campos: dict
    orden: tuple[str, ...]


def normalized(text):
    if type(text) is not str or len(text) > MAX:
        raise ValueError("Revisa la entrada")
    clean = unicodedata.normalize("NFC", text)
    if not clean.strip() or any(
        c not in " \r\n\t" and (c.isspace() or unicodedata.category(c).startswith("C"))
        for c in clean
    ):
        raise ValueError("Revisa los caracteres")
    return " ".join(clean.split())


def parts(masked):
    text = masked.lower().removesuffix(".")
    sections = [s.strip() for s in re.split(r"[.;]|(?<=\?) (?=solo )", text)]
    if any(not s for s in sections) or len(sections) > 9:
        raise ValueError("Se necesita un solo parte")
    if re.fullmatch(r"solo (?:un entero|(?:el )?número|la cifra)", sections[-1]):
        sections.pop()
    if not sections or "[" in sections[-1]:
        raise ValueError("Indica la medida al final")
    query = sections.pop()
    return sections, query


def match_role(text, grammar):
    candidates = [name for name, pattern in grammar.items() if re.fullmatch(pattern, text)]
    if len(candidates) != 1:
        raise ValueError("Falta un campo o hay más de una lectura")
    return candidates[0]


def classify(facts, grammar, roles):
    """Match complete clauses. Each marker and each semantic role must occur exactly once."""
    order = []
    for clause in facts:
        marker = re.findall(r"\[([abc])\]", clause)
        if len(marker) != 1 or len(order) >= 3 or marker[0] != "abc"[len(order)]:
            raise ValueError("Cantidad sin identificar")
        order.append(match_role(clause.replace("[" + marker[0] + "]", "@"), grammar))
    if sorted(order) != sorted(roles):
        raise ValueError("Cifras repetidas o ausentes")
    return tuple(order)


# The roles are determined by the clauses, never by sorting the amounts.
FILE = r"(?:archivo|fichero|gguf|imagen en disco)"
WHEN = r"(?:en (?:la )?(?:muestra|captura)(?: intermedia)?|al (?:tomar la muestra|capturar)|ahora)"
END = r"(?:al (?:final|terminar|finalizar|quedar listo)(?: la carga| el modelo)?|hasta (?:estar|quedar) listo)"
READING = r"(?:de lectura|leídos?)"
DISK = {
    "archivo": (
        rf"(?:(?:el |la |un )?(?:tamaño (?:lógico )?(?:del |de la )?)?{FILE}"
        rf"(?: (?:mide|ocupa|pesa|era de|es de|de))?|tamaño(?: lógico)?"
        rf"|(?:última )?(?:muestra|captura) de (?:carga de )?(?:un )?{FILE} de)"
        r":? @ gib(?: en disco)?"
    ),
    "muestra": (
        rf"(?:(?:lectura|contador)(?: (?:actual|parcial|acumulad[oa]))? {WHEN}"
        r"|(?:muestra|captura)(?: actual| intermedia)?|(?:lectura|contador) (?:parcial|actual)|leídos? (?:ahora|hasta ahora)"
        rf"|{WHEN} (?:iban|llevábamos|se leyeron|se habían leído)"
        r"|(?:en esta|la) (?:muestra|captura)(?: actual)? (?:ya se leyeron|indica que se han leído)"
        r"|(?:el )?(?:nvme|contador) (?:marca ahora|al tomar la muestra valía)"
        rf"|del nvme llevamos leídos|durante la carga el contador indicaba)[,:]? @ gib(?: {READING})?"
    ),
    "final": (
        r"(?:(?:(?:lectura|contador) (?:al finalizar|final|total|al quedar listo|al terminar)|total leído"
        rf"|{END} (?:el contador marcó|se leyeron|solo se leyeron|se habían leído)"
        r"|la carga (?:acabó después de leer|terminó con))[,:]? @ gib(?: de lectura| en total)?"
        rf"|(?:el contador llegó a|(?:la )?captura completa registró|se observaron en total) @ gib(?: de lectura)? {END})"
    ),
}
DISK_QUERY = (
    r"(?:¿?(?:cuánto|cuántos gib) (?:quedaba|quedaban|faltaba|faltaban) por leer\??"
    r"|¿?cuántos gib se leyeron (?:desde la (?:captura|muestra) hasta|entre la (?:captura|muestra) y) el final\??"
    r"|(?:calcula|dime|indica) (?:la lectura pendiente|los gib pendientes|la diferencia de lectura)"
    r"|calcula (?:los|cuántos) gib(?: de lectura)? (?:que )?(?:faltan|faltaban|faltaba leer)"
    r" (?:hasta (?:estar listo|el final observado)|para alcanzar la lectura final medida)(?: según la captura)?)"
)
RANGE = re.compile(
    rf"(?:la |el )?(?:lectura(?: acumulada)?|contador) (?:(?:creció|pasó|avanzó) )?(?P<from>desde|de) "
    rf"(?P<start>\[[abc]\] gib) {WHEN} (?P<to>hasta|a) (?P<end>\[[abc]\] gib) {END}"
)
GIB = re.compile(r"(?<![\w.,])(?:0|[1-9][0-9]{0,8})(?:,[0-9]{1,3})?(?= GiB\b)")


def disk(text):
    # The panel may present a rounded decimal comma. Preserve the number of decimal places.
    # Mask with 0 for the existing structural check. Keep actual amounts apart until assignment.
    values = GIB.findall(text)
    if len(values) != 3:
        raise ValueError("Se necesitan tres cantidades en GiB")
    places = max(len(s.partition(",")[2]) for s in values)
    scale = 10**places
    amounts = []
    for number in values:
        whole, _, fraction = number.partition(",")
        amounts.append(int(whole) * scale + int(fraction.ljust(places, "0") or "0"))
    sample = readings.parse(GIB.sub("0", text))
    facts, query = parts(sample.masked)
    if not re.fullmatch(DISK_QUERY, query):
        raise ValueError("No se identifica la diferencia solicitada")
    rows = []
    for clause in facts:
        interval = RANGE.fullmatch(clause)
        if interval:
            if (interval["from"], interval["to"]) not in (("desde", "hasta"), ("de", "a")):
                raise ValueError("Intervalo ambiguo")
            rows += ["muestra " + interval["start"], "lectura final " + interval["end"]]
        else:
            rows.extend(re.split(r" (?:de un|del) (?=(?:archivo|fichero) de \[)", clause))
    order = classify(rows, DISK, readings.ROLES)
    data = dict(zip(order, amounts, strict=True))
    left = data["final"] - data["muestra"]
    if left < 0:
        raise ValueError("El contador disminuye")

    def render(n):
        if not places:
            return n
        whole, cents = divmod(n, scale)
        return f"{whole},{cents:0{places}d}"

    return Result("nvme", str(render(left)), {label: render(n) for label, n in data.items()}, order)


# Each line describes one role. Package size is not a second item category.
UNIT = r"(?:piezas?|unidad(?:es)?|libros?|tornillos?|cajas?|artículos?|botellas?|paquetes?)"
PACK = re.compile(
    r"(?:(?:entrada|recepción)(?: de)?|recibimos|entra(?:n|ron)|llega(?:n|ron)|se incorporaron"
    r"|(?:la única )?entrada fue de):? \[lotes\] (?P<pack>paquete|caja|lote|bulto)s?"
    rf" (?:con|de) \[tamaño\](?: {UNIT})?(?: cada un(?P<gender>[ao])| por (?P=pack))?"
)
STOCK = {
    "inicial": (
        r"(?:(?:inventario|existencias|stock) (?:de apertura|inicial)(?: de)?"
        r"|(?:inicial|apertura)(?: con)?|al (?:abrir|comenzar|empezar|inicio) (?:había|contábamos|se contaron)"
        rf"|partimos de|(?:el )?recuento (?:inicial|al empezar el día) (?:es|fue) de|había):? @(?: {UNIT})?(?: al empezar)?"
    ),
    "salidas": (
        r"(?:(?:salidas(?: de)?|devolvimos|envío al proveedor de|salen|salieron):? @(?: "
        rf"{UNIT})?(?: de vuelta)?(?: al proveedor| hacia el proveedor| a la editorial| al fabricante)?(?: por defectos)?"
        rf"|(?:(?:hubo )?una devolución de|devoluciones:?|se devolvieron) @(?: {UNIT})? (?:al proveedor|al fabricante))"
    ),
    "reservadas": (
        r"(?:(?:reservas|reservad[ao]s|apartad[ao]s|(?:tenemos )?una reserva de|se han reservado)"
        rf":? @(?: {UNIT})?(?: que aún no (?:han salido|salieron))?"
        r"|(?:hay|se guardan|las estanterías incluyen|quedan|quedaron) "
        rf"(?:apartad[ao]s @ {UNIT}|@ (?:{UNIT} )?(?:reservad[ao]s|apartad[ao]s))"
        r"(?: que permanecen dentro| en el almacén| dentro del almacén| en las estanterías)?)"
    ),
}
TOTAL = rf"(?:el total|el stock|las existencias|la cantidad|(?:el número de )?l[oa]s {UNIT}|tod[ao]s l[oa]s {UNIT})"
BASE = r"(?:calcula|dime|indica|cuenta) "
HELD = r"(?:las reservas|l[oa]s (?:que siguen )?(?:apartad[ao]s|reservad[ao]s))"
MEASURE = {
    "fisico": (
        rf"(?:{BASE}{TOTAL} (?:físic[ao]s?|presentes?)(?: de {UNIT})?"
        rf"(?:,? (?:con|incluyendo|contando)(?: también)? {HELD}|, también {HELD})?"
        rf"|(?:dime |¿)?cuánt[ao]s (?:hay|quedan) (?:contando|incluyendo)(?: también)? {HELD}\??)"
    ),
    "disponible": (
        rf"(?:{BASE}{TOTAL} (?:disponibles?|libres?|sin reservar)(?: para (?:la )?venta)?"
        rf"(?: (?:excluyendo|descontando) {HELD})?"
        rf"|(?:dime |¿)?cuánt[ao]s(?: {UNIT})? (?:quedan (?:disponibles|libres)(?:,? sin {HELD})?"
        rf"|(?:puedo|podemos|se pueden) (?:vender|ofrecer) sin (?:tocar|incluir|vender) {HELD})\??)"
    ),
}


def stock(text):
    shipment = inventory.parse(text)
    facts, query = parts(shipment.masked)
    if facts and facts[0] in ("parte del almacén", "inventario", "parte de inventario"):
        facts.pop(0)
    # Each complete clause must still match a whole field after splitting.
    rows = []
    for clause in facts:
        rows.extend(re.split(r", | y ", clause.removeprefix("durante el día ")))
    packs = [match for s in rows if (match := PACK.fullmatch(s))]
    if len(packs) != 1:
        raise ValueError("Se necesita una sola entrada")
    pack = packs[0]
    if pack["gender"] and (pack["gender"] == "a") != (pack["pack"] == "caja"):
        raise ValueError("Entrada ambigua")
    rows.remove(pack[0])
    # Don't count the package itself as the unit for individual items.
    contents = pack[0].partition("[tamaño]")[2].partition(" por ")[0]
    units = {
        "unidad" if w == "unidades" else w.removesuffix("s")
        for part in [*rows, contents, query]
        for w in re.findall(rf"\b{UNIT}\b", part)
    }
    if len(units) > 1:
        raise ValueError("Unidades distintas")
    measure = match_role(query, MEASURE)
    order = classify(rows, STOCK, inventory.ROLES)
    data = inventory.values(shipment, " ".join(order), measure)
    values = inventory.calculate(data)
    return Result("inventario", str(values.pop("resultado")), values, order)


# The expected input is a fictional example table. Labels never confer permissions.
STATUS = {
    "aprobado": r"(?:aprobado|autorizado|con autorización(?: de inicio)?|permiso concedido)",
    "pendiente": r"(?:pendiente(?: de revisión)?|en espera)",
    "rechazado": r"(?:rechazado|denegado|sin autorización)",
}


def status(text):
    table, question = labels.split_table(text)
    query = (
        re.sub(r"[?.] solo (?:el número|el id)\.?$", "", question.lower())
        .removesuffix(".")
        .removesuffix("?")
    )
    request = re.fullmatch(
        r"(?:indica|dime|selecciona|devuelve|dame|elige|¿?qué)(?: solo)? (?:la |el )?(?:únic[oa] )?"
        r"(?:(?:referencia|etiqueta|id|identificador|número|registro|código) )?"
        r"(?:figura como |está )?([a-záéíóúüñ ]+)",
        query,
    )
    if not request:
        raise ValueError("Solo se admite una consulta de etiqueta")
    expression = re.sub(r"\b(aprobad|autorizad|rechazad|denegad)a\b", r"\1o", request.group(1))
    state = match_role(expression, STATUS)
    matches = [identifier for identifier, label in table if label == state]
    if len(matches) != 1:
        raise ValueError("Falta una coincidencia única")
    return Result("prioridad", matches[0], dict(estado=state), ())


def resolve(kind, text):
    if type(kind) is not str or kind not in TYPES:
        raise ValueError("Tipo de parte desconocido")
    route = {"nvme": disk, "inventario": stock, "prioridad": status}[kind]
    return route(normalized(text))


def main(argv=None):
    cli = argparse.ArgumentParser(
        description="Lee un parte local sin conectarse a ningún servicio."
    )
    opts = cli.add_mutually_exclusive_group(required=True)
    opts.add_argument("--demo", action="store_true")
    opts.add_argument("--stdin", choices=TYPES, metavar="TIPO", help="nvme, inventario o prioridad")
    args = cli.parse_args(argv)
    try:
        cases = (
            EXAMPLES.items()
            if args.demo
            else [(args.stdin, sys.stdin.buffer.read(4 * MAX + 1).decode("utf-8"))]
        )
        for kind, text in cases:
            print(json.dumps(asdict(resolve(kind, text)), ensure_ascii=False))
    except (ValueError, TypeError):
        print("Parte ambiguo o no compatible. Comprueba los campos.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
