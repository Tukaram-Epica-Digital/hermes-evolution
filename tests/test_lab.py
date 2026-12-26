"""Synthetic fixtures, scoring and transport. No model or extra package required."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from unittest.mock import Mock, patch

from lab import cases, contracts, evaluate, measure


def read(invoice):
    call = dict(
        type="function",
        id="call-1",
        function=dict(name="consultar", arguments=json.dumps({"id": invoice})),
    )
    return dict(finish_reason="tool_calls", message=dict(role="assistant", tool_calls=[call]))


def reply(text):
    return {"choices": [dict(finish_reason="stop", message=dict(role="assistant", content=text))]}


class Reference(unittest.TestCase):
    def setUp(self):
        self.quote = contracts.Quote("session", "task", "call-1", 23)
        self.receipt = dict(
            identity=self.quote,
            message=dict(role="tool", tool_call_id="call-1", content='{"saldo":0}'),
        )

    def test_allowed_integer(self):
        self.assertEqual(contracts.literal(self.quote, self.receipt, {23}), "0")
        self.receipt["message"]["content"] = '{"saldo":-42}'
        self.assertEqual(contracts.literal(self.quote, self.receipt, {23}), "-42")

    def test_denied_or_mismatched(self):
        with self.assertRaises(PermissionError):
            contracts.literal(self.quote, self.receipt, {42})
        for edit in (
            dict(session="other"),
            dict(task="other"),
            dict(call="other"),
            dict(invoice=24),
        ):
            with self.assertRaises(ValueError):
                contracts.literal(replace(self.quote, **edit), self.receipt, {23, 24})
        self.receipt["message"]["tool_call_id"] = "other"
        with self.assertRaises(ValueError):
            contracts.literal(self.quote, self.receipt, {23})

    def test_ambiguous_receipt(self):
        for text in (
            '{"saldo":1,"saldo":2}',
            '{"saldo":2,"extra":2}',
            '{"saldo":true}',
            '{"saldo":1.5}',
            '{"saldo":"10"}',
            '{"saldo":null}',
            "[]",
            "{" * 16385,
        ):
            self.receipt["message"]["content"] = text
            with self.assertRaises(ValueError):
                contracts.literal(self.quote, self.receipt, {23})

    def test_native_call_only(self):
        self.assertEqual(contracts.requested(read(23), "session", "task"), self.quote)
        for choice in (
            read(True),
            read(-1),
            read("23"),
            read(23) | {"finish_reason": "length"},
            reply("<tool_call> texto")["choices"][0],
        ):
            with self.assertRaises(ValueError):
                contracts.requested(choice, "session", "task")
        doubled = read(23)
        doubled["message"]["tool_calls"] *= 2
        with self.assertRaises(ValueError):
            contracts.requested(doubled, "session", "task")


class Decisions(unittest.TestCase):
    def resolve(self, kind, *values):
        return contracts.resolve(kind, dict(zip(contracts.FIELDS[kind], values, strict=True)))

    def test_smallest_capacity_including_output(self):
        self.assertEqual(self.resolve("capacidad", 8, 32, 16, 8, 8), "C")
        self.assertEqual(self.resolve("capacidad", 8, 32, 16, 30, 3), "SIN_RUTA")

    def test_slots_gpu_and_required_link(self):
        self.assertEqual(self.resolve("estado", 41111, 41111, 200, 1920), "LISTA")
        for values in ((41111, 41112, 200, 100), (41111, 41111, 503, 100), (41111, 41111, 200, 0)):
            self.assertEqual(self.resolve("estado", *values), "DEGRADADA")

    def test_no_second_dispatch(self):
        self.assertEqual(self.resolve("continuidad", 1, 1, 1), "HECHO")
        self.assertEqual(self.resolve("continuidad", 1, 2, 1), "ENVIAR")
        self.assertEqual(self.resolve("continuidad", 1, 2, 3), "PEDIR")

    def test_inventory_and_nvme(self):
        self.assertEqual(self.resolve("inventario", 3, 6, 9, 2, 3, "fisico"), "55")
        self.assertEqual(self.resolve("inventario", 3, 6, 9, 2, 3, "disponible"), "52")
        self.assertEqual(self.resolve("nvme", 13, 9), "4")
        for args in (
            ("nvme", 2, 4),
            ("inventario", 3, 6, 9, 2, 56, "fisico"),
            ("nvme", True, 0),
            ("nvme", 3.0, 1),
        ):
            with self.assertRaises(ValueError):
                self.resolve(*args)


class Protocol(unittest.TestCase):
    def test_offline_preview(self):
        buf = io.StringIO()
        with patch("http.client.HTTPConnection", side_effect=AssertionError), redirect_stdout(buf):
            self.assertEqual(evaluate.main(["--ports", "18231", "18232"]), 0)
        obj = json.loads(buf.getvalue())
        self.assertTrue(obj["offline"])
        self.assertEqual(obj["planned"], 2400)
        self.assertEqual(
            obj["workload"], "b2924b91bae497f8c23a83565a369e9853226b83b27b4c26691e1fd0985711d7"
        )

    def test_conditions_once_per_question(self):
        banks = evaluate.checked_banks()
        plan = list(evaluate.schedule(banks, 2, measure.MODES, 100))
        self.assertEqual(len(plan), 2400)
        self.assertEqual(
            len({(bank, case[0], case[1], node, mode) for bank, case, node, mode in plan}), 2400
        )
        for pos in range(0, len(plan), 6):
            group = plan[pos : pos + 6]
            self.assertEqual(len({item[1][2] for item in group}), 1)
            self.assertEqual(len({(item[2], item[3]) for item in group}), 6)

    def test_bad_arguments(self):
        for args in (
            ["--limit", "0"],
            ["--limit", "101"],
            ["--ports", "13001", "13001"],
            ["--modes", "precision", "precision"],
        ):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                evaluate.main(args)

    def test_inert_tool_one_pass(self):
        case = next(row for row in cases.bank("A") if row[0] == "tool")
        first = {"choices": [read(case[3])]}
        for mode, expected in (("control", 2), ("contracts", 1)):
            sender = Mock(side_effect=[first, reply(str(cases.balance("A", case[1])))])
            item = measure.evaluate("A", case, mode, "local", sender)
            self.assertTrue(item["ok"])
            self.assertEqual(item["reads"], 1)
            self.assertEqual(sender.call_count, expected)
        wrong = Mock(return_value={"choices": [read(case[3] + 1)]})
        item = measure.evaluate("A", case, "contracts", "local", wrong)
        self.assertFalse(item["ok"])
        self.assertEqual(item["reads"], 0)
        wrong.assert_called_once()

    def test_output_must_be_complete(self):
        case = ("nvme", 0, "¿Cuánto falta?", "7")
        for raw in ('{"valor":7}', '{"valor":"7","ruido":1}', '{"valor":"8"}', "<tool_call>"):
            item = measure.evaluate("B", case, "control", "local", lambda body, raw=raw: reply(raw))
            self.assertFalse(item["ok"])
        first = reply('{"lectura_final":9,"leido_ahora":2}')
        item = measure.evaluate("B", case, "contracts", "local", lambda _: first)
        self.assertTrue(item["typed"] and item["ok"])

    def test_p95_includes_failed_attempts(self):
        rows = [
            dict(ok=i <= 10, seconds=i, kind="nvme", calls=1, node=0, mode="contracts", bank="B")
            for i in range(1, 21)
        ]
        group = evaluate.aggregate(rows)[0]
        self.assertEqual((group["median"], group["p95"], group["cost"]), (10.5, 19, 21))
        self.assertFalse(group["meets_target"])

    def test_no_model_no_dispatch(self):
        engine = evaluate.LocalEngine(18231, "evolution-4b")
        with patch.object(engine, "request", return_value={"data": [{"id": "other"}]}) as request:
            with self.assertRaises(ValueError):
                evaluate.compare([], [engine], engine.model)
            request.assert_called_once_with("/v1/models")
        with self.assertRaises(ValueError):
            evaluate.LocalEngine(65536, "evolution-4b")

    def test_transport_stops_without_retry(self):
        client = Mock()
        client.send.side_effect = ConnectionError()
        plan = list(evaluate.schedule({"A": cases.bank("A")}, 1, measure.MODES, 3))
        rows = evaluate.compare(plan, [client], "evolution-4b")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["error"], "transport")
        client.send.assert_called_once()
