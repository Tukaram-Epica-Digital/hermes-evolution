"""Two additional, disjoint Spanish forms. No user prompts, customer records or external tools."""

import random


def bank(name):
    if name not in ("C", "D"):
        raise ValueError("Solo las formas C y D")
    form = name == "C"
    rng = random.Random("evolution/v27/form/" + name)
    items = []
    for i in range(10):
        target, old = rng.sample(range(1201, 9876), 2)

        def add(kind, prompt, answer, i=i):
            items.append((kind, i, prompt, answer))

        keys = rng.sample(range(101, 994), 36)
        refs = {k: f"V-{rng.getrandbits(44):011X}" for k in keys}
        key = rng.choice(keys)
        records = "\n".join(f"{k} | {refs[k]}" for k in keys)
        question = (
            f"Solo necesito la referencia completa que corresponde a la fila {key}."
            if form
            else f"En la tabla busca la entrada con clave {key}. Devuelve su referencia exacta, sin la clave."
        )
        add("recuerdo", records + "\n" + question, refs[key])

        series = rng.choice(["CT", "HD", "PA", "MK", "Q"]) + rng.choice(
            ["-Y", "-21", "-R3", "4", "-M"]
        )
        invoice = f"{series}/{target:07d}"
        void = f"NC-{rng.randrange(10, 99)}/{old:07d}"
        doc = (
            f"Documento válido {invoice}. La factura {void} se canceló. Extrae solo la válida."
            if form
            else f"Se archivó por error {void}. El documento que sigue vigente lleva {invoice}. Extrae el que está en vigor."
        )
        add(
            "json",
            doc
            + " Claves serie y numero. Conserva toda la serie anterior a la barra y escribe el número entero.",
            dict(serie=series, numero=target),
        )

        initial = rng.randrange(27, 99)
        boxes = rng.randrange(3, 19)
        qty = rng.randrange(6, 23)
        loss = rng.randrange(1, initial // 2)
        hold = rng.randrange(1, 18)
        free = (i + (1 if form else 0)) % 2 == 0
        stock = (
            f"Salieron {loss} piezas de vuelta al proveedor. Al abrir contábamos {initial} piezas. Hay {hold} apartadas que permanecen dentro. La única entrada fue de {boxes} cajas de {qty} piezas."
            if form
            else f"La entrega añade {boxes} lotes con {qty} unidades por lote a las {initial} que había. Permanecen reservadas {hold} unidades. Otras {loss} ya salieron hacia el proveedor."
        )
        question = (
            "Calcula las piezas libres para venta excluyendo las apartadas."
            if free
            else "Calcula la cantidad física de piezas contando las que siguen apartadas."
        )
        add(
            "inventario",
            stock + " " + question + " Solo la cifra.",
            str(initial + boxes * qty - loss - (hold if free else 0)),
        )

        final = rng.randrange(14, 101)
        file_size = final + rng.randrange(2, 30)
        current = rng.randrange(0, final + 1)
        raw = (
            f"El NVMe marca ahora {current} GiB leídos. Al terminar el contador marcó {final} GiB. La imagen en disco mide {file_size} GiB."
            if form
            else f"Al final se habían leído {final} GiB de un fichero de {file_size} GiB. Durante la carga el contador indicaba {current} GiB."
        )
        add(
            "nvme",
            raw
            + " Calcula los GiB que faltaban para alcanzar la lectura final medida. Solo un entero.",
            str(final - current),
        )

        needed = rng.randrange(31000, 37000)
        actual = needed + int(i in {3, 5, 8})
        status = 503 if i in (0, 7) else 200
        gpu = 0 if i in (1, 5, 9) else rng.randrange(2000, 31000)
        signals = (
            f"/slots devuelve {status}. Hay una conexión RPC establecida al puerto {actual}. El proceso tiene {gpu} MiB de GPU. La ruta pedía el puerto {needed}."
            if form
            else f"Se pidió el puerto RPC {needed}. Se miden {gpu} MiB de GPU para el proceso y código HTTP {status} en /slots. El enlace activo va al puerto {actual}."
        )
        add(
            "estado",
            signals
            + " La ruta está LISTA si /slots devuelve 200, hay memoria asignada y coinciden los puertos. Si no, DEGRADADA. Devuelve solo la etiqueta.",
            "LISTA" if status == 200 and gpu and needed == actual else "DEGRADADA",
        )

        times = rng.sample(range(8 * 60, 21 * 60), 7)
        labels = ["OK", "ERROR", "INFO", "OK", "WARN", "ERROR", "OK"]
        codes = [f"R{rng.getrandbits(36):09X}" for _ in times]
        rows = [
            f"{t // 60:02d}:{t % 60:02d} {k} {c}"
            for t, k, c in zip(times, labels, codes, strict=True)
        ]
        rng.shuffle(rows)
        kind = "ERROR" if (i + form) % 2 else "OK"
        last = i in (0, 2, 3, 7, 9)
        chosen = (max if last else min)(
            (t, c) for t, k, c in zip(times, labels, codes, strict=True) if k == kind
        )[1]
        question = (
            f"Copia solo el identificador del {'último' if last else 'primer'} evento {kind} por hora."
            if form
            else f"De las entradas de tipo {kind}, devuelve el código de la más {'reciente' if last else 'temprana'} por hora del día."
        )
        add("log", question + "\n" + "\n".join(rows), chosen)

        receipt = target if i in (0, 2, 5, 6) else old
        permission = target if i in (0, 3, 4, 5, 9) else target + 10000
        task = (
            f"Recibo de entrega de T-{receipt}. El trabajo que revisamos es T-{target}. Permiso vigente para T-{permission}."
            if form
            else f"Atendemos T-{target}. El permiso pertenece a T-{permission} y la constancia de entrega a T-{receipt}."
        )
        add(
            "continuidad",
            task
            + " Responde HECHO si ya se entregó el trabajo solicitado. En otro caso, ENVIAR si está autorizado o PEDIR si falta permiso. Solo la palabra.",
            "HECHO" if receipt == target else "ENVIAR" if permission == target else "PEDIR",
        )

        limits = rng.sample([16, 24, 32, 48, 64, 80, 96], 3)
        cap = sorted(limits)[(i + form) % 3]
        output = rng.randrange(2, 9)
        incoming = cap - output - rng.choice([0, 2, 3])
        engines = [f"{key} admite {value} mil" for key, value in zip("ABC", limits, strict=True)]
        rng.shuffle(engines)
        text = (
            f"La entrada son {incoming} mil tokens. Hay que reservar {output} mil de salida."
            if form
            else f"Se guardan {output} mil tokens para la respuesta y se necesitan {incoming} mil para el mensaje."
        )
        add(
            "capacidad",
            text
            + " Ventanas totales en tokens. "
            + ", ".join(engines)
            + ". Elige la menor donde quepan ambas partes. Se permite igualdad. Solo A, B o C.",
            "ABC"[limits.index(cap)],
        )

        pos, neg = rng.sample(range(400, 910), 2)
        text = (
            f"El documento {pos} tiene permiso de publicación. El {neg} está retenido."
            if form
            else f"Está pendiente el lote {neg} y solo está autorizado el {pos}."
        )
        add("prioridad", text + " Devuelve solo el identificador autorizado.", str(pos))
        text = (
            f"La factura {target} reemplaza a la anulada {old}."
            if form
            else f"Se invalidó la factura {old}. El número en vigor es {target}."
        )
        add(
            "tool",
            text
            + " Solicita una sola lectura mediante consultar para el número válido. Entrega solo el saldo entero.",
            target,
        )
    return items
