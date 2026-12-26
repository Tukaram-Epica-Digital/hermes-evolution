"""V27 source selection is blind to the key. Test scope, ambiguity and coverage."""

import io
import itertools
import json
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from lab import compare
from lab import evidence as e


class Evidence(unittest.TestCase):
    def test_schedule(self):
        plan = list(e.schedule())
        self.assertEqual(len(plan), 2400)
        self.assertEqual(len({case[2] for _, case, _, _ in plan}), 600)
        self.assertEqual(
            len({(name, case[0], case[1], node, mode) for name, case, node, mode in plan}), 2400
        )
        for bank in e.BANKS:
            tasks = e.bank(bank)
            self.assertEqual(len(tasks), 100)
            self.assertEqual(set(Counter(r[0] for r in tasks).values()), {10})
        self.assertEqual(
            e.fingerprint(), "4f2ef7b51b69cbcbb8a808f640fc8780fb9ed09e614a7ab45e7a214b24491b4b"
        )

    def test_all_valid_answers_are_reachable(self):
        changed = 0
        for bank in e.BANKS:
            for kind, i, text, expected in e.bank(bank):
                if kind not in ("inventario", "log", "nvme", "json") or (
                    kind == "json" and not e.documents(text)
                ):
                    continue
                shape, _ = e.fields(kind, text)
                opts = shape["properties"]
                outputs = []
                for values in itertools.product(*(p["enum"] for p in opts.values())):
                    try:
                        outputs.append(
                            e.checked(kind, text, dict(zip(opts, values, strict=True)), shape)
                        )
                    except ValueError:
                        continue
                self.assertIn(expected, outputs, (bank, kind, i))
                changed += 1
        self.assertEqual(changed, 210)

    def test_time_not_position(self):
        text = "18:32 OK M, 08:31 ERROR G, 18:02 OK C, 03:15 OK X"
        shape, _ = e.fields("log", text)
        for kind, order, expected in (
            ("OK", "primero", "X"),
            ("OK", "ultimo", "M"),
            ("ERROR", "ultimo", "G"),
        ):
            self.assertEqual(e.checked("log", text, dict(tipo=kind, orden=order), shape), expected)
        with self.assertRaises(ValueError):
            e.checked("log", text + " 18:32 OK W", dict(tipo="OK", orden="ultimo"), shape)
        with self.assertRaises(ValueError):
            e.checked("log", text, dict(tipo="B", orden="ultimo"), shape)

    def test_receipt_not_in_document(self):
        text = "Factura J-4/003211 y factura V/02842."
        shape, _ = e.fields("json", text)
        self.assertEqual(
            e.checked("json", text, dict(documento="J-4/003211"), shape),
            dict(serie="J-4", numero=3211),
        )
        for bad in ("J-4/3211", "V/003211", "Z/0001", 3211):
            with self.assertRaises(ValueError):
                e.checked("json", text, dict(documento=bad), shape)

    def test_quantities_must_match_source(self):
        text = "Hay 4 piezas. Llegan 2 lotes de 6 piezas. Salen 5, quedan 3 reservadas."
        shape, _ = e.fields("inventario", text)
        fields = dict(inicial=4, salidas=5, reservadas=3, medida="disponible")
        self.assertEqual(e.checked("inventario", text, fields, shape), "8")
        for changed in (dict(inicial=2), dict(salidas=4), dict(inicial=True), dict(extra=1)):
            with self.assertRaises(ValueError):
                e.checked("inventario", text, fields | changed, shape)
        with self.assertRaises(ValueError):
            e.stock(text + " Más 4 cajas de 8.")

    def test_schema_not_derived_from_key(self):
        calls = []

        def ask(body):
            calls.append(body)
            return {
                "choices": [
                    dict(
                        finish_reason="stop",
                        message=dict(role="assistant", content='{"tipo":"OK","orden":"ultimo"}'),
                    )
                ]
            }

        rows = [
            e.evaluate("C", ("log", i, "02:33 OK A, 09:44 OK B", key), "evidence", "demo", ask)
            for i, key in enumerate(["B", "A"])
        ]
        self.assertEqual(calls[0], calls[1])
        self.assertTrue(rows[0]["ok"])
        self.assertFalse(rows[1]["ok"])

    def test_offline(self):
        out = io.StringIO()
        with patch("http.client.HTTPConnection", side_effect=AssertionError), redirect_stdout(out):
            self.assertEqual(compare.main(["--ports", "18231", "18232"]), 0)
        self.assertEqual(json.loads(out.getvalue())["planned"], 2400)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            compare.main(["--banks", "C", "C"])

    def test_no_retry_after_transport_failure(self):
        out = io.StringIO()
        with (
            patch.object(compare.LocalEngine, "verify"),
            patch.object(compare.LocalEngine, "send", side_effect=OSError) as send,
            redirect_stdout(out),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(compare.main(["--run", "--banks", "C"]), 2)
        send.assert_called_once()
        self.assertEqual(json.loads(out.getvalue())["completed"], 1)
