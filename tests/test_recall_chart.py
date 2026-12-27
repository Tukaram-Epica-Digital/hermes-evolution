"""Verify the frozen numeric receipts against the earlier summary and the portable page."""

import csv
import io
import re
import unittest

from scripts import recall_chart as chart


class TestDialogues(unittest.TestCase):
    def test_numeric(self):
        rows = chart.current()
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(r["phase"] == "lookup" for r in rows), 6)
        self.assertEqual(sum(len(r["lookup_ms"]) for r in rows if r["phase"] == "lookup"), 18)
        for k, r in enumerate(rows):
            for bad in [
                {"prompt": "text"},
                {"run": True},
                {"summary": [1, 1, 7]},
                {"phase": "<script>"},
                {"route": "another"},
                {"seconds": [float("nan")] * 16},
                {"seconds": [0] * 16},
                {"other_tools": -1},
                {"lookup_ms": [4]},
                {"ok": not r["ok"]},
            ]:
                with self.assertRaises(ValueError):
                    chart.validate([*rows[:k], {**r, **bad}, *rows[k + 1 :]])
        with self.assertRaises(ValueError):
            chart.validate([*rows[:-1], rows[0]])
        with self.assertRaises(ValueError):
            chart.validate(rows[:-1])

    def test_delivery(self):
        rows = chart.current()
        direct = [r for r in rows if r["phase"] == "literal"]
        self.assertEqual(len(direct), 6)
        for i, row in enumerate(rows):
            if row["phase"] not in ("literal", "diagnostic_local"):
                self.assertNotIn("stored", row)
                continue
            for key in ["stable", "stored"]:
                for faulty in [0, None, [0], [1] * 4, [1, True, 1], [0.0, 1.0, 1.0], [1, 1, -1]]:
                    with self.assertRaises(ValueError):
                        chart.validate([*rows[:i], {**row, key: faulty}, *rows[i + 1 :]])
        for item in (s for s in chart.stats(rows) if s["phase"] == "literal"):
            group = [r for r in direct if r["route"] == item["route"]]
            self.assertEqual(
                item["median_query_s"], sorted(t for r in group for t in r["seconds"][13:])[4]
            )
            for k in ["stable", "stored"]:
                self.assertEqual(sum(sum(r[k]) for r in group), item[k])

    def test_measured_delivery(self):
        rows = chart.current()
        phases = {x["phase"] for x in rows if x["phase"] not in chart.CHECKS}
        self.assertEqual(phases, {"control", "lookup", "literal"})
        self.assertEqual(
            [sum(sum(r["exact"]) for r in rows if r["phase"] == label) for label in chart.PHASES],
            [13, 17, 18],
        )
        direct = {s["route"]: s for s in chart.stats(rows) if s["phase"] == "literal"}
        self.assertEqual(set(direct), {"wide", "widepeer"})
        for route, duration, search in [("wide", 0.973, 3.44), ("widepeer", 1.36, 3.013)]:
            group = direct[route]
            self.assertEqual(group["median_query_s"], duration)
            self.assertEqual(group["median_lookup_ms"], search)
            self.assertEqual([group[f] for f in ("stored", "stable", "recalled")], [9, 9, 9])
            self.assertEqual(
                [group[f] for f in ("absent", "recalled_absent", "accepted")], [3, 3, 3]
            )

    def test_controls(self):
        original = (chart.DATA.parent / "memoria.csv").read_text()
        controls = {
            (v["profile"], int(v["run"])): v
            for v in csv.DictReader(io.StringIO(original))
            if v["profile"] in ("widepeer", "wide") and v["extra"] == "1"
        }
        self.assertEqual(len(controls), 6)
        for r in chart.current():
            if r["phase"] != "control":
                continue
            base = controls.pop((r["route"], r["run"]))
            self.assertEqual(int(base["hits"]), sum(r["exact"]))
            self.assertEqual(int(base["carried"]), sum(r["summary"]))
            self.assertEqual(int(base["other_tools"]), r["other_tools"])
            self.assertEqual(float(base["peak_s"]), max(r["seconds"][:12]))
            self.assertEqual(float(base["extra_peak_s"]), max(r["seconds"][13:]))
            self.assertEqual(float(base["total_s"]), round(sum(r["seconds"][:12]), 3))
            self.assertEqual(float(base["approved_s"]), r["seconds"][12])
        self.assertFalse(controls)

    def test_offline(self):
        page = chart.render(chart.current())
        self.assertEqual(chart.PAGE.read_bytes(), page.encode("utf-8"))
        self.assertIn("connect-src 'none'", page)
        for tag in ("style", "script"):
            block = re.findall(f"<{tag}>(.*?)</{tag}>", page, flags=re.DOTALL)
            self.assertEqual(len(block), 1)
            self.assertIn(tag + "-src '" + chart.integrity(block[0]) + "'", page)
        self.assertNotRegex(page, r"(?i)<(?:script [^>]*src|img |iframe |link |object |form )")
        self.assertNotIn("fetch(", page)

    def test_diagnostic_separate(self):
        measures = chart.stats(chart.current())
        self.assertEqual(len(measures), 8)
        (check,) = [s for s in measures if s["phase"] == "diagnostic"]
        self.assertEqual(check["sessions"], 1)
        self.assertEqual(check["questions"], 3)
        self.assertEqual(sum(s["questions"] for s in measures if s["phase"] == "lookup"), 18)
        for r in measures:
            self.assertLessEqual(r["recalled_absent"], min(r["absent"], r["recalled"]))
            self.assertLessEqual(r["median_peak_s"], r["peak_s"])
