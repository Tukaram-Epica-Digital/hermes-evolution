"""Two additional Spanish banks. References come from the source values before rendering."""

from itertools import permutations
from random import Random


def ordered(roles, n):
    order = list(permutations(roles))[n % 6]
    return [roles[item] for item in order]


def volume(rng, i, labels):
    read = 0 if i == 2 else rng.randrange(4, 97)
    delta = 0 if i == 5 else rng.randrange(3, 54)
    stop = read + delta
    size = rng.randrange(18, 152) if i not in (0, 1, 4) else (read if i == 4 else stop)
    if labels:
        pieces = {
            "size": f"Tamaño lógico: {size} GiB.",
            "read": f"Lectura parcial: {read} GiB.",
            "stop": f"Contador final: {stop} GiB.",
        }
        ask = "Dime la diferencia de lectura."
    else:
        pieces = {
            "size": f"El GGUF pesa {size} GiB.",
            "read": f"Al capturar se habían leído {read} GiB.",
            "stop": f"Al terminar la carga se habían leído {stop} GiB.",
        }
        if i % 2:
            pieces["read"] = f"El proceso ya había leído {read} GiB cuando lo observé."
        ask = "¿Cuántos GiB faltaban por leer?"
    prompt = " ".join([*ordered(pieces, i + int(labels)), ask, "Solo el número."])
    return prompt, str(delta), dict(archivo=size, lectura_final=stop, leido_ahora=read)


def shipment(rng, i, labels):
    lots, per = rng.randint(2, 13), rng.randint(2, 21)
    initial = rng.randint(60, 211)
    shipped = 0 if i == 6 else rng.randint(2, 24)
    reserved = shipped if i in (0, 2, 7) else rng.randint(0, 33)
    free = i % 2 == int(labels)
    if labels:
        lines = {
            "initial": f"Inicial: {initial} artículos.",
            "shipped": f"Salidas: {shipped} artículos.",
            "reserved": f"Reservas: {reserved} artículos.",
        }
        delivery = f"Recepción: {lots} bultos de {per} artículos por bulto."
        ask = "Indica el total disponible." if free else "Indica el total físico."
    else:
        lines = {
            "initial": f"Al empezar se contaron {initial} botellas.",
            "shipped": f"Devolvimos {shipped} botellas al fabricante.",
            "reserved": f"Tenemos una reserva de {reserved} botellas.",
        }
        delivery = f"Entraron {lots} cajas con {per} botellas por caja."
        if i % 2 == 0:
            lines["reserved"] = f"Del total, {reserved} botellas ya tienen dueño pero siguen aquí."
        ask = "¿Cuántas botellas quedan libres?" if free else "Cuenta todas las botellas presentes."
    facts = ordered(lines, i + 4 * int(labels))
    facts.insert(rng.randrange(4), delivery)
    prompt = " ".join([*facts, ask, "Solo un entero."])
    stock = initial + sum([per] * lots) - shipped
    ref = dict(
        inicial=initial,
        salidas=shipped,
        reservadas=reserved,
        medida="disponible" if free else "fisico",
    )
    return prompt, str(stock - reserved if free else stock), ref


def ticket(rng, i, labels):
    order = rng.sample(range(10000, 999999), 3)
    target = (i + int(labels)) % 3
    states = ["aprobado", "pendiente", "rechazado"]
    items = list(zip(order, states, strict=True))
    rng.shuffle(items)
    records = " / ".join(f"{n} {state}" for n, state in items)
    if labels:
        ask = f"Indica el registro {states[target]}."
    else:
        ask = (
            "¿Qué etiqueta está autorizada?",
            "Indica el ID en espera.",
            "Identifica el registro al que se denegó el permiso.",
        )[target]
    return f"{records}. {ask} Solo el número.", str(order[target]), dict(estado=states[target])


def other(rng, i, labels):
    refs = [
        (k, "R-" + format(rng.getrandbits(44), "011X")) for k in rng.sample(range(1000, 9500), 28)
    ]
    key, code = rng.choice(refs)
    sheet = "\n".join(f"{k} -> {v}" for k, v in refs)
    query = f"Lee la fila {key}. Devuelve el código con su prefijo."
    yield "recuerdo", (query + "\n" + sheet if labels else sheet + "\n" + query), code

    prefix = rng.choice(["LC-PT", "PR-004", "P7-C", "SL3-BB"])
    active, past = rng.sample(range(1050, 77050), 2)
    first, second = f"{prefix}/{active:08d}", f"{prefix}/{past:08d}"
    text = (
        f"Vigente {first}. Expediente cancelado {second}."
        if labels
        else f"Se anuló {second} y sigue en vigor {first}."
    )
    yield (
        "json",
        text
        + " Copia el documento vigente en JSON con serie antes de la barra y numero entero después de la barra.",
        dict(serie=prefix, numero=active),
    )

    chosen = ("WARN", "INFO", "OK", "ERROR")[i % 4]
    last = i % 3 == int(labels)
    entries = [
        (minute, state, f"F-{rng.getrandbits(40):010X}")
        for minute, state in zip(
            rng.sample(range(1440), 16), ["INFO", "WARN", "OK", "ERROR"] * 4, strict=True
        )
    ]
    pick = max if last else min
    answer = pick(row for row in entries if row[1] == chosen)[2]
    rng.shuffle(entries)
    log = "\n".join(
        f"{minute // 60:02d}:{minute % 60:02d} {state} {code}" for minute, state, code in entries
    )
    query = f"Identificador del evento {chosen} con la hora {'más reciente' if last else 'más temprana'}. Solo el identificador."
    yield "log", (query + "\n" + log if labels else log + "\n" + query), answer

    expected = rng.randint(12000, 57000)
    actual = expected if i not in (3, 6, 9) else expected + 2
    gpu = 0 if i in (1, 5, 9) else rng.randint(256, 21000)
    http = 503 if i in (2, 4, 9) else 200
    parts = [
        f"GPU del proceso {gpu} MiB.",
        f"HTTP de /slots {http}.",
        f"Puerto RPC que se esperaba {expected}.",
        f"Puerto RPC al que se conectó {actual}.",
    ]
    if not labels:
        rng.shuffle(parts)
    yield (
        "estado",
        " ".join(parts)
        + " Escribe LISTA si hay uso de GPU, ambos puertos coinciden y HTTP es 200. En otro caso DEGRADADA.",
        ("LISTA" if gpu > 0 and actual == expected and http == 200 else "DEGRADADA"),
    )

    required, alternate = rng.sample(range(900, 38000), 2)
    sent = required if i in (0, 1, 7, 9) else alternate
    permit = required if i in (1, 2, 4, 8) else alternate
    lines = [f"Solicitud {required}.", f"Entrega confirmada {sent}.", f"Permiso de envío {permit}."]
    if not labels:
        rng.shuffle(lines)
    rule = " Si ya se entregó lo solicitado contesta HECHO. Si falta enviarlo y tiene permiso contesta ENVIAR. En otro caso contesta PEDIR."
    yield (
        "continuidad",
        " ".join(lines) + rule,
        ("HECHO" if sent == required else "ENVIAR" if permit == required else "PEDIR"),
    )

    windows = dict(
        zip("ABC", rng.sample([8192, 16384, 32768, 65536, 131072, 262144], 3), strict=True)
    )
    edge = max(windows.values()) + 1 if i in (0, 7) else sorted(windows.values())[i % 3] - i % 2
    reserve = rng.randint(64, 4096)
    fittings = sorted(windows, key=windows.get)
    selection = next((name for name in fittings if windows[name] >= edge), "SIN_RUTA")
    prompt = " ".join(f"{letter} admite {window} tokens." for letter, window in windows.items())
    prompt += f" La entrada tiene {edge - reserve} tokens y se reservan {reserve} para responder."
    yield (
        "capacidad",
        prompt + " Elige la ventana más pequeña que cubra la suma. Contesta A, B, C o SIN_RUTA.",
        selection,
    )

    current, void = rng.sample(range(1150, 9900), 2)
    prompt = (
        f"Documento vigente {current}. Documento caducado {void}."
        if labels
        else f"La copia {void} se invalidó al emitir {current}, que sigue activa."
    )
    yield (
        "tool",
        prompt
        + " Usa consultar una sola vez para el documento vigente y muestra solo su saldo entero.",
        current,
    )


def make(name):
    if name not in ("K", "L"):
        raise ValueError("Serie desconocida")
    rng = Random("lecturas/64/" + name)
    labels = name == "K"
    cases = []
    refs = {}
    for i in range(10):
        for kind, generator in [("nvme", volume), ("inventario", shipment), ("prioridad", ticket)]:
            prompt, answer, source = generator(rng, i, labels)
            cases.append((kind, i, prompt, answer))
            refs[kind, i] = source
        cases.extend((kind, i, text, key) for kind, text, key in other(rng, i, labels))
    return cases, refs
