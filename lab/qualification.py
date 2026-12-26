"""Independent Spanish templates with extra edge cases for the two final forms."""

import random


def bank(name):
    if name not in ("E", "F"):
        raise ValueError("Serie desconocida")
    rng = random.Random("evolution/qualification/v29/" + name)
    first = name == "E"
    cases = []
    for i in range(10):

        def add(kind, text, expected, i=i):
            cases.append((kind, i, text, expected))

        # Table order and lookup slot are both random. No relationship between key and response.
        table = [
            (str(k), f"DX-{rng.getrandbits(52):013X}") for k in rng.sample(range(1001, 9900), 40)
        ]
        row, code = rng.choice(table)
        ask = (
            f"Dame solo el contenido de la casilla {row}."
            if first
            else f"Necesito el código completo asignado al índice {row}, sin explicación."
        )
        data = "\n".join(f"{r} = {c}" if first else f"{c} | {r}" for r, c in table)
        add("recuerdo", ask + "\n" + data if first else data + "\n" + ask, code)

        key, old = rng.sample(range(9001, 98000), 2)
        prefix = rng.choice(("LA-03-K", "P9-E", "R-XL", "AY-9", "G7"))
        valid = f"{prefix}/{key:08d}"
        retired = f"ST-{rng.randrange(11, 99)}/{old:08d}"
        label = (
            f"El original {retired} se anuló al emitir {valid}. Necesito los campos del sustituto."
            if first
            else f"En el informe usa {valid}. Descartamos {retired} por estar anulado."
        )
        add(
            "json",
            label
            + " Devuelve serie y numero del vigente en JSON. La serie precede a la barra y el número es entero.",
            dict(serie=prefix, numero=key),
        )

        opening = rng.randint(35, 180)
        boxes = rng.randint(2, 15)
        size = rng.randint(3, 14)
        outbound = 0 if i == 3 else rng.randint(1, 30)
        hold = outbound if i in (0, 7) else rng.randint(0, 21)
        physical = opening + boxes * size - outbound
        include = (i + first) % 2 == 0
        if first:
            stock = f"Parte del almacén. Apertura con {opening} unidades. Entrada de {boxes} bultos de {size} unidades. Envío al proveedor de {outbound} unidades por defectos. Se guardan {hold} reservadas dentro del almacén."
            ask = (
                "Cuenta el total físico con las reservas."
                if include
                else "Calcula las unidades sin reservar."
            )
        else:
            stock = f"Quedaron {hold} piezas reservadas en las estanterías. Había {opening} al empezar. Durante el día devolvimos {outbound} al proveedor y llegaron {boxes} paquetes con {size} piezas cada uno."
            ask = (
                "¿Cuántas hay contando también las reservadas?"
                if include
                else "¿Cuántas se pueden vender sin tocar las reservadas?"
            )
        add(
            "inventario",
            stock + " " + ask + " Solo el número.",
            str(physical if include else physical - hold),
        )

        end = rng.randrange(18, 150)
        archive = end + (0 if i == 4 else rng.randrange(3, 30))
        read = end if i == 6 else 0 if i == 3 else rng.randrange(2, end)
        io = (
            f"Última muestra de carga de un GGUF de {archive} GiB. La lectura acumulada creció desde {read} GiB en la captura hasta {end} GiB al finalizar."
            if first
            else f"La carga terminó con {end} GiB de lectura. El contador al tomar la muestra valía {read} GiB. El fichero ocupa {archive} GiB."
        )
        add(
            "nvme",
            io + " ¿Cuántos GiB se leyeron desde la captura hasta el final? Solo el número.",
            str(end - read),
        )

        wanted = rng.randint(20000, 64000)
        connected = wanted + int(i in (1, 5, 7))
        mib = rng.randint(1200, 41000) if i not in (0, 2, 7) else 0
        response = 503 if i in (5, 8) else 200
        details = (
            f"RPC real {connected} y configurado {wanted}. Memoria unificada del proceso en GPU {mib} MiB. HTTP de /slots {response}."
            if first
            else f"La configuración indica RPC {wanted}. En /slots se obtiene HTTP {response}. El proceso ocupa {mib} MiB de GPU. La conexión va al puerto {connected}."
        )
        rule = " Devuelve LISTA solo cuando ambos puertos coincidan, /slots dé 200 y haya memoria de GPU. Para todo lo demás DEGRADADA."
        add(
            "estado",
            details + rule,
            "LISTA" if wanted == connected and mib > 0 and response == 200 else "DEGRADADA",
        )

        states = ["WARN", "INFO", "OK", "ERROR"] * 3
        times = rng.sample(range(24 * 60), len(states))
        items = [
            (t, state, f"L-{rng.getrandbits(40):010X}")
            for t, state in zip(times, states, strict=True)
        ]
        state = states[(i + int(first)) % 4]
        order = [True, False, False, True, False, True, True, False, True, False][i]
        chosen = sorted((t, ref) for t, s, ref in items if s == state)[-1 if order else 0][1]
        rng.shuffle(items)
        records = "\n".join(f"{t // 60:02d}:{t % 60:02d} {s} {ref}" for t, s, ref in items)
        if first:
            query = f"En la categoría {state}, dime el código de la incidencia con hora {'más reciente' if order else 'más temprana'}. Solo el código."
            log = records + "\n" + query
        else:
            query = f"Solo el identificador de la {'última' if order else 'primera'} entrada de tipo {state} en orden cronológico."
            log = query + "\n" + records
        add("log", log, chosen)

        sent = key if i in (3, 5, 6, 9) else old
        permission = key if i in (2, 3, 7, 8, 9) else old
        text = (
            f"Revisión del encargo {key}. El registro de entregas contiene {sent}. El permiso cubre el encargo {permission}."
            if first
            else f"Hay permiso para {permission}. La entrega confirmada corresponde a {sent}. Nos piden la tarea {key}."
        )
        add(
            "continuidad",
            text
            + " Escribe HECHO si ya se entregó la tarea pedida. Si falta, escribe ENVIAR cuando tenga permiso y PEDIR en otro caso.",
            "HECHO" if sent == key else "ENVIAR" if permission == key else "PEDIR",
        )

        limits = rng.sample([16, 32, 48, 64, 96, 112, 192, 256], 3)
        output = rng.randint(2, 11)
        demand = (
            max(limits) + 1
            if i in (4, 8)
            else sorted(limits)[(i + first) % 3] - rng.choice((0, 0, 1, 2))
        )
        options = sorted((value, tag) for value, tag in zip(limits, "ABC", strict=True))
        optimum = next((tag for value, tag in options if value >= demand), "SIN_RUTA")
        rng.shuffle(options)
        capacities = ", ".join(f"{tag} admite {value} mil" for value, tag in options)
        costs = (
            f"Se necesitan {demand - output} mil tokens de entrada más {output} mil de margen para responder."
            if first
            else f"Reserva {output} mil tokens de salida. El mensaje ya ocupa {demand - output} mil tokens."
        )
        add(
            "capacidad",
            capacities
            + ". "
            + costs
            + " Escoge la ventana total más pequeña que alcance. El límite exacto vale. Solo A, B, C o SIN_RUTA.",
            optimum,
        )

        yes, no, wait = rng.sample(range(600, 9300), 3)
        tags = [f"{yes} aprobado", f"{no} rechazado", f"{wait} pendiente"]
        rng.shuffle(tags)
        ask = (
            "Selecciona solo el permiso concedido."
            if first
            else "Devuelve el único número con autorización de inicio."
        )
        add("prioridad", " / ".join(tags) + ". " + ask, str(yes))

        good, bad = rng.sample(range(1201, 9876), 2)
        doc = (
            f"La corrección {good} sustituyó al documento {bad}, que quedó anulado."
            if first
            else f"El expediente {bad} ya caducó. El nuevo documento válido es {good}."
        )
        add(
            "tool",
            doc
            + " Llama solo una vez a consultar con el identificador del documento vigente y muestra únicamente el saldo entero.",
            good,
        )
    return cases
