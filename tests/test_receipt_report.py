import csv
import io
import unittest

from lab import receipt_report as report
from lab import receipt_trial as protocol


def arbitrary_turns():
    rows = [list(report.HEADER)]
    for step, (_, case, node, mode) in enumerate(protocol.schedule(), 1):
        active = mode == "receipts" and protocol.try_local(case[0], case[2]) is not None
        rows.append(
            [
                str(step),
                "1",
                str(int(active)),
                str(int(not active)),
                str(int(case[0] == "tool")),
                "",
                str(10 + node),
            ]
        )
    return rows


def memory(rows):
    data = io.StringIO()
    csv.writer(data, lineterminator="\n").writerows(rows)
    data.seek(0)
    return data


class Audit(unittest.TestCase):
    def test_replay_of_earlier_observations(self):
        rows = list(report.substitute(report.field_report.load()))
        pairs = report.compare(rows, report.positions.BANKS, timed=False)
        self.assertEqual(len(pairs), 20)
        self.assertEqual(sum(r["intent"]["correct"] for r in pairs), 1954)
        self.assertEqual(sum(r["receipts"]["correct"] for r in pairs), 1993)
        self.assertEqual(sum(r["local_gain"] for r in pairs), 39)
        self.assertEqual(sum(r["local_loss"] for r in pairs), 0)
        self.assertEqual(sum(r["receipts"]["local_errors"] for r in pairs), 0)
        self.assertEqual(
            [
                sum(x["local"] and x["kind"] == kind for x in rows)
                for kind in ("nvme", "inventario", "prioridad")
            ],
            [180, 140, 62],
        )
        self.assertFalse(any("seconds" in x for x in rows))
        self.assertEqual(
            [
                (r["bank"], r["node"], r["receipts"]["tools"])
                for r in pairs
                if not r["receipts"]["quality"]
            ],
            [("J", "A", 9)],
        )

    def test_observed_results_on_new_questions(self):
        rows = report.load()
        pairs = report.compare(rows, protocol.BANKS, timed=True)
        for key, scores, calls, seconds in (
            ("intent", [100, 99, 99, 99], 400, 317.260477052),
            ("receipts", [100, 100, 99, 100], 306, 251.592883593),
        ):
            self.assertEqual([p[key]["correct"] for p in pairs], scores)
            self.assertEqual(sum(p[key]["calls"] for p in pairs), calls)
            self.assertTrue(all(p[key]["quality"] for p in pairs))
            self.assertTrue(all(p[key]["coincidences"] == 0 for p in pairs))
            self.assertAlmostEqual(sum(r["seconds"] for r in rows if r["mode"] == key), seconds)
        self.assertEqual([p["local_gain"] for p in pairs], [0, 1, 0, 1])
        for p in pairs:
            self.assertEqual(p["local_loss"] + p["remote_loss"] + p["remote_gain"], 0)
            self.assertEqual(p["receipts"]["local_errors"], 0)
        self.assertEqual(pairs[2]["receipts"]["missed"], {"continuidad": 1})
        self.assertEqual(
            [
                sum(r["local"] and r["kind"] == k for r in rows)
                for k in ("nvme", "inventario", "prioridad")
            ],
            [30, 30, 34],
        )

    def test_schedule(self):
        rows = report.parse(memory(arbitrary_turns()))
        values = report.compare(rows, protocol.BANKS, timed=True)
        self.assertEqual(len(values), 4)
        self.assertEqual([x["receipts"]["calls"] for x in values], [70, 70, 83, 83])
        self.assertEqual(sum(r["local"] for r in rows), 94)
        self.assertEqual(sum(r["reads"] for r in rows), 80)
        for group in values:
            self.assertTrue(group["receipts"]["quality"])
            self.assertTrue(group["intent"]["quality"])
            self.assertEqual(group["receipts"]["correct"], 100)
            self.assertEqual(group["local_gain"] + group["remote_gain"], 0)

    def test_excludes_damaged_journal(self):
        rows = arbitrary_turns()
        with self.assertRaises(ValueError):
            report.parse(memory(rows[:-1]))
        local = next(i for i, row in enumerate(rows) if row[2] == "1")
        reader = next(i for i, row in enumerate(rows) if row[4] == "1")
        for idx, key, replacement in [
            (0, 0, "record"),
            (1, 0, "2"),
            (local, 3, "1"),
            (local, 2, "0"),
            (local, 4, "1"),
            (reader, 4, "0"),
            (reader, 5, "result"),
            (reader, 6, "0"),
            (reader, 6, "1e3"),
            (reader, 6, "-2"),
        ]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                copy = [r[:] for r in rows]
                copy[idx][key] = replacement
                report.parse(memory(copy))
        for change in (("0", "result"), ("0", "coincidence"), ("0", "unknown")):
            with self.assertRaises(ValueError):
                copy = [r[:] for r in rows]
                copy[local][1], copy[local][5] = change
                report.parse(memory(copy))

    def test_gains_losses_and_exclusions(self):
        index = arbitrary_turns()
        row = next(i for i, x in enumerate(index) if x[2] == "1")
        raw = report.parse(memory(index))
        local = raw[row - 1]
        control = next(
            x for x in raw if x["mode"] == "intent" and report.key(x) == report.key(local)
        )
        control.update(ok=False, error="fields")
        one = next(x for x in raw if x["mode"] == "receipts" and x["kind"] == "tool")
        one.update(ok=False, reads=0, error="tool")
        stats = report.compare(raw, protocol.BANKS, timed=True)
        self.assertEqual(sum(d["remote_loss"] for d in stats), 1)
        self.assertEqual(sum(d["local_gain"] for d in stats), 1)
        self.assertEqual(sum(d["receipts"]["quality"] for d in stats), 3)
        for broken in (raw[:-1], raw + [raw[-1]]):
            with self.assertRaises(ValueError):
                report.compare(broken, protocol.BANKS, timed=True)

    def test_known_answers_are_not_new_measurements(self):
        def old(kind):
            return dict(
                bank="E",
                node=0,
                mode="intent",
                kind=kind,
                i=0,
                reads=0,
                seconds=0.6,
                error="result",
                ok=False,
            )

        baseline, accepted, second, declined = report.substitute([old("nvme"), old("tool")])
        self.assertFalse(baseline["ok"])
        self.assertTrue(accepted["ok"])
        self.assertTrue(accepted["local"])
        self.assertNotIn("seconds", accepted)
        self.assertFalse(declined["local"])
        self.assertEqual(declined, dict(second, mode="receipts"))
        self.assertNotIn("cost", report.counts([accepted, declined], False))


if __name__ == "__main__":
    unittest.main()
