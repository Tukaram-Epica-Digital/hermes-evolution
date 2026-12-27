import base64
import io
import json
import struct
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import routing
from lab import vision_context as v


class Local:
    def __init__(self):
        self.body = None
        self.generated = 0
        self.usage = 512
        self.n = 512
        self.color = "verde"
        self.capacity = 32768
        self.model = "demo"
        self.mode = "stop"

    def __call__(self, port, path, body=None):
        if port != 12345:
            raise AssertionError()
        if path == "/health":
            return dict(status="ok")
        if path == "/v1/models":
            return dict(data=[dict(id=self.model)])
        if path == "/slots":
            return [dict(id=0, n_ctx=self.capacity, is_processing=False)]
        if path == routing.COUNT_PATH:
            self.body = json.dumps(body)
            return dict(input_tokens=self.n)
        if path != "/v1/chat/completions" or self.body != json.dumps(body):
            raise AssertionError()
        self.generated += 1
        return dict(
            model=self.model,
            choices=[
                dict(finish_reason=self.mode, message=dict(role="assistant", content=self.color))
            ],
            usage=dict(prompt_tokens=self.usage),
        )


class TestVision(unittest.TestCase):
    def setUp(self):
        self.server = Local()

    def consult(self, run=True):
        return v.measure(v.TESTS[0], 12345, "demo", generate=run, send=self.server)

    def test_preview_offline_and_consistent(self):
        with (
            patch("http.client.HTTPConnection", side_effect=AssertionError),
            redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(v.main([]), 0)
        data = json.loads(out.getvalue())
        self.assertTrue(data["offline"])
        self.assertEqual((len(data["inputs"]), data["cases"]), (16, 16))
        self.assertEqual(
            data["workload"], "1b508bb9819797099204afe5835e3e283ab5407c8a48a6b16f686bb5c0bb0521"
        )
        self.assertNotIn("image_url", out.getvalue())

    def test_fixture_size_png_and_color(self):
        for case in v.TESTS:
            body = v.payload(case, "demo")
            parts = body["messages"][0]["content"]
            self.assertEqual(len(parts), len(case.colors) + 1)
            self.assertEqual(parts[-1], dict(type="text", text=v.QUESTION))
            for part, color in zip(parts[:-1], case.colors, strict=True):
                url = part["image_url"]["url"]
                self.assertTrue(url.startswith("data:image/png;base64,"))
                png = base64.b64decode(url.split(",")[1], validate=True)
                self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", png[16:24]), (case.width, case.height))
                pos = 8
                for item in (b"IHDR", b"IDAT", b"IEND"):
                    n = struct.unpack(">I", png[pos : pos + 4])[0]
                    block = png[pos + 4 : pos + 8 + n]
                    self.assertEqual(block[:4], item)
                    self.assertEqual(
                        zlib.crc32(block), struct.unpack(">I", png[pos + 8 + n : pos + 12 + n])[0]
                    )
                    if item == b"IDAT":
                        self.assertEqual(
                            zlib.decompress(block[4:]),
                            (b"\0" + bytes(v.PALETTE[color]) * case.width) * case.height,
                        )
                    pos += 12 + n
                self.assertEqual(pos, len(png))

    def test_same_payload_and_scalar_evidence(self):
        row = self.consult()
        self.assertTrue(row["matched"] and row["correct"])
        self.assertEqual((row["tokens"], row["free"], self.server.generated), (512, 32232, 1))
        self.assertNotIn("verde", repr(row))
        self.assertNotIn("image_url", repr(row))
        self.server.color = "ROJO"
        self.server.usage = True
        row = self.consult()
        self.assertFalse(row["matched"] or row["correct"])
        self.assertIsNone(row["reported"])

    def test_refused_or_count_only_means_no_completion(self):
        self.assertEqual(self.consult(False)["tokens"], 512)
        self.server.capacity = self.server.n + 23
        with self.assertRaises(routing.ContextLimit):
            self.consult()
        self.assertEqual(self.server.generated, 0)
        self.server.capacity += 1
        self.assertEqual(self.consult()["free"], 0)
        self.assertEqual(self.server.generated, 1)

    def test_no_retry_after_incomplete_reply(self):
        self.server.mode = "length"
        with self.assertRaises(RuntimeError):
            self.consult()
        self.assertEqual(self.server.generated, 1)

    def test_rejects_bad_options_and_sizes(self):
        for args in (
            [0, 1, ("rojo",)],
            [1024, 1024, ("rojo",) * 3],
            [True, 1, ("verde",)],
            [1, 1, ("other",)],
            [1, 1, ()],
        ):
            with self.assertRaises(ValueError):
                v.Case(*args)
        with redirect_stderr(io.StringIO()):
            for args in (["--verify"], ["--run"], ["--limit", "17"], ["--port", "1"]):
                with self.assertRaises(SystemExit):
                    v.main(args)
