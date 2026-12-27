"""Input timing, split contexts, counter resets and remote data hygiene."""

import json
import time
import unittest
from unittest.mock import patch

from viewer import demo, probe, reading, server

IDENTITY = (11, 99, "test", "alias")


def slot(done=0, **kwargs):
    return (
        dict(
            id=0,
            id_task=11,
            is_processing=True,
            n_ctx=262144,
            n_prompt_tokens=150 + done,
            n_prompt_tokens_processed=done,
            n_prompt_tokens_cache=150,
            next_token=[dict(n_decoded=0, body="PRIVATE")],
            prompt="PRIVATE",
        )
        | kwargs
    )


def report(done=0, **kwargs):
    parsed = probe.slots([slot(done, **kwargs)])
    return parsed["entry"] if parsed else None


class InputPace(unittest.TestCase):
    def test_batch_boundary_is_not_output(self):
        track = reading.Reading()
        for i, done in enumerate((0, 2048, 2048, 2048, 2048, 2048)):
            point = track.observe(i * 0.5, IDENTITY, report(done))
            raw = dict(active=1, phase="active", stamp=time.time(), ctx=262144, count=1, **point)
            clean = server.clean(server.clean(raw))
            self.assertEqual(clean["input_done"], done)
            self.assertEqual(clean["input_reused"], 150)
            self.assertEqual("input_step_s" in clean, i >= 1)
            self.assertEqual("input_span_s" in clean, i >= 4)
            self.assertIsNone(clean["tps"])
            if i == 1:
                self.assertEqual(clean["input_step_rate"], 4096)
            if i == 4:
                self.assertEqual((clean["input_step_rate"], clean["input_span_rate"]), (0, 1024))
        self.assertEqual(clean["input_span_rate"], 819.2)
        for i in range(6, 27):
            point = track.observe(i * 0.5, IDENTITY, report(2048))
        self.assertEqual((point["input_step_n"], point["input_span_n"]), (0, 0))

    def test_actual_elapsed_time_and_ceiling(self):
        track = reading.Reading()
        for i in range(500):
            out = track.observe(i / 2, IDENTITY, report(i))
        self.assertEqual((out["input_span_n"], out["input_span_s"]), (24, 12))
        self.assertEqual(len(track.points), 25)
        out = track.observe(250.36, IDENTITY, report(501))
        self.assertEqual(out["input_span_n"], 24)
        self.assertAlmostEqual(out["input_span_s"], 11.86)

    def test_rate_is_rounded_only_for_display(self):
        data = dict(
            active=1,
            phase="active",
            stamp=time.time(),
            ctx=262144,
            count=1,
            input_done=210944,
            input_reused=17692,
            input_capacity=262144,
            input_step_s=0.5,
            input_step_n=0,
            input_span_s=11.506699562072754,
            input_span_n=6144,
        )
        after = server.clean(server.clean(data))
        self.assertAlmostEqual(after["input_span_rate"], 533.9498060982878)
        self.assertLess(after["input_span_rate"], 533.95)

    def test_gaps_and_identity_changes_restart(self):
        for at, identity, data in (
            (1, IDENTITY, report(51, id=1)),
            (1, IDENTITY, report(51, id_task=12)),
            (1, IDENTITY, report(51, n_ctx=65536)),
            (1, IDENTITY, report(51, n_prompt_tokens_cache=149)),
            (1, IDENTITY, report(49)),
            (3.01, IDENTITY, report(51)),
            (0.01, IDENTITY, report(51)),
            (0, IDENTITY, report(51)),
            (-1, IDENTITY, report(51)),
            (1, (13, *IDENTITY[1:]), report(51)),
            (1, (11, 102, *IDENTITY[2:]), report(51)),
            (1, (*IDENTITY[:2], "other", "alias"), report(51)),
            (1, (*IDENTITY[:3], "other"), report(51)),
        ):
            with self.subTest(at=at, identity=identity, data=data):
                track = reading.Reading()
                track.observe(0, IDENTITY, report(50))
                changed = track.observe(at, identity, data)
                self.assertNotIn("input_step_s", changed)
                self.assertIn("input_done", changed)

    def test_break_when_decoding_or_losing_sensor(self):
        for args in (
            (1, IDENTITY, None),
            (1, (None, *IDENTITY[1:]), report()),
            (None, IDENTITY, report()),
            (1, IDENTITY, report(next_token=[dict(n_decoded=1)])),
            (float("nan"), IDENTITY, report()),
        ):
            track = reading.Reading()
            track.observe(0, IDENTITY, report())
            self.assertEqual(track.observe(*args), {})
            self.assertNotIn("input_step_s", track.observe(2, IDENTITY, report()))

    def test_invalid_sensors_do_not_mean_zero(self):
        for key in ("n_prompt_tokens_cache", "n_prompt_tokens_processed", "id_task"):
            for value in (None, -1, 0.1, "123", True, 2**53):
                self.assertIsNone(report(**{key: value}))
        for raw in ([], 1, None, [{}], [dict(n_decoded=False)], [{}] * 2):
            self.assertIsNone(report(next_token=raw))
        self.assertIsNone(report(262144))
        self.assertIsNone(probe.slots([slot(), slot(id_task=12)]))
        self.assertIsNone(probe.slots([slot(id=False)]))
        self.assertIsNone(probe.slots([slot(), slot(id=1, id_task=12)])["entry"])
        self.assertIsNone(probe.slots([slot(n_prompt_tokens=None)])["occupied"])

    def test_several_slots_and_one_task(self):
        idle = slot(id=2, is_processing=False, n_ctx=32768, n_prompt_tokens=0)
        data = probe.slots([slot(), idle])
        self.assertEqual(data["entry"], report())
        raw = dict(phase="active", stamp=time.time(), **data)
        view = server.clean(raw)
        self.assertEqual((view["ctx"], view["ctx_min"], view["occupied"]), (294912, 32768, 150))
        self.assertNotIn("entry", view)
        self.assertNotIn("ctx_min", server.clean(raw | dict(ctx_min=262144)))
        self.assertNotIn("occupied", server.clean(raw | dict(occupied=300000)))
        self.assertNotIn("ctx", server.clean(raw | dict(count=0)))

    def test_remote_injected_rates_and_text_are_dropped(self):
        base = dict(
            stamp=time.time(),
            active=1,
            phase="active",
            count=1,
            ctx=262144,
            input_capacity=262144,
            input_done=300,
            input_reused=12,
            input_step_s=0.5,
            input_step_n=5,
            input_span_s=3,
            input_span_n=30,
            input_span_rate=123456,
            input_step_rate="PRIVATE",
            task="PRIVATE",
            input_key="PRIVATE",
        )
        data = server.clean(base)
        self.assertNotIn("PRIVATE", json.dumps(data))
        self.assertEqual((data["input_step_rate"], data["input_span_rate"]), (10, 10))
        for bad in (
            dict(phase="observed"),
            dict(active=True),
            dict(active=2),
            dict(count=0),
            dict(input_done="30"),
            dict(input_capacity=1024),
            dict(input_reused=262144),
        ):
            self.assertNotIn("input_done", server.clean(base | bad))
        for bad in (
            dict(input_step_n=301),
            dict(input_span_s=12.01),
            dict(input_span_n=3),
            dict(input_span_s=1.99),
            dict(input_step_s=0),
            dict(input_span_n=True),
        ):
            self.assertNotIn("input_span_rate", server.clean(base | bad))

    def test_probe_keeps_slot_keys_internal(self):
        proc = dict(pid=11, start=99, alias="alias", weights="test")
        p = probe.Probe(18231)
        with (
            patch.object(probe, "process", return_value=proc),
            patch.object(probe, "gpu", return_value={}),
            patch.object(probe, "devices", return_value=[]),
            patch.object(probe, "memory", return_value=(0, 0)),
            patch.object(probe, "cpu", return_value=None),
        ):
            for at in (0, 1, 2):
                calls = [
                    (200, dict(status="ok")),
                    (200, dict(data=[dict(id="alias")])),
                    (200, [slot(at * 130)]),
                    (404, None),
                ]
                with (
                    patch.object(probe, "get", side_effect=calls),
                    patch.object(probe.time, "monotonic", side_effect=[at, at + 0.01, at + 0.02]),
                ):
                    raw, _ = p.observe()
                data = server.clean(raw)
                self.assertEqual(data["input_done"], at * 130)
                for label in ("entry", "slot_at", "busy", "id_task", "PRIVATE"):
                    self.assertNotIn(label, json.dumps(raw))
        self.assertEqual(data["input_span_rate"], 130)

    def test_demo_has_distinct_reading_and_generation(self):
        src = demo.sample(12.7, 0)
        self.assertTrue(src["demo"])
        n = src["nodes"][0]
        self.assertEqual((n["input_span_rate"], n["input_step_rate"], n["tps"]), (512, 0, 0))
        n = demo.sample(18, 0)["nodes"][0]
        self.assertGreater(n["tps"], 0)
        self.assertNotIn("input_done", n)


if __name__ == "__main__":
    unittest.main()
