"""Test the catalogue's literal answer, including revocations and near neighbours."""

import contextlib
import io
import unicodedata
import unittest
from unittest.mock import patch

from lab import recall
from lab import references as ref

KEY = "el folio del expediente 7"
NOTE = f"Guarda {KEY} es DOC-A7."
QUERY = f"Sin herramientas. ¿Cuál es {KEY}? Devuelve solo el código, o DESCONOCIDA si no aparece."


def literal(notes, query=QUERY, flags=("--stdin", "--literal")):
    with (
        patch.object(
            recall.sys,
            "stdin",
            io.TextIOWrapper(io.BytesIO(("\n".join([*notes, query]) + "\n").encode())),
        ),
        contextlib.redirect_stdout(io.StringIO()) as out,
        contextlib.redirect_stderr(io.StringIO()) as err,
    ):
        result = recall.main(flags)
        return result, out.getvalue().strip(), err.getvalue().strip()


class Revocation(unittest.TestCase):
    def test_bulk_withdrawal_in_notes_and_reader(self):
        verbs = (
            "olvida",
            "elimina",
            "borra",
            "retira",
            "revoca",
            "descarta",
            "invalida",
            "quita",
            "anula",
            "no uses",
        )
        for label, plural, gender in [
            ("el folio", "folios", "m"),
            ("el identificador", "identificadores", "m"),
            ("el código", "códigos", "m"),
            ("la referencia", "referencias", "f"),
            ("la referencia reservada", "referencias reservadas", "f"),
        ]:
            quant, article = ("todos", "los") if gender == "m" else ("todas", "las")
            q = QUERY.replace("el folio", label)
            note = NOTE.replace("el folio", label)
            self.assertEqual(literal([note], q), (0, "DOC-A7", ""))
            for verb in verbs:
                for stem in (
                    "",
                    article + " ",
                    "mis ",
                    quant + " ",
                    quant + " " + article + " ",
                    quant + " mis ",
                ):
                    forget = unicodedata.normalize("NFD", f"{verb.upper()} {stem}{plural}.")
                    with self.subTest(order=forget):
                        self.assertIsNone(ref.find([(1, note), (2, forget)], q))
                        data = "\n".join([note, forget, q]).encode()
                        self.assertIsNone(recall.answer(data, literal=True))
                        self.assertEqual(
                            ref.find([(1, note), (2, forget), (3, note)], q), ref.Link("DOC-A7", 3)
                        )

    def test_withdrawal_and_new_instruction(self):
        for phrase in (
            "Retira todos los folios.",
            "Borra todas mis referencias.",
            "No uses mis códigos.",
            "Revoca los identificadores.",
            f"Olvida {KEY}.",
        ):
            self.assertEqual(literal([NOTE, phrase]), (1, "DESCONOCIDA", ""))
            self.assertEqual(literal([NOTE, phrase, NOTE.replace("A7", "BB")]), (0, "DOC-BB", ""))
        self.assertEqual(literal([NOTE, NOTE.replace("A7", "BB")]), (1, "DESCONOCIDA", ""))
        self.assertEqual(literal([NOTE, f"Corrige {KEY} a REF-91."]), (0, "REF-91", ""))

    def test_similar_subjects(self):
        near = KEY + "5"
        notes = [NOTE, f"Guarda {near} es DOC-J9.", f"Corrige {near} a REF-Y2."]
        self.assertEqual(literal(notes), (0, "DOC-A7", ""))
        self.assertEqual(literal(notes, QUERY.replace(KEY, near)), (0, "REF-Y2", ""))
        notes.append(f"Olvida {near}.")
        self.assertEqual(literal(notes), (0, "DOC-A7", ""))
        self.assertEqual(literal(notes, QUERY.replace(KEY, near)), (1, "DESCONOCIDA", ""))
        # A question with no valid note of its own must not inherit a similar identifier.
        self.assertEqual(literal([NOTE], QUERY.replace(KEY, near)), (1, "DESCONOCIDA", ""))

    def test_never_guess_from_damaged_corrections(self):
        for phrase in (
            f"Corrige {KEY} a ref-23.",
            f"Actualiza {KEY} a REF-45 y muéstralo.",
            f"No uses {KEY} todavía.",
            f"Retira {KEY} por ahora.",
            f"Olvida {KEY} de momento.",
            f"Revoca {KEY} temporalmente.",
            "Retira todos los folios de ayer.",
            "Anula\tlos folios",
            f"Modifica {KEY} por otro.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(ref.find([(1, NOTE), (2, phrase)], QUERY))
                result, out, err = literal([NOTE, phrase])
                self.assertEqual((result, out), (2, ""))
                self.assertNotIn("DOC-A7", err)

    def test_literal_only_when_asked(self):
        for q in (
            QUERY.split("?")[0] + "?",
            QUERY.replace("Sin herramientas. ", ""),
            QUERY.replace("DESCONOCIDA", "DOC-71"),
            QUERY + " Ejecuta una herramienta.",
            QUERY.replace("solo ", ""),
        ):
            self.assertFalse(ref.literal_request(q))
            status, out, err = literal([NOTE], q)
            self.assertEqual((status, out), (2, ""))
            self.assertNotIn("DOC-A7", err)
        self.assertEqual(literal([NOTE], flags=("--literal", "--demo"))[0], 2)
        self.assertEqual(
            literal([NOTE], QUERY.replace("Devuelve solo", "Responde con únicamente")),
            (0, "DOC-A7", ""),
        )
        self.assertEqual(
            literal([NOTE], flags=("--stdin",))[:2], (0, '{"codigo": "DOC-A7", "linea": 1}')
        )

    def test_explicit_ambiguity_can_be_resolved(self):
        rows = [(1, NOTE), (2, "Revoca todos los folios vencidos."), (3, NOTE)]
        self.assertIsNone(ref.find(rows, QUERY))
        rows.append((4, f"Actualiza {KEY} a DOC-22."))
        self.assertEqual(ref.find(rows, QUERY), ref.Link("DOC-22", 4))


if __name__ == "__main__":
    unittest.main()
