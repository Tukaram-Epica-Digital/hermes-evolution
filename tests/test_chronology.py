"""Chronological selection remains deterministic even when records are shuffled."""

import contextlib
import io
import itertools
import json
import random
import unittest
from unittest.mock import patch

from lab import chronology as c


def reply(data):
    message = dict(role="assistant", content=data if isinstance(data, str) else json.dumps(data))
    return dict(choices=[dict(message=message, finish_reason="stop")])


class Chronology(unittest.TestCase):
    def test_select_unordered_days(self):
        rng = random.Random(606)
        for seconds in (False, True):
            for case in range(50):
                source = rng.sample(range(86400 if seconds else 1440), 20)
                codes = [f"ID-{case}-{i}" for i in range(len(source))]
                status = list(c.STATES[:4]) * 5
                stamps = [
                    f"{t // 60:02d}:{t % 60:02d}"
                    if not seconds
                    else f"{t // 3600:02d}:{(t // 60) % 60:02d}:{t % 60:02d}"
                    for t in source
                ]
                rows = [f"{t}\t{s}  {v}" for t, s, v in zip(stamps, status, codes, strict=True)]
                rng.shuffle(rows)
                result = c.parse("\r\n".join(["", *rows, ""]))
                for kind, order in itertools.product(c.STATES, c.ORDERS):
                    options = [
                        (t, v)
                        for t, s, v in zip(source, status, codes, strict=True)
                        if s == kind or kind == "TODOS"
                    ]
                    target = (min if order == "primero" else max)(options)[1]
                    self.assertEqual(c.select(result, kind, order).code, target)

    def test_exclude_malformed_partial_and_ambiguous(self):
        for line in (
            "",
            "24:00 OK V",
            "12:60 ERROR X",
            "00:00:60 OK X",
            "1:00 OK X",
            "00:00 OK",
            "00:00 BAD T",
            "00:01 OK T more",
            "12:19 OK A/B",
            "00:03 OK X\n00:04:00 OK X",
            "00:00 OK X\nbad row",
            "2026-03-04 18:59 INFO X",
            "00:00 OK X\n" * 1025,
            " " * 65537,
        ):
            with self.subTest(line=line[:20]), self.assertRaises(ValueError):
                c.parse(line)
        rows = c.parse("09:43 OK a\n09:43 OK b\n09:43 ERROR c\n23:10 OK z")
        for tag, order in (
            ("OK", "primero"),
            ("TODOS", "primero"),
            ("INFO", "ultimo"),
            ("anything", "primero"),
            ("ERROR", "otro"),
        ):
            with self.assertRaises(ValueError):
                c.select(rows, tag, order)
        self.assertEqual(c.select(rows, "OK", "ultimo").code, "z")
        self.assertEqual(c.select(c.parse("00:00 OK X\n00:00 OK X"), "OK", "ultimo").code, "X")

    def test_records_are_local_and_one_turn_is_sufficient(self):
        original = "Último OK del día. 17:15 ERROR PRIVATE, 16:43 OK DATO, 10:54 OK OTRO."
        rows, q = c.partition(original)
        self.assertEqual(q, "Último OK del día")
        requests = []

        def engine(body):
            requests.append(body)
            return reply(dict(estado="OK", orden="ultimo"))

        event = c.select(rows, *c.intent(q, "example", engine))
        self.assertEqual(event.code, "DATO")
        self.assertEqual(len(requests), 1)
        self.assertNotIn("tools", requests[0])
        for private in ("16:43", "PRIVATE", "DATO", "OTRO"):
            self.assertNotIn(private, json.dumps(requests))
        for bad in (
            "12:60 OK bad, 12:01 OK valid. último OK",
            "último\n00:00 OK T\nNOISE\n12:00 OK Z",
            "primero",
            "12:14 WARN X",
        ):
            with self.assertRaises(ValueError):
                c.partition(bad)

    def test_model_choice_fails_closed(self):
        ok = dict(estado="OK", orden="ultimo")
        malformed = [None, {}, dict(choices=[]), dict(choices=reply(ok)["choices"] * 2)]
        for data in (
            {},
            dict(ok, extra=True),
            dict(ok, orden="indeterminado"),
            dict(ok, estado=False),
            dict(ok, estado=[]),
            ["OK", "ultimo"],
            '{"estado":"OK","estado":"OK","orden":"ultimo"}',
        ):
            malformed.append(reply(data))
        for field in ("tool_calls", "function_call", "refusal"):
            obj = reply(ok)
            obj["choices"][0]["message"][field] = [{"name": "inert"}]
            malformed.append(obj)
        truncated = reply(ok)
        truncated["choices"][0]["finish_reason"] = "length"
        malformed.append(truncated)
        for item in malformed:
            with self.assertRaises(ValueError):
                c.intent("primer OK", "local", lambda _, item=item: item)
        for text in ("", "después de las 05:40", "x" * 801, "18:12 ERROR ID"):
            with self.assertRaises(ValueError):
                c.intent(text, "local", lambda _: self.fail("Unexpected submission"))

    def test_offline_cli(self):
        out = io.StringIO()
        with (
            patch.object(c, "LocalEngine", side_effect=AssertionError),
            contextlib.redirect_stdout(out),
        ):
            rc = c.main(
                ["--estado", "OK", "--orden", "ultimo"],
                io.StringIO("03:04 OK INICIO\n19:45 ERROR CIERRE"),
            )
        self.assertEqual(rc, 0)
        data = json.loads(out.getvalue())
        self.assertFalse(data["propuesto_por_modelo"])
        self.assertEqual(data["evento"], dict(hora="03:04", estado="OK", codigo="INICIO"))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                c.main(["--estado", "WARN", "--orden", "ultimo"], io.StringIO("03:04 OK INICIO")), 2
            )
            with self.assertRaises(SystemExit):
                c.main(["--pregunta", "primer OK", "--orden", "primero"], io.StringIO(""))
            with self.assertRaises(SystemExit):
                c.main(["--pregunta", "último", "--port", "80"], io.StringIO(""))
