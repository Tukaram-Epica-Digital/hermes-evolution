import json
import subprocess
import sys
import unittest

from lab import tool_stream as s


def event(d, finish=None, **extra):
    item = dict(index=0, delta=d, finish_reason=finish)
    return dict(choices=[item], **extra)


def data(item):
    return b"data: " + json.dumps(item).encode() + b"\n\n"


DONE = b"data: [DONE]\n\n"


def stream(*items):
    return b"".join(data(i) for i in items) + DONE


def proposal(i=0, ref="private-id", name="private-name", args='{"id":7}'):
    return dict(
        index=i,
        id=ref,
        type="function",
        function=dict(name=name, arguments=args),
    )


class Offline(unittest.TestCase):
    def test_completed_native_and_usage(self):
        chunks = (
            event({"role": "assistant", "content": None}, id="stream"),
            event({"tool_calls": [proposal(args='{"id":')]}),
            event({"tool_calls": [{"index": 0, "function": {"arguments": "7}"}}]}),
            event({}, "tool_calls", id="stream"),
            {"choices": [], "usage": {}},
        )
        for newline in (b"\n", b"\r", b"\r\n"):
            content = (b": keep-alive\n\n" + stream(*chunks)).replace(b"\n", newline)
            r = s.inspect(content)
            self.assertEqual(r["frames"], 5)
            self.assertEqual(r["native_calls"], 1)
            self.assertTrue(r["call_objects"])
            self.assertFalse(
                any(r[k] for k in ("visible", "visible_markup", "reasoning", "executed"))
            )
            self.assertNotIn("private", json.dumps(r))

    def test_visible_mixed_and_reasoning_are_separate(self):
        r = s.inspect(
            stream(
                event(dict(content=" Voy a comprobarlo ", reasoning_content="<tool_")),
                event(dict(reasoning_content="call>", tool_calls=[proposal()]), "stop"),
            )
        )
        self.assertTrue(r["visible"] and r["reasoning"] and r["reasoning_markup"])
        self.assertFalse(r["visible_markup"])
        self.assertEqual(r["native_calls"], 1)
        self.assertFalse(r["executed"])

    def test_literal_think_tag_differs_from_a_reasoning_channel(self):
        r = s.inspect(
            stream(event({"content": "<thi"}), event({"content": "nk>ok</think>"}, "stop"))
        )
        self.assertTrue(r["visible"] and r["visible_think_tag"])
        self.assertFalse(r["reasoning"] or r["visible_markup"])
        channel = s.inspect(stream(event({"reasoning_content": "<think>"}, "stop")))
        self.assertFalse(channel["visible_think_tag"])

    def test_all_marker_splits(self):
        for marker in (
            "<tool_call>",
            "&lt;tool_call&gt;",
            "< FUNCTION =leer>",
            "<Parameter=clave>",
        ):
            for cut in range(len(marker) + 1):
                r = s.inspect(
                    stream(
                        event({"content": marker[:cut]}), event({"content": marker[cut:]}, "stop")
                    )
                )
                self.assertTrue(r["visible_markup"])
                self.assertIsNone(r["call_objects"])
                self.assertEqual(r["native_calls"], 0)

    def test_multiple_calls_and_unparseable_arguments(self):
        for args, ok in (
            ("{}", True),
            ('{"x":1,"x":2}', False),
            ('{"a":NaN}', False),
            ("[]", False),
            ("{", False),
        ):
            calls = [proposal(), proposal(1, "private-2", args=args)]
            r = s.inspect(stream(event({"tool_calls": calls}, "length")))
            self.assertEqual(r["finish"], "length")
            self.assertEqual(r["native_calls"], 2)
            self.assertIs(r["call_objects"], ok)

    def test_malformed_stream(self):
        e = event({}, "stop")
        good = stream(e)
        for bad in (
            b"",
            DONE,
            good[:-1],
            good + DONE,
            good + b"data",
            good + b"data: {}\n",
            good + b"\xff",
            data(e),
            b"data: " + b"1" * s.LIMIT + DONE,
            b"event: approval.request\n" + good,
            b'data: {"choices":[],"choices":[]}\n\n' + good,
            stream(event({})),
            stream(e, e),
            stream({"error": "private"}),
            stream(event({}, id="stream"), dict(e, id="other")),
            stream({"choices": [dict(e["choices"][0], index=True)]}),
            stream({"choices": e["choices"] * 2}),
            stream(event({"content": 7}, "stop")),
            stream(event({"function_call": {}}, "stop")),
            stream(event({"role": "user"}, "stop")),
            stream(event({"tool_calls": [proposal(1)]}, "stop")),
            stream(event({"tool_calls": [proposal(), proposal(1)]}, "stop")),
            stream(event({"tool_calls": [proposal(), proposal(0, "other")]}, "tool_calls")),
            stream(event({"tool_calls": [proposal(name=7)]}, "tool_calls")),
            stream(event({"tool_calls": False}, "tool_calls")),
        ):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                s.inspect(bad)

    def test_event_fields_and_multiline_data(self):
        raw = b"\xef\xbb\xbfid: 4\nevent: message\nretry: 2000\n" + stream(
            event({"content": "a"}, "stop")
        ).replace(b" [{", b"\ndata: [{")
        self.assertTrue(s.inspect(raw)["visible"])

    def test_no_conversation_data_on_output(self):
        for raw, code in [
            (stream(event({"content": "private", "tool_calls": [proposal()]}, "tool_calls")), 0),
            (b"data: private\n\n" + DONE, 2),
            (stream(event({}, "private")), 2),
        ]:
            p = subprocess.run(
                [sys.executable, "-B", "-m", "lab.tool_stream", "--stdin"],
                capture_output=True,
                input=raw,
                timeout=10,
            )
            self.assertEqual(p.returncode, code)
            self.assertNotIn(b"private", p.stdout + p.stderr)
            if code == 0:
                self.assertFalse(json.loads(p.stdout)["executed"])
