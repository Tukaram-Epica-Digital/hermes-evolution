import sqlite3
import unittest
from unittest.mock import patch

from assisted import calculate
from gateway import Conflict, turn


class Arithmetic(unittest.TestCase):
    def test_bounds(self):
        for op, args in [
            ("rank", [0, 1]),
            ("range_sum", [1, 3, 0]),
            ("mul_add", [1, True, 2]),
            ("eval", [1]),
            ("rank", [1, 10**11]),
        ]:
            with self.assertRaises(ValueError):
                calculate(dict(op=op, args=args))

    def test_other_values(self):
        for a, b, c in [(8, -12, -4), (-5, 21, 5), (5, 5, 7)]:
            self.assertEqual(
                calculate(dict(op="range_sum", args=[a, b, c])),
                str(sum(range(a, b, c))),
            )
        self.assertEqual(calculate(dict(op="rank", args=[3, 9, -2, 7, 9])), "7")
        self.assertEqual(calculate(dict(op="mul_add", args=[123, 17, -6])), "2085")


class Gateway(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.body = dict(model="test", messages=[dict(role="user", content="hola")])

    def ask(self, sid="a", key="k"):
        return turn(self.db, self.body, [1234], "test", sid, key)

    @patch("gateway.choose", return_value=1234)
    @patch("gateway.request")
    def test_sessions(self, request, choose):
        request.return_value = dict(
            choices=[
                dict(finish_reason="stop", message=dict(role="assistant", content="ok"))
            ]
        )
        self.assertEqual(self.ask(), self.ask())
        self.assertEqual(request.call_count, 1)
        self.body["messages"][0]["content"] = "otro"
        with self.assertRaises(Conflict):
            self.ask()
        self.ask("b")
        self.assertEqual(len(request.call_args.args[2]["messages"]), 1)
        self.ask("a", "next")
        self.assertEqual(len(request.call_args.args[2]["messages"]), 3)

    def test_reject(self):
        with self.assertRaises(ValueError):
            self.ask("", "k")
        self.body["stream"] = True
        with self.assertRaises(ValueError):
            self.ask()

    @patch("gateway.choose", return_value=1234)
    @patch("gateway.request", side_effect=TimeoutError)
    def test_timeout(self, request, choose):
        with self.assertRaises(TimeoutError):
            self.ask()
        self.assertEqual(request.call_count, 1)
        self.assertEqual(self.db.execute("select count(*) from turns").fetchone()[0], 0)
