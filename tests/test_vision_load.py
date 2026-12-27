import base64
import csv
import hashlib
import io
import unittest

from scripts import vision_load as v


class VisionTrace(unittest.TestCase):
    def test_numeric(self):
        rows = v.read(v.DATA.read_bytes())
        self.assertEqual(len(rows), 962)
        self.assertEqual([i for i, row in enumerate(rows) if row[4]], [105, 144])
        self.assertEqual(len([r for r in rows if r[3] and r[10] > 0]), 5)
        self.assertEqual(rows[760][6:10], [262144, 230684, 17692, 210944])
        self.assertEqual(rows[951][8] + rows[951][9], 262048)
        self.assertEqual(rows[-1][7], 262062)
        self.assertLess(rows[155][7], 32768)
        self.assertGreater(rows[156][7], 32768)
        self.assertLess(rows[354][7], 131072)
        self.assertGreaterEqual(rows[355][7], 131072)
        self.assertEqual(set(r[1] for r in rows), {24788})
        self.assertEqual(rows[0][0], 0)
        self.assertGreater(rows[-1][0], 480_000_000)

    def test_standalone(self):
        data = v.page()
        self.assertEqual(data.encode(), v.PAGE.read_bytes())
        raw = data.split("<script>")[1].split("</script>")[0]
        self.assertEqual(data.count("<script>"), 1)
        self.assertNotIn("fetch(", raw)
        self.assertNotIn("import ", raw)
        self.assertNotIn("export ", raw)
        self.assertEqual(raw.count("function setupCapacityBoard("), 1)
        self.assertIn("capacity / 256", raw)
        self.assertNotIn("https:", data)
        self.assertNotIn("__SAMPLES__", raw)
        sha = base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + sha + "'", data)

    def test_invalid(self):
        data = v.DATA.read_bytes()
        for corrupt in (
            data[:-100],
            data.replace(b"24788", b"65536", 1),
            data.replace(b"2388", b"-1", 1),
            data.replace(b"2388", b"NaN", 1),
            data.replace(b"2388", b"</script>", 1),
            data.replace(b"262144", b"32768", 1),
        ):
            with self.assertRaises(ValueError):
                v.read(corrupt)
        rows = csv.reader(io.StringIO(data.decode()))
        self.assertEqual(next(rows), v.FIELDS)
        self.assertEqual(sum(bool(r[11]) for r in rows), 960)
