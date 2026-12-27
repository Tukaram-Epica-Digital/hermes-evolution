import contextlib
import io
import json
import unittest
from unittest.mock import patch

from lab import fields as f


class FieldChecks(unittest.TestCase):
    def test_receipt(self):
        src = "Cabecera\nCLAVE N = AR-123\nOtra cosa\nCLAVE T=abc/a.2\t\nCLAVE Z = 5\n"
        self.assertEqual(list(f.find_fields(src, ["T", "N"])), ["T", "N"])
        self.assertEqual(f.find_fields(src, ["N"]), {"N": {"line": 2, "value": "AR-123"}})
        self.assertEqual(f.find_fields(src, ["T"]), {"T": {"line": 4, "value": "abc/a.2"}})
        self.assertNotIn("Z", f.find_fields(src, ["T"]))

    def test_invalid_values_not_inferred(self):
        for text in [
            "",
            "clave N = X",
            "CLAVE N : 9",
            "CLAVE n = A",
            "CLAVE N = ",
            "CLAVE N = valor con espacios",
            "CLAVE N=X\nCLAVE N=Y",
            "CLAVE N=X\nCLAVE N=X",
            "CLAVE N = <tag>",
            "CLAVE N = 8\nCLAVE N =",
            "CLAVE N = X\x1b",
            "CLAVE N = " + "T" * 97,
        ]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                f.find_fields(text, ["N"])
        for labels in ([], ["N", "N"], ["n"], ["N", "M"], ["../"], "N", [False], ["N" * 48 + "C"]):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                f.find_fields("CLAVE N = 8", labels)
        with self.assertRaises(ValueError):
            f.find_fields("é" * int(f.MAX / 2) + "\nCLAVE N = X", ["N"])

    def text_cli(self, data, code):
        out, err = io.StringIO(), io.StringIO()
        with (
            patch("sys.stdin", io.TextIOWrapper(io.BytesIO(data))),
            patch.object(f, "trial", side_effect=AssertionError()),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            self.assertEqual(f.main(["N"]), code)
        self.assertNotIn("PRIVADO", out.getvalue() + err.getvalue())
        return out.getvalue()

    def test_cli(self):
        doc = b"PRIVADO\nCLAVE N = X\r\n"
        self.assertEqual(json.loads(self.text_cli(doc, 0)), {"N": {"line": 2, "value": "X"}})
        for data in (doc + b"\xff", doc * 2, doc + b"x" * f.MAX):
            self.assertEqual(self.text_cli(data, 2), "")

    def test_mode_separation(self):
        for args in (
            [],
            ["N", "--model", "m"],
            ["N", "--port", "18231"],
            ["N", "--require-gpu"],
            ["N", "--demo-image", "--port", "18231", "--model", "m"],
            ["--demo-image", "--model", "m"],
        ):
            with (
                self.subTest(args=args),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exc,
            ):
                f.main(args)
            self.assertEqual(exc.exception.code, 2)

    def test_image_only(self):
        calls = []

        def visual(case, port, model, *, generate, gpu):
            self.assertEqual(
                (case, port, model, generate, gpu), (f.v.TESTS[0], 18231, "m", True, True)
            )
            sent = json.dumps(f.v.payload(case, model))
            for key in ("Ficha", "CLAVE", *f.s.EXPECTED):
                self.assertNotIn(key, sent)
            calls.append(case)
            return {"matched": True, "correct": True}

        report = f.trial(18231, "m", True, visual)
        self.assertTrue(report["correct"])
        self.assertEqual(report["lines"], [3, 6031, 12061])
        self.assertEqual(len(calls), 1)
        self.assertFalse(
            f.trial(18231, "m", measure=lambda *a, **kw: dict(matched=False, correct=True))[
                "correct"
            ]
        )
        self.assertFalse(
            f.trial(18231, "m", measure=lambda *a, **kw: dict(matched=True, correct=False))[
                "correct"
            ]
        )
