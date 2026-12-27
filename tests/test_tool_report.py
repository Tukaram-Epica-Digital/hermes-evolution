import csv
import io
import unittest
from unittest.mock import patch

from lab import tool_report as r


class ToolRecords(unittest.TestCase):
    def test_published_proposals(self):
        rows = r.summary(r.load())
        self.assertEqual(
            [[p["groups"][key]["correct"] for key in r.t.GROUPS] for p in rows],
            [[1, 0, 0, 0], [10, 5, 9, 0], [0, 0, 0, 0], [10, 10, 6, 0]],
        )
        self.assertEqual([p["seventh"] for p in rows], ["text", "native", "mixed", "native"])
        self.assertFalse(any(p["passed"] for p in rows))
        self.assertFalse(any(rec["label"] == "markup" for rec in r.load()))

    def test_schedule(self):
        rows = r.load()
        self.assertEqual(len(rows), 280)
        summary = r.summary(rows)
        self.assertEqual(len(summary), 4)
        for arm in summary:
            new = arm["new"]
            self.assertEqual(new["n"], 60)
            self.assertEqual(sum(new["labels"].values()), 60)
            self.assertEqual(
                new["correct"],
                arm["groups"]["primero"]["labels"].get("native", 0)
                + arm["groups"]["ultimo"]["labels"].get("native", 0)
                + arm["groups"]["duda"]["labels"].get("clarify", 0),
            )
            self.assertEqual(
                arm["passed"], new["correct"] == 60 and arm["groups"]["J"]["correct"] == 10
            )
            self.assertEqual(arm["groups"]["J"]["n"], 10)
            self.assertGreater(new["median_ms"], 0)
            self.assertIn(arm["seventh"], r.t.LABELS)
        for sample, (case, node, mode) in zip(rows, r.t.schedule(), strict=True):
            self.assertEqual(
                (sample["group"], sample["i"], sample["node"], sample["mode"]),
                (case.group, case.index, node, mode),
            )
            if sample["ok"]:
                self.assertEqual(sample["label"], "clarify" if case.group == "duda" else "native")

    def test_input(self):
        good = r.SOURCE.read_bytes()
        for bad in [good[:-45], good + b"extra\n", good.replace(b"ns", b"ms", 1), b""]:
            with self.assertRaises(ValueError):
                r.parse(bad)
        lines = list(csv.reader(io.StringIO(good.decode("ascii"))))
        for index, col, value in [
            (1, 0, "02"),
            (5, 0, "6"),
            (4, 1, "unverified"),
            (280, 1, "native"),
            (245, 1, "wrong_id"),
            (3, 1, "transport"),
            (2, 1, "unknown"),
            (76, 2, "0"),
            (8, 2, "NaN"),
            (1, 2, "140000000000"),
        ]:
            with self.subTest(step=index, col=col), self.assertRaises(ValueError):
                data = [line[:] for line in lines]
                data[index][col] = value
                r.parse(("\n".join(",".join(line) for line in data)).encode())
        for field in ("TRIAL", "SAMPLE"):
            with patch.object(r, field, "a" * 64), self.assertRaises(ValueError):
                r.load()
