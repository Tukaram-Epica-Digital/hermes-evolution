import unittest
from unittest.mock import patch

import evolution as e


class Routes(unittest.TestCase):
    def test_primary(self):
        def probe(port, path):
            self.assertEqual(port, 1)
            return {"status": "ok", "data": [{"id": "a"}]}

        self.assertEqual(e.choose([1, 2], "a", probe), 1)

    def test_wrong_model(self):
        def probe(port, path):
            return {"status": "ok", "data": [{"id": str(port)}]}

        self.assertEqual(e.choose([1, 2], "2", probe), 2)

    def test_unavailable(self):
        def probe(port, path):
            raise TimeoutError()

        with self.assertRaises(RuntimeError):
            e.choose([1, 2], "a", probe)

    def test_incomplete(self):
        with (
            patch.object(
                e, "request", return_value={"choices": [{"finish_reason": "length"}]}
            ),
            self.assertRaises(RuntimeError),
        ):
            e.complete(1, "a", "prueba")

    def test_no_retry_after_dispatch(self):
        with patch.object(e, "request", side_effect=TimeoutError()) as send:
            with self.assertRaises(TimeoutError):
                e.complete(1, "a", "prueba")
            send.assert_called_once()

    def test_no_implicit_success(self):
        with self.assertRaises(RuntimeError):
            e.choose([1], "a", lambda *_: {"status": "loading"})
