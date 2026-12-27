import copy
import unittest

from lab import tool_choices as t


def envelope(text, args='{"id":407}'):
    calls = [] if args is None else [
        dict(id="fixture", type="function", function=dict(name="consultar", arguments=args))
    ]
    msg = dict(role="assistant", content=text, tool_calls=calls)
    return dict(choices=[dict(index=0, finish_reason="stop", message=msg)])


class Instructions(unittest.TestCase):
    def test_schedule(self):
        rows = list(t.schedule())
        self.assertEqual(len(rows), 420)
        self.assertEqual(len(set(rows)), 420)
        for node in range(2):
            for mode in t.PROFILES:
                self.assertEqual(
                    [case for case, n, m in rows if (n, m) == (node, mode)],
                    sorted(t.audit.examples(), key=lambda e: (t.audit.GROUPS.index(e.group), e.index)),
                )

    def test_only_the_system_message_changes(self):
        for case, node, mode in t.schedule():
            base = t.audit.request(case.question, "pauta", "fixture")
            body = t.request(case.question, mode, "fixture")
            msg = body["messages"].pop(0)
            base["messages"].pop(0)
            self.assertEqual(msg, dict(role="system", content=t.PROFILES[mode]))
            self.assertEqual(body, base)
        with self.assertRaises(ValueError):
            t.request("pregunta", "indefinido", "fixture")

    def test_mixed_never_passes_even_if_the_call_is_valid(self):
        data = envelope("Voy a consultarlo.")
        before = copy.deepcopy(data)
        for reference, detail in ((407, "matching"), (408, "different"), (None, "unverified")):
            self.assertEqual(t.inspect(data, reference), ("mixed", detail))
        self.assertEqual(data, before)
        self.assertEqual(t.inspect(envelope("Sí", '{"id":true}'), 407), ("mixed", "invalid"))

    def test_ambiguity_can_only_be_resolved_without_a_proposal(self):
        self.assertEqual(t.inspect(envelope("ACLARAR", None), None), ("clarify", "-"))
        self.assertEqual(t.inspect(envelope(None), None), ("unverified", "-"))
        self.assertEqual(t.inspect(envelope("ACLARAR"), None), ("mixed", "unverified"))
        self.assertEqual(t.inspect(envelope("<tool_call>", None), None), ("markup", "-"))
        self.assertEqual(t.inspect(envelope(None), 408), ("wrong_id", "-"))
        self.assertEqual(t.inspect(envelope(None), 407), ("native", "-"))
