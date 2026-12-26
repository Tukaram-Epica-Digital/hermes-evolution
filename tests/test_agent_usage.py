import io
import os
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, closing, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import evolution as cli
import gateway
from viewer import usage

PAIR = {"prompt_tokens": 1223, "completion_tokens": 19, "extra": "never record this"}
ANSWER = dict(
    model="test",
    usage=PAIR,
    choices=[dict(finish_reason="stop", message=dict(role="assistant", content="private answer"))],
)


class Counts(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        temp = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(usage, "DB", Path(temp) / "stats.db"))
        stack.enter_context(patch.dict(os.environ, EVOLUTION_STATS="1"))

    def test_legacy_read_write(self):
        with closing(sqlite3.connect(usage.DB)) as db, db:
            db.execute("CREATE TABLE samples(kind TEXT, at REAL, elapsed REAL, ok INTEGER)")
            db.execute("INSERT INTO samples VALUES('agent',1,0.2,1)")
        old = usage.report()["channels"]["agent"]
        self.assertEqual(
            (old["n"], old["measured"], old["total"], old["latest"]), (1, 0, None, None)
        )
        usage.record("agent", 3, True, PAIR)
        with closing(sqlite3.connect(usage.DB)) as db, db:
            db.execute("INSERT INTO samples VALUES('agent',2,0.2,1)")
        current = usage.report()["channels"]["agent"]
        self.assertEqual(
            (current["n"], current["measured"], current["total"], current["latest"]),
            (3, 1, [1223, 19], None),
        )

    def test_bad_values_are_gaps(self):
        for v in (
            None,
            {},
            [1, 2],
            "3",
            dict(prompt_tokens=5),
            dict(completion_tokens=7),
            *(
                dict(prompt_tokens=x, completion_tokens=0)
                for x in (False, True, 0, 1.3, 2**31, -1, "9")
            ),
        ):
            self.assertIsNone(usage.counts(v))
        usage.record("agent", 2, True, dict(prompt_tokens=5, completion_tokens=0))
        usage.record("agent", 2, False, PAIR)
        usage.record("api", 3, True, dict(prompt_tokens=0, completion_tokens=5))
        data = usage.report()["channels"]
        self.assertIsNone(data["agent"]["latest"])
        self.assertEqual(data["agent"]["total"], [5, 0])
        self.assertEqual(data["api"]["latest"], [0, 5])

    def test_gateway_excludes_reply_reuse_and_text(self):
        body = dict(model="test", messages=[dict(role="user", content="private question")])
        with (
            closing(sqlite3.connect(":memory:")) as db,
            patch.object(gateway, "choose", return_value=1),
            patch.object(gateway, "request", return_value=ANSWER) as dispatch,
        ):
            for _ in range(2):
                result = gateway.turn(db, body, [1], "test", "private-session", "private-key")
                self.assertEqual(result, ANSWER)
        dispatch.assert_called_once()
        data = usage.report()
        self.assertEqual((data["n"], data["replays"]), (1, 1))
        self.assertEqual(list(data["channels"]), ["api"])
        self.assertEqual(data["channels"]["api"]["total"], [1223, 19])
        for token in (b"private", b"never record this"):
            self.assertNotIn(token, usage.DB.read_bytes())

    def test_ask_measured_without_changing_stdout(self):
        out = io.StringIO()
        with (
            patch.object(
                sys, "argv", ["evolution.py", "ask", "private question", "--model", "test"]
            ),
            patch.object(cli, "select", return_value=type("Route", (), {"port": 1})),
            patch.object(cli, "request", return_value=ANSWER) as dispatch,
            redirect_stdout(out),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(cli.main(), 0)
        dispatch.assert_called_once()
        self.assertEqual(out.getvalue(), "private answer\n")
        self.assertEqual(usage.report()["channels"]["ask"]["latest"], [1223, 19])
        self.assertNotIn(b"private", usage.DB.read_bytes())

    def test_bounded_with_holes(self):
        for index in range(usage.CAP + 4):
            usage.record("agent", 1, True, PAIR if index % 2 == 0 else None)
        with closing(sqlite3.connect(usage.DB)) as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM token_counts").fetchone()[0], usage.CAP // 2
            )
        data = usage.report()["channels"]["agent"]
        self.assertEqual((data["n"], data["measured"]), (usage.CAP, usage.CAP // 2))
        self.assertIsNone(data["latest"])
        self.assertEqual(data["total"], [1223 * 64, 19 * 64])

    @unittest.skipUnless(hasattr(os, "pipe2"), "optional pipe unavailable")
    def test_cross_process(self):
        with usage.timing("agent") as stats, usage.counter_pipe(stats) as fds:
            self.assertEqual(len(fds), 1)
            subprocess.run(
                [
                    sys.executable,
                    "-IBc",
                    "import struct,os,sys; os.write(int(sys.argv[1]),struct.pack('!II',701,21))",
                    str(fds[0]),
                ],
                pass_fds=fds,
                check=True,
            )
        self.assertEqual(usage.report()["channels"]["agent"]["total"], [701, 21])

    @unittest.skipUnless(hasattr(os, "pipe2"), "optional pipe unavailable")
    def test_pipe_partial_malformed_or_child_failure(self):
        for data in (b"", b"1234", b"123456789", struct.pack("!II", 2**31, 8)):
            with usage.timing("agent") as stats, usage.counter_pipe(stats) as fds:
                os.write(fds[0], data)
        with (
            self.assertRaises(RuntimeError),
            usage.timing("agent") as stats,
            usage.counter_pipe(stats) as fds,
        ):
            os.write(fds[0], struct.pack("!II", 7, 8))
            raise RuntimeError("child failure")
        info = usage.report()
        self.assertEqual((info["failures"], info["n"]), (1, 5))
        self.assertIsNone(info["channels"]["agent"]["total"])

    def test_no_descriptors_without_opt_in_or_when_unavailable(self):
        with (
            patch.dict(os.environ, EVOLUTION_STATS="0"),
            usage.timing("agent") as status,
            usage.counter_pipe(status) as fds,
        ):
            self.assertEqual(fds, ())
        self.assertIsNone(usage.report())
        with (
            patch.object(os, "pipe2", create=True, side_effect=OSError()),
            usage.timing("agent") as status,
            usage.counter_pipe(status) as fds,
        ):
            self.assertEqual(fds, ())
        self.assertEqual(usage.report()["channels"]["agent"]["measured"], 0)
