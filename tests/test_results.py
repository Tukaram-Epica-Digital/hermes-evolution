"""The result tables must reject a missing condition and contradictory values."""

import io
import unittest

from scripts import results


class Tables(unittest.TestCase):
    def setUp(self):
        self.csv = (results.DATA / "v25.csv").read_text()

    def parse(self, text):
        return results.quality(io.StringIO(text), ("v4", "v25"), ("control", "precision"))

    def test_complete_table(self):
        rows = self.parse(self.csv)
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(r[2] for r in rows.values()), 880)
        self.assertEqual(rows["v25", "A", "precision"][:2], (83, 6))

    def test_duplicate_missing_and_impossible(self):
        lines = self.csv.splitlines()
        for bad in (
            lines[:-1],
            lines + [lines[-1]],
            [row.replace("100,78,6", "100,100,6") for row in lines],
            [row.replace("56.8944", "inf") for row in lines],
        ):
            with self.subTest(sample=bad[-1]):
                with self.assertRaises(ValueError):
                    self.parse("\n".join(bad))

    def test_v26_against_complete_public_plan(self):
        from lab import measure
        from lab.evaluate import checked_banks, schedule

        plan = list(schedule(checked_banks(), 2, measure.MODES, 100))
        with (results.DATA / "v26.csv").open() as source:
            rows = results.quality(source, measure.BANKS, measure.MODES)
        self.assertEqual(len(plan), len(rows) * 100)
        self.assertEqual(sum(r[2] for r in rows.values()), 2560)
        self.assertEqual(sum(r[3] for r in rows.values()), 0)
        for tag, hits, tools in [
            ("control", 600, 53),
            ("precision", 690, 53),
            ("contracts", 740, 80),
        ]:
            arm = [r for k, r in rows.items() if k[2] == tag]
            self.assertEqual((sum(r[0] for r in arm), sum(r[1] for r in arm)), (hits, tools))
        self.assertEqual(rows["B", "A", "contracts"][:2], (87, 10))
        self.assertEqual(rows["v25", "B", "contracts"][:2], (95, 10))

    def test_v27_complete_pairs(self):
        from lab import evidence as exercise

        with (results.DATA / "v27.csv").open() as source:
            rows = results.quality(source, exercise.BANKS, exercise.MODES)
        self.assertEqual(len(rows), 24)
        self.assertEqual(len(list(exercise.schedule())), 100 * len(rows))
        self.assertEqual(sum(r[1] for r in rows.values()), 10 * len(rows))
        self.assertEqual(sum(r[3] for r in rows.values()), 0)
        self.assertEqual(sum(r[2] for r in rows.values()), 2400)
        self.assertEqual(sum(r[0] for k, r in rows.items() if k[2] == "evidence"), 1179)
        self.assertEqual(rows["C", "B", "evidence"][:2], (97, 10))
        self.assertEqual(rows["D", "A", "evidence"][:2], (100, 10))

    def test_v29_complete_pairs(self):
        from lab import intent as exercise

        with (results.DATA / "v29.csv").open() as source:
            rows = results.quality(source, exercise.BANKS, exercise.MODES)
        self.assertEqual(len(rows), 32)
        self.assertEqual(len(list(exercise.schedule())), 100 * len(rows))
        self.assertEqual(sum(r[1] for r in rows.values()), 10 * len(rows))
        self.assertEqual(sum(r[3] for r in rows.values()), 0)
        self.assertEqual(sum(r[2] for r in rows.values()), 3200)
        for tag, hits, passing in [("evidence", 1546, 12), ("intent", 1563, 14)]:
            arm = [r for k, r in rows.items() if k[2] == tag]
            self.assertEqual(sum(r[0] for r in arm), hits)
            self.assertEqual(sum(r[0] >= 94 for r in arm), passing)
        self.assertEqual(rows["v25", "A", "intent"][:2], (100, 10))
        self.assertEqual(rows["E", "B", "intent"][:2], (91, 10))

    def test_v52_complete_pairs(self):
        from lab import positions as exercise

        with (results.DATA / "v52.csv").open() as source:
            rows = results.quality(source, exercise.BANKS, exercise.MODES)
        self.assertEqual(len(rows), 40)
        self.assertEqual(len(list(exercise.schedule())), 100 * len(rows))
        self.assertEqual(
            {k: r[1] for k, r in rows.items() if r[1] != 10},
            {("J", "A", tag): 9 for tag in exercise.MODES},
        )
        self.assertEqual(sum(r[1] for r in rows.values()), 398)
        self.assertEqual(sum(r[3] for r in rows.values()), 0)
        self.assertEqual(sum(r[2] for r in rows.values()), 4000)
