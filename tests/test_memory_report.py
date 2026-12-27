"""Cross-check the anonymous continuity receipts with independent statistics."""

import csv
import io
import json
import statistics
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from lab import memory_report as report


class MemoryReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with report.DATA.open(encoding="utf-8", newline="") as src:
            cls.raw = list(csv.DictReader(src))
        cls.rows = report.load()
        cls.item = next(
            r
            for r in cls.raw
            if r["profile"] == "widepeer" and r["extra"] == "1" and r["passed"] == "1"
        )

    def test_denominators_include_stops(self):
        groups = report.compare(self.rows)
        self.assertEqual(len(self.rows), sum(g["sesiones"] for g in groups))
        for g in groups:
            key = (g["perfil"], g["referencias"])
            source = [r for r in self.raw if (r["profile"], 3 * int(r["extra"])) == key]
            self.assertEqual(len(source), g["sesiones"])
            times = [float(r["peak_s"]) for r in source if r["peak_s"]]
            totals = [float(r["total_s"]) for r in source if r["total_s"]]
            self.assertEqual(g["interrupciones"], len(source) - len(times))
            self.assertEqual(g["interrupciones"], g["memoria"] + g["control_previo"])
            self.assertEqual(
                g["mediana_total_s"], round(statistics.median(totals), 3) if totals else None
            )
            self.assertEqual(
                g["mediana_peor_turno_s"], round(statistics.median(times), 3) if times else None
            )
            self.assertEqual(g["max_turno_s"], max(times, default=None))
            self.assertLessEqual(g["objetivo_30s"], g["sin_incidencias"])
            self.assertLessEqual(g["sin_incidencias"], g["correctas"])
            self.assertLessEqual(g["correctas"] + g["interrupciones"], len(source))

    def test_recall_is_separate_from_summary(self):
        basic = next(r for r in self.rows if r["profile"] == "widepeer" and not r["extra"])
        recall = report.parse(self.item)
        ordinary, extra = report.compare([basic, recall])
        self.assertIsNone(ordinary["aciertos_extra"])
        self.assertEqual(extra["aciertos_extra"], 3)
        self.assertEqual(extra["en_resumen"], 2)
        self.assertEqual(extra["preguntas_extra"], 3)
        self.assertEqual(
            extra["max_espera_s"], max(recall[k] for k in ("approved_s", "extra_peak_s", "peak_s"))
        )

    def test_strict_limit_concerns_every_wait(self):
        row = report.parse(self.item)
        self.assertEqual(report.compare([row])[0]["objetivo_30s"], 1)
        for override in (
            dict(peak_s=30),
            dict(approved_s=30.001),
            dict(extra_peak_s=30, extra_s=31),
        ):
            g = report.compare([{**row, **override}])[0]
            self.assertEqual(g["objetivo_30s"], 0)
            self.assertEqual(g["correctas"], 1)

    def test_stopped_trials_do_not_get_made_up_durations(self):
        for kind in ("stopped", "fixture_stop"):
            r = next(r for r in self.rows if r[kind])
            self.assertIsNone(r["total_s"])
            g = report.compare([r])[0]
            self.assertEqual((g["sesiones"], g["correctas"], g["interrupciones"]), (1, 0, 1))
            self.assertIsNone(g["max_espera_s"])
            self.assertIsNone(g["mediana_total_s"])

    def test_any_untraced_route_fails(self):
        r = next(r for r in self.rows if r["profile"] == "peerprep")
        self.assertLess(r["route_ok"], r["route_count"])
        self.assertEqual(r["passed"], 0)
        self.assertEqual(report.compare([r])[0]["sin_incidencias"], 0)

    def test_ambiguous_values_rejected(self):
        for update in (
            dict(profile="unknown"),
            dict(extra="false"),
            dict(clean="2"),
            dict(peak_turn="0"),
            dict(total_s="nan"),
            dict(approved_s="-1"),
            dict(peak_s="2e3"),
            dict(peak_s="0.0009"),
            dict(direct_requests=""),
            dict(peak_s="9999"),
            dict(peak_s="=1+1"),
            dict(other_tools="1"),
            dict(route_verified="0"),
            dict(summary_replica="0"),
            dict(direct_requests="0"),
            dict(route_ok="0"),
            dict(hits="2"),
            dict(carried="5"),
            dict(reads="2"),
            dict(extra_xml="1"),
            dict(recall="0"),
            dict(done="0"),
            dict(stopped="1"),
            dict(fixture_stop="1"),
            dict(limited="1"),
            dict(other_field="0"),
            dict(api_errors="1"),
            dict(promoted="7"),
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                report.parse({**self.item, **update})

    def test_not_permitted_to_change_csv_shape_or_repeat_runs(self):
        with tempfile.TemporaryDirectory() as name:
            file = Path(name) / "copy.csv"
            rows = report.DATA.read_text().splitlines()
            for data in (
                [rows[0]],
                rows + [rows[1]],
                ["col," + rows[0], rows[1]],
                [rows[0], rows[1] + ",0"],
            ):
                file.write_text("\n".join(data) + "\n")
                with self.assertRaises(ValueError):
                    report.load(file)

    def test_cli_displays_only_matching_conditions(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(report.main(["--extended", "--json", "--profile", "widepeer"]), 0)
        (group,) = json.loads(out.getvalue())
        self.assertEqual((group["perfil"], group["referencias"]), ("widepeer", 3))
        with redirect_stderr(io.StringIO()):
            with patch.object(report, "load", return_value=[]):
                self.assertEqual(report.main([]), 1)
            with patch.object(report, "load", side_effect=ValueError()):
                self.assertEqual(report.main(["--json"]), 2)
