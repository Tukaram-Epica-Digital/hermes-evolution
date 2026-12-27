"""Local-only data and HTTP checks for the 3D panel. No GPU or engine required."""

import http.client
import json
import tempfile
import threading
import time
import unittest
from contextlib import closing, redirect_stderr
from http.server import ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from viewer import probe, server, timing, usage


def snapshot(t=1, pid=8, n=4, task=12):
    return dict(
        at=t,
        identity=(pid, 1, "model", "alias"),
        read=200 * t,
        mib=4 * t,
        cpu=(10 * t, 6 * t),
        disks=[("disk", 10 * t, 4 * t)],
        links=[],
        busy={(1, task): n},
    )


def part():
    return dict(
        stamp=time.time(),
        phase="active",
        active=1,
        uses_rpc=True,
        process_mib=123,
        rpc_ids=["e" * 24],
    )


class Gauges(unittest.TestCase):
    def test_numeric_only(self):
        for value in (True, None, "[N/A]", float("inf"), float("nan"), -20, 1e30):
            self.assertIsNone(probe.number(value))
        self.assertEqual(probe.number("0"), 0)
        self.assertEqual(probe.label("/private/path/model.gguf"), "model.gguf")
        self.assertIsNone(probe.label({}))

    def test_unified_assignments_never_add_to_ram(self):
        with patch.object(
            probe,
            "nvidia",
            side_effect=[
                [["NVIDIA GB10", "23", "44", "16.5", "[N/A]", "[N/A]"]],
                [["701", "2200"], ["701", "100"], ["702", "4200"]],
            ],
        ):
            row = probe.gpu(701, 702)
        self.assertEqual((row["gpu_mib"], row["process_mib"], row["rpc_mib"]), (6500, 2300, 4200))
        self.assertTrue(row["unified"] and row["by_process"])

    def test_missing_gpu_and_multiple_devices(self):
        for rows in ([], [["x"] * 6, ["y"] * 6]):
            with patch.object(probe, "nvidia", return_value=rows):
                self.assertEqual(probe.gpu(1), {})
        with patch.object(
            probe, "nvidia", side_effect=[[["GPU", "0", "30", "12", "16000", "7000"]], []]
        ):
            row = probe.gpu(13)
        self.assertEqual(row["gpu_mib"], 7000)
        self.assertIsNone(row["process_mib"])

    def test_task_deltas_and_processing(self):
        p = probe.Probe(18231)
        first, _ = p.derive(snapshot(), {"active": 1})
        self.assertIsNone(first["tps"])
        second, _ = p.derive(snapshot(2, n=70), {"active": 1})
        self.assertEqual(
            (second["tps"], second["read"], second["cpu"], second["delta"]), (66, 200, 40, 4)
        )
        self.assertEqual((second["disk_read"], second["disk_write"]), (10, 4))
        new_task, _ = p.derive(snapshot(3, n=101, task=13), {"active": 1})
        self.assertIsNone(new_task["tps"])
        reloaded, _ = p.derive(snapshot(4, pid=9, n=410, task=13), {"active": 1})
        self.assertIsNone(reloaded["tps"])
        self.assertNotIn("delta", reloaded)
        self.assertNotEqual(first["version"], reloaded["version"])

    def test_counter_reset_and_gap(self):
        p = probe.Probe(18231)
        p.derive(snapshot(), {})
        raw = snapshot(2, n=1) | dict(read=1)
        restarted, _ = p.derive(raw, {"active": 1})
        self.assertIsNone(restarted["read"])
        self.assertIsNone(restarted["tps"])
        lost, links = p.derive(snapshot(8), {"active": 1})
        self.assertNotIn("disk_read", lost)
        self.assertIsNone(lost["tps"])

    def test_link_does_not_double_count(self):
        old = dict(speed=200000, up=True, tx=100, rx=300, rdma_tx=20, rdma_rx=40)
        current = old | dict(tx=200, rx=500, rdma_tx=50, rdma_rx=50)
        v = probe.link_rates(current, old, 0.5)
        self.assertEqual((v["tx"], v["rx"], v["rdma_tx"], v["rdma_rx"]), (260, 420, 60, 20))
        self.assertIsNone(probe.link_rates(current, old | {"up": False}, 1)["tx"])
        self.assertIsNone(probe.link_rates(current, old, 10)["tx"])
        self.assertIsNone(probe.link_rates(current | dict(rdma_rx=0), old, 1)["rx"])
        base = {k: v for k, v in old.items() if not k.startswith("rdma_")}
        self.assertIsNone(probe.link_rates(current, base, 1)["rx"])
        self.assertEqual(probe.link_rates(base | dict(rx=375), base, 1)["rx"], 75)

    def test_slots_never_export_text(self):
        obj = [
            dict(
                id=1,
                is_processing=True,
                id_task=12,
                n_ctx=128,
                n_prompt_tokens=79,
                next_token=[dict(n_decoded=16)],
                prompt="sensitive",
                generated="sensitive",
            )
        ]
        row = probe.slots(obj)
        self.assertNotIn("sensitive", str(row))
        self.assertEqual(row["busy"], {(1, 12): 16})
        self.assertEqual(row["occupied"], 79)
        for missing in ([], {}, [123], [dict(is_processing=False)]):
            self.assertIsNone(probe.slots(missing))

    def test_no_false_success_from_health(self):
        sequence = [(200, dict(status="ok")), (200, dict(data=[{"id": "local"}]))]
        with patch.object(probe, "get", side_effect=[*sequence, (503, None)]):
            self.assertEqual(probe.engine(18231, {}, {}, False)["phase"], "no_slots")
        more = [(200, [dict(id=0, is_processing=False, n_ctx=8192)]), (404, None)]
        for proc, label in (({}, "no_gpu"), ({"cpu_only": True}, "cpu")):
            with patch.object(probe, "get", side_effect=sequence + more):
                self.assertEqual(probe.engine(18231, proc, {}, True)["phase"], label)
        with patch.object(probe, "get", return_value=(None, None)):
            self.assertEqual(probe.engine(18231, {"pid": 1}, {}, False)["phase"], "no_http")

    def test_metrics_and_model_load(self):
        text = "llamacpp:tokens_predicted_total 203\nllamacpp:requests_deferred 2\nllamacpp:predicted_tokens_seconds 1.45e1\n"
        v = probe.metrics(text)
        self.assertEqual((v["generated"], v["queued"], v["decode"]), (203, 2, 14.5))
        self.assertIsNone(v["prompt"])
        body = dict(status="loading", progress=dict(current="text_model", value=0.312))
        self.assertEqual(timing.parse_progress({"event": "status_change", "data": body}), 0.312)
        for value in (-1, True, 1.3, None, "25"):
            body["progress"]["value"] = value
            self.assertIsNone(timing.parse_progress({"event": "status_change", "data": body}))

    def test_last_completed_task_is_consistent(self):
        header = b"0.10.345.001 I slot print_timing: id 0 | task 6 | "
        raw = b"\n".join(
            header + part
            for part in (
                b"prompt eval time = 10.00 ms / 25 tokens",
                b"eval time = 250.00 ms / 20 tokens (12.50 ms per token, 80.00 tokens per second)",
                b"total time = 260.00 ms / 45 tokens",
            )
        )
        self.assertEqual(timing.latest(raw, 11, 6)["last_tps"], 80)
        for damaged in (
            raw.replace(b"45 tokens", b"46 tokens"),
            raw.replace(b"260.", b"270."),
            raw.splitlines()[1],
        ):
            self.assertEqual(timing.latest(damaged, 11, 6), {})
        self.assertEqual(timing.latest(raw, 1, 6), {})
        self.assertEqual(timing.latest(raw, 11, 5), {})

    def test_rpc_needs_both_ends_and_memory(self):
        args = [part(), part() | dict(rpc_mib=256)]
        self.assertEqual(server.correlate(args, True), "observed")
        self.assertFalse(any("rpc_ids" in item for item in args))
        self.assertEqual(server.correlate([part(), part()], True), "unverified")
        self.assertEqual(server.correlate([part(), None], True), "unverified")
        self.assertEqual(
            server.correlate([part(), part() | dict(rpc_ids=[])], True), "disconnected"
        )
        self.assertEqual(server.correlate([part(), part()], False), "unverified")

    def test_process_owner_and_stale_peer(self):
        self.assertIsNone(server.clean(part() | dict(stamp=time.time() - 60)))
        self.assertIsNone(server.clean({"phase": "untrusted"}))
        obj = server.clean(
            part()
            | dict(model="/hidden/route/model.gguf", prompt="hidden", cmdline="hidden", pid=3)
        )
        self.assertNotIn("hidden", json.dumps(obj))
        self.assertNotIn("pid", obj)
        with patch.object(probe.sp, "check_output") as run:
            self.assertIsNone(probe.bound_address({"bind": "example.invalid", "pid": 14}, 18231))
            run.assert_not_called()

    def test_invalid_args(self):
        for argv in (
            ["--engine", "18290"],
            ["--demo", "--timings"],
            ["--port", "80"],
            ["--link", "../other"],
            ["--demo", "--peer", "18291"],
            ["--peer", "18291", "--probe-only"],
        ):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                server.options(argv)


class Web(unittest.TestCase):
    def setUp(self):
        self.s = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.s.samples = server.Samples(server.options(["--demo"]))
        self.s.probe_only = False
        thread = threading.Thread(target=self.s.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def fetch(self, path, headers=None):
        with closing(http.client.HTTPConnection(*self.s.server_address, timeout=3)) as c:
            c.request("GET", path, headers=headers or {})
            with c.getresponse() as r:
                return r.status, r.headers, r.read()

    def test_demo_cannot_be_used_as_a_real_probe(self):
        with patch.object(probe.Probe, "observe", side_effect=AssertionError):
            data = json.loads(self.fetch("/sample")[2])
        self.assertTrue(data["demo"])
        self.assertEqual(self.fetch("/node")[0], 404)
        code, headers, body = self.fetch("/")
        self.assertEqual(code, 200)
        self.assertIn(b'id="cam"', body)
        self.assertIn("camera=()", headers["Permissions-Policy"])
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])

    def test_static_list_and_local_origin(self):
        for path in (
            "/app.js",
            "/style.css",
            "/scene.js",
            "/three181.js",
            "/budget.js",
            "/cells.js",
            "/context.js",
            "/front.js",
        ):
            self.assertEqual(self.fetch(path)[0], 200)
        for path in ("/../gateway.py", "/.runtime/usage.sqlite3", "/metrics", "/probe.py"):
            self.assertEqual(self.fetch(path)[0], 404)
        self.assertEqual(self.fetch("/sample", {"Host": "example.invalid"})[0], 403)
        self.assertEqual(self.fetch("/sample", {"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.s.probe_only = True
        self.assertEqual(self.fetch("/")[0], 404)


class AgentStats(unittest.TestCase):
    def test_opt_in_and_cap(self):
        with tempfile.TemporaryDirectory() as d, patch.object(usage, "DB", Path(d) / "u.db"):
            with patch.dict("os.environ", {"EVOLUTION_STATS": "0"}):
                usage.record("agent", 0.5, True)
                self.assertFalse(usage.DB.exists())
            with patch.dict("os.environ", {"EVOLUTION_STATS": "1"}):
                for _ in range(129):
                    usage.record("ask", 0.1, True)
                with usage.timing("agent"):
                    pass
                with self.assertRaises(RuntimeError), usage.timing("api"):
                    raise RuntimeError("unreported")
                with usage.timing("replay"):
                    pass
                usage.record("untrusted", 1, True)
                data = usage.report()
                self.assertEqual(
                    (data["n"], data["agents"], data["failures"], data["replays"]), (127, 1, 1, 1)
                )
                self.assertNotIn(b"unreported", usage.DB.read_bytes())
