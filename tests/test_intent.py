"""V29 coverage, disjoint banks and admissible outputs without a model."""

import collections
import contextlib
import io
import itertools
import json
import unittest
from unittest.mock import patch

from lab import chronology as c
from lab import compare, evidence
from lab import intent as q

HASH = "412638a6697c31b02738a0e6223bf964d74cf1c776e6d5ace5b58c61e875cf11"


class Qualification(unittest.TestCase):
    def test_schedule(self):
        plan = list(q.schedule())
        self.assertEqual(len(plan), 3200)
        self.assertEqual(q.fingerprint(), HASH)
        self.assertEqual(len({case[2] for _, case, _, _ in plan}), 800)
        self.assertEqual(len({(name, case[:2], idx, mode) for name, case, idx, mode in plan}), 3200)
        for bank in q.BANKS:
            kinds = collections.Counter(case[0] for case in q.bank(bank))
            self.assertEqual(list(kinds.values()), [10] * 10)
        short = list(q.schedule(only_events=True))
        self.assertEqual(len(short), 320)
        self.assertTrue(all(case[0] == "log" for _, case, _, _ in short))

    def test_source_rows_not_in_question_and_direction_supported(self):
        checks = 0
        for name in q.BANKS:
            for case in q.bank(name):
                kind, _, text, answer = case
                if kind != "log":
                    continue
                rows, question = c.partition(text)
                possible = []
                for state, order in itertools.product(c.STATES[:4], c.ORDERS):
                    try:
                        if c.select(rows, state, order).code == answer:
                            possible.append((state, order))
                    except ValueError:
                        pass
                self.assertEqual(len(possible), 1)
                state, order = possible[0]
                called = []

                def model(body, state=state, order=order, called=called):
                    called.append(body)
                    content = json.dumps(dict(estado=state, orden=order))
                    return dict(
                        choices=[
                            dict(
                                message=dict(role="assistant", content=content),
                                finish_reason="stop",
                            )
                        ]
                    )

                attempt = q.evaluate(name, case, "intent", "mock", model)
                self.assertTrue(attempt["ok"])
                self.assertEqual(len(called), 1)
                self.assertEqual(question, called[0]["messages"][-1]["content"])
                self.assertFalse(any(r.code in question or r.time in question for r in rows))
                self.assertNotIn(answer, json.dumps(attempt))
                checks += 1
        self.assertEqual(checks, 80)

    def test_new_fields_admit_solution(self):
        checks = 0
        for name in ("E", "F"):
            for kind, _, text, expected in q.bank(name):
                if kind not in ("json", "inventario", "nvme", "log"):
                    continue
                shape, _ = evidence.fields(kind, text)
                props = shape["properties"]
                choices = [p["enum"] for p in props.values()]
                valid = []
                for values in itertools.product(*choices):
                    with contextlib.suppress(ValueError):
                        valid.append(
                            evidence.checked(
                                kind, text, dict(zip(props, values, strict=True)), shape
                            )
                        )
                self.assertIn(expected, valid)
                checks += 1
        self.assertEqual(checks, 80)

    def test_unchanged_requests_and_wrong_decisions(self):
        for name in q.BANKS:
            for case in q.bank(name):
                if case[0] == "log":
                    continue
                requests = []

                def fail(body, requests=requests):
                    requests.append(body)
                    raise OSError()

                for mode in q.MODES:
                    r = q.evaluate(name, case, mode, "local", fail)
                    self.assertFalse(r["ok"])
                    self.assertEqual(r.get("error"), "transport")
                    self.assertEqual(r["calls"], 1)
                self.assertEqual(requests[0], requests[1])
        case = ("log", 1, "Último OK. 00:01 OK A, 00:03 OK B.", "B")
        fake = dict(
            choices=[
                dict(
                    message=dict(role="assistant", content='{"orden":"primero","estado":"OK"}'),
                    finish_reason="stop",
                )
            ]
        )
        r = q.evaluate("A", case, "intent", "local", lambda _: fake)
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "result")

    def test_cli_scopes(self):
        with patch.object(compare, "LocalEngine", side_effect=AssertionError):
            for args, size in [
                ([], 1200),
                (["--trial", "v29"], 1600),
                (["--trial", "v29", "--events", "--banks", "E", "F"], 40),
            ]:
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(compare.main(args), 0)
                    self.assertEqual(json.loads(output.getvalue())["planned"], size)
            for args in (["--events"], ["--banks", "E"], ["--trial", "v29", "--limit", "0"]):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    compare.main(args)
