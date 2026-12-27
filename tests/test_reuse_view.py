import base64
import csv
import hashlib
import io
import unittest
from unittest import mock

from scripts import reuse_view as v


class ReuseTest(unittest.TestCase):
    def test_summary(self):
        rows = v.parse(v.DATA.read_bytes())
        self.assertEqual(len(rows), 3)
        self.assertEqual([len(a) for a in rows], [5, 5, 5])
        self.assertEqual([rows[i][0]["input_tokens"] for i in [0, 2]], [262048, 35584])
        for group in rows:
            self.assertEqual(group[0]["input_tokens"], group[1]["input_tokens"])
            self.assertEqual(group[2]["input_tokens"], group[4]["input_tokens"])
            for r in group:
                self.assertEqual(r["cached"] + r["new"], r["input_tokens"])
                self.assertGreaterEqual(r["total_us"], r["first_us"])
                self.assertLessEqual(r["input_tokens"] + r["reserve"], r["capacity"])
                self.assertLessEqual(r["correct"], r["stopped"])

    def test_measured_transition(self):
        groups = v.parse(v.DATA.read_bytes())
        self.assertEqual(
            [[r["correct"] for r in g] for g in groups], [[0, 0, 0, 1, 0], [1, 1, 0, 1, 0], [1] * 5]
        )
        self.assertEqual([g[1]["new"] for g in groups], [1, 1, 1])
        self.assertEqual([g[4]["cached"] for g in groups], [3, 3, 35551])
        self.assertEqual([g[4]["new"] for g in groups], [262013, 130436, 1])
        self.assertEqual([g[4]["first_us"] for g in groups], [411415313, 112917783, 350058])
        self.assertEqual([g[3].get("state_mib") for g in groups], [19580.809, 9754.796, None])
        self.assertEqual(
            [(i, j) for i, g in enumerate(groups) for j, r in enumerate(g) if not r["stopped"]],
            [(1, 2), (1, 4)],
        )

    def test_reject(self):
        rows = list(csv.reader(io.StringIO(v.DATA.read_text())))
        for a, b, x in (
            (0, 0, "code"),
            (1, 0, "medio"),
            (2, 1, "leer"),
            (1, 2, "1"),
            (1, 3, "-1"),
            (1, 4, "999999"),
            (3, 5, "0"),
            (1, 6, "97"),
            (4, 6, "96"),
            (5, 7, "32768"),
            (6, 8, "0"),
            (8, 9, "0"),
            (9, 10, "2"),
            (11, 11, "2"),
            (10, 12, "1.000"),
            (12, 13, "8192.00"),
            (4, 4, "</script>"),
            (9, 2, "00"),
            (5, 9, "NaN"),
            (1, 8, "1.0"),
            (3, 12, "1e10"),
        ):
            with self.subTest(row=a, column=b, value=x):
                bad = [r[:] for r in rows]
                bad[a][b] = x
                with self.assertRaises(ValueError):
                    v.parse(b"\n".join(",".join(row).encode() for row in bad))
        data = v.DATA.read_bytes()
        for bad in [data[:-95], data + b"extra\n", b""]:
            with self.assertRaises(ValueError):
                v.parse(bad)
        with mock.patch.object(v, "SHA", "0" * 64), self.assertRaises(ValueError):
            v.page()
        with mock.patch.object(v, "TRIAL", "0" * 64), self.assertRaises(ValueError):
            v.page()

    def test_device_samples(self):
        series = v.parse(v.DATA.read_bytes())[0]
        raw = v.TAPE.read_bytes()
        trace = v.read_tape(raw, series)
        rows = trace["rows"]
        points = trace["points"]
        self.assertEqual(len(rows), 1652)
        self.assertEqual(points, [811, 818, 823, 825, 826, 1647])
        self.assertEqual(sum(r[5] for r in rows), 1648)
        self.assertEqual([r[9] for r in rows], [24788] * 826 + [24790] * 826)
        self.assertEqual(len(points), 6)
        self.assertEqual(len(set(points)), 6)
        self.assertEqual(points, sorted(points))
        start, repeat, center, image, again, end = [rows[i] for i in points]
        self.assertEqual(start[1], 262048)
        self.assertEqual(repeat[2], series[1]["cached"])
        self.assertEqual(center[2], series[2]["cached"])
        self.assertEqual(image[1], series[3]["input_tokens"])
        self.assertEqual(again[2], series[4]["cached"])
        self.assertGreaterEqual(end[1], series[4]["input_tokens"])
        self.assertTrue(any(r[10] is None for r in rows))
        self.assertTrue(any(r[10] and r[4] and r[5] for r in rows))
        self.assertEqual(rows[0][0], 0)
        self.assertTrue(
            all(0 < b[0] - a[0] < 1600 for a, b in zip(rows[:-1], rows[1:], strict=True))
        )
        with mock.patch.object(v, "CAPTURE", "0" * 64), self.assertRaises(ValueError):
            v.page()
        for bad in [
            raw[:400],
            raw + raw.splitlines()[-1],
            raw.replace(b"ms,", b"ns,", 1),
            raw.replace(b"24788", b"32768", 1),
        ]:
            with self.assertRaises(ValueError):
                v.read_tape(bad, series)
        lines = raw.splitlines()
        for i, k, data in [
            (1, 0, b"1"),
            (2, 0, b"0"),
            (8, 1, b"300000"),
            (9, 2, b"-1"),
            (30, 5, b"2"),
            (36, 6, b"101"),
            (40, 8, b"NaN"),
            (1, 11, b"10000"),
        ]:
            fields = lines[i].split(b",")
            fields[k] = data
            with self.subTest(row=i, key=k), self.assertRaises(ValueError):
                v.read_tape(b"\n".join([*lines[:i], b",".join(fields), *lines[i + 1 :]]), series)
        mismatched = list(series)
        mismatched[1] = dict(series[1], cached=0)
        with self.assertRaises(ValueError):
            v.read_tape(raw, mismatched)

    def test_page(self):
        html = v.page()
        self.assertEqual(html.encode(), v.PAGE.read_bytes())
        self.assertEqual(html.count("<script>"), 1)
        js = html.split("<script>")[1].split("</script>")[0]
        self.assertEqual(js.count("function setupCapacityBoard("), 1)
        self.assertEqual(js.count("function mountReuseStudy("), 1)
        for word in (
            "<iframe",
            "<img",
            "fetch(",
            "http:",
            "https:",
            "__STYLES__",
            "__MEASURES__",
            "__TAPE__",
            "import ",
            "export ",
        ):
            self.assertNotIn(word, html)
        digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        self.assertIn("default-src 'none'", html)
