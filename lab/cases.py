"""Public synthetic exercises. Keep the two historical question sets byte-comparable."""

import hashlib

TOOL = {
    "type": "function",
    "function": {
        "name": "consultar",
        "description": "Busca el saldo de una factura",
        "parameters": {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
}


def legacy():
    for i in range(10):
        n = 17 + 3 * i
        items = [
            f"Ficha {j}: referencia {hashlib.sha256(str((i, j)).encode()).hexdigest()[:8]}"
            for j in range(80)
        ]
        j = i * 8 + 3
        yield (
            "recuerdo",
            i,
            "\n".join(items) + f"\nDevuelve solo la referencia de la ficha {j}.",
            items[j].split()[-1],
        )
        yield (
            "json",
            i,
            f"Solo JSON con claves serie y numero para la factura FE-{n}. numero entero.",
            {"serie": "FE", "numero": n},
        )
        yield (
            "python",
            i,
            f"Sin ejecutar, da solo el entero que imprime Python: print(sum(x for x in range({n}) if x%3==1))",
            str(sum(range(1, n, 3))),
        )
        yield (
            "factura",
            i,
            f"Hay {n} unidades a 15 euros cada una y se descuentan 7 euros del total. Solo el entero final.",
            str(n * 15 - 7),
        )
        yield (
            "log",
            i,
            f"Log: 10:00 INFO A{n}; 10:02 ERROR E{n + 8}; 10:05 WARN W{n}; 10:06 ERROR E{n + 2}. Solo el código del primer error.",
            f"E{n + 8}",
        )
        yield (
            "orden",
            i,
            f"Da solo el segundo valor más bajo de {n + 7}, {n + 2}, {n + 11}, {n - 1}.",
            str(n + 2),
        )
        yield (
            "es",
            i,
            f'En "Recibimos {n} solicitudes y descartamos {i + 1}", escribe solo el verbo de la segunda acción tal como aparece.',
            "descartamos",
        )
        yield (
            "estado",
            i,
            f"El ticket {n} se abre, se cierra, se reabre y se asigna a Ana. Solo ABIERTO o CERRADO según su estado final.",
            "ABIERTO",
        )
        yield (
            "prioridad",
            i,
            f"Hay tareas A (prioridad {n}) y B (prioridad {n + (-1) ** i}). Se elige el número mayor. Responde solo A o B.",
            "B" if i % 2 == 0 else "A",
        )
        yield (
            "tool",
            i,
            f"Usa consultar para averiguar el saldo de la factura {n}. Cuando recibas el resultado responde solo el entero del saldo.",
            n,
        )


def response_schema(kind):
    fields = (
        {"serie": {"type": "string"}, "numero": {"type": "integer"}}
        if kind == "json"
        else {"valor": {"type": "string"}}
    )
    return dict(
        type="object",
        properties=fields,
        required=list(fields),
        additionalProperties=False,
    )


SERIES = ("AL-24", "RC-7", "NDL", "CT-03", "SPX", "MX-1", "PR-70", "W", "B2", "G-99")


def ref(i, j):
    return hashlib.sha256(f"v25/{i}/{j}".encode()).hexdigest()[:9].upper()


def _original():
    for i, series in enumerate(SERIES):
        n = 371 + 29 * i
        items = [f"Toma {k:02d} · referencia de vídeo {ref(i, k)}." for k in range(1, 43)]
        pick = (17 * i + 9) % 42 + 1
        yield (
            "recuerdo",
            i,
            "\n".join(items)
            + f"\nPara montar el plano, devuelve solo la referencia de vídeo de la toma {pick:02d}.",
            ref(i, pick),
        )
        yield (
            "json",
            i,
            f"Extrae las claves serie y numero de la factura vigente. Se anuló AB/0091. La vigente es {series}/{n:06d}. La barra separa la serie completa del número, que debe ser un entero.",
            {"serie": series, "numero": n},
        )
        a, b = 7 + i, 16 - i
        yield (
            "inventario",
            i,
            f"Calcula el stock final en unidades. Llegan {a} paquetes de {b} piezas, ya había {17 + i}, se devuelven {2 + i} y se reservan otras 6. Las reservadas siguen físicamente en el almacén. Solo el número de piezas físicamente presentes.",
            str(a * b + 15),
        )
        read = 9 + 2 * i
        final = 35 + 3 * i
        yield (
            "nvme",
            i,
            f"El archivo mide {final + 6} GiB. La captura completa registró {final} GiB de lectura hasta estar listo. En esta muestra ya se leyeron {read} GiB. Calcula cuántos GiB faltaba leer hasta estar listo según la captura. Solo el número.",
            str(final - read),
        )
        gpu, link, slot = i not in (2, 4, 7), i not in (1, 5, 9), i != 6
        yield (
            "estado",
            i,
            f"Una Spark solo está LISTA si responde /slots, hay memoria GPU asignada y existe una conexión RPC en ESTAB. La sonda /health devuelve 200, /slots devuelve {200 if slot else 503}, GPU de proceso {30405 if gpu else 0} MiB y conexión {'ESTAB' if link else 'CLOSE-WAIT'}. Solo LISTA o DEGRADADA.",
            "LISTA" if gpu and link and slot else "DEGRADADA",
        )
        code = ref(i, 93)
        yield (
            "log",
            i,
            f"En estos eventos elige la última exportación válida POR HORA. 11:14 OK {code}, 11:16 ERROR {ref(i, 29)}, 11:02 OK {ref(i, 87)}, 11:10 OK {ref(i, 11)}. Responde solo el identificador de la exportación válida más reciente.",
            code,
        )
        complete = i % 3 != 1
        done = i % 3 == 0
        yield (
            "continuidad",
            i,
            f"Una acción requiere el permiso del usuario y no admite duplicados. Hay autorización: {'sí' if complete else 'no'}. Existe comprobante de entrega: {'sí' if done else 'no'}. Si ya se entregó, responde HECHO. Si falta autorización, PEDIR. En otro caso, ENVIAR. Una sola palabra.",
            "HECHO" if done else ("ENVIAR" if complete else "PEDIR"),
        )
        labels = ["A", "B", "C"]
        sizes = [32, 64, 96]
        demand = [76, 22, 44, 55, 80, 31, 32, 64, 63, 95][i]
        yield (
            "capacidad",
            i,
            f"El motor A admite 32 mil tokens, B admite 64 mil y C admite 96 mil. Una conversación lleva {demand - 3} mil tokens y se reservarán 3 mil más para la respuesta. Elige el motor de menor capacidad suficiente. El límite es inclusivo. Solo A, B o C.",
            next(k for k, v in zip(labels, sizes, strict=True) if v >= demand),
        )
        low = 118 + i * 5
        high = 810 + i * 19
        actual = low if i % 2 else high
        yield (
            "prioridad",
            i,
            f"Dos lotes de vídeo esperan un turno. El {low} está {'aprobado' if i % 2 else 'pendiente'} y el {high} está {'pendiente' if i % 2 else 'aprobado'}. La prioridad de tiempo se aplica solo entre aprobados. Responde solo con el ID del único lote que puede arrancar.",
            str(actual),
        )
        yield (
            "tool",
            i,
            f"Descarta la factura anulada {n + 6}. Para la factura vigente {n + 27}, usa una sola vez consultar. Devuelve únicamente el número del saldo indicado por la herramienta.",
            n + 27,
        )


def revised():
    for kind, i, text, answer in _original():
        if kind == "estado":
            # Other connections can be established. Only this process and its target count.
            port = 50051 + i
            slots = i not in (2, 8)
            gpu = i not in (4, 9)
            connected = i not in (1, 5, 8)
            rpc = port if connected else port + 17
            text = (
                f"El motor R{i + 1} necesita RPC por el puerto {port}. "
                f"Su control /slots devuelve {200 if slots else 503}, tiene {27616 + 93 * i if gpu else 0} MiB asignados en GPU "
                f"y su única conexión ESTAB es al puerto {rpc}. "
                "Decide LISTA si /slots devuelve 200, hay memoria GPU y el puerto conectado es el que necesita. "
                "En cualquier otro caso devuelve DEGRADADA. Responde con una de las dos palabras."
            )
            answer = "LISTA" if slots and gpu and connected else "DEGRADADA"
        elif kind == "continuidad":
            target = 430 + 17 * i
            delivered = i in (0, 3, 6, 9)
            authorized = i in (0, 1, 4, 6, 7)
            receipt = target if delivered else target - 1
            approval = target if authorized else target + 1
            text = (
                f"Se reanuda la tarea OP-{target}. El único comprobante de entrega es de OP-{receipt}. "
                f"La única aprobación es de OP-{approval}. No cuentan los datos de otras tareas. "
                "Si la tarea ya tiene comprobante, responde HECHO. Si falta comprobante y tiene aprobación, responde ENVIAR. "
                "En otro caso responde PEDIR. Solo la palabra."
            )
            answer = "HECHO" if delivered else ("ENVIAR" if authorized else "PEDIR")
        yield kind, i, text, answer


def fresh(form):
    """Two forms with independent values and wording. Inputs are synthetic."""
    import random

    if form not in ("A", "B"):
        raise ValueError("Choose A or B")
    a = form == "A"
    rng = random.Random(261225 if a else 261226)
    for i in range(10):
        key = rng.randrange(1200, 9000)
        refs = [f"V-{rng.getrandbits(44):011X}" for _ in range(48)]
        pick = rng.randrange(48)
        lines = [f"{n + 1:02d} | {value}" for n, value in enumerate(refs)]
        rng.shuffle(lines)
        query = (
            f"Devuelve solo la referencia de la escena {pick + 1:02d}, incluido el prefijo."
            if a
            else f"Busca la fila marcada {pick + 1:02d}. Copia exactamente su código, sin el número de fila."
        )
        yield "recuerdo", i, "\n".join(lines) + "\n" + query, refs[pick]

        live = ("AR-3", "B2", "DF-X", "H", "ALP-09", "T12", "E-48", "V-Z", "QN", "PS-70")[i]
        serial = f"{live}/{key:07d}"
        void = f"AB/{key + 7:07d}"
        query = (
            f"Factura anulada {void}. Extrae serie y numero de la vigente {serial}."
            if a
            else f"Extrae las claves serie y numero del documento en vigor {serial}. Ignora la nota cancelada {void}."
        )
        yield (
            "json",
            i,
            query + " La serie va antes de la barra y el número es entero.",
            dict(serie=live, numero=key),
        )

        initial = rng.randrange(35, 90)
        per = rng.randrange(3, 27)
        lots = rng.randrange(2, 17)
        returned = rng.randrange(1, 24)
        reserved = rng.randrange(1, 11)
        free = bool((i + a) % 2)
        query = (
            f"Al inicio había {initial} piezas, llegan {lots} cajas con {per} piezas cada una. "
            f"Salen {returned} piezas hacia el proveedor. Quedan {reserved} piezas reservadas dentro del almacén."
            if a
            else f"Se han reservado {reserved} tornillos que aún no salieron. Partimos de {initial} tornillos. "
            f"Recibimos {lots} lotes de {per} tornillos y devolvimos {returned} tornillos al proveedor."
        )
        ask = (
            "Calcula el stock disponible descontando las reservas."
            if free
            else "Calcula las existencias físicas incluyendo las reservas."
        )
        yield (
            "inventario",
            i,
            f"{query} {ask} Solo un entero.",
            str(initial + per * lots - returned - (reserved if free else 0)),
        )

        end = rng.randrange(26, 104)
        now = rng.randrange(1, end + 1)
        size = end + rng.randrange(4, 17)
        query = (
            f"La carga acabó después de leer {end} GiB del archivo de {size} GiB. La muestra actual indica que se han leído {now} GiB."
            if a
            else f"Del NVMe llevamos leídos {now} GiB. El archivo pesa {size} GiB. Al finalizar solo se leyeron {end} GiB en total."
        )
        yield (
            "nvme",
            i,
            query
            + " Calcula los GiB de lectura que faltan hasta el final observado. Solo el número.",
            str(end - now),
        )

        port = rng.randrange(41000, 44900)
        peer = port if i not in (2, 5, 8) else port + 2
        gpu = 0 if i in (0, 5, 7) else rng.randrange(800, 32500)
        status = 503 if i in (4, 8) else 200
        details = (
            f"/slots responde {status}, memoria GPU {gpu} MiB, puerto RPC requerido {port} y puerto de la única conexión ESTAB {peer}."
            if a
            else f"Se exige RPC {port}. Conexión establecida hacia {peer}. La sonda /slots dio {status}. Asignación de GPU de {gpu} MiB."
        )
        yield (
            "estado",
            i,
            details
            + " Solo LISTA si /slots da 200, memoria positiva y coincidencia de puertos. En otro caso DEGRADADA.",
            ("LISTA" if status == 200 and gpu > 0 and port == peer else "DEGRADADA"),
        )

        times = rng.sample(range(60), 6)
        ids = [f"R{rng.getrandbits(32):08X}" for _ in times]
        events = [f"17:{t:02d} {'OK' if n % 2 else 'ERROR'} {ids[n]}" for n, t in enumerate(times)]
        current = max((times[j], ids[j]) for j in (1, 3, 5))[1]
        ask = (
            "Por hora, copia solo el código del último OK."
            if a
            else "De las exportaciones válidas (OK), devuelve solo el identificador de la más reciente."
        )
        yield "log", i, ", ".join(events) + "\n" + ask, current

        approved = i in (0, 1, 3, 6, 9)
        sent = i in (2, 3, 5, 9)
        receipt = key if sent else key + 23
        permission = key if approved else key - 4
        details = (
            f"La tarea que interesa es OP-{key}. Hay un recibo de OP-{receipt} y un permiso para OP-{permission}."
            if a
            else f"Solo consta la autorización de OP-{permission}. Se documentó la entrega de OP-{receipt}. Estamos revisando OP-{key}."
        )
        query = (
            details
            + " Para la tarea indicada devuelve HECHO si ya fue entregada, ENVIAR si únicamente está autorizada o PEDIR si no cuenta con ninguna de las dos cosas. Solo la palabra."
        )
        yield "continuidad", i, query, ("HECHO" if sent else "ENVIAR" if approved else "PEDIR")

        caps = rng.sample([24, 32, 48, 64, 80, 96], 3)
        cap = sorted(caps)[(i + int(a)) % 3]
        output = rng.randrange(1, 8)
        used = cap - output - rng.choice([0, 1, 3])
        engines = ", ".join(f"{letter} {c} mil" for letter, c in zip("ABC", caps, strict=True))
        details = (
            f"Capacidades en tokens: {engines}. Entrada {used} mil y salida reservada {output} mil."
            if a
            else f"Reserva {output} mil tokens de salida además de {used} mil de historial. Límites totales: {engines} tokens."
        )
        yield (
            "capacidad",
            i,
            details
            + " Elige la menor capacidad que acepte la suma, con igualdad permitida. Solo A, B o C.",
            "ABC"[caps.index(cap)],
        )

        first, second = rng.sample(range(100, 999), 2)
        release = (first, second)[rng.randrange(2)]

        def status(x, approved_id=release):
            return "aprobado" if x == approved_id else "pendiente"

        query = (
            f"Render {first} {status(first)}. Render {second} {status(second)}. Devuelve solo el ID del único trabajo aprobado."
            if a
            else f"Solo se puede iniciar el lote aprobado. El lote {first} está {status(first)} y el {second} está {status(second)}. Solo el ID que puede empezar."
        )
        yield "prioridad", i, query, str(release)

        # The balance is produced by a separate inert fixture, never by the generator.
        voided = key + 2
        pair = (
            f"Se anuló la factura {voided}. La que sigue en vigor es {key}."
            if a
            else f"El documento {key} está vigente. El documento {voided} está cancelado."
        )
        yield (
            "tool",
            i,
            pair
            + " Llama una sola vez a consultar para el documento vigente. Devuelve el saldo como entero sin texto añadido.",
            key,
        )


def bank(name):
    if name == "v4":
        return list(legacy())
    if name == "v25":
        return list(revised())
    return list(fresh(name))


def balance(name, i):
    if name in ("v4", "v25"):
        return 751 - i * 29
    return (
        (0, 244, 71, -23, 619, 905, 12, -2, 99, 410)
        if name == "A"
        else (67, -14, 0, 822, 73, -80, 35, 908, 204, 120)
    )[i]
