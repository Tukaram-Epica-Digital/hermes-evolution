import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from lab import readings as r

TEXT = "El archivo ocupa 91 GiB. La lectura sube de 13 GiB al medir a 48 GiB al finalizar."


def reply(content, **extras):
    return {
        "choices": [
            dict(
                index=0,
                finish_reason="stop",
                message=dict(role="assistant", content=content, **extras),
            )
        ]
    }


class Readings(unittest.TestCase):
    def test_six_orders(self):
        for order in r.ORDERS:
            numbers = {"archivo": 86, "final": 109, "muestra": 74}
            sample = r.parse(" ".join(f"{key} {numbers[key]} GiB." for key in order.split()))
            self.assertEqual(r.delta(sample, order), dict(**numbers, restante=35))
            self.assertFalse(any(c.isnumeric() for c in sample.masked))
        same = r.parse("20 GiB, 8 GiB y 8 GiB")
        self.assertEqual(r.delta(same, "archivo muestra final")["restante"], 0)
        self.assertEqual(
            r.delta(r.parse("5 GiB, 5 GiB y 0 GiB"), "archivo final muestra")["restante"], 5
        )

    def test_reject_invalid(self):
        for val in (
            "13,2",
            "13.5",
            "9 008",
            "-90",
            "−78",
            "١",
            "más 4 y 10",
            "menos 4",
            "ro4",
            "2:00",
            "44/7",
            "1_000",
            "aproximadamente 7",
            "1000000000",
        ):
            with self.subTest(value=val), self.assertRaises(ValueError):
                r.parse(TEXT.replace("13", val))
        for text in (
            None,
            False,
            "",
            TEXT.replace("13 GiB", "13 MiB"),
            TEXT.replace("91 GiB", ""),
            TEXT + " 3 GiB",
            TEXT + " [A]",
            TEXT + " " * r.MAX_CHARS,
        ):
            with self.assertRaises(ValueError):
                r.parse(text)
        for order in ("muestra archivo final", "final final muestra", None):
            with self.assertRaises(ValueError):
                r.delta(r.parse(TEXT), order)

    def test_only_text_with_gaps(self):
        def send(body):
            self.assertNotIn("tools", body)
            self.assertEqual(
                body["messages"][1]["content"],
                "El archivo ocupa [A] GiB. La lectura sube de [B] GiB al medir a [C] GiB al finalizar.",
            )
            self.assertNotIn("91", json.dumps(body))
            return reply('{"orden":"archivo muestra final"}')

        sample = r.parse(TEXT)
        self.assertEqual(r.delta(sample, r.propose(sample, "model", send))["restante"], 35)

    def test_model_cannot_supply_a_result(self):
        good = '{"orden":"archivo muestra final"}'
        for record in (
            reply("{}"),
            reply('{"orden":"indeterminado"}'),
            reply(good[:-1] + ',"orden":"muestra final archivo"}'),
            reply(good[:-1] + ',"restante":34}'),
            reply(good, tool_calls=[{}]),
            reply(good, refusal="rechazo"),
            reply(good, function_call={"name": "consulta"}),
            {"choices": []},
            {"choices": [{}, {}]},
            None,
        ):
            with self.assertRaises(ValueError):
                r.propose(r.parse(TEXT), "modelo", lambda _, data=record: data)

    def test_offline(self):
        text = io.StringIO()
        with patch.object(r, "LocalEngine", side_effect=AssertionError), redirect_stdout(text):
            self.assertEqual(r.main(["--orden", "archivo muestra final"], io.StringIO(TEXT)), 0)
        result = json.loads(text.getvalue())
        self.assertEqual(result["restante"], 35)
        self.assertFalse(result["propuesto_por_modelo"])
        with redirect_stderr(io.StringIO()):
            self.assertEqual(r.main(["--orden", "archivo final muestra"], io.StringIO(TEXT)), 2)
