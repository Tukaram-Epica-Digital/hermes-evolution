import csv
import io
import unittest

from lab import field_report as f


class FieldReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = f.load()
        cls.src = (f.results.DATA / "v52-turnos.csv").read_text("ascii")
        cls.samples = list(csv.reader(io.StringIO(cls.src)))
        cls.data = f.report(cls.rows)

    def test_order(self):
        for modes in ((), ("intent",), ("intent", "intent"), ("x", "y")):
            with self.assertRaises(ValueError):
                f.matched(self.rows, modes)
        forward = f.matched(self.rows)
        backward = f.matched(self.rows, f.positions.MODES[::-1])
        for key, (a, b, c, d) in forward.items():
            self.assertEqual(backward[key], (a, c, b, d))

    def test_schedule_and_pairs(self):
        self.assertEqual(len(self.rows), 4000)
        self.assertEqual(len(f.matched(self.rows)), 200)
        self.assertEqual(sum(r["changed"] for r in self.rows), 440)
        tools = [r for r in self.rows if r["kind"] == "tool"]
        self.assertEqual(len(tools), 400)
        self.assertEqual(sum(r["reads"] for r in tools), 398)
        rejected = {
            (r["bank"], r["node"], r["mode"], r["i"], r["error"], r["reads"])
            for r in tools
            if not r["ok"]
        }
        self.assertEqual(rejected, {("J", 0, tag, 6, "tool", 0) for tag in f.positions.MODES})
        for r in self.data:
            self.assertEqual(r["same_number"], r["exact"] + r["coincidences"])
            self.assertEqual(r["errors"], 0)
            self.assertEqual(r["n"], r["calls"])
            self.assertEqual(r["cost"], r["seconds_per_correct"])
            self.assertLessEqual(r["median"], r["p95"])
            if r["sample"] == "total":
                self.assertEqual((r["n"], r["numeric"], r["tools"]), (2000, 360, 199))
            if r["sample"] == "I+J":
                self.assertEqual((r["n"], r["numeric"], r["tools"]), (400, 80, 39))
            if r["sample"] == "prioridad con tabla":
                self.assertEqual(r["n"], 80)

    def test_measured_failures_are_kept(self):
        matrix = f.matched(self.rows)
        self.assertEqual(f.pairs.combine(matrix.values()), (1746, 33, 208, 13))
        fresh = f.pairs.combine(r for k, r in matrix.items() if k[0] in ("I", "J"))
        self.assertEqual(fresh, (328, 0, 62, 10))
        cases = [r for r in self.rows if r["error"] == "coincidence"]
        self.assertEqual(len(cases), 13)
        self.assertEqual(
            {(r["kind"], r["mode"], r["ok"]) for r in cases}, {("inventario", "positions", False)}
        )
        self.assertEqual(sum(r["bank"] in ("I", "J") for r in cases), 2)
        for tag, hits, accepted in [("intent", 1954, 17), ("positions", 1779, 5)]:
            groups = [g for g in f.evaluate.aggregate(self.rows) if g["mode"] == tag]
            self.assertEqual(sum(g["correct"] for g in groups), hits)
            self.assertEqual(sum(g["meets_target"] for g in groups), accepted)
            failed = next(g for g in groups if g["bank"] == "J" and g["engine"] == "A")
            self.assertEqual(failed["tools"], 9)
            self.assertFalse(failed["meets_target"])

    def test_reject_broken_rows(self):
        first = self.samples[1]
        for col, val in [
            (0, "0001"),
            (1, "yes"),
            (2, "9"),
            (3, "0"),
            (4, "text"),
            (5, "NaN"),
            (5, "001"),
            (5, "-1"),
            (5, "0"),
        ]:
            with self.subTest(col=col, val=val), self.assertRaises(ValueError):
                copy = self.samples[1:]
                copy[0] = [v if i != col else val for i, v in enumerate(first)]
                f.parse(io.StringIO("\n".join(",".join(q) for q in [self.samples[0], *copy])))
        with self.assertRaises(ValueError):
            f.parse(io.StringIO(self.src.rsplit("\n", 2)[0]))
        with self.assertRaises(ValueError):
            f.parse(io.StringIO(self.src + ",".join(first) + "\n"))
        with self.assertRaises(ValueError):
            f.parse(io.StringIO(self.src.replace("us", "ms", 1)))

    def test_no_dropped_or_duplicated_tasks(self):
        with self.assertRaises(ValueError):
            f.matched(self.rows[:-1])
        with self.assertRaises(ValueError):
            f.matched(self.rows + [self.rows[0]])

    def test_cannot_change_reported_times_or_counts(self):
        with (f.results.DATA / "v52.csv").open() as source:
            scores = f.results.quality(source, f.positions.BANKS, f.positions.MODES)
        with (f.results.DATA / "v52-pairs.csv").open() as source:
            evidence = f.pairs.load_pairs(source, f.positions.BANKS, f.positions.MODES, scores)
        pairs = f.pairs.subset(evidence, *f.positions.MODES)
        for changes in (dict(seconds=22.0), dict(ok=not self.rows[0]["ok"]), dict(calls=2)):
            with self.assertRaises(ValueError):
                f.validate([{**self.rows[0], **changes}] + self.rows[1:], scores, pairs)
