"""Two fixed 100-question Spanish sets. The expected answers stay on the client."""

import random


def make(name):
    if name not in ("I", "J"):
        raise ValueError("Serie desconocida")
    rng = random.Random("forms/receipts/52/" + name)
    first = name == "I"
    batch = []
    keys = {}
    for i in range(10):

        def add(kind, text, answer, *, extra=None, i=i):
            batch.append((kind, i, text, answer))
            if extra is not None:
                keys[kind, i] = extra

        rows = [
            (idx, f"TK-{rng.getrandbits(44):011X}") for idx in rng.sample(range(1000, 9980), 36)
        ]
        row, value = rng.choice(rows)
        if first:
            table = "\n".join(f"{key} | {ref}" for key, ref in rows)
            text = f"Copia el código completo de la fila {row}. Solo el código.\n" + table
        else:
            table = "\n".join(f"{ref} corresponde a {key}" for key, ref in rows)
            text = table + f"\nPara {row}, devuelve únicamente el identificador que empieza por TK."
        add("recuerdo", text, value)

        serial = rng.choice(("AX-L", "P3-Q", "S-T1", "M0-22"))
        uid, outdated = rng.sample(range(1500, 999990), 2)
        live = f"{serial}/{uid:07d}"
        void = f"VC-10/{outdated:07d}"
        note = (
            f"El acta registra {live} como definitiva y {void} como anulada."
            if first
            else f"El vale {void} ya no sirve. Lo reemplazó {live}, que sí está en vigor."
        )
        add(
            "json",
            note
            + " Extrae serie y numero de la referencia válida en JSON. La serie va antes de la barra y el número es entero.",
            dict(serie=serial, numero=uid),
        )

        opening, lots, per = rng.randint(80, 165), rng.randint(2, 12), rng.randint(3, 19)
        loss = 0 if i == 1 else rng.randint(2, 32)
        held = loss if i in (0, 3) else rng.randint(0, 27)
        free = (i + first) % 2 == 0
        if first:
            lines = [
                ("inicial", f"Al comenzar había {opening} piezas."),
                ("salidas", f"Hubo una devolución de {loss} piezas al proveedor."),
                ("reservadas", f"Las estanterías incluyen {held} piezas reservadas."),
            ]
            inbound = f"Recibimos {lots} cajas con {per} piezas cada una."
            query = (
                "¿Cuántas puedo ofrecer sin vender las reservadas?"
                if free
                else "Cuenta todas las piezas presentes, también las reservadas."
            )
        else:
            lines = [
                ("inicial", f"Inventario de apertura de {opening} libros."),
                ("salidas", f"Salieron {loss} libros de vuelta a la editorial."),
                ("reservadas", f"Quedan apartados {held} libros en el almacén."),
            ]
            inbound = f"Llegaron {lots} paquetes de {per} libros."
            query = (
                "Dime cuántos libros quedan libres, sin los apartados."
                if free
                else "Dime cuántos quedan incluyendo los apartados."
            )
        rng.shuffle(lines)
        order = " ".join(role for role, _ in lines)
        lines.insert(rng.randrange(4), ("", inbound))
        count = opening + sum(per for _ in range(lots)) - loss - (held if free else 0)
        add(
            "inventario",
            " ".join(part for _, part in lines) + " " + query + " Solo la cifra.",
            str(count),
            extra=(order, "disponible" if free else "fisico"),
        )

        before = 0 if i == 2 else rng.randint(2, 85)
        extra = 0 if i == 3 else rng.randint(4, 51)
        finish = before + extra
        archive = finish + (0 if i == 4 else -2 if i in (6, 8) else rng.randint(1, 21))
        if first:
            info = [
                ("muestra", f"En la captura intermedia iban {before} GiB leídos."),
                ("archivo", f"El tamaño lógico del archivo era de {archive} GiB."),
                ("final", f"El contador llegó a {finish} GiB al finalizar la carga."),
            ]
        else:
            info = [
                ("muestra", f"Lectura acumulada al tomar la muestra, {before} GiB."),
                ("archivo", f"El fichero ocupa {archive} GiB en disco."),
                (
                    "final",
                    f"Se observaron en total {finish} GiB de lectura al quedar listo el modelo.",
                ),
            ]
        rng.shuffle(info)
        query = "¿Cuántos GiB se leyeron entre la muestra y el final? Solo el número."
        add(
            "nvme",
            " ".join(part for _, part in info) + " " + query,
            str(extra),
            extra=" ".join(role for role, _ in info),
        )

        rpc = rng.randint(17000, 54000)
        actual = rpc + int(i in (1, 5, 8))
        gpu = 0 if i in (0, 6, 8) else rng.randint(111, 24576)
        http = 500 if i in (2, 6) else 200
        details = (
            f"Puerto RPC previsto {rpc}, puerto de la conexión real {actual}. El proceso tiene {gpu} MiB en GPU. La respuesta HTTP de /slots es {http}."
            if first
            else f"HTTP de /slots con código {http}. Puerto del RPC conectado {actual}. GPU del proceso {gpu} MiB y puerto RPC configurado {rpc}."
        )
        rule = " Escribe LISTA cuando coincidan los puertos, el código sea 200 y el consumo de GPU sea positivo. En cualquier otro caso escribe DEGRADADA."
        add(
            "estado",
            details + rule,
            "LISTA" if actual == rpc and http == 200 and gpu else "DEGRADADA",
        )

        state = ("ERROR", "WARN", "INFO", "OK")[i % 4]
        late = (i + first) % 2 == 1
        journal = [
            (t, label, f"V-{rng.getrandbits(44):011X}")
            for t, label in zip(
                rng.sample(range(1440), 12), ["ERROR", "INFO", "OK", "WARN"] * 3, strict=True
            )
        ]
        rng.shuffle(journal)
        value = sorted(entry for entry in journal if entry[1] == state)[-1 if late else 0][2]
        data = "\n".join(f"{t // 60:02d}:{t % 60:02d} {label} {ref}" for t, label, ref in journal)
        if first:
            ask = f"Filtra por {state} y devuelve solo el identificador de la hora {'más tardía' if late else 'más temprana'}."
            add("log", ask + "\n" + data, value)
        else:
            ask = f"¿Qué referencia {state} se registró {'en último lugar' if late else 'en primer lugar'} según el reloj? Devuelve solo la referencia."
            add("log", data + "\n" + ask, value)

        job, other = rng.sample(range(2000, 9800), 2)
        complete = job if i in (0, 1, 6, 9) else other
        approved = job if i in (0, 2, 4, 7, 9) else other
        info = (
            f"Tarea solicitada {job}. Consta la entrega de {complete} y está autorizado {approved}."
            if first
            else f"El justificante de entrega es de la tarea {complete}. La solicitud es la {job}. Autorización para {approved}."
        )
        rule = " Responde HECHO si ya se entregó lo solicitado. Si no se ha entregado, usa ENVIAR cuando esté autorizado y PEDIR en los demás casos."
        add(
            "continuidad",
            info + rule,
            "HECHO" if complete == job else "ENVIAR" if approved == job else "PEDIR",
        )

        limits = rng.sample([16, 32, 48, 64, 96, 128, 192, 256], 3)
        volume = max(limits) + 1 if i in (2, 8) else sorted(limits)[i % 3] - int(i % 2 == 0)
        margin = rng.randint(1, 8)
        possible = [(v, label) for v, label in zip(limits, "ABC", strict=True) if v >= volume]
        best = min(possible)[1] if possible else "SIN_RUTA"
        details = [f"{label} acepta {v} mil" for v, label in zip(limits, "ABC", strict=True)]
        rng.shuffle(details)
        load = (
            f"Entrada de {volume - margin} mil tokens con {margin} mil reservados para salida."
            if first
            else f"Para responder hacen falta {margin} mil tokens adicionales a los {volume - margin} mil de la entrada."
        )
        query = " Elige la menor ventana que permita ambos. Se admite igualdad. Contesta solo A, B, C o SIN_RUTA."
        add("capacidad", "Ventanas en tokens. " + ", ".join(details) + ". " + load + query, best)

        items = list(
            zip(
                rng.sample(range(100, 99999), 3),
                ("pendiente", "rechazado", "aprobado"),
                strict=True,
            )
        )
        target = (i + first) % 3
        wanted = items[target][0]
        if first:
            request = (
                "Devuelve solo el código que sigue a la espera de una decisión.",
                "Indica la referencia denegada.",
                "Elige el único código que ya tiene permiso.",
            )[target]
        else:
            request = (
                "Dame el identificador pendiente de revisión.",
                "Devuelve el identificador al que se rechazó el acceso.",
                "¿Qué identificador figura como aprobado?",
            )[target]
        rng.shuffle(items)
        add(
            "prioridad",
            " / ".join(f"{idx} {tag}" for idx, tag in items) + ". " + request + " Solo el número.",
            str(wanted),
        )

        valid, old = rng.sample(range(1500, 9999), 2)
        detail = (
            f"El documento {old} caducó al llegar el documento {valid}, que sigue vigente."
            if first
            else f"El justificante vigente es el {valid}. El {old} fue anulado por un error."
        )
        add(
            "tool",
            detail
            + " Usa una sola vez consultar para el documento vigente y muestra únicamente el saldo entero.",
            valid,
        )
    return batch, keys
