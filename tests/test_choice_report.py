import unittest

from lab import choice_report as report


class DecisionReport(unittest.TestCase):
    def test_cells(self):
        cells = report.report()
        self.assertEqual([x["correct"] for x in cells], [27, 59, 70, 33, 65, 62])
        self.assertEqual(sum(r["n"] for r in cells), 420)
        self.assertEqual(sum(r["mixed"].get("matching", 0) for r in cells), 46)
        self.assertEqual([r["by_group"]["duda"] for r in cells], [0, 20, 20, 0, 20, 20])
        self.assertTrue(all(r["p95_ms"] >= r["median_ms"] for r in cells))

    def test_invalid_series(self):
        data = report.SOURCE.read_bytes()
        first = data.splitlines()[1]
        for corrupted in (
            data[:200], data + b"\n", data.replace(first, b"0,mixed,-,3", 1),
            data.replace(first, b"1,native,-,3", 1), data.replace(first, b"0,native,-,NaN", 1),
            data.replace(first, b"0,native,matching,3", 1), data.replace(first, b"0,unverified,-,3", 1),
            data.replace(first, b"0,mixed,unverified,3", 1),
        ):
            with self.assertRaises(ValueError):
                list(report.parse(corrupted))

    def test_a_valid_argument_after_prose_does_not_count_as_a_correct_response(self):
        rows = list(report.parse(report.SOURCE.read_bytes()))
        mixed = [r for r in rows if r["detail"] == "matching"]
        self.assertTrue(mixed)
        self.assertFalse(any(r["ok"] for r in mixed))
