"""The offline load trace must be auditable without accidentally opening a live probe."""

from contextlib import redirect_stderr
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from viewer import probe, replay, server, usage


class Playback(TestCase):
    def test_isolated_modes(self):
        for other in (
            ["--engine", "18231"],
            ["--demo"],
            ["--timings"],
            ["--use-bind"],
            ["--rpc", "18220"],
            ["--link", "lo"],
            ["--probe-only"],
            ["--peer", "18291"],
            ["--require-gpu"],
        ):
            with (
                self.subTest(other=other),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit),
            ):
                server.options(["--replay", *other])
        self.assertEqual(server.options([]).engine, 18231)

    def test_no_live_data(self):
        with (
            patch.object(probe, "Probe", side_effect=AssertionError),
            patch.object(probe, "get", side_effect=AssertionError),
            patch.object(usage, "report", side_effect=AssertionError),
        ):
            sampler = server.Samples(server.options(["--replay", "--port", "18231"]))
            self.assertIsNone(sampler.snapshot(True))
            data = sampler.snapshot()
        self.assertTrue(data["recording"])
        self.assertFalse(data["demo"])
        self.assertEqual(len(data["frames"]), 120)
        self.assertEqual(sum(f["linked"] for f in data["frames"]), 104)
        self.assertTrue(all(f["recording"] and "usage" not in f for f in data["frames"]))
        slots = [f["nodes"][0] for f in data["frames"] if f["nodes"][0].get("ctx")]
        self.assertEqual(len(slots), 9)
        self.assertTrue(all(node["count"] == 1 for node in slots))

    def test_raw_input_has_relative_time_and_numbers_only(self):
        raw = replay.TRACE.read_text(encoding="ascii").splitlines()
        self.assertEqual(len(raw), 121)
        self.assertEqual(len(raw[0].split(",")), 37)
        for line in raw[1:]:
            self.assertRegex(line, r"^[0-9.,]+$")
            self.assertEqual(line.count(","), 36)
        with patch.object(replay, "DIGEST", ""):
            with self.assertRaises(ValueError):
                replay.rows()

    def test_nearest_and_limits(self):
        self.assertEqual(replay.at(0.25)["ts"], 0)
        self.assertEqual(replay.at(0.251)["ts"], 0.5)
        self.assertEqual(replay.at(59.519)["ts"], 59.519)
        for x in (-1, 59.52, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                replay.at(x)

    def test_4b_generation_and_release(self):
        first = replay.at(3)
        self.assertEqual(first["load"]["at_load_bytes"], 2912096256)
        self.assertEqual(first["load"]["pending_bytes"], 2912096256)
        self.assertEqual(first["nodes"][0]["phase"], "init")
        self.assertIsNone(first["nodes"][0]["delta"])
        sample = replay.at(9.5)["nodes"][0]
        self.assertEqual((sample["ctx"], sample["occupied"], sample["tps"]), (4096, 62, 56.42))
        release = replay.at(13.5)
        self.assertFalse(release["linked"])
        self.assertEqual(release["nodes"][0]["phase"], "release")
        self.assertLess(release["nodes"][0]["delta"], 0)
        gap = replay.at(14)
        self.assertIsNone(gap["load"])
        self.assertIsNone(gap["nodes"][0]["model"])
        self.assertEqual(gap["nodes"][1]["process_mib"], 334)

    def test_35b_two_different_progress_values(self):
        f = replay.at(30)
        self.assertAlmostEqual(f["ts"], 30.011)
        self.assertTrue(f["linked"])
        load = f["load"]
        self.assertEqual((load["start_ms"], load["loaded_ms"]), (16507, 54517))
        self.assertEqual((load["read_bytes"], load["pending_bytes"]), (11170271232, 24476237824))
        a, b = f["nodes"]
        self.assertEqual((a["process_mib"], b["process_mib"]), (5447, 17784))
        self.assertEqual(a["progress"], 0.305868)
        self.assertNotAlmostEqual(a["progress"], load["read_bytes"] / load["at_load_bytes"])
        self.assertIsNone(a["tps"])
        self.assertIsNone(a["ctx"])
        self.assertNotIn("tps", b)
        self.assertGreater(f["links"][0]["tx"], 1e9)
        self.assertGreater(f["links"][0]["rdma_tx"], 1e9)

    def test_no_afterload_bytes_or_other_processes_in_budget(self):
        with self.subTest(name="first load signal"):
            frame = replay.at(54.52)
            self.assertEqual(frame["load"]["at_load_bytes"], 35646509056)
            self.assertEqual(frame["load"]["pending_bytes"], 0)
            self.assertEqual(frame["load"]["later_bytes"], 0)
            self.assertEqual(frame["nodes"][0]["phase"], "loaded")
        last = replay.at(59.519)["load"]
        self.assertEqual(last["later_bytes"], 35706707968 - 35646509056)
        self.assertEqual(last["pending_bytes"], 0)
        self.assertEqual(last["at_load_bytes"], 35646509056)
        for f in replay.recording()["frames"]:
            load = f["load"]
            if load:
                self.assertEqual(
                    load["read_bytes"] + load["pending_bytes"],
                    load["at_load_bytes"] + load["later_bytes"],
                )
                self.assertEqual(load["pending_bytes"] * load["later_bytes"], 0)

    def test_discontinuities_fail_closed(self):
        for i, k, v in [(60, "ms", 0), (60, "size", 0), (60, "read_bytes", 0), (60, "loaded", 1)]:
            data = replay.rows()
            data[i][k] = v
            with (
                self.subTest(k=k),
                patch.object(replay, "rows", return_value=data),
                self.assertRaises(ValueError),
            ):
                replay.recording()
