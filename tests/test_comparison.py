"""The offline dashboard must stay deterministic, self-contained and traceable to the CSVs."""

import collections
import unittest
from html.parser import HTMLParser

from scripts import comparison as c


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = collections.Counter()
        self.ids = []
        self.inputs = {}
        self.labels = []
        self.by_group = collections.Counter()
        self.resources = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.tags[tag] += 1
        if "id" in values:
            self.ids.append(values["id"])
        if tag == "input":
            self.inputs[values["id"]] = values["type"]
            self.by_group[values["name"]] += int("checked" in values)
        if tag == "label":
            self.labels.append(values["for"])
        for attr, value in attrs:
            if attr in ("src", "href", "action", "poster", "srcset") or attr.startswith("on"):
                self.resources.append((attr, value))


class Reports(unittest.TestCase):
    def test_exact_frozen_csv_and_interactive_coverage(self):
        page = c.render()
        self.assertEqual(page.encode(), c.OUT.read_bytes())
        parser = Markup()
        parser.feed(page)
        parser.close()
        self.assertEqual(parser.tags["script"], 0)
        self.assertEqual(parser.resources, [("href", "data:,")])
        self.assertNotIn("url(", page.lower())
        self.assertNotIn("@import", page.lower())
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertEqual(sorted(parser.inputs), sorted(parser.labels))
        self.assertEqual(set(parser.inputs.values()), {"radio"})
        self.assertEqual(set(parser.by_group.values()), {1})
        self.assertEqual(len(parser.by_group), len(c.TRIALS) + 1)
        self.assertEqual(parser.tags["details"], sum(2 * len(t.banks) for t in c.TRIALS))
        self.assertEqual(
            parser.tags["article"], parser.tags["details"] + sum(len(t.methods) for t in c.TRIALS)
        )

    def test_group_cost_uses_all_seconds_and_total_successes(self):
        summary = c.totals(
            {
                ("X", "A", "control"): (1, 0, 100, 0, 0.2, 0.4, 23.0),
                ("X", "B", "control"): (77, 6, 110, 0, 0.3, 1.9, 55.0),
            },
            "control",
        )
        self.assertIn("1,000", summary)
        self.assertEqual(c.num(1234.125, 3), "1.234,125")
        self.assertEqual(c.measures((0, 0, 100, 1, 1.0, 2.0, 3.0))[-1], None)
        for hits, tools, errors, expected in [
            (93, 10, 0, False),
            (99, 9, 0, False),
            (94, 10, 1, False),
            (94, 10, 0, True),
        ]:
            self.assertEqual(c.qualifies((hits, tools, 100, errors, 0.5, 1.0, 60.0)), expected)
