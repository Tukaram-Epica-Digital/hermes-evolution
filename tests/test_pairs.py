"""A change in the total can hide correct answers lost by the new method."""

import io
import unittest

from scripts import comparison as report
from scripts import pairs


class Paired(unittest.TestCase):
    def setUp(self):
        self.trial = next(t for t in report.TRIALS if t.slug == "v26")
        self.csv = (report.DATA / "v26-pairs.csv").read_text()
        self.rows = report.load(self.trial)

    def parse(self, text):
        return pairs.load_pairs(io.StringIO(text), self.trial.banks, self.trial.methods, self.rows)

    def test_all_studies_have_exact_pairs(self):
        for study in report.TRIALS:
            with self.subTest(study=study.slug):
                scores = report.load(study)
                data = report.load_pairs(study, scores)
                selected = pairs.subset(data, study.methods[0], study.methods[-1])
                totals = pairs.combine(pairs.by_family(selected).values())
                self.assertEqual(sum(totals), len(study.banks) * 200)
                self.assertEqual(
                    totals.after,
                    sum(row[0] for k, row in scores.items() if k[2] == study.methods[-1]),
                )
                self.assertEqual(totals.after - totals.before, totals.gain - totals.loss)

    def test_families_exact_counts(self):
        data = self.parse(self.csv)
        results = pairs.by_family(pairs.subset(data, "control", "contracts"))
        self.assertEqual(pairs.combine(results.values()), (595, 145, 5, 55))
        self.assertEqual({k: v.loss for k, v in results.items() if v.loss}, {"json": 2, "nvme": 3})
        self.assertEqual(
            pairs.combine(pairs.by_family(pairs.subset(data, "precision", "contracts")).values()),
            (672, 68, 18, 42),
        )

    def test_v29_only_event_cases_improve(self):
        study = next(t for t in report.TRIALS if t.slug == "v29")
        with (report.DATA / "v29-pairs.csv").open() as source:
            data = pairs.load_pairs(source, study.banks, study.methods, report.load(study))
        results = pairs.by_family(pairs.subset(data, "evidence", "intent"))
        self.assertEqual(pairs.combine(results.values()), (1546, 17, 0, 37))
        self.assertEqual(pairs.combine([results["log"]]), (143, 17, 0, 0))
        self.assertEqual(
            {k: v.miss for k, v in results.items() if v.miss},
            {"inventario": 9, "nvme": 17, "prioridad": 11},
        )

    def test_impossible_pairs_fail(self):
        rows = self.csv.splitlines()
        for source in (
            "\n".join(rows[:-1]),
            self.csv + rows[1] + "\n",
            self.csv.replace(",10,0,0,0", ",10,1,0,0", 1),
            self.csv.replace(",10,0,0,0", ",10,-1,1,0", 1),
            self.csv.replace(",10,0,0,0", ",9,1,0,0", 1),
            self.csv.replace(",estado,", ",unknown,", 1),
            self.csv.replace(",estado,", ",estado,,", 1),
            self.csv.replace("loss", "unexpected", 1),
            self.csv.replace("10,0,0,0", "10,0,0", 1),
        ):
            with self.assertRaises(ValueError):
                self.parse(source)

    def test_aggregate_mismatch(self):
        key = "v4", "A", "control"
        values = list(self.rows[key])
        values[1] -= 1
        self.rows[key] = tuple(values)
        with self.assertRaises(ValueError):
            self.parse(self.csv)
