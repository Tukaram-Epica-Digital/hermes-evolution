"""Traceable stock calculations using only roles in the model's response."""

import io
import json
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from lab import inventory as stock
from lab import stock_trial as trial

TEXT = "Salieron 39 piezas para el proveedor. Había 96. Se reservan 5. Recibimos 13 cajas de 18 piezas. Calcula las piezas libres."
ORDER = "salidas inicial reservadas"


def response(data, **changes):
    content = data if isinstance(data, str) else json.dumps(data)
    msg = dict(role="assistant", content=content)
    choice = dict(message=msg, finish_reason="stop", index=0)
    choice.update(changes)
    return dict(choices=[choice])


class Inventory(unittest.TestCase):
    def test_mask_and_role_result(self):
        r = stock.parse(TEXT)
        self.assertEqual((r.amounts, r.lots, r.per_lot), ((39, 96, 5), 13, 18))
        self.assertIn("[LOTES] cajas de [TAMAÑO]", r.masked)
        self.assertNotRegex(r.masked, r"\d")
        result = stock.calculate(stock.values(r, ORDER, "disponible"))
        self.assertEqual(
            (result["fisico"], result["disponible"], result["resultado"]), (291, 286, 286)
        )
        result = stock.calculate(stock.values(r, ORDER, "fisico"))
        self.assertEqual(result["resultado"], 291)

    def test_repeated_values_and_zero_are_distinct_positions(self):
        raw = TEXT.replace("39", "5").replace("96", "0")
        r = stock.parse(raw)
        self.assertEqual(r.amounts, (5, 0, 5))
        self.assertEqual(stock.calculate(stock.values(r, ORDER, "disponible"))["resultado"], 224)
        with self.assertRaises(ValueError):
            stock.values(r, "inicial salidas salidas", "fisico")
        with self.assertRaises(ValueError):
            stock.values(r, ORDER, "otra")
        with self.assertRaises(ValueError):
            stock.calculate(
                stock.values(stock.parse(raw.replace("13 cajas", "0 cajas")), ORDER, "fisico")
            )

    def test_bad_text_or_unclear_numbers(self):
        for other in (
            "-7",
            "+7",
            "7/8",
            "3.2",
            "3,2",
            "3, 2",
            "7A",
            "3 000",
            "9999999",
            "٣",
            "Ⅱ",
            "Ⅵ",
            "³",
            "[A]",
            "",
        ):
            with self.subTest(other=other), self.assertRaises(ValueError):
                stock.parse(TEXT.replace("39", other))
        for other in (
            None,
            False,
            "",
            TEXT * 30,
            TEXT + " 0",
            TEXT + " 3 cajas de 1",
            TEXT.replace("cajas", "grupos"),
            TEXT + "[A]",
        ):
            with self.assertRaises(ValueError):
                stock.parse(other)

    def test_invalid_totals(self):
        for source in (
            TEXT.replace("39", "800"),
            TEXT.replace("5", "920"),
            TEXT.replace("18", "999999").replace("13", "999999"),
        ):
            with self.assertRaises(ValueError):
                stock.calculate(stock.values(stock.parse(source), ORDER, "disponible"))

    def test_proposal_sees_only_masks(self):
        invoked = []

        def ask(body):
            invoked.append(body)
            return response(dict(orden=ORDER, medida="fisico"))

        v = stock.propose(stock.parse(TEXT), "example", ask)
        self.assertEqual(v, (ORDER, "fisico"))
        (body,) = invoked
        self.assertNotRegex(str(body["messages"]), r"\d")
        self.assertNotIn("tools", body)
        self.assertNotIn("inicial salidas salidas", str(body))
        props = body["response_format"]["json_schema"]["schema"]["properties"]
        self.assertEqual(set(props), {"orden", "medida"})
        self.assertEqual(set(props["orden"]["enum"]), {*stock.ORDERS, stock.UNKNOWN})

    def test_ambiguous_malformed_and_tool_responses(self):
        good = dict(orden=ORDER, medida="fisico")
        base = dict(role="assistant", content=json.dumps(good))
        for reply in (
            {},
            None,
            dict(choices=[]),
            dict(choices=response(good)["choices"] * 2),
            response(good | {"medida": "indeterminado"}),
            response(good | dict(n=2)),
            response(good | {"orden": "salidas salidas inicial"}),
            response(good | dict(orden=None)),
            response('{"orden":"x","orden":"y","medida":"fisico"}'),
            response(good, index=True),
            response(good, message=base | dict(tool_calls=[{}])),
            response(good, finish_reason="length"),
            response(good, message=base | dict(refusal="x")),
            response(good, message=base | dict(function_call="x")),
        ):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                stock.propose(stock.parse(TEXT), "example", lambda body, reply=reply: reply)

    def test_cli_is_local_until_explicit_request(self):
        args = ["--orden", ORDER, "--medida", "disponible"]
        with patch.object(stock, "LocalEngine") as client:
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(stock.main(args, io.StringIO(TEXT)), 0)
            self.assertEqual(json.loads(out.getvalue())["resultado"], 286)
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(stock.main(["--mostrar"], io.StringIO(TEXT)), 0)
            self.assertNotRegex(out.getvalue(), r"\d")
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(stock.main(["--proponer"], io.StringIO(TEXT + " 2")), 2)
            self.assertNotIn("39", err.getvalue())
            client.assert_not_called()
            client.return_value.send.return_value = response(dict(orden=ORDER, medida="disponible"))
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(stock.main(["--proponer"], io.StringIO(TEXT)), 0)
            self.assertTrue(json.loads(out.getvalue())["propuesto_por_modelo"])
            client.return_value.verify.assert_called_once()
            client.return_value.send.assert_called_once()

    def test_cli_rejects_mixed_modes(self):
        for args in (
            [],
            ["--orden", ORDER],
            ["--mostrar", "--medida", "fisico"],
            ["--proponer", "--mostrar"],
        ):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                stock.main(args, io.StringIO(TEXT))


class StockCases(unittest.TestCase):
    def test_order_and_templates(self):
        rows = trial.cases()
        self.assertEqual(len(rows), 118)
        self.assertEqual(len(list(trial.schedule(1))), 236)
        self.assertEqual(len(list(trial.schedule())), 472)
        self.assertEqual(len({(r.group, r.i, n, m) for r, n, m in trial.schedule()}), 472)
        for group in ("G", "H"):
            selected = [r for r in rows if r.group == group]
            self.assertEqual(Counter(x.order for x in selected), {p: 4 for p in stock.ORDERS})
            self.assertEqual(Counter(x.measure for x in selected), {"fisico": 12, "disponible": 12})
            self.assertEqual(len({stock.parse(x.text).masked for x in selected}), 24)
        self.assertEqual(trial.fingerprint(), trial.fingerprint())

    def test_reference_fields_and_outputs(self):
        for r in trial.cases():
            for mode in trial.MODES:
                expected = (
                    dict(orden=r.order, medida=r.measure)
                    if mode == "positions"
                    else dict(zip(stock.ROLES, r.roles, strict=True), medida=r.measure)
                )
                state = trial.evaluate(r, mode, "local", lambda body, data=expected: response(data))
                self.assertEqual((state["calls"], state["ok"], state["number"]), (1, True, True))
                self.assertNotIn("error", state)

    def test_reuse_transport_and_numeric_matches(self):
        item = next(
            c for c in trial.cases() if c.group == "H" and c.roles[2] == 0 and c.roles[1] == 0
        )

        def reuse(body):
            return response(dict(inicial=0, salidas=0, reservadas=0, medida=item.measure))

        self.assertEqual(trial.evaluate(item, "evidence", "a", reuse)["error"], "reuse")
        wrong = next(x for x in stock.MEASURES if x != item.measure)
        state = trial.evaluate(
            item, "positions", "a", lambda body: response(dict(orden=item.order, medida=wrong))
        )
        self.assertTrue(state["number"])
        self.assertFalse(state["ok"])
        self.assertEqual(state["error"], "measure")

        def stop(body):
            raise OSError("no data")

        for mode in trial.MODES:
            row = trial.evaluate(item, mode, "a", stop)
            self.assertEqual((row["error"], row["calls"]), ("transport", 1))


if __name__ == "__main__":
    unittest.main()
