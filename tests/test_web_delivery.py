import copy
import json
import subprocess
import sys
import unittest

from lab import web_delivery as web


def sample():
    question = {"id": "p", "role": "user", "content": "A-17\nB-49"}
    reply = {
        "id": "r",
        "role": "assistant",
        "parentId": "p",
        "content": "A-17",
        "done": True,
    }
    return {
        "expect": {
            "parentId": "p",
            "prompt": question["content"],
            "answer": reply["content"],
        },
        "chat": {
            "history": {"messages": {"p": question, "r": reply}, "currentId": "r"}
        },
    }


def raw(record):
    return json.dumps(record).encode()


def messages(item):
    return item["chat"]["history"]["messages"]


def invoke(data):
    return subprocess.run(
        [sys.executable, "-B", "-m", "lab.web_delivery"],
        input=data,
        capture_output=True,
        timeout=10,
    )


class Delivery(unittest.TestCase):
    def test_committed(self):
        r = web.audit(raw(sample()))
        self.assertTrue(r["ok"] and r["done"] and r["same_turn"])
        self.assertFalse(
            r["markdown_breaks"] or r["screen_checked"] or r["reload_checked"]
        )

    def test_out_of_order_branches(self):
        x = sample()
        messages(x)["old"] = {**messages(x)["r"], "id": "old", "content": "A-18"}
        x.update(
            reload=copy.deepcopy(x["chat"]), screen="A-17", busy=False, pending=False
        )
        r = web.inspect(x)
        self.assertTrue(r["ok"] and r["screen_checked"] and r["reload_checked"])

    def test_single_markdown_variant(self):
        x = sample()
        messages(x)["p"]["content"] = "A-17  \nB-49"
        result = web.audit(b"\xef\xbb\xbf" + raw(x))
        self.assertTrue(result["ok"] and result["markdown_breaks"])

    def test_significant_space_and_reference(self):
        for prompt in ("A-17 \nB-49", "A-17 B-49", "A-17\nB-94", "A-17\n B-49"):
            x = sample()
            messages(x)["p"]["content"] = prompt
            self.assertEqual(web.inspect(x)["issues"], ["other_turn"])

    def test_same_question_sent_again(self):
        x = sample()
        x["expect"]["parentId"] = "other"
        self.assertEqual(web.inspect(x)["issues"], ["other_turn"])

    def test_stream_pause_is_not_commit(self):
        for value in (False, None, 1, "true"):
            x = sample()
            messages(x)["r"]["done"] = value
            self.assertEqual(web.inspect(x)["issues"], ["incomplete"])
        x = sample()
        del messages(x)["r"]["done"]
        self.assertFalse(web.inspect(x)["done"])

    def test_pending_or_busy(self):
        x = {**sample(), "pending": True, "busy": True}
        self.assertEqual(web.inspect(x)["issues"], ["pending_approval", "incomplete"])

    def test_empty_or_error(self):
        x = sample()
        messages(x)["r"].update(error="diagnostic", content=" \n ")
        self.assertEqual(web.inspect(x)["issues"], ["error", "empty"])

    def test_mismatch_and_markup(self):
        for item in ("<tool_call>", "&lt;function=run&gt;", "texto <parameter=code>"):
            x = sample()
            messages(x)["r"]["content"] = item
            self.assertEqual(web.inspect(x)["issues"], ["different_answer", "markup"])

    def test_visible_mismatch(self):
        x = {**sample(), "screen": "A-17\n"}
        self.assertEqual(web.inspect(x)["issues"], ["different_screen"])
        x["screen"] = "<tool_call>"
        self.assertEqual(web.inspect(x)["issues"], ["different_screen", "markup"])

    def test_reload_checks_ids_even_if_text_matches(self):
        x = sample()
        x["reload"] = copy.deepcopy(x["chat"])
        hist = x["reload"]["history"]
        hist["currentId"] = "s"
        hist["messages"]["s"] = {**messages(x)["r"], "id": "s"}
        self.assertEqual(web.inspect(x)["issues"], ["other_branch"])

    def test_reload_checks_status_and_content(self):
        for fields in ({"content": "A-18"}, {"done": False}, {"error": True}):
            x = sample()
            x["reload"] = copy.deepcopy(x["chat"])
            x["reload"]["history"]["messages"]["r"].update(fields)
            self.assertEqual(web.inspect(x)["issues"], ["changed_after_reload"])

    def test_malformed_links_and_roles(self):
        for fields in (
            {"parentId": "r"},
            {"parentId": "?"},
            {"id": "s"},
            {"role": "tool"},
        ):
            x = sample()
            messages(x)["r"].update(fields)
            with self.assertRaises(ValueError):
                web.inspect(x)
        x = sample()
        messages(x)["p"]["role"] = "system"
        with self.assertRaises(ValueError):
            web.inspect(x)

    def test_reject_ambiguous_envelopes(self):
        for invalid in (
            {**sample(), "pending": "false"},
            {**sample(), "busy": 1},
            {**sample(), "reload": None},
            {**sample(), "screen": []},
            {**sample(), "unexpected": True},
            {**sample(), "expect": {}},
        ):
            with self.assertRaises(ValueError):
                web.audit(raw(invalid))
        for value in (
            b'{"chat":1,"chat":2}',
            b'{"chat":NaN}',
            b"\xff",
            b" " * (web.LIMIT + 1),
        ):
            with self.assertRaises(ValueError):
                web.audit(value)

    def test_cli_status_and_privacy(self):
        x = sample()
        messages(x)["r"]["content"] = "sensitive-output"
        for code, data in (
            (0, raw(sample())),
            (1, raw(x)),
            (2, b"private-parse-error"),
        ):
            p = invoke(data)
            self.assertEqual(p.returncode, code)
            self.assertEqual(json.loads(p.stdout)["ok"], code == 0)
            self.assertEqual(p.stderr, b"")
            self.assertNotIn(b"sensitive-output", p.stdout)
            self.assertNotIn(b"private-parse-error", p.stdout)
            self.assertNotIn(b"A-17", p.stdout)


if __name__ == "__main__":
    unittest.main()
