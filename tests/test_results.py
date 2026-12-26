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
