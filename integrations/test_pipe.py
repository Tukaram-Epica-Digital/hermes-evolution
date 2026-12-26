"""Approval policy and retry isolation without running commands."""

import unittest
from unittest.mock import AsyncMock

import httpx
from openwebui_pipe import Pipe


class Controls(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pipe = Pipe()
        self.pipe.valves = Pipe.Valves(API_KEY="test-only")
        self.pipe._cache.clear()
        self.event = dict(run_id="r", request_id="q", command="example", choices=["deny", "once"])
        self.state = dict(
            run_id="r",
            execution_generation=4,
            pending_controls=[dict(kind="approval", prompt_id="q")],
        )
        self.client = AsyncMock()
        self.client.get.return_value = httpx.Response(
            200,
            json=self.state,
            request=httpx.Request("GET", "https://example.invalid"),
        )
        self.client.post.return_value = httpx.Response(200, json=dict(resolved=1))

    async def test_only_explicit_true(self):
        for value, expected in [
            (True, "once"),
            (False, "deny"),
            ("true", "deny"),
            (1, "deny"),
            (None, "deny"),
        ]:
            await self.pipe.approval(self.client, self.event, AsyncMock(return_value=value))
            self.client.post.assert_awaited_with(
                "runs/r/approval",
                json={"choice": expected, "request_id": "q", "execution_generation": 4},
            )

    async def test_dialog_unavailable(self):
        for fn in (None, AsyncMock(side_effect=TimeoutError)):
            await self.pipe.approval(self.client, self.event, fn)
            self.assertEqual(self.client.post.await_args.kwargs["json"]["choice"], "deny")

    async def test_stale(self):
        callback = AsyncMock(return_value=True)
        for patch in [
            dict(request_id=None),
            dict(request_id="other"),
            dict(execution_generation=2),
            dict(run_id="wrong"),
        ]:
            with self.assertRaises(RuntimeError):
                await self.pipe.approval(self.client, self.event | patch, callback)
        self.client.post.assert_not_awaited()
        callback.assert_not_awaited()

    async def test_no_generation(self):
        self.client.get.return_value = httpx.Response(
            200, json={}, request=httpx.Request("GET", "https://example.invalid")
        )
        with self.assertRaises(RuntimeError):
            await self.pipe.approval(self.client, self.event, AsyncMock(return_value=True))
        self.client.post.assert_not_awaited()

    async def test_replay_scoped(self):
        calls = []

        async def send(base, headers, payload, callback):
            calls.append(headers["X-Hermes-Session-Id"])
            yield "ok"

        self.pipe._send = send

        async def ask(user, content="hola"):
            stream = self.pipe.pipe(
                {"messages": [dict(role="user", content=content)]},
                {"id": user},
                dict(chat_id="1", message_id="2"),
            )
            return "".join([x async for x in stream])

        self.assertEqual(await ask("a"), await ask("a"))
        with self.assertRaises(RuntimeError):
            await ask("a", "otra")
        await ask("b")
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(*calls)

    async def test_parallel_controls(self):
        import asyncio

        pending = [dict(kind="approval", prompt_id=k) for k in ("q", "q2")]
        self.client.get.return_value = httpx.Response(
            200,
            json=dict(self.state, pending_controls=pending),
            request=httpx.Request("GET", "https://example.invalid"),
        )
        await asyncio.gather(
            self.pipe.approval(self.client, self.event, AsyncMock(return_value=False)),
            self.pipe.approval(
                self.client, dict(self.event, request_id="q2"), AsyncMock(return_value=True)
            ),
        )
        self.assertEqual(
            {
                (call.kwargs["json"]["request_id"], call.kwargs["json"]["choice"])
                for call in self.client.post.await_args_list
            },
            {("q", "deny"), ("q2", "once")},
        )

    async def test_wrong_ack(self):
        self.client.post.return_value = httpx.Response(
            200, json=dict(resolved=1, prompt_id="another")
        )
        with self.assertRaises(RuntimeError):
            await self.pipe.approval(self.client, self.event, AsyncMock(return_value=False))

    async def test_conflicting_controls(self):
        callback = AsyncMock(return_value=True)
        with self.assertRaises(RuntimeError):
            await self.pipe.approval(self.client, dict(self.event, prompt_id="q2"), callback)
        callback.assert_not_awaited()
        self.client.post.assert_not_awaited()

    async def test_repeated_stream_frame(self):
        import json
        from unittest.mock import patch

        async def handler(req):
            if req.url.path.endswith("completions"):
                event = json.dumps(dict(self.event, type="approval.request"))
                return httpx.Response(
                    200, text=("data: " + event + "\n\n") * 2 + "data: [DONE]\n\n"
                )
            if req.method == "GET":
                return httpx.Response(200, json=self.state)
            return httpx.Response(200, json={"resolved": 1})

        callback = AsyncMock(return_value=False)
        client = httpx.AsyncClient(
            base_url="http://localhost/", transport=httpx.MockTransport(handler)
        )
        with patch("openwebui_pipe.httpx.AsyncClient", return_value=client):
            stream = self.pipe._send(
                "http://localhost/", {"Authorization": "example"}, {}, callback
            )
            self.assertEqual([x async for x in stream], [])
        callback.assert_awaited_once()


class LiteralCopy(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pipe = Pipe()
        self.pipe.valves = Pipe.Valves(API_KEY="copy-test")
        self.pipe._cache.clear()
        self.calls = 0

    def stream(self, pieces, text="Devuelve solo la referencia ZX-501B. No uses herramientas."):
        async def send(*args):
            self.calls += 1
            for piece in pieces:
                yield piece

        self.pipe._send = send
        return self.pipe.pipe(
            {"messages": [dict(role="user", content=text)]},
            {"id": "copy"},
            dict(chat_id="copy", message_id="one"),
        )

    async def test_exact_once(self):
        self.assertEqual([x async for x in self.stream([" ZX-", "501B\n"])], ["ZX-501B"])
        self.assertEqual([x async for x in self.stream([])], ["ZX-501B"])
        self.assertEqual(self.calls, 1)

    async def test_mismatch_never_streamed_or_replayed(self):
        output = []
        for _ in range(2):
            with self.assertRaises(RuntimeError):
                async for piece in self.stream(["ZX-", "511B"]):
                    output.append(piece)
        self.assertEqual(output, [])
        self.assertEqual(self.calls, 1)

    async def test_ambiguous_stays_streaming(self):
        self.assertEqual(
            [x async for x in self.stream(["A", "B"], "Copia solo la referencia de la fila 5.")],
            ["A", "B"],
        )

    def test_scope(self):
        from openwebui_pipe import literal_reference

        self.assertEqual(literal_reference("Copy only the identifier: Ab-32."), "Ab-32")
        self.assertIsNone(literal_reference("Copia solo la referencia X23 y traduce."))
        self.assertIsNone(literal_reference("Devuelve solo el código actual."))
        self.assertIsNone(literal_reference([{"type": "text"}]))

    async def test_control_text_is_not_streamed_or_replayed(self):
        from openwebui_pipe import UNCONFIRMED

        parts = ["<tool", "_call> <function=execute_code>", "<parameter=code>prueba"]
        self.assertEqual([x async for x in self.stream(parts, "Lee el documento")], [UNCONFIRMED])
        self.assertEqual([x async for x in self.stream([], "Lee el documento")], [UNCONFIRMED])
        self.assertEqual(self.calls, 1)


class TextProtocol(unittest.IsolatedAsyncioTestCase):
    async def send(self, parts):
        from openwebui_pipe import visible_text

        async def original():
            for value in parts:
                yield value

        return "".join([piece async for piece in visible_text(original())])

    async def test_all_boundaries(self):
        from openwebui_pipe import UNCONFIRMED

        for marker in ("<tool_call>", "<function=", "<parameter="):
            raw = "Vuelvo.\n  " + marker + "texto privado"
            for cut in range(1, len(raw)):
                self.assertEqual(
                    await self.send([raw[:cut], raw[cut:]]), "Vuelvo.\n  " + UNCONFIRMED
                )
            self.assertEqual(await self.send(list(raw)), "Vuelvo.\n  " + UNCONFIRMED)

    async def test_code_and_plain_text(self):
        for text in (
            "un ejemplo con <tool_call>",
            "A\n<tool> es una etiqueta",
            "texto\n<",
            "  \n",
            "<main>contenido</main>",
            "~~~xml\n<tool_call>\n~~~\nFin",
            chr(96) * 3 + "xml\n<function=name>\n" + chr(96) * 3 + "\nFin",
        ):
            self.assertEqual(await self.send(list(text)), text)
            self.assertEqual(await self.send([text]), text)

    async def test_unintended_inline_call_is_never_visible(self):
        from openwebui_pipe import UNCONFIRMED

        for nested in (
            "<tool_call> <function=execute_code> <parameter=code>oculto </parameter> </function> </tool_call>",
            "<TOOL_CALL >\n<FUNCTION =read_file>contenido oculto",
            '<tool_call> {"name":"oculto"} </tool_call>',
        ):
            raw = "Déjame comprobarlo. " + nested
            expected = "Déjame comprobarlo. \n\n" + UNCONFIRMED
            for cut in range(1, len(raw)):
                self.assertEqual(await self.send([raw[:cut], raw[cut:]]), expected)
            self.assertEqual(await self.send(list(raw)), expected)
        for marker in ("<TOOL_CALL >", "<function  =", "<parameter\t="):
            self.assertEqual(
                await self.send(list("\ufeff  " + marker + "oculto")), "\ufeff  " + UNCONFIRMED
            )

    async def test_inline_markdown_and_fenced_code(self):
        from openwebui_pipe import UNCONFIRMED

        tag = "<tool_call> <function=execute_code>"
        tick = chr(96)
        for example in (
            "Muestra " + tick + tag + tick,
            tick + tag + tick,
            tick * 3 + "xml\n" + tag + "\n" + tick * 3,
            "~~~html\n" + tag + "\n~~~",
        ):
            text = example + "\n" + tag + "privado"
            self.assertEqual(await self.send(list(text)), example + "\n" + UNCONFIRMED)
            self.assertEqual(await self.send([text]), example + "\n" + UNCONFIRMED)

    async def test_structured_outbound_calls(self):
        import json
        from unittest.mock import patch

        from openwebui_pipe import UNCONFIRMED

        for shape in ("function_call", "tool_calls", "finish"):
            value = {"name": "oculto", "arguments": "{}"}
            delta = (
                {}
                if shape == "finish"
                else {shape: value if shape == "function_call" else [dict(function=value)]}
            )

            def handler(request, delta=delta, shape=shape):
                v = dict(delta=delta, finish_reason="tool_calls" if shape == "finish" else None)
                return httpx.Response(
                    200, text="data: " + json.dumps(dict(choices=[v])) + "\n\ndata: [DONE]\n\n"
                )

            cli = httpx.AsyncClient(
                base_url="http://localhost/", transport=httpx.MockTransport(handler)
            )
            with patch("openwebui_pipe.httpx.AsyncClient", return_value=cli):
                stream = Pipe()._send("http://localhost/", {"Authorization": "dummy"}, {}, None)
                self.assertEqual([x async for x in stream], [UNCONFIRMED])

        def json_handler(request):
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"tool_calls": [{"id": "no-local"}], "content": None}}]
                },
            )

        client = httpx.AsyncClient(
            base_url="http://localhost/", transport=httpx.MockTransport(json_handler)
        )
        with patch("openwebui_pipe.httpx.AsyncClient", return_value=client):
            stream = Pipe()._send("http://localhost/", {"Authorization": "dummy"}, {}, None)
            self.assertEqual([x async for x in stream], [UNCONFIRMED])


class AutomaticLookups(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pipe = Pipe()
        self.pipe.valves = Pipe.Valves(API_KEY="lookup-test")
        self.pipe._cache.clear()
        self.user = {"role": "user", "content": "El juego de un tractor en 3D"}
        self.calls = [
            dict(type="function", id=f"auto_{i}", function=dict(name=name, arguments="{}"))
            for i, name in enumerate(("recall_memories", "list_available_skills"))
        ]
        self.results = [
            dict(role="tool", tool_call_id=x["id"], content="dato externo") for x in self.calls
        ]
        self.sent = []

        async def send(base, headers, payload, callback):
            self.sent.append(payload)
            yield "Respuesta de control"

        self.pipe._send = send

    async def show(self, tail):
        return [
            s
            async for s in self.pipe.pipe(
                {"messages": [dict(role="system", content="contexto"), self.user, *tail]},
                {"id": "lab"},
                dict(chat_id="a", message_id="unique"),
            )
        ]

    async def test_same_id_with_and_without_context(self):
        together = [
            dict(role="assistant", content=None, tool_calls=self.calls),
            *reversed(self.results),
        ]
        separate = [
            v
            for c, t in zip(self.calls, self.results, strict=True)
            for v in (dict(role="assistant", tool_calls=[c]), t)
        ]
        for tail in (together, separate, []):
            self.assertEqual(await self.show(tail), ["Respuesta de control"])
        self.assertEqual([x["messages"] for x in self.sent], [[self.user]])

    async def test_reject_ambiguous_suffix_even_when_cached(self):
        await self.show([])
        a, b = self.calls
        r, s = self.results
        assistant = dict(role="assistant", tool_calls=[a])
        for tail in (
            [r],
            [assistant],
            [assistant, s],
            [assistant, dict(r, name="other")],
            [assistant, r, r],
            [assistant, r, assistant, r],
            [dict(assistant, content="acción propia"), r],
            [dict(assistant, tool_calls=[a, b]), r],
            [dict(assistant, tool_calls=[a, a]), r, r],
            [dict(assistant, tool_calls=[a, dict(b, function=dict(name="execute_code"))]), r, s],
            [dict(assistant, tool_calls=[a, dict(b, id=a["id"])]), r, s],
            [dict(assistant, tool_calls=[None]), r],
            [assistant, r, dict(role="assistant", content="Respuesta")],
            [assistant, r, assistant, r, assistant, r],
            [None],
        ):
            with self.assertRaises(ValueError):
                await self.show(tail)
        self.assertEqual(len(self.sent), 1)
