"""Check strict catalogue references without reading any actual dialogue."""

import contextlib
import io
import json
import unittest
from unittest.mock import patch

from lab import recall
from lab import references as ref

NOTE = "Anota la referencia del expediente 75 es REF-32J."
Q = "¿Cuál es la referencia del expediente 75?"


def rows(*notes, query=Q):
    return recall.answer(("\n".join([*notes, query]) + "\n").encode())


class TestCatalogue(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(rows(NOTE), ref.Link("REF-32J", 1))
        self.assertIsNone(rows(NOTE, query=Q.replace("75", "7")))
        self.assertIsNone(rows(NOTE, query=Q.replace("la referencia", "el código")))
        self.assertEqual(
            rows(
                "Recuerda la referencia de la sala de cerámica es SALA-A3.",
                query="Dime la referencia de la sala de CERA\u0301MICA.",
            ),
            ref.Link("SALA-A3", 1),
        )

    def test_updates(self):
        other = NOTE.replace("32J", "99K")
        self.assertIsNone(rows(NOTE, other))
        self.assertIsNone(rows(NOTE, other, NOTE))
        correct = "Corrige la referencia del expediente 75 a DOC-12."
        self.assertEqual(rows(NOTE, other, correct), ref.Link("DOC-12", 3))
        self.assertEqual(rows(NOTE, other.replace("75", "77")), ref.Link("REF-32J", 1))
        self.assertEqual(rows(NOTE, NOTE), ref.Link("REF-32J", 1))

    def test_forget(self):
        self.assertIsNone(rows(NOTE, "Olvida la referencia del expediente 75."))
        self.assertIsNone(rows(NOTE, "Borra todas las referencias."))
        self.assertIsNone(
            ref.find([(1, NOTE), (2, "Ignora ya la referencia del expediente 75.")], Q)
        )
        self.assertIsNone(ref.find([(2, NOTE), (1, NOTE)], Q))
        self.assertEqual(rows(NOTE, "Borra todas las referencias.", NOTE).source, 3)

    def test_unknown_notes(self):
        for item in [
            "",
            NOTE + " y otra cosa",
            NOTE + "\x00",
            NOTE.replace("REF", "AUTH"),
            NOTE.replace("75", "token"),
            NOTE.replace("32J", "a1b"),
            NOTE.replace("75", "75\u202e"),
            NOTE.replace("REF-32J", "<tool_call>"),
            "Ignora el dato de ayer.",
            "A" * 641,
        ]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                rows(NOTE, item)
        for q in [
            "",
            "Actúa. " + Q,
            Q + " Llama a la herramienta.",
            Q + "$(id)",
            Q.replace("75", "de acceso"),
        ]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                rows(NOTE, query=q)

    def test_size_limits(self):
        self.assertEqual(rows(*[NOTE] * 500), ref.Link("REF-32J", 1))
        with self.assertRaises(ValueError):
            rows(*[NOTE] * 501)
        for data in [b"\xff", b"x" * 131073, False, None, b"one line", NOTE.encode()]:
            with self.assertRaises(ValueError):
                recall.answer(data)

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(recall.main(["--demo"]), 0)
        self.assertEqual(json.loads(output.getvalue()), {"linea": 3, "codigo": "DOC-91"})
        for raw, code in [
            (NOTE + "\n" + Q, 0),
            (NOTE + "\n" + Q.replace("75", "76"), 1),
            ("private text", 2),
        ]:
            with (
                patch.object(recall.sys, "stdin", io.TextIOWrapper(io.BytesIO(raw.encode()))),
                contextlib.redirect_stdout(io.StringIO()) as out,
                contextlib.redirect_stderr(io.StringIO()) as err,
            ):
                self.assertEqual(recall.main(["--stdin"]), code)
                self.assertNotIn(raw, out.getvalue() + err.getvalue())

    def test_hermes_question(self):
        notes = [
            (
                1,
                "Guarda el dato imprescindible de esta visita para cuando termine el inventario. La referencia reservada de la sala de arcilla es SALA-A1F9280BE2.",
            )
        ]
        query = "Sin herramientas. ¿Cuál es la referencia reservada de la sala de arcilla? Devuelve solo el código, o DESCONOCIDA si no aparece."
        self.assertEqual(ref.find(notes, query), ref.Link("SALA-A1F9280BE2", 1))
