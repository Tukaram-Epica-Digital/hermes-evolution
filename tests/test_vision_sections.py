import contextlib
import hashlib
import io
import json
import re
import unittest
from unittest.mock import patch

from lab import vision_sections as s


class VisionParts(unittest.TestCase):
    def setUp(self):
        self.text = s.document()
        self.blocks = s.sections(self.text)

    def test_complete_ordered_document(self):
        self.assertEqual(
            hashlib.sha256(self.text.encode()).hexdigest(),
            "887907524a0d1730e986c3e68e76cc22000f4305057d4a456b4f53bbfe9187f3",
        )
        self.assertEqual("".join(self.blocks), self.text)
        self.assertEqual(self.text.count("Ficha "), 12053)
        self.assertEqual(len(self.blocks), 9)
        self.assertTrue(all(b.endswith("\n") for b in self.blocks))
        self.assertEqual([i for i, b in enumerate(self.blocks) if "CLAVE " in b], [0, 4, 8])

    def test_offline(self):
        out = io.StringIO()
        with (
            patch.object(s, "evaluate", side_effect=AssertionError()),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(s.main([]), 0)
        self.assertEqual(json.loads(out.getvalue())["offline"], True)
        with self.assertRaises(ValueError):
            s.sections("un solo registro")

    def test_literal_position(self):
        self.assertEqual(s.check_fields("ORBE742|-|-|verde", self.blocks[0])[0], "ORBE742")
        for q in [
            "ORBE742|CEDRO951|-|verde",
            "-|ORBE742|-|verde",
            "ORBE742 |-|-|verde",
            "ORBE742|-|-|VERDE",
            "ORBE742|-|-|azul|",
            "ORBE742|-|-",
            "Texto|-|-|verde",
        ]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                s.check_fields(q, self.blocks[0])
        with self.assertRaises(ValueError):
            s.check_fields("ORBE742|-|-|verde", self.blocks[0] * 2)

    def test_consistency(self):
        answers = [("-", "-", "-", "verde")] * 9
        answers[0] = ("ORBE742", "-", "-", "verde")
        answers[4] = ("-", "CEDRO951", "-", "verde")
        answers[8] = ("-", "-", "VELA608", "verde")
        self.assertEqual(s.combine(answers), s.EXPECTED + ("verde",))
        for bad in (
            answers[:-1],
            answers[:4] + [answers[2]] + answers[5:],
            [answers[0], *answers[:-1]],
            answers[:2] + [("-", "-", "-", "azul")] + answers[3:],
        ):
            with self.assertRaises(ValueError):
                s.combine(bad)

    def job(self, fault=""):
        self.sent = []
        self.measured = []

        def local(port, path, body=None):
            self.assertEqual(port, 18231)
            if path == "/health":
                return {"status": "ok"}
            if path == "/v1/models":
                return {"data": [dict(id="visual")]}
            if path == "/slots":
                cap = 4096 if fault == "small" or (fault == "changed" and self.sent) else 32768
                return [dict(id=0, n_ctx=cap, is_processing=False)]
            if path == "/v1/chat/completions/input_tokens":
                self.measured.append(body)
                return dict(input_tokens=29123)
            self.assertEqual(path, "/v1/chat/completions")
            self.assertEqual(body, self.measured[-1])
            self.assertIs(body["stream"], False)
            parts = body["messages"][0]["content"]
            self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/png;base64,"))
            text = parts[0]["text"]
            self.sent.append(text)
            literals = dict(re.findall(r"^CLAVE ([A-Z]+) = ([A-Z0-9]+)$", text, re.M))
            fields = [literals.get(k, "-") for k in s.LABELS]
            if fault == "omission":
                fields[1] = "-"
            if fault == "invention" and not literals:
                fields[0] = "ORBE742"
            choices = [
                dict(
                    message=dict(role="assistant", content="|".join((*fields, "verde"))),
                    finish_reason="stop",
                )
            ]
            return dict(
                model="visual",
                choices=choices,
                usage=dict(prompt_tokens=29124 if fault == "count" else 29123),
            )

        return s.evaluate(18231, "visual", send=local)

    def test_single_attempt(self):
        result = self.job()
        self.assertTrue(result["correct"])
        self.assertEqual(len(self.measured), 9)
        self.assertEqual(self.sent, self.blocks)
        self.assertEqual(result["total_tokens"], 9 * 29123)
        self.assertNotIn("ORBE742", json.dumps(result))

    def test_no_reconstruction(self):
        for fault in ("omission", "invention"):
            with self.subTest(fault=fault):
                result = self.job(fault)
                self.assertFalse(result["correct"])
                self.assertFalse(result["combined"])
                self.assertEqual(len(self.sent), 9)

    def test_guard(self):
        for fault, n in (("small", 0), ("changed", 1), ("count", 1)):
            with self.subTest(fault=fault), self.assertRaises(RuntimeError):
                self.job(fault)
            self.assertEqual(len(self.sent), n)
