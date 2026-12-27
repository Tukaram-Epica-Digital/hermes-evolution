"""The offline function inspector pins its own code and never embeds a Pipe or endpoints."""

import re
import unittest
from unittest.mock import patch

from scripts import pipe_card as c


class Document(unittest.TestCase):
    def setUp(self):
        self.html = c.OUTPUT.read_text(encoding="utf-8")

    def test_self_contained_and_deterministic(self):
        self.assertEqual(c.render(), c.OUTPUT.read_bytes())
        self.assertLess(len(self.html), 22000)
        for tag in ("script", "style"):
            pieces = re.findall(rf"<{tag}>(.*?)</{tag}>", self.html, re.S)
            self.assertEqual(len(pieces), 1)
            self.assertIn(f"{tag}-src 'sha256-{c.digest(pieces[0])}'", self.html)
        for key in ["default-src", "connect-src", "form-action", "base-uri", "object-src"]:
            self.assertIn(key + " 'none'", self.html)
        self.assertIn("location.protocol !== 'file:'", self.html)
        self.assertIn("window.self !== window.top", self.html)
        self.assertEqual(self.html.count('type="file"'), 1)
        self.assertIn("crypto.subtle.digest('SHA-256'", self.html)
        self.assertNotRegex(
            self.html,
            r"(?i)\b(?:https?:|src\s*=|on[a-z]+=|url\(|@import|eval\(|fetch\(|localStorage|sessionStorage|innerHTML|XMLHttpRequest|new Function\b|sendBeacon\()",
        )

    def test_three_known_digests_without_function_source(self):
        self.assertEqual(set(c.COPIES.values()), {"1.4.0", "1.4.1", "1.5.0"})
        for fingerprint in c.COPIES:
            self.assertEqual(self.html.count(fingerprint), 1)
            self.assertRegex(fingerprint, "^[a-f0-9]{64}$")
        self.assertNotIn("class Pipe", self.html)
        self.assertNotIn("__KNOWN_PIPES__", self.html)
        with patch.object(c.check_pipe, "EXPECTED", "0" * 64), self.assertRaises(ValueError):
            c.render()

    def test_access_by_labels_and_keyboard(self):
        self.assertIn('for="key"', self.html)
        self.assertIn('id="key"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn('id="pick" disabled', self.html)
        self.assertIn('id="reset" disabled', self.html)
        self.assertIn(":focus-visible", self.html)
        self.assertNotIn('tabindex="-1"', self.html)
        self.assertIn("source.value = ''", self.html)
        self.assertIn("ticket === revision", self.html)
