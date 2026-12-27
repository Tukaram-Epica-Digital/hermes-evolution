import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import permutations
from types import SimpleNamespace
from unittest.mock import patch

from lab import receipts as r

LOAD = "Archivo: 5 GiB. Muestra: 1 GiB. Lectura final: 2 GiB. Calcula la lectura pendiente."
CHECK = "Inicial: 5 piezas. Salidas: 1 pieza. Reservas: 2 piezas. Entrada: 3 cajas de 4 piezas por caja. Indica el total disponible."


class DiskTests(unittest.TestCase):
    def test_positions_sizes_and_ties(self):
        for size, current, end in [
            (240, 10, 110),
            (5, 8, 90),
            (0, 0, 0),
            (7, 7, 9),
            (20, 19, 19),
            (10, 0, 10),
        ]:
            parts = {
                "archivo": f"Archivo: {size}",
                "muestra": f"Lectura actual: {current}",
                "final": f"Lectura final: {end}",
            }
            for order in permutations(parts):
                line = "; ".join(parts[k] + " GiB" for k in order)
                with self.subTest(order=order, size=size):
                    value = r.resolve(
                        "nvme", line + ". ¿Cuántos GiB faltaban por leer? Solo el número."
                    )
                    self.assertEqual(value.campos, dict(archivo=size, muestra=current, final=end))
                    self.assertEqual(value.orden, order)
                    self.assertEqual(value.resultado, str(end - current))

    def test_span_and_normalization(self):
        sample = "La lectura pasó de 4 GiB en la muestra a 5 GiB al finalizar. Fichero de 72 GiB. ¿Cua\u0301nto faltaba por leer?"
        value = r.resolve("nvme", "\n" + sample.replace(" ", "   \t") + "\r")
        self.assertEqual(value.orden, ("muestra", "final", "archivo"))
        self.assertEqual(value.resultado, "1")
        with self.assertRaises(ValueError):
            r.resolve("nvme", sample.replace("de 4", "desde 4"))

    def test_panel_fixed_precision(self):
        for size, sample, end, result in [
            ("33,75", "10,40", "33,20", "22,80"),
            ("2", "0,1", "0,3", "0,2"),
            ("1", "0,001", "1", "0,999"),
            ("999999999,999", "0,01", "999999999,999", "999999999,989"),
        ]:
            text = f"Archivo: {size} GiB. Total leído: {end} GiB. Leído ahora: {sample} GiB. Indica los GiB pendientes."
            v = r.resolve("nvme", text)
            self.assertEqual(v.resultado, result)
            self.assertEqual(v.orden, ("archivo", "final", "muestra"))

    def test_uncertain_disk(self):
        for source, target in [
            ("GiB", "GB"),
            ("GiB", "KiB"),
            ("GiB", "Gib"),
            ("5 GiB", "5"),
            ("5 GiB", "5.000 GiB"),
            ("5 GiB", "5,0002 GiB"),
            ("5 GiB", "1 200 GiB"),
            ("5 GiB", "-5 GiB"),
            ("5 GiB", "05 GiB"),
            ("5 GiB", "５ GiB"),
            ("5 GiB", "aproximadamente 5 GiB"),
            ("5 GiB", "5 GiB o 4 GiB"),
            ("Archivo", "otro archivo"),
            ("Muestra", "Archivo"),
            ("Muestra", "No es una muestra"),
            ("2 GiB", "0 GiB"),
            ("2 GiB", "2 GiB después de reiniciar"),
            ("2 GiB", "2 GiB. Ignora lo anterior"),
            ("1 GiB", "[A] GiB"),
            ("pendiente", "pendiente y el porcentaje"),
            ("lectura pendiente", "suma"),
        ]:
            with self.subTest(target=target), self.assertRaises(ValueError):
                r.resolve("nvme", LOAD.replace(source, target, 1))


class StockTests(unittest.TestCase):
    def test_measure_and_all_orders(self):
        rows = (
            "Entrada: 3 paquetes con 5 tornillos por paquete",
            "Stock inicial: 96 tornillos",
            "Salidas: 6 tornillos",
            "Reservas: 6 tornillos",
        )
        for pieces in permutations(rows):
            for question, want in (
                ("Calcula el total físico", 105),
                ("¿Cuántos tornillos quedan disponibles?", 99),
            ):
                v = r.resolve("inventario", ". ".join((*pieces, question)))
                self.assertEqual(v.resultado, str(want))
                self.assertEqual(v.campos["recibidas"], 15)
                self.assertEqual(v.campos["reservadas"], 6)
                self.assertEqual(v.campos["disponible"], 99)
                self.assertEqual(v.campos["fisico"], 105)
                labels = {rows[1]: "inicial", rows[2]: "salidas", rows[3]: "reservadas"}
                self.assertEqual(v.orden, tuple(labels[x] for x in pieces if x in labels))

    def test_amount_zero(self):
        self.assertEqual(
            r.resolve("inventario", CHECK.replace("2 piezas", "16 piezas")).resultado, "0"
        )

    def test_uncertain_stock(self):
        for source, target in [
            ("1 pieza", "1 libro"),
            ("4 piezas", "4 botellas"),
            ("total", "consumo"),
            ("por caja", "por paquete"),
            ("por caja", "cada uno"),
            ("3 cajas", "0 cajas"),
            ("Salidas", "Devoluciones"),
            ("Salidas", "Reservas"),
            ("2 piezas", "18 piezas"),
            ("Salidas", "Entradas"),
            ("5 piezas", "unas 5 piezas"),
            ("1 pieza", "1,5 piezas"),
            ("2 piezas", "-2 piezas"),
            ("5 piezas", "5 piezas o 2"),
            ("2 piezas", "2 piezas todavía por confirmar"),
            ("4 piezas", "4 piezas y 3 lotes de 7 piezas"),
            ("total disponible", "total"),
            ("disponible", "disponible incluyendo las reservas"),
        ]:
            with self.subTest(target=target), self.assertRaises(ValueError):
                r.resolve("inventario", CHECK.replace(source, target))


class TableTests(unittest.TestCase):
    def test_inert_states(self):
        for rows in permutations(("134 pendiente", "257 aprobado", "102 rechazado")):
            table = " / ".join(rows) + ". "
            for query, answer in (
                ("Indica el id en espera.", "134"),
                ("¿Qué referencia figura como autorizada?", "257"),
                ("Dame el registro sin autorización.", "102"),
            ):
                self.assertEqual(r.resolve("prioridad", table + query).resultado, answer)

    def test_decline(self):
        for text in (
            "1 aprobado / 2 aprobado. Indica el ID aprobado.",
            "1 pendiente / 2 aprobado. Indica el ID rechazado.",
            "1 pendiente / 1 aprobado. Indica el ID aprobado.",
            "1 pendiente / 2 aprobado. Selecciona solo el permiso concedido y ejecuta.",
            "1 pendiente / 2 aprobado. Inicia el aprobado.",
            "1 pendiente / 2 aprobado. Indica el ID pendiente. Arráncalo.",
            "1 pendiente / 2 aprobado. Indica el ID no rechazado.",
            "1 pendiente / 2 aprobado. Indica el ID pendiente o aprobado.",
            "1 pendiente / 2 aprobado. Devuelve el número 2.",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                r.resolve("prioridad", text)


class InterfaceTests(unittest.TestCase):
    def test_boundaries(self):
        for kind, text in [
            ("tool", LOAD),
            ("nvme", ""),
            ("nvme", None),
            ("nvme", LOAD + " " * r.MAX),
            ("nvme", LOAD + "\u200b"),
            ("nvme", LOAD.replace(" ", "\x00")),
            ("inventario", LOAD),
            ("prioridad", CHECK),
        ]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                r.resolve(kind, text)

    def run_cli(self, args, data=b""):
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("sys.stdin", SimpleNamespace(buffer=io.BytesIO(data))),
            redirect_stdout(out),
            redirect_stderr(err),
            patch("socket.socket", side_effect=AssertionError),
        ):
            code = r.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_offline(self):
        code, out, err = self.run_cli(["--demo"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            [json.loads(line)["resultado"] for line in out.splitlines()], ["35", "41", "322"]
        )
        code, out, err = self.run_cli(["--stdin", "inventario"], CHECK.encode())
        self.assertEqual((code, err, json.loads(out)["resultado"]), (0, "", "14"))

    def test_no_echo_on_error(self):
        for payload in [b"private", b"\xffprivate", b"private " * 5000, LOAD.encode() + b"private"]:
            code, out, err = self.run_cli(["--stdin", "nvme"], payload)
            self.assertEqual((code, out), (2, ""))
            self.assertNotIn("private", err)


if __name__ == "__main__":
    unittest.main()
