"""Audit V44 at the request and case level, including accidental numerical matches."""

import contextlib
import io
import json
import math
import statistics
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import stock_report as report
from lab import stock_trial as trial


class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = list(trial.schedule())
        cls.head = dict(sha256=trial.fingerprint(), casos=118, solicitudes=472, ejecutar=True)
        cls.sample = [
            dict(
                node=n,
                group=c.group,
                i=c.i,
                mode=m,
                ok=True,
                number=True,
                calls=1,
                seconds=(j + 1) / 100,
            )
            for j, (c, n, m) in enumerate(cls.plan)
        ]
        cls.data = "".join(json.dumps(r) + "\n" for r in [cls.head, *cls.sample])

    def test_strict_keys(self):
        ref = self.sample[0]
        self.assertEqual(report.verify(ref, self.plan[0]), ref)
        for extra in [
            dict(i=True),
            dict(node=False),
            dict(ok=1),
            dict(number=False),
            dict(seconds=math.nan),
            dict(seconds=True),
            dict(seconds=0),
            dict(seconds=180),
            dict(calls=2),
            dict(error="measure"),
            dict(personal="text"),
            dict(group="T"),
            dict(mode="other"),
            dict(ok=False, number=False, error="transport"),
            dict(ok=False, number=True, error="reuse"),
            dict(ok=False, error=[]),
        ]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                report.verify({**ref, **extra}, self.plan[0])

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "cases.jsonl"
            path.write_text(self.data, encoding="utf-8")
            self.assertEqual(report.read(path), self.sample)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(report.main([str(path), "--json"]), 0)
            self.assertTrue(json.loads(out.getvalue())["eligible"])

    def test_edited_or_partial_log(self):
        lines = self.data.splitlines(keepends=True)
        corrupt = (
            self.data.replace('"ejecutar": true', '"ejecutar": 1'),
            self.data.replace(self.head["sha256"], "invalid"),
            "".join(lines[:-1]),
            self.data + lines[1],
            "".join([lines[0], lines[2], *lines[2:]]),
            self.data.replace('"ok": true', '"ok": false, "ok": true', 1),
            "{}",
            "[]",
            "{",
        )
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(trial, "fingerprint", return_value=self.head["sha256"]),
            patch.object(trial, "schedule", return_value=self.plan),
        ):
            path = Path(work) / "trial"
            for bad in corrupt:
                path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    report.read(path)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(report.main([str(path)]), 2)

    def test_decision_is_per_engine(self):
        rows = [r.copy() for r in self.sample]

        def fail(engine, mode, k, accidental=False, known=False):
            sel = [
                r
                for r in rows
                if r["node"] == engine and r["mode"] == mode and (r["group"] in ("G", "H")) != known
            ]
            for r in sel[:k]:
                r.update(number=accidental, ok=False, error="roles")

        fail(0, "positions", 70, known=True)
        fail(1, "positions", 2)
        self.assertFalse(report.eligible(report.comparison(rows)))
        fail(1, "evidence", 2)
        self.assertTrue(report.eligible(report.comparison(rows)))
        fail(1, "positions", 1, True)
        self.assertFalse(report.eligible(report.comparison(rows)))
        fail(1, "positions", 3)
        fail(1, "evidence", 3)
        self.assertFalse(report.eligible(report.comparison(rows)))

    def test_zero_and_one_win_one_loss(self):
        rows = [r.copy() for r in self.sample]
        for r in rows:
            if (
                r["node"] == 1
                and r["group"] == "G"
                and (
                    (r["i"] == 0 and r["mode"] == "positions")
                    or (r["i"] == 2 and r["mode"] == "evidence")
                )
            ):
                r.update(number=False, ok=False, error="fields")
        result = report.comparison(rows)
        self.assertEqual(result["pairs"][-1], dict(node=1, group="new", wins=1, losses=1))
        self.assertEqual(result["parts"][-1]["hits"], 47)
        self.assertEqual(result["parts"][-2]["hits"], 47)
        self.assertIsNone(
            report.metrics([dict(seconds=5, ok=False, number=False, error="measure")])["cost"]
        )

    def test_published_results(self):
        rows = report.read()
        result = report.comparison(rows)
        self.assertEqual(sum(r["n"] for r in result["parts"]), 472)
        self.assertEqual(len(result["pairs"]), 4)
        for row in result["parts"]:
            sample = [
                t
                for t in rows
                if row["mode"] == t["mode"]
                and row["node"] == t["node"]
                and ((row["group"] == "new") == (t["group"] in ("G", "H")))
            ]
            times = sorted(t["seconds"] for t in sample)
            self.assertEqual(row["p95"], times[45 if len(times) == 48 else 66])
            self.assertEqual(row["p50"], round(statistics.median(times), 4))
            self.assertEqual(row["hits"] + sum(row["errors"].values()), len(sample))
            self.assertEqual(row["hits"] + row["accidental"], sum(t["number"] for t in sample))
        for p, (left, right) in zip(
            result["pairs"],
            zip(result["parts"][::2], result["parts"][1::2], strict=True),
            strict=True,
        ):
            self.assertEqual(p["wins"] - p["losses"], right["hits"] - left["hits"])
