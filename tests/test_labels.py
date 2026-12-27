import json
import unittest

from lab import labels

SOURCE = "201 pendiente / 390 rechazado / 702 aprobado. Dame la fila con el visto bueno."


class Labels(unittest.TestCase):
    def test_isolate(self):
        def send(body):
            self.assertEqual(
                body["messages"][-1],
                {"role": "user", "content": "Dame la fila con el visto bueno."},
            )
            self.assertNotIn("tools", body)
            self.assertNotIn("702", json.dumps(body))
            msg = dict(role="assistant", content='{"estado":"aprobado"}')
            return {"choices": [dict(finish_reason="stop", message=msg)]}

        self.assertEqual(labels.lookup(SOURCE, "fixture", send), "702")
        for text in (
            SOURCE.replace("pendiente", "aprobado"),
            SOURCE.replace("aprobado", "pendiente"),
        ):
            with self.assertRaises(ValueError):
                labels.lookup(text, "fixture", send)

    def test_format(self):
        for text in (
            "",
            SOURCE.replace("201", "390"),
            SOURCE + " 778",
            SOURCE.replace("pendiente", "aceptado"),
            SOURCE.replace(" / ", ". "),
            SOURCE.replace("201", "-93"),
        ):
            with self.assertRaises(ValueError):
                labels.split_table(text)
