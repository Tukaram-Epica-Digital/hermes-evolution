"""Read local export bytes only. No imports from a dynamic function."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import check_pipe as c

SOURCE = (Path(__file__).resolve().parents[1] / "integrations" / "openwebui_pipe.py").read_bytes()


def exported(**more):
    item = dict(
        id="demo",
        type="pipe",
        content=SOURCE.decode(),
        is_active=True,
        valves={"example": "private"},
    )
    return {**item, **more}


class Audit(unittest.TestCase):
    def run_file(self, data, *args):
        with tempfile.TemporaryDirectory() as base:
            path = Path(base) / "private"
            path.write_bytes(data)
            out = io.StringIO()
            with redirect_stdout(out):
                status = c.main([str(path), *args])
            self.assertNotIn("private", out.getvalue())
            return status, json.loads(out.getvalue())

    def test_exact_export_and_plain_file(self):
        for source in (SOURCE, json.dumps(exported()).encode(), json.dumps([exported()]).encode()):
            status, row = self.run_file(source)
            self.assertEqual(status, 0)
            self.assertEqual(
                row,
                dict(
                    code="exact",
                    verified_version="1.5.0",
                    active=None if source is SOURCE else True,
                ),
            )
        self.assertEqual(self.run_file(SOURCE, "--require-active")[0], 3)

    def test_required_activation_independent_from_code(self):
        for active in (False, None, True):
            source = json.dumps(exported(is_active=active)).encode()
            status, report = self.run_file(source, "--require-active")
            self.assertEqual(status, 0 if active is True else 3)
            self.assertIs(report["active"], active)
            self.assertEqual(report["code"], "exact")

    def test_multiple_or_ambiguous(self):
        items = json.dumps([exported(id="another", content="private"), exported()]).encode()
        self.assertEqual(self.run_file(items)[0], 2)
        self.assertEqual(self.run_file(items, "--id", "demo")[0], 0)
        self.assertEqual(self.run_file(items, "--id", "another")[0], 1)
        self.assertEqual(self.run_file(items, "--id", "absent")[0], 2)
        self.assertEqual(
            self.run_file(json.dumps([exported(), exported()]).encode(), "--id", "demo")[0], 2
        )
        self.assertEqual(self.run_file(SOURCE, "--id", "demo")[0], 2)

    def test_corrupted_or_incompatible(self):
        for value in (
            b"{",
            b"",
            b"\0",
            b"\xff",
            b"[]",
            b"a" * (c.LIMIT + 1),
            b'{"content":"private","content":"b"}',
            b'{"content":"x","extra":NaN}',
            b'{"content":"x","type":"filter"}',
            b'{"content":"x","is_active":1}',
            b'{"private":"ABC"}',
            b"[1,2]",
            b'{"content":[]}',
            b'{"content":"\\ud800"}',
        ):
            status, report = self.run_file(value)
            self.assertEqual((status, report["code"]), (2, "invalid"))

    def test_format_drift_is_not_a_match(self):
        for value in (b"\xef\xbb\xbf" + SOURCE, SOURCE.replace(b"\n", b"\r\n")):
            status, report = self.run_file(value)
            self.assertEqual(
                (status, report["code"], report["verified_version"]), (1, "format", None)
            )

    def test_no_execution_or_disclosure(self):
        with tempfile.TemporaryDirectory() as base:
            marker = Path(base) / "marker"
            value = SOURCE + ("\nopen(" + repr(str(marker)) + ",'w').close() # private\n").encode()
            status, report = self.run_file(value)
            self.assertEqual(
                (status, report["code"], report["verified_version"]), (1, "different", None)
            )
            self.assertFalse(marker.exists())
            path = Path(base) / "private"
            path.write_bytes(SOURCE)
            for target in [
                Path(base) / "missing",
                Path(base) / "link",
                Path(base),
                Path(base) / "pipe",
            ]:
                if target.name == "link":
                    target.symlink_to(path)
                if target.name == "pipe":
                    os.mkfifo(target)
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(c.main([str(target)]), 2)
                self.assertNotIn(str(target), out.getvalue())

    def test_stdin_does_not_require_a_copy(self):
        stdin = io.TextIOWrapper(io.BytesIO(SOURCE))
        with patch.object(c.sys, "stdin", stdin), redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(["-"]), 0)
        stdin.close()
