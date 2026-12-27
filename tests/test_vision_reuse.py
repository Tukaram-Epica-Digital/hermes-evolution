import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from lab import vision_reuse as v


def usage():
    return dict(
        prompt_tokens=210,
        completion_tokens=3,
        total_tokens=213,
        prompt_tokens_details=dict(cached_tokens=200),
    )


def event(body):
    return b"data: " + json.dumps(body).encode() + b"\n\n"


START = event(dict(prompt_progress=dict(cache=200)))
HEAD = event(dict(choices=[dict(delta=dict(content="ce"))]))
TAIL = event(dict(choices=[dict(delta=dict(content="ntro"), finish_reason="stop")]))
COUNT = event(dict(choices=[], usage=usage()))
DONE = b"data: [DONE]\n"
GOOD = START + HEAD + TAIL + COUNT + DONE


class Reuse(unittest.TestCase):
    def test_questions(self):
        for size, n in [("largo", 12053), ("medio", 6000), ("corto", 1624)]:
            parts = [v.turn(size, step, "alias") for step in v.STEPS]
            self.assertEqual(parts[0], parts[1])
            self.assertEqual(parts[2], parts[4])
            read = parts[0][0]["messages"][0]["content"]
            follow = parts[2][0]["messages"][0]["content"]
            self.assertEqual(read[:2], follow[:2])
            self.assertNotEqual(read[-1], follow[-1])
            self.assertEqual(read[0]["text"].count("Ficha "), n)
            self.assertNotIn(parts[2][1], follow[-1]["text"])
            self.assertEqual(parts[3][1], "azul")
            self.assertNotEqual(read[1], parts[3][0]["messages"][0]["content"][0])
            self.assertEqual(len(set(v.fingerprint(k) for k in v.PLAN)), 3)
        self.assertEqual(
            v.turn("largo", "leer", "X")[0], v.source.payload("X", v.source.document(), whole=True)
        )

    def test_read(self):
        fields = v.read(io.BytesIO(GOOD), "demo", self.fail)
        self.assertEqual(fields[:2], (usage(), 200))
        self.assertEqual(fields[-2:], ("stop", "centro"))
        self.assertEqual(
            v.usage_counts(*fields[:2], 210, 96),
            dict(input_tokens=210, cached=200, new=10, output=3),
        )

    def test_no_inferred_count(self):
        for n in [0, 210, 1, 209]:
            data = dict(usage(), prompt_tokens_details=dict(cached_tokens=n))
            self.assertEqual(v.usage_counts(data, None, 210, 96)["cached"], n)
        for override in [
            dict(prompt_tokens_details={}),
            dict(prompt_tokens_details=dict(cached_tokens=True)),
            dict(prompt_tokens_details=dict(cached_tokens=2.0)),
            dict(prompt_tokens_details=dict(cached_tokens=-1)),
            dict(prompt_tokens_details=dict(cached_tokens=211)),
            dict(prompt_tokens=209, total_tokens=212),
            dict(completion_tokens=0, total_tokens=210),
            dict(completion_tokens=97, total_tokens=307),
            dict(total_tokens=211),
        ]:
            with self.subTest(override=override), self.assertRaises((ValueError, KeyError)):
                v.usage_counts(dict(usage(), **override), None, 210, 96)
        with self.assertRaises(ValueError):
            v.usage_counts(usage(), 199, 210, 96)

    def test_stream_errors(self):
        for raw in [
            GOOD.removesuffix(DONE),
            GOOD.replace(HEAD, b"data: unknown\n"),
            GOOD.replace(COUNT, b""),
            GOOD.replace(COUNT, COUNT + COUNT),
            GOOD.replace(TAIL, b""),
            GOOD.replace(COUNT, HEAD + COUNT),
            event(dict(model="wrong")) + GOOD,
            event(dict(error="test")) + GOOD,
            event(dict(choices=[dict(delta=dict(tool_calls=[{}]))])) + GOOD,
            event(dict(choices=[{}, {}])) + GOOD,
            b"data:" + b" " * v.MAX_LINE + b"\n" + GOOD,
        ]:
            with self.subTest(prefix=raw[:32]), self.assertRaises((ConnectionError, ValueError)):
                v.read(io.BytesIO(raw), "demo", self.fail)

    def test_checks_before_send(self):
        from routing import Route

        single = Route(18233, "test", capacity=262144, sequences=1)
        with (
            patch.object(v.routing, "inspect", return_value=single),
            patch.object(v.routing, "check_budget", return_value=dict(input_tokens=210)) as check,
            patch.object(v, "generate", return_value=dict(input_tokens=210)) as send,
        ):
            results = v.evaluate(18233, "test", "corto")
            self.assertEqual([x["step"] for x in results], list(v.STEPS))
            self.assertEqual((check.call_count, send.call_count), (5, 5))
            for a, b in zip(check.call_args_list, send.call_args_list, strict=True):
                self.assertEqual(a.args[1], b.args[1])
        with (
            patch.object(v.routing, "inspect", return_value=single),
            patch.object(v.routing, "check_budget", side_effect=v.routing.ContextLimit),
            patch.object(v, "generate", side_effect=AssertionError),
        ):
            with self.assertRaises(v.routing.ContextLimit):
                v.evaluate(18233, "test", "corto")

    def test_no_retries(self):
        route = v.routing.Route(18233, "test", capacity=262144, sequences=1)
        with (
            patch.object(v.routing, "inspect", return_value=route),
            patch.object(v.routing, "check_budget", return_value=dict(input_tokens=210)),
            patch.object(v, "generate", side_effect=TimeoutError) as send,
        ):
            with self.assertRaises(TimeoutError):
                v.evaluate(18233, "test", "corto")
            self.assertEqual(send.call_count, 1)

    def test_offline(self):
        out = io.StringIO()
        with (
            patch.object(v.routing, "inspect", side_effect=AssertionError),
            redirect_stdout(out),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(v.main([]), 0)
            meta = json.loads(out.getvalue())
            self.assertEqual((meta["offline"], meta["series"]), (True, "corto"))
            for argv in [
                [],
                ["--port", "80", "--model", "demo"],
                ["--port", "70000", "--model", "demo"],
            ]:
                self.assertEqual(v.main(["--run", *argv]), 2)


if __name__ == "__main__":
    unittest.main()
