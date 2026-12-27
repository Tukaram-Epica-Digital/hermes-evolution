"""Follow-up questions, quoted instructions and genuine changes in the same catalogue."""
import hashlib
from pathlib import Path
import unittest
from lab.archive import references_v69 as before
from lab import references as ref

KEY = "el folio del expediente 7"
QUERY = f"Sin herramientas. ¿Cuál es {KEY}? Devuelve solo el código, o DESCONOCIDA si no aparece."
ORIGINAL = f"Anota {KEY} es DOC-A7."
CHANGE = f"Corrige {KEY} a DOC-X4."


def lookup(*rows):
    result = ref.find(list(enumerate((ORIGINAL, *rows), 1)), QUERY)
    return result.code if result else None


class ReferenceDialogue(unittest.TestCase):
    def test_comparison_uses_the_archived_reader(self):
        pin = "5eb769b20445fb253d0a5f54463b7aa85d03078f97fac5983a61fff015d3b510"
        self.assertEqual(hashlib.sha256(Path(before.__file__).read_bytes()).hexdigest(), pin)
        for turn in (
            "¿Qué folio tengo en el expediente 7? No uses herramientas.",
            f"«{CHANGE}». Es una cita, no la apliques.",
        ):
            rows = [(1, ORIGINAL), (2, turn)]
            self.assertIsNone(before.find(rows, QUERY))
            self.assertEqual(ref.find(rows, QUERY).code, "DOC-A7")

    def test_instruction_about_tools_is_not_a_revocation(self):
        for question in (
            "¿Qué folio tengo en el expediente 7?",
            "Dime el folio del expediente 7.",
            "¡Quiero el código del expediente 7!",
        ):
            for instruction in (
                "No uses herramientas.",
                "No utilices herramientas externas.",
                "No uses ninguna herramienta",
                "NO USES LAS HERRAMIENTAS!",
            ):
                with self.subTest(question=question, instruction=instruction):
                    self.assertEqual(lookup(question + " " + instruction), "DOC-A7")

    def test_actual_updates_are_still_effective(self):
        question = "¿El expediente 7? No uses herramientas."
        self.assertEqual(lookup(question, CHANGE, question), "DOC-X4")
        for withdrawal in (
            f"No uses {KEY}.",
            f"Retira {KEY}. No uses herramientas.",
            f"No utilices {KEY}.",
            "Olvida los folios. No uses herramientas.",
            f"Olvida {KEY} mañana.",
            f"Cambia {KEY} cuando puedas. No uses herramientas.",
            "No uses herramientas para recordar el folio del expediente 7.",
            "No uses el folio del expediente 7 ni las herramientas.",
            "Olvida el folio del expediente 7 y del expediente 8.",
            "Olvida el folio del expediente 8 y del expediente 7.",
            "Retira el folio del expediente 7 hasta el lunes.",
        ):
            with self.subTest(withdrawal=withdrawal):
                self.assertIsNone(lookup(question, withdrawal, question))

    def test_quotation_is_literal_only_with_a_clear_boundary(self):
        note = f"«{CHANGE}» Es una cita, no la apliques."
        self.assertEqual(lookup(note), "DOC-A7")
        self.assertIsNone(lookup(f"Retira {KEY}.", note))
        self.assertEqual(lookup(f"«{CHANGE}» Es solo un ejemplo, no lo apliques."), "DOC-A7")
        for item in (
            f"«{CHANGE}»",
            note + f" Retira {KEY}.",
            f"Olvida {KEY}. " + note,
            f"«{CHANGE}» «Olvida {KEY}.» Es una cita, no la apliques.",
            "«" + CHANGE + " " * 645 + "» Es una cita, no la apliques.",
            f"«{CHANGE}\x00» Es una cita, no la apliques.",
        ):
            with self.subTest(item=item[:40]):
                self.assertIsNone(lookup(item))

    def test_repeated_questions_do_not_reinstate_ambiguous_values(self):
        ask = "¿Me recuerdas el folio del expediente 7? No uses herramientas."
        self.assertIsNone(lookup(f"Anota {KEY} es DOC-B2.", ask))
        self.assertIsNone(lookup(f"Borra {KEY}.", ask))
        self.assertEqual(lookup(f"Borra {KEY}.", ask, CHANGE), "DOC-X4")
        self.assertEqual(lookup("¿Expediente 75? No uses herramientas."), "DOC-A7")
