import io
import json
import unittest
from collections import Counter
from contextlib import redirect_stdout
from unittest.mock import patch

from lab import positions as p


def message(data):
    msg = dict(role="assistant", content=json.dumps(data))
    return dict(choices=[dict(index=0, finish_reason="stop", message=msg)])


class Positions(unittest.TestCase):
    def test_schedule(self):
        plan = list(p.schedule())
        keys = {(n, c[0], c[1], node, mode) for n, c, node, mode in plan}
        self.assertEqual(len(plan), len(keys))
        self.assertEqual(len(keys), 4000)
        self.assertEqual(p.check(), 1000)
        self.assertEqual([len(p.bank(n)) for n in p.BANKS], [100] * 10)
        for group in range(10):
            for slot in range(4):
                arms = Counter(
                    (node, mode)
                    for _, _, node, mode in plan[group * 400 + slot : (group + 1) * 400 : 4]
                )
                self.assertEqual(list(arms.values()), [25] * 4)
        self.assertEqual(len(list(p.schedule(["I"], 1, 6))), 12)
        for names, count, limit in (
            (["Q"], 1, 1),
            (["I", "I"], 2, 4),
            (["I"], 3, 1),
            (["J"], 2, 101),
        ):
            with self.assertRaises(ValueError):
                list(p.schedule(names, count, limit))

    def test_reference_fields(self):
        for name in p.BANKS:
            refs = p.references(name)
            for case in p.bank(name):
                k, i, text, _ = case
                if k not in ("nvme", "inventario"):
                    continue
                key = refs[k, i]
                if k == "nvme":
                    values = dict(orden=key)
                    reading = p.readings.delta(p.readings.parse(text), key)
                    actual = dict(
                        archivo=reading["archivo"],
                        lectura_final=reading["final"],
                        leido_ahora=reading["muestra"],
                    )
                else:
                    values = dict(orden=key[0], medida=key[1])
                    st = p.inventory.parse(text)
                    data = p.inventory.values(st, *key)
                    actual = {
                        label: data[label]
                        for label in ("inicial", "salidas", "reservadas", "medida")
                    }
                for mode, decision in zip(p.MODES, (actual, values), strict=True):
                    with self.subTest(bank=name, kind=k, i=i, mode=mode):
                        result = p.evaluate(
                            name, case, mode, "fixture", lambda body, d=decision: message(d)
                        )
                        self.assertTrue(result["ok"])
                        self.assertEqual(result["calls"], 1)
                        self.assertEqual(result["changed"], mode == "positions")

    def test_equal_totals_do_not_credit_a_different_measure(self):
        item = next(case for case in p.bank("E") if case[0] == "inventario")
        order, unit = p.references("E")[item[:2]]
        bad = "disponible" if unit == "fisico" else "fisico"
        # Fixture with no reservations. Either total is identical, the requested measure is not.
        text = "Al abrir había 60 piezas. Llegaron 2 cajas de 10. Se devolvieron 5 al proveedor y se reservan 0. Cuenta todo."
        trial = (item[0], item[1], text, "75")
        row = p.evaluate(
            "E", trial, "positions", "fixture", lambda _: message(dict(orden=order, medida=bad))
        )
        self.assertTrue(row["number"])
        self.assertFalse(row["ok"])
        self.assertEqual(row["error"], "coincidence")

    def test_identical_non_specialized_body(self):
        for name in ("I", "J", "E"):
            case = next(c for c in p.bank(name) if c[0] == "tool")
            bodies = []

            def run(body, captured=bodies):
                captured.append(body)
                return message({})

            for mode in p.MODES:
                row = p.evaluate(name, case, mode, "fixture", run)
                self.assertFalse(row["ok"])
                self.assertEqual(row["reads"], 0)
            self.assertEqual(bodies[0], bodies[1])

    def test_offline(self):
        with (
            patch.object(p, "LocalEngine", side_effect=AssertionError),
            redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(p.main([]), 0)
        metadata = json.loads(out.getvalue())
        self.assertFalse(metadata["ejecutar"])
        self.assertEqual(metadata["huella"], p.fingerprint())
