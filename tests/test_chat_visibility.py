import itertools
import unittest

from integrations.chat_visibility import EMPTY, NOTICE, ChatContent, use_chat_guard, visible_answer


def splits(s):
    yield [s]
    yield list(s)
    for i in range(len(s) + 1):
        yield [s[:i], "", s[i:]]


def run(parts):
    gate = ChatContent()
    shown = [gate.feed(x) for x in parts]
    shown.append(gate.finish())
    return "".join(shown)


class ChatVisibilityTests(unittest.TestCase):
    def test_fragmented_envelopes(self):
        for head in (
            "<tool_call> <function=demo>",
            "\ufeff<TOOL_CALL > <function =demo>",
            "<tool_ca\u200bll>\n<parameter=demo>",
            "&lt;tool_call&gt; &lt;function=demo&gt;",
            "<function=demo>",
            "<parameter = demo>",
            '<tool_call>{"name":"demo"}',
        ):
            body = head + "OBSERVABLE</function></tool_call>"
            for parts in splits(body):
                with self.subTest(head=head, first=len(parts[0])):
                    self.assertEqual(run(parts).strip("\ufeff"), NOTICE)
            for pre in ("Una idea. ", "Resultado\n  "):
                self.assertEqual(run(list(pre + body)).strip("\ufeff"), pre + "\n\n" + NOTICE
                                 if not head.startswith("\ufeff") else pre + "\ufeff\n\n" + NOTICE)

    def test_prose_and_code(self):
        tick = chr(96)
        line = "<tool_call> <function=demo> ejemplo </function> </tool_call>"
        for s in (
            "Te envío el plano. A < B y x > 0. Ana & Luis.",
            "La etiqueta <tool_call> se cita en la guía.",
            "Lista de títulos\n<em>Rojo</em> &amp; azul",
            "Necesitamos el parámetro <parameterName>.",
            "Compara A <= B, C >= 2. \nMultiplica 3 * 4",
            '{"mensaje":"La etiqueta <tool_call> es literal"}',
            "Un enlace [campo](https://example.invalid/a?x=1&y=2)",
            "10 <",
            "Fin &lt;",
            "A ~ B y otros ~~casos~~.",
            "Muestra " + tick + line + tick + " en la documentación.",
            tick * 2 + line + tick * 2,
            "Ejemplo\n" + tick * 3 + "xml\n" + line + "\n" + tick * 3 + "\nFin.",
            "  ~~~xml\r\n" + line + "\r\n  ~~~",
            tick * 4 + "\n" + tick * 3 + "\n" + line + "\n" + tick * 4,
        ):
            with self.subTest(s=s[:25]):
                self.assertEqual(visible_answer(s), s)
                for parts in splits(s):
                    self.assertEqual(run(parts), s)

    def test_truncation_and_bound(self):
        for s in ("<tool_ca", "<function", "<parameter", "&lt;tool_call", "<tool_call" + " " * 130):
            self.assertEqual(visible_answer(s), NOTICE)
        gate = ChatContent()
        self.assertEqual(gate.feed("Hola"), "Hola")
        self.assertEqual(gate.feed("<tool_call"), "")
        self.assertEqual(gate.feed(" " * 100000), "")
        self.assertTrue(gate.blocked)
        self.assertEqual(gate.feed("nada más"), "")
        self.assertEqual(gate.finish(), "\n\n" + NOTICE)
        self.assertEqual(gate.finish(), "")
        with self.assertRaises(ValueError):
            gate.feed("otro turno")

    def test_event_separation(self):
        gate = ChatContent()
        with self.assertRaises(ValueError):
            gate.feed({"role": "tool"})
        a, b = ChatContent(), ChatContent()
        chunks = ("<tool", "_call>", "privado")
        shown = []
        for x, y in itertools.zip_longest(chunks, ["Per", "fec", "to"]):
            self.assertEqual(a.feed(x), "")
            shown.append(b.feed(y))
        self.assertEqual("".join(shown) + b.finish(), "Perfecto")
        self.assertEqual(a.finish(), NOTICE)
        self.assertEqual(visible_answer(""), "")
        self.assertEqual(visible_answer("", explain_empty=True), EMPTY)

    def test_resume_only_on_native_completion(self):
        for text in ("Lectura disponible.", "La herramienta falló.", "Solicitud denegada."):
            gate = ChatContent()
            self.assertEqual(gate.feed("<tool_call>propuesta</tool_call>"), "")
            self.assertEqual(gate.feed('{"status":"completed"}'), "")
            self.assertEqual(gate.feed("No hay evento."), "")
            self.assertTrue(gate.tool_completed())
            self.assertEqual(gate.feed(text), text)
            self.assertFalse(gate.tool_completed())
            self.assertEqual(gate.finish(), "")
        gate = ChatContent()
        self.assertEqual(gate.feed("<tool_call>"), "")
        gate.tool_completed()
        self.assertEqual(gate.feed("\n"), "\n")
        self.assertEqual(gate.finish(), NOTICE)

    def test_scope_and_multiple_rounds(self):
        for sid in ("", " ", "owui-" + 32 * "ef"):
            self.assertTrue(use_chat_guard(sid))
        for sid in ("unknown", "owui-short", "cli", "other-profile", None):
            self.assertFalse(use_chat_guard(sid))
        gate = ChatContent()
        for _ in range(3):
            self.assertEqual(gate.feed("<tool_call>"), "")
            self.assertTrue(gate.tool_completed())
        self.assertEqual(gate.feed("<function="), "")
        self.assertEqual(gate.finish(), NOTICE)
        with self.assertRaises(ValueError):
            gate.tool_completed()

    def test_after_fence(self):
        s = "~~~xml\n<tool_call>\n~~~\n"
        self.assertEqual(run(list(s + "<tool_call>privado")), s + "\n\n" + NOTICE)
        self.assertEqual(run(list("R&D: <tool_call> <function=x>privado")), "R&D: \n\n" + NOTICE)
        self.assertEqual(run(list("1 < 3 <function=x>privado")), "1 < 3 \n\n" + NOTICE)
