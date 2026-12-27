import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import check_routes as routes

NOW = 1776078301
FIRST = "api-" + "0a" * 8
CHAT = "owui-" + "f9" * 32
OTHER = "private-user"


def line(key, age=1, platform="api_server", private="do not show this"):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(NOW - age))
    return (
        f"{stamp},000 INFO [{key}] agent.turn_context: conversation turn: "
        f"model=demo platform={platform} payload={private}\n"
    ).encode()


class SessionRoutes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "example.log"

    def test_exact_buckets(self):
        for sid, bucket in ((FIRST, "initial"), (CHAT, "chat"), (OTHER, "other")):
            self.assertEqual(routes.session_style(sid), bucket)
        for sid in (None, [], CHAT[:-1], CHAT.upper(), CHAT + "\n", " " + FIRST, FIRST + "9", "api-" + "z" * 16):
            self.assertEqual(routes.session_style(sid), "other")

    def test_window_and_redaction(self):
        self.path.write_bytes(
            line(FIRST) + line(FIRST) + line(CHAT, 89) + line(OTHER) + line(CHAT, 90)
            + line(CHAT, -1) + line(FIRST, platform="api_server_x") + line(CHAT, platform="cli")
            + line(FIRST).replace(b"turn_context", b"conversation_loop") + line(CHAT)[:-1]
        )
        result = routes.scan(self.path, 90, NOW)
        self.assertEqual([result[k] for k in ("starts", "initial", "chat", "other")], [4, 2, 1, 1])
        self.assertTrue(result["unfinished_line"])
        self.assertFalse(result["byte_limit"])
        for value in (FIRST, CHAT, OTHER, "do not show this", "example.log"):
            self.assertNotIn(value, json.dumps(result))

    def test_partial_read(self):
        self.path.write_bytes(line(FIRST) + line(CHAT))
        with patch.object(routes, "MAX_BYTES", len(line(CHAT)) + 7):
            result = routes.scan(self.path, 60, NOW)
        self.assertTrue(result["byte_limit"])
        self.assertEqual(result["initial"], 0)
        self.assertEqual(result["chat"], 1)

    def test_malformed(self):
        self.path.write_bytes(line(CHAT).replace(b":00,", b":98,")[:4] + b"-99-" + line(CHAT)[8:])
        self.assertEqual(routes.scan(self.path, 60, NOW)["invalid_time"], 1)

    def test_local_file_only(self):
        self.path.write_bytes(line(CHAT))
        link = self.root / "link"
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            routes.scan(link, 60, NOW)
        for n in (0, 86401):
            with self.assertRaises(ValueError):
                routes.scan(self.path, n, NOW)
