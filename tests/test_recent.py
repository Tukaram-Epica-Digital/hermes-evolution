"""Counts for short turns, skipped samples, changes of process, and sharing a probe."""

import time
import unittest

from viewer import probe, server
from viewer.recent import Recent

KEY = (25, "123456", "model", "alias")


def datapoint(n):
    return dict(generated=10 + n, prompt=80 + 2 * n, cached=3 * n)


def snapshot(t, key=KEY):
    return dict(at=t, identity=key, read=100, mib=512, cpu=(1, 3), disks=[], links=[], busy={})


class RecentCounts(unittest.TestCase):
    def test_idle_endpoints_still_capture_a_short_turn(self):
        view = probe.Probe(18231)
        first, _ = view.derive(snapshot(0), dict(active=0, **datapoint(0)))
        self.assertNotIn("recent_output", first)
        second, _ = view.derive(snapshot(0.5), dict(active=0, **datapoint(3)))
        self.assertEqual(second["tps"], 0)
        self.assertEqual(
            (second["recent_s"], second["recent_output"], second["recent_rate"]), (0.5, 3, 6)
        )
        self.assertEqual((second["recent_prompt"], second["recent_cached"]), (6, 9))
        third, _ = view.derive(snapshot(2), dict(active=0, **datapoint(3)))
        self.assertEqual((third["recent_output"], third["recent_rate"]), (3, 1.5))

    def test_rolling_window_is_bounded_and_uses_actual_duration(self):
        win = Recent()
        for i in range(600):
            out = win.observe(i * 0.5, KEY, datapoint(i))
        self.assertEqual(len(win.points), 121)
        self.assertEqual((out["recent_s"], out["recent_output"]), (60, 120))
        other = win.observe(300.4, KEY, datapoint(600))
        self.assertEqual((other["recent_s"], other["recent_output"]), (59.9, 119))
        self.assertEqual(other["recent_rate"], round(119 / 59.9, 3))

    def test_no_persistence_across_sensor_gaps(self):
        for bad in (-1, 0, 0.01, 3.01, float("nan"), None):
            win = Recent()
            win.observe(0, KEY, datapoint(1))
            self.assertEqual(win.observe(bad, KEY, datapoint(2)), {})
        for change in (
            (26, *KEY[1:]),
            (25, "123457", *KEY[2:]),
            (*KEY[:2], "other", "alias"),
            (*KEY[:3], "new"),
        ):
            win = Recent()
            win.observe(0, KEY, datapoint(1))
            self.assertEqual(win.observe(1, change, datapoint(2)), {})
            self.assertEqual(win.observe(2, change, datapoint(3))["recent_output"], 1)

    def test_reset_or_removed_metrics(self):
        for key in ("generated", "cached", "prompt"):
            for value in (0, -1, None, "3", True, 0.5, float("inf"), 2**53):
                win = Recent()
                win.observe(0, KEY, datapoint(3))
                self.assertEqual(win.observe(1, KEY, {**datapoint(5), key: value}), {})
        for invalid in (None, (None, None, "x", "x"), (1, None, "x", "x"), (1, 2, "x", None)):
            win = Recent()
            for i in (0, 1):
                self.assertEqual(win.observe(i, invalid, datapoint(i)), {})

    def test_known_zero_and_unknown_cache_stay_distinct(self):
        win = Recent()
        win.observe(1, KEY, {"generated": 100})
        row = win.observe(2, KEY, {"generated": 100})
        self.assertEqual(row["recent_output"], 0)
        self.assertEqual(row["recent_rate"], 0)
        self.assertIsNone(row["recent_prompt"])
        self.assertIsNone(row["recent_cached"])

    def test_only_numeric_consistent_peer_counts(self):
        row = dict(
            phase="observed",
            stamp=time.time(),
            **datapoint(4),
            recent_s=2,
            recent_output=3,
            recent_prompt=8,
            recent_cached=0,
            recent_rate=999,
        )
        first = server.clean(row)
        self.assertEqual(first["recent_rate"], 1.5)
        self.assertEqual((first["recent_output"], first["recent_cached"]), (3, 0))
        second = server.clean(first)
        self.assertEqual(second, first)
        for key, value in (
            ("recent_s", 0),
            ("recent_s", 61),
            ("recent_s", True),
            ("recent_output", True),
            ("recent_output", 15),
            ("recent_output", "4"),
            ("generated", None),
        ):
            self.assertNotIn("recent_output", server.clean({**row, key: value}))
        for key, value in (
            ("recent_cached", 13),
            ("recent_prompt", "private"),
            ("recent_cached", False),
        ):
            data = server.clean({**row, key: value})
            self.assertNotIn(key, data)
            self.assertEqual(data["recent_output"], 3)
            self.assertNotIn("private", repr(data))

    def test_prometheus_text(self):
        text = "llamacpp:tokens_predicted_total 103\nllamacpp:prompt_tokens_total 96\nllamacpp:prompt_tokens_cached_total 6\n"
        row = probe.metrics(text)
        self.assertEqual((row["generated"], row["prompt"], row["cached"]), (103, 96, 6))
        self.assertIsNone(probe.metrics(text + text)["generated"])
        self.assertIsNone(probe.metrics("other 23")["cached"])
