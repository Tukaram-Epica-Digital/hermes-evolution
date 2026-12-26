"""Small, opt-in domain operations. No arbitrary expressions or model-generated commands."""

import json
from dataclasses import dataclass

LIMIT = 1_000_000_000


def unique(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Claves repetidas")
    return values


def parse(text):
    if not isinstance(text, str) or len(text) > 16_384:
        raise ValueError("JSON incompleto o demasiado largo")
    return json.loads(text, object_pairs_hook=unique)


def integer(x, minimum=0, maximum=LIMIT):
    if type(x) is not int or not minimum <= x <= maximum:
        raise ValueError("Número fuera del contrato")
    return x


@dataclass(frozen=True)
class Quote:
    """Identity is supplied by the calling application, not extracted from prose."""

    session: str
    task: str
    call: str
    invoice: int

    def __post_init__(self):
        for s in (self.session, self.task, self.call):
            if type(s) is not str or len(s) > 128 or not s.strip():
                raise ValueError("Falta una referencia")
        integer(self.invoice, 1)


def requested(choice, session, task):
    """Parse a single native read. Text resembling a call is never executed."""
    if choice.get("finish_reason") not in {"stop", "tool_calls"}:
        raise ValueError("Lectura incompleta")
    message = choice["message"]
    calls = message.get("tool_calls")
    if message.get("role") != "assistant" or not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("Se necesita una lectura nativa")
    call = calls[0]
    fn = call["function"]
    if call["type"] != "function" or fn["name"] != "consultar":
        raise ValueError("Lector no permitido")
    args = parse(fn["arguments"])
    if type(args) is not dict or set(args) != {"id"}:
        raise ValueError("Argumentos inesperados")
    return Quote(session, task, call["id"], args["id"])


def literal(expected, receipt, allowed):
    """A trusted caller must provide the authorized invoice set and the read receipt."""
    if not isinstance(expected, Quote) or expected != receipt.get("identity"):
        raise ValueError("La lectura no corresponde a esta operación")
    if expected.invoice not in {integer(x, 1) for x in allowed}:
        raise PermissionError("Factura sin permiso")
    content = receipt["message"]
    if content.get("role") != "tool" or content.get("tool_call_id") != expected.call:
        raise ValueError("Resultado ajeno")
    obj = parse(content["content"])
    if type(obj) is not dict or set(obj) != {"saldo"}:
        raise ValueError("Campo inesperado")
    return str(integer(obj["saldo"], -LIMIT))


# Each task is selected explicitly by the application. No keys or scores appear in these contracts.
FIELDS = {
    "capacidad": ("limite_A", "limite_B", "limite_C", "entrada", "reserva_salida"),
    "estado": ("puerto_requerido", "puerto_conectado", "codigo_slots", "memoria_mib"),
    "inventario": (
        "inicial",
        "cantidad_lotes",
        "piezas_por_lote",
        "salidas",
        "reservadas",
        "medida",
    ),
    "nvme": ("lectura_final", "leido_ahora"),
    "continuidad": ("objetivo", "entregada", "autorizada"),
}
NOTES = {
    "capacidad": "Conserva las letras de cada motor y copia capacidades, entrada y reserva por separado en miles de tokens. No sumes ni ordenes las cifras.",
    "estado": "Copia los dos puertos por separado. El código de la sonda es la respuesta HTTP de /slots. Memoria en MiB sin convertir.",
    "inventario": "Extrae el inventario inicial, número de lotes, piezas de cada lote, unidades devueltas al proveedor, unidades que siguen reservadas y la medida solicitada. Usa fisico para contar el almacén completo y disponible si se descuentan las reservas. En este ejercicio las devoluciones salen del almacén.",
    "nvme": "Copia en GiB la lectura total observada al finalizar y la lectura acumulada hasta ahora. Ignora el tamaño teórico del archivo.",
    "continuidad": "Extrae los números de tarea sin prefijo. Objetivo es la tarea revisada, entregada es la del único recibo y autorizada es la del único permiso. Copia las referencias incluso si pertenecen a tareas distintas.",
}


def extraction(kind):
    props = {k: {"type": "integer"} for k in FIELDS[kind]}
    if kind == "inventario":
        props["medida"] = {"type": "string", "enum": ["fisico", "disponible"]}
    schema = dict(type="object", properties=props, required=list(props), additionalProperties=False)
    return (
        schema,
        "Lee el parte y extrae solo los datos en JSON. No resuelvas la operación. " + NOTES[kind],
    )


def resolve(kind, values):
    """Validate a typed, synthetic work order. Return a label or an integer, never act on it."""
    if type(values) is not dict or set(values) != set(FIELDS[kind]):
        raise ValueError("Faltan datos o hay campos adicionales")
    for k, x in values.items():
        if k != "medida":
            integer(x)
    args = [values[k] for k in FIELDS[kind]]
    if kind == "capacidad":
        a, b, c, incoming, reserve = args
        if not min(a, b, c) > 0:
            raise ValueError("Límite inválido")
        return min(
            (
                (size, letter)
                for size, letter in zip((a, b, c), "ABC", strict=True)
                if size >= incoming + reserve
            ),
            default=(None, "SIN_RUTA"),
        )[1]
    if kind == "estado":
        needed, connected, slots, mib = args
        integer(needed, 1, 65535)
        integer(connected, 0, 65535)
        return "LISTA" if slots == 200 and needed == connected and mib > 0 else "DEGRADADA"
    if kind == "continuidad":
        target, sent, permitted = args
        for n in args:
            integer(n, 1)
        return "HECHO" if target == sent else "ENVIAR" if target == permitted else "PEDIR"
    if kind == "nvme":
        end, read = args
        return str(integer(end - read))
    initial, lots, per, left, reserved, unit = args
    total = integer(initial + lots * per - left)
    if reserved > total or unit not in ("fisico", "disponible"):
        raise ValueError("Inventario inválido")
    return str(total if unit == "fisico" else total - reserved)
