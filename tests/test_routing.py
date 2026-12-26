"""Coverage for the portable policy. Only simulated dispatches and loopback fixtures."""

import contextlib
import io
import itertools
import json
import sqlite3
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import evolution as cli
import gateway
import routing as r

COMPLETION = "/v1/chat/completions"


def slot(i=0, cap=65536, active=False):
    return dict(id=i, n_ctx=cap, is_processing=active)


def response(model="test", text="52"):
    return dict(
        model=model,
        choices=[dict(finish_reason="stop", index=0, message=dict(role="assistant", content=text))],
    )


class Simulation:
    def __init__(self):
        self.by_port = {18231: [slot(0, 32768), slot(1, 32768)], 18232: [slot()]}
        self.models = {18231: "test", 18232: "test"}
        self.requests = []
        self.count = 19
        self.fail = False
        self.update = None

    def __call__(self, p, path, body=None):
        self.requests.append((p, path, body))
        if path == "/health":
            return {"status": "ok"}
        if path == "/v1/models":
            return {"data": [{"id": self.models[p]}]}
        if path == "/slots":
            return self.by_port[p]
        if path == r.COUNT_PATH:
            if self.update:
                self.update()
            return dict(input_tokens=self.count)
        if path == COMPLETION:
            if self.fail:
                raise TimeoutError()
            return response()
        raise AssertionError(path)

    def submissions(self):
        return [(p, path) for p, path, b in self.requests if b is not None]


class Selection(unittest.TestCase):
    def setUp(self):
        self.eng = Simulation()
        self.ports = list(self.eng.by_port)
        self.guard = r.Policy(64000, budget=True)
        self.body = cli.question("test", "Sintético", 96)

    def choose(self):
        return r.select(self.ports, "test", self.guard, self.eng)

    def test_floor_not_sum_and_idle(self):
        self.assertEqual(self.choose().port, 18232)
        self.assertFalse(self.eng.submissions())
        self.eng.by_port[18231] = [slot(1, 16000), slot(2, 100000)]
        self.assertEqual(self.choose().port, 18232)
        self.eng.by_port[18231] = [slot(active=True)]
        self.guard = r.Policy(64000, idle=True)
        self.assertEqual(self.choose().port, 18232)
        self.eng.by_port[18231].append(slot(1))
        self.assertEqual(self.choose().port, 18231)
        self.assertEqual(self.choose().available, 1)

    def test_unobservable_routes(self):
        for bad in (
            [],
            None,
            False,
            [None],
            [slot(), slot()],
            [slot(active=0)],
            [slot(cap=True)],
            [slot(cap=0)],
            [slot(i=False)],
            [slot(i=-1)],
            [slot(cap="66000")],
        ):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                r.slots(bad)
        self.eng.by_port[18232] = []
        with self.assertRaises(RuntimeError):
            self.choose()
        self.assertFalse(self.eng.submissions())
        for n in (False, -1, 0.5, "1"):
            with self.assertRaises(ValueError):
                r.Policy(min_context=n)

    def test_matrix(self):
        # 2,400 combinations. No addition of unrelated slots, exact fit is allowed.
        n = 0
        for cap, floor, used, sent, outgoing, free in itertools.product(
            (1024, 32768, 64000, 65536, 262144),
            (0, 64000, 65536, 1048576),
            (False, True),
            (1, 700, 32767, 63999, 65440, 262143),
            (1, 96, 1024, 2048, 20000),
            (False, True),
        ):
            n += 1
            self.eng.by_port[18231] = [slot(0, cap, used)]
            self.eng.count = sent
            rule = r.Policy(floor, idle=free, budget=True)
            data = cli.question("test", "x", outgoing)
            try:
                route = r.select([18231], "test", rule, self.eng)
                measured = r.check_budget(route, data, rule, self.eng)
            except RuntimeError:
                ok = False
            else:
                ok = True
                self.assertEqual(measured["remaining"], cap - sent - outgoing)
            self.assertEqual(ok, cap >= floor and sent + outgoing <= cap and (not used or not free))
        self.assertEqual(n, 2400)
        self.assertNotIn(COMPLETION, [p[1] for p in self.eng.requests])

    def test_exact_budget_and_overflow(self):
        route = self.choose()
        self.eng.count = 65536 - 96
        report = r.check_budget(route, self.body, self.guard, self.eng)
        self.assertEqual(report["remaining"], 0)
        self.assertNotIn("identity", report)
        self.eng.count += 1
        with self.assertRaises(r.ContextLimit):
            r.check_budget(route, self.body, self.guard, self.eng)
        with self.assertRaises(r.ContextLimit):
            r.check_budget(route, dict(self.body, max_tokens=65536), self.guard, self.eng)
        self.assertEqual(self.eng.submissions(), [(18232, r.COUNT_PATH)] * 2)

    def test_budget_not_replayed_when_the_model_changes(self):
        route = self.choose()
        self.eng.update = lambda: self.eng.models.update({18232: "different"})
        with patch.object(cli, "request", self.eng), self.assertRaises(RuntimeError):
            cli.complete(route.port, route.model, "ask", route=route, policy=self.guard)
        self.assertEqual(self.eng.submissions(), [(18232, r.COUNT_PATH)])

    def test_reject_context_change_even_when_text_still_fits(self):
        route = self.choose()
        self.eng.update = lambda: self.eng.by_port.update({18232: [slot(cap=70000)]})
        with self.assertRaises(RuntimeError):
            r.check_budget(route, self.body, self.guard, self.eng)

    def test_count_is_strict(self):
        route = self.choose()
        for bad in (0, -1, None, False, 4.0, "42", []):
            self.eng.count = bad
            with self.assertRaises(RuntimeError):
                r.check_budget(route, self.body, self.guard, self.eng)

    def test_command_dry_budget_has_no_completion(self):
        with (
            patch.object(cli, "request", self.eng),
            patch(
                "sys.argv",
                ["evolution.py", "budget", "x", "--min-context", "64000", "--model", "test"],
            ),
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(cli.main(), 0)
        self.assertEqual(json.loads(out.getvalue())["remaining"], 65536 - 19 - 96)
        self.assertEqual(self.eng.submissions(), [(18232, r.COUNT_PATH)])

    def test_timeout_after_dispatch(self):
        route = self.choose()
        self.eng.fail = True
        with patch.object(cli, "request", self.eng), self.assertRaises(TimeoutError):
            cli.complete(route.port, "test", "ask", route=route, policy=self.guard)
        self.assertEqual(self.eng.submissions(), [(18232, r.COUNT_PATH), (18232, COMPLETION)])

    def test_gateway_includes_history_before_check_and_honors_cache(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)

        def ask(key):
            return gateway.turn(
                db, self.body, self.ports, "test", "session", key, policy=self.guard
            )

        with patch.object(gateway, "request", self.eng):
            self.assertEqual(ask("first"), ask("first"))
            self.assertEqual(self.eng.submissions(), [(18232, r.COUNT_PATH), (18232, COMPLETION)])
            self.eng.count = 65536
            with self.assertRaises(r.ContextLimit):
                ask("second")
            self.assertEqual(self.eng.submissions()[-1], (18232, r.COUNT_PATH))
            payload = [b for _, s, b in self.eng.requests if s == r.COUNT_PATH][-1]
            self.assertEqual(
                [x["role"] for x in payload["messages"]], ["user", "assistant", "user"]
            )
            self.assertEqual(db.execute("select count(*) from turns").fetchone()[0], 1)
            self.eng.count = 15
            self.assertEqual(ask("second"), response())
            submitted = [b for _, s, b in self.eng.requests if s in (r.COUNT_PATH, COMPLETION)]
            self.assertEqual(submitted[-2], submitted[-1])

    def test_reject_unexpected_final_content(self):
        for item in (
            response(text=""),
            response("different"),
            dict(choices=[]),
            dict(choices=response()["choices"] * 2),
            {},
            None,
        ):
            with self.assertRaises(RuntimeError):
                r.text_reply(item, "test")
        data = response()
        data["choices"][0]["message"]["tool_calls"] = [dict(name="inert")]
        with self.assertRaises(RuntimeError):
            r.text_reply(data, "test")


class Placement(unittest.TestCase):
    def setUp(self):
        self.proc = dict(
            pid=24, start="104", cpu_only=False, alias="test", remote="127.0.0.1:39101"
        )
        self.iface = 'LISTEN 0 128 127.0.0.1:18231 0.0.0.0:* users:(("server",pid=24,fd=4))'
        self.channel = '0 0 127.0.0.1:32456 127.0.0.1:39101 users:(("server",pid=24,fd=6))'

    def confirm(self, mem=1024, now=None):
        with (
            patch.object(r.telemetry, "process", side_effect=[self.proc, now or self.proc]),
            patch.object(r.telemetry, "gpu", return_value=dict(process_mib=mem)),
            patch.object(r.subprocess, "check_output", side_effect=[self.iface, self.channel]),
        ):
            return r.placement(18231, "test")

    def test_exact_endpoint(self):
        self.assertEqual(self.confirm(), (1024, 1, (24, "104")))
        self.proc["remote"] = None
        self.assertEqual(self.confirm(), (1024, 0, (24, "104")))

    def test_socket_and_pid_match(self):
        for changed in (
            "",
            "0 0 x 127.0.0.1:39101 pid=124,",
            "0 0 x 127.0.0.1:39102 pid=24,",
            "0 0 x 127.0.0.2:39101 pid=24,",
        ):
            self.channel = changed
            with self.assertRaises(ValueError):
                self.confirm()
        self.iface = self.iface.replace("pid=24,", "pid=124,")
        self.proc["remote"] = None
        with self.assertRaises(ValueError):
            self.confirm()

    def test_restart_and_missing_gpu(self):
        with self.assertRaises(ValueError):
            self.confirm(now=dict(self.proc, start="105"))
        for amount in (True, None, 0, -1):
            with self.assertRaises(ValueError):
                self.confirm(mem=amount)
        self.proc["cpu_only"] = True
        with self.assertRaises(ValueError):
            self.confirm()


class DirectHTTP(unittest.TestCase):
    def test_no_redirect_and_json_limit(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.do_GET()

            def do_GET(self):
                seen.append(self.path)
                self.send_response(307 if self.path == "/redirect" else 200)
                self.send_header("Location", "/other")
                self.end_headers()
                self.wfile.write(b"garbage" if self.path == "/bad" else b'{"value":1}')

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            port = server.server_port
            try:
                self.assertEqual(r.request(port, "/ok"), dict(value=1))
                with self.assertRaises(ConnectionError):
                    r.request(port, "/redirect", dict(model="test"))
                with self.assertRaises(ConnectionError):
                    r.request(port, "/bad")
                with patch.object(r, "MAX_RESPONSE", 8), self.assertRaises(ConnectionError):
                    r.request(port, "/long")
                self.assertEqual(seen, ["/ok", "/redirect", "/bad", "/long"])
            finally:
                server.shutdown()
                thread.join(2)
        for port, path in (
            (-1, "/"),
            (False, "/"),
            (80, "//example.invalid/"),
            (80, "http://example.invalid"),
        ):
            with self.assertRaises(ValueError):
                r.request(port, path)
