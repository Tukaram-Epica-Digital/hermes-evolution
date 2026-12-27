import io
import json
import unittest
from collections import Counter
from contextlib import redirect_stdout
from unittest.mock import patch

from lab import receipt_trial as t


def response(payload):
    item = dict(role="assistant", content=json.dumps(payload))
    return dict(choices=[dict(message=item, finish_reason="stop")])


def lookup(identifier):
    func = dict(name="consultar", arguments=json.dumps({"id": identifier}))
    tool = dict(id="demo", type="function", function=func)
    msg = dict(role="assistant", tool_calls=[tool])
    return dict(choices=[dict(message=msg, finish_reason="tool_calls")])


class ReceiptRoutes(unittest.TestCase):
    def test_schedule(self):
        plan = list(t.schedule())
        keys = {(name, c[0], c[1], node, mode) for name, c, node, mode in plan}
        self.assertEqual(len(plan), 800)
        self.assertEqual(len(keys), 800)
        self.assertEqual(t.check(), 200)
        for start in [0, 400]:
            for slot in range(4):
                order = Counter(
                    (node, mode) for _, _, node, mode in plan[start + slot : start + 400 : 4]
                )
                self.assertEqual(list(order.values()), [25] * 4)
        self.assertEqual(len(list(t.schedule(["L"], 1, 4))), 8)
        for args in [(["K", "K"], 1, 1), (["I"], 1, 1), (["L"], 1, 101), (["K"], 3, 1)]:
            with self.assertRaises(ValueError):
                list(t.schedule(*args))

    def test_routes(self):
        for name, closed in [("K", 30), ("L", 17)]:
            n = 0
            for case in t.bank(name):
                kind, i, text, want = case
                if kind not in t.receipts.TYPES:
                    self.assertIsNone(t.try_local(kind, text))
                    continue
                calls = []
                target = t.references(name)[kind, i]
                reply = response(target if kind in t.NUMERIC else dict(valor=want))

                def send(body, calls=calls, reply=reply, text=text):
                    self.assertEqual(body["messages"][-1], dict(role="user", content=text))
                    calls.append(body)
                    return reply

                base = t.evaluate(name, case, "intent", "demo", send)
                self.assertTrue(base["ok"], case)
                self.assertEqual(base["calls"], 1)
                one = t.evaluate(name, case, "receipts", "demo", send)
                self.assertTrue(one["ok"], case)
                n += one["local"]
                self.assertEqual((one["calls"], one["reads"]), (int(not one["local"]), 0))
                self.assertEqual(len(calls), 2 - int(one["local"]))
                self.assertEqual(calls[0], calls[-1])
            self.assertEqual(n, closed)

    def test_source_controls_selection(self):
        case = next(c for c in t.bank("K") if c[0] == "nvme")
        with patch.object(t, "try_local", wraps=t.try_local) as choose:
            result = t.evaluate("K", (*case[:3], "incorrecto"), "receipts", "demo", self.fail)
            self.assertFalse(result["ok"])
            self.assertTrue(result["local"])
            choose.assert_called_once_with(case[0], case[2])

    def test_coincidences_on_both_routes(self):
        case = next(c for c in t.bank("K") if c[0] == "nvme")
        fields = t.references("K")[case[:2]]
        answer = t.try_local(case[0], case[2])
        wrong = {case[:2]: dict(fields, archivo=0)}
        with patch.object(t, "references", return_value=wrong):
            for mode in t.MODES:
                row = t.evaluate("K", case, mode, "demo", lambda _: response(fields))
                self.assertEqual((row["ok"], row["error"]), (False, "coincidence"))
        self.assertEqual(answer.resultado, case[3])

    def test_tool_requires_exact_native_id(self):
        for case in (c for c in t.bank("L") if c[0] == "tool"):
            for mode in t.MODES:
                for payload, ok in [
                    (lookup(case[3]), True),
                    (lookup(1), False),
                    (response({"id": case[3]}), False),
                ]:
                    row = t.evaluate("L", case, mode, "demo", lambda _, content=payload: content)
                    self.assertEqual(
                        (row["ok"], row["local"], row["calls"], row["reads"]),
                        (ok, False, 1, int(ok)),
                    )

    def test_no_retry_on_transport_failure(self):
        calls = []

        def interrupted(body):
            calls.append(body)
            raise TimeoutError

        case = next(c for c in t.bank("L") if c[0] == "nvme" and c[1] == 1)
        row = t.evaluate("L", case, "receipts", "demo", interrupted)
        self.assertEqual((row["error"], row["ok"], len(calls)), ("transport", False, 1))

    def test_offline_cli(self):
        buf = io.StringIO()
        with patch.object(t, "LocalEngine", side_effect=AssertionError), redirect_stdout(buf):
            self.assertEqual(t.main(["--banks", "K", "--limit", "1"]), 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(
            (data["ejecutar"], data["tareas"], data["banco_completo"]), (False, 4, 200)
        )
        self.assertEqual(data["huella"], t.fingerprint())


if __name__ == "__main__":
    unittest.main()
