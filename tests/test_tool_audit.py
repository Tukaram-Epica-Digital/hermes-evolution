import io
import json
import unittest
from unittest.mock import patch

from lab import tool_audit as t


def call(args='{"id":9077}', name="consultar"):
    return dict(id="fixture", type="function", function=dict(name=name, arguments=args))


def envelope(content=None, calls=None, reason="stop", role="assistant"):
    message = dict(role=role, content=content, tool_calls=calls)
    return dict(choices=[dict(index=0, finish_reason=reason, message=message)])


class NativeFormat(unittest.TestCase):
    def test_examples(self):
        for reason in ("stop", "tool_calls"):
            self.assertEqual(t.classify(envelope(calls=[call()], reason=reason)), ("native", 9077))
        self.assertEqual(t.classify(envelope(" ACLARAR ")), ("clarify", None))
        self.assertEqual(t.classify(envelope("Se consultó.")), ("text", None))
        self.assertEqual(t.classify(envelope("ACLARAR", reason="length")), ("incomplete", None))
        self.assertEqual(t.classify(envelope(reason="tool_calls")), ("incomplete", None))

    def test_no_execution_or_sensitive_output(self):
        for text in [
            "<tool_call><function=execute_code>",
            " < TOOL_CALL >",
            "<parameter=code>",
            "Literal </tool_call>",
        ]:
            with patch.object(t.contracts, "requested", side_effect=AssertionError):
                self.assertEqual(t.classify(envelope(text)), ("markup", None))
                self.assertEqual(t.classify(envelope(text, [call()])), ("mixed", None))
        for msg in [envelope("texto reservado"), envelope(calls=[call()])]:
            result = t.inspect_stdin(io.BytesIO(json.dumps(msg).encode()))
            self.assertEqual(set(result), {"category", "executed"})
            self.assertFalse(result["executed"])
            for fragment in ("reservado", "9077", "fixture", "consultar"):
                self.assertNotIn(fragment, json.dumps(result))

    def test_reject_incomplete_or_duplicate_fields(self):
        for args in [
            "null",
            '{"id":0}',
            '{"id":true}',
            '{"id":1.0}',
            '{"id":1,"id":2}',
            '{"id":"7"}',
            '{"id":7,"txt":0}',
            '{"id":99999999999}',
            "[" * 5000,
            False,
            {},
            None,
        ]:
            self.assertEqual(t.classify(envelope(calls=[call(args)])), ("arguments", None))
        self.assertEqual(t.classify(envelope(calls=[call(name="otra")])), ("other_tool", None))
        self.assertEqual(t.classify(envelope(calls=[call(), call()])), ("multiple", None))
        self.assertEqual(t.classify(envelope("saldo", [call()])), ("mixed", None))
        for raw in [b"\xff", b'{"choices":1,"choices":[]}', b'{"x":NaN}', b"{}" + b" " * t.LIMIT]:
            with self.assertRaises(ValueError):
                t.inspect_stdin(io.BytesIO(raw))
        for bad in [
            None,
            "",
            {"choices": []},
            {"choices": [None]},
            dict(envelope(), error="failed"),
            envelope(role="user"),
            envelope(calls={}),
            envelope(content=1),
        ]:
            self.assertEqual(t.classify(bad), ("response", None))

    def test_decisions(self):
        ok = t.Case("J", 6, "test", 9077)
        unclear = t.Case("duda", 0, "test", None)
        for ref, result, label, right in [
            (ok, envelope(calls=[call()]), "native", True),
            (ok, envelope(calls=[call('{"id":6210}')]), "wrong_id", False),
            (ok, envelope("ACLARAR"), "clarify", False),
            (unclear, envelope("ACLARAR"), "clarify", True),
            (unclear, envelope(calls=[call()]), "unverified", False),
            (unclear, envelope("No lo sé"), "text", False),
        ]:
            with patch.object(t.contracts, "literal", side_effect=AssertionError):
                data = t.evaluate(ref, "control", "demo", lambda _, output=result: output)
            self.assertEqual((data["label"], data["ok"]), (label, right))
            self.assertIn(label, t.LABELS)
            self.assertNotIn("expected", data)

        def unavailable(_):
            raise ConnectionError

        self.assertEqual(t.evaluate(ok, "pauta", "demo", unavailable)["label"], "transport")

    def test_fixed_schedule(self):
        plan = list(t.schedule())
        self.assertEqual(len(plan), 280)
        self.assertEqual(len(set(plan)), 280)
        self.assertEqual(len(list(t.schedule(1))), 140)
        self.assertEqual(len({case.question for case, _, _ in plan}), 70)
        for a, b in [(False, 1), (3, 3), (1.0, 1.0)]:
            with self.subTest(value=b), self.assertRaises(ValueError):
                list(t.schedule(a))
        for i in range(0, len(plan), 4):
            chunk = plan[i : i + 4]
            self.assertEqual(len({c for c, n, m in chunk}), 1)
            self.assertEqual(len({(n, m) for c, n, m in chunk}), 4)
        for case in t.examples():
            body = t.request(case.question, "control", "demo")
            guided = t.request(case.question, "pauta", "demo")
            self.assertEqual(guided["messages"].pop(0), dict(role="system", content=t.GUIDE))
            self.assertEqual(guided, body)
            self.assertEqual(body["messages"], [dict(role="user", content=case.question)])
            self.assertEqual(body["tool_choice"], "auto")
            if case.group == "J" and case.index == 6:
                self.assertEqual(case.expected, 9077)
            if case.group == "duda":
                self.assertIsNone(case.expected)
        self.assertFalse(any(c.isdigit() for c in t.GUIDE))

    def test_local_default(self):
        with patch.object(t, "LocalEngine", side_effect=AssertionError), patch("builtins.print"):
            self.assertEqual(t.main([]), 0)
            self.assertEqual(t.main(["--ports", "18231", "18231"]), 2)
