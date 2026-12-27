import json
import tempfile
import unittest
from pathlib import Path
import edition


class Editions(unittest.TestCase):
    def test_external_only(self):
        with self.assertRaises(ValueError):
            edition.load_profile(edition.ROOT / "README.md")

    def test_permissions_and_credentials(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profile"
            conf = dict(version=1, engines=[dict(url="http://localhost", model="demo")])
            path.write_text(json.dumps(conf))
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                edition.load_profile(path)
            path.chmod(0o600)
            self.assertEqual(edition.load_profile(path), conf)
            conf["engines"][0]["url"] = "http://guest@localhost"
            path.write_text(json.dumps(conf))
            with self.assertRaises(ValueError):
                edition.load_profile(path)
