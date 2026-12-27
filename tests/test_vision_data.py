import csv
import math
import unittest
from pathlib import Path

from lab.vision_context import TESTS

DATA = Path(__file__).resolve().parents[1] / "data" / "vision.csv"


class PublishedVision(unittest.TestCase):
    def test_synthetic_pairs_match_the_published_cases(self):
        with DATA.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 2 * len(TESTS))
        expected = [
            46,
            79,
            130,
            226,
            286,
            471,
            814,
            1054,
            910,
            910,
            2070,
            2070,
            130,
            424,
            914,
            2386,
        ]
        for i, case in enumerate(TESTS):
            for r, window, cache in zip(
                rows[i * 2 : i * 2 + 2], (32768, 262144), ("f16", "q8_0"), strict=True
            ):
                with self.subTest(case=i + 1, window=window):
                    self.assertEqual(int(r["case"]), i + 1)
                    self.assertEqual(int(r["window"]), window)
                    self.assertEqual(r["kv"], cache)
                    for k, v in case.dimensions().items():
                        self.assertEqual(int(r[k]), v)
                    self.assertEqual(int(r["estimated"]), {1: 20, 2: 23, 3: 25}[len(case.colors)])
                    self.assertEqual(int(r["counted"]), expected[i])
                    self.assertEqual(int(r["reported"]), expected[i])
                    self.assertEqual((r["matched"], r["correct"]), ("1", "1"))
                    self.assertLessEqual(expected[i] + 24, window)
                    for k in ("count_ms", "reply_ms"):
                        self.assertTrue(0 < float(r[k]) < math.inf)
