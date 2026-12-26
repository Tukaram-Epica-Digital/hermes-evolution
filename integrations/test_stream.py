"""Synthetic streams and inert prompts. No connection to a Gateway, tools or user data."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from openwebui_pipe import UNCONFIRMED, Pipe, original_user, visible_text


class Segments(unittest.IsolatedAsyncioTestCase):
    async def filtered(self, chunks):
        async def parts():
            for value in chunks:
                yield value

        return "".join([value async for value in visible_text(parts())])

    async def boundaries(self, text, expected):
        for pos in range(len(text) + 1):
            self.assertEqual(await self.filtered([text[:pos], text[pos:]]), expected, pos)
        self.assertEqual(await self.filtered(list(text)), expected)

    async def test_structured(self):
        for text in (
            '{"valor": "}<tool_call>16*7+17-2-6>7+17+16-2-6>{"}',
            '{"dato":"<tool_call> -15 / 5"}',
            '{"dato":"<TOOL_CALL > 31.7+8"}',
            '{"dato":"<tool_call>{\\"name\\":\\"inert\\"}"}',
            '[{"texto":"<tool_call>16+7"}]',
            '[\n{"texto":"<tool_call> <function=INERTE>"}]',
            "<tool_call> <function=execute_code> <parameter=code>INERTE</parameter> </function> </tool_call>",
            "&lt;tool_call&gt; &lt;function=INERTE&gt;",
            "<tool_call",
            "\u200b<tool_\u200bcall> <function=INERTE>",
        ):
            await self.boundaries(
                text, ("\u200b" if text.startswith("\u200b") else "") + UNCONFIRMED
            )

    async def test_after_prefix(self):
        for text in (
            "<parameter=texto>INERTE",
            "<function=INERTE>",
            "<tool_call> <function",
            "&lt;tool_call&gt; &lt;function=INERTE&gt;",
        ):
            await self.boundaries("Texto. " + text, "Texto. \n\n" + UNCONFIRMED)

    async def test_examples_are_not_executions(self):
        for text in (
            "Explicación de <tool_call> en un manual.",
            '{"texto":"Etiqueta <tool_call> 2 veces en la guía."}',
            '["Mención de <tool_call> en una lista."]',
            "[Enlace](#inicio) & otro título",
            "&& <a>2 &lt; 4</a>",
            "~~~xml\n<tool_call> <function=INERTE>\n~~~",
            "La expresión " + chr(96) + "<function=ejemplo>" + chr(96) + " es un ejemplo.",
            "Hoy 1 < 2 y 3 > 1, con IVA & IRPF.",
        ):
            await self.boundaries(text, text)

    async def test_large_data_and_first_chunk(self):
        prefix = '{"valor":"' + "a" * 5000
        self.assertEqual(await self.filtered(list(prefix + '"}')), prefix + '"}')
        result = await self.filtered(list(prefix + '<tool_call> <function=INERTE>"}'))
        self.assertNotIn("INERTE", result)
        self.assertNotIn("tool_call", result)
        self.assertIn(UNCONFIRMED, result)

        async def stream():
            yield "Primer texto"
            raise AssertionError("El primer fragmento se ha retenido")

        result = visible_text(stream())
        try:
            self.assertEqual(await anext(result), "Primer texto")
        finally:
            await result.aclose()


def sse(*frames):
    return "".join("data: " + (v if isinstance(v, str) else json.dumps(v)) + "\n\n" for v in frames)


def chunk(text, finish=None):
    return {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": finish}]}


class Delivery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.p = Pipe()
        self.p.valves = Pipe.Valves(API_KEY="local-test")
        self.p._cache.clear()
        self.calls = 0

    async def run_pipe(self, reply, mid="m", extra=None):
        def answer(request):
            self.calls += 1
            if callable(reply):
                return reply(request)
            if isinstance(reply, dict):
                return httpx.Response(200, json=reply)
            return httpx.Response(200, text=reply, headers={"content-type": "text/event-stream"})

        client = httpx.AsyncClient(
            base_url="http://localhost/", transport=httpx.MockTransport(answer)
        )
        try:
            with patch("openwebui_pipe.httpx.AsyncClient", return_value=client):
                user = {"role": "user", "content": "¿Listo?"} | (extra or {})
                stream = self.p.pipe(
                    {"messages": [user]}, {"id": "synthetic"}, {"chat_id": "c", "message_id": mid}
                )
                return "".join([s async for s in stream])
        finally:
            await client.aclose()

    async def test_multi_line_sse_with_metadata(self):
        data = ': comentario\n\nevent: hermes.status\ndata: {"type":"status"}\n\n'
        data += 'data: {"choices":[\ndata: {"delta":{"content":"OK"}}]}\n\n'
        data += sse(chunk(" final", "stop"), "[DONE]")
        self.assertEqual(await self.run_pipe(data), "OK final")
        self.assertEqual(await self.run_pipe(data), "OK final")
        self.assertEqual(self.calls, 1)

    async def test_interruption_never_replayed(self):
        for idx, data in enumerate(
            (
                sse(chunk("Texto")),
                sse(chunk("Nada", "length"), "[DONE]"),
                sse(chunk("Nada", "error"), "[DONE]"),
                sse({"choices": []}, "[DONE]"),
                sse({"choices": chunk("Uno")["choices"] + chunk("Dos")["choices"]}, "[DONE]"),
                {"choices": [{"message": {"content": "parcial"}, "finish_reason": "length"}]},
            )
        ):
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    await self.run_pipe(data, str(idx))
            self.assertEqual(self.calls, idx + 1)

    async def test_escaped_json_reply_has_no_local_call(self):
        data = {"choices": [{"message": {"content": "&lt;tool_call&gt; &lt;function=INERTE&gt;"}}]}
        self.assertEqual(await self.run_pipe(data), UNCONFIRMED)
        self.assertEqual(await self.run_pipe(data), UNCONFIRMED)
        self.assertEqual(self.calls, 1)

    async def test_no_extra_headers_or_tools_in_turn(self):
        def inspect(request):
            body = json.loads(request.content)
            self.assertEqual(body["messages"], [{"role": "user", "content": "¿Listo?"}])
            self.assertNotIn("private", request.headers)
            return httpx.Response(200, text=sse(chunk("OK"), "[DONE]"))

        self.assertEqual(
            await self.run_pipe(inspect, extra={"private": "x", "name": "untrusted"}), "OK"
        )
        for value in (
            {"function_call": {"name": "INERTE"}},
            {"tool_calls": [{}]},
            {"content": [{"type": "tool_result"}]},
        ):
            with self.assertRaises(ValueError):
                original_user([dict(role="user", content="x") | value])

    async def test_no_cleartext_remote_or_url_with_identity(self):
        for base in (
            "http://example.invalid/v1",
            "https://guest@localhost/v1",
            "https://example.invalid/v1?remote=1",
            "https://example.invalid/v1#x",
        ):
            self.p.valves.BASE_URL = base
            with self.assertRaises(ValueError):
                await self.run_pipe("unreachable")
        self.assertEqual(self.calls, 0)

    async def test_same_message_in_flight(self):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def first(*args):
            entered.set()
            await release.wait()
            yield "Primera"

        self.p._send = first
        job = asyncio.create_task(self.run_pipe(""))
        try:
            await asyncio.wait_for(entered.wait(), timeout=2)
            with self.assertRaises(RuntimeError):
                await self.run_pipe("")
        finally:
            release.set()
        self.assertEqual(await job, "Primera")
        self.assertEqual(await self.run_pipe(""), "Primera")


class Approval(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.p = Pipe()
        self.state = {
            "execution_generation": 7,
            "run_id": "run",
            "pending_controls": [{"prompt_id": "task", "kind": "approval"}],
        }
        self.event = {
            "run_id": "run",
            "request_id": "task",
            "choices": ["once", "deny"],
            "command": "INERTE",
        }

    def reply(self, **changes):
        return httpx.Response(
            200, request=httpx.Request("GET", "https://example.invalid"), json=self.state | changes
        )

    async def test_expired_after_dialog(self):
        for expired in (
            {"execution_generation": 8},
            {"pending_controls": []},
            {"run_id": "another"},
        ):
            self.client.get.side_effect = [self.reply(), self.reply(**expired)]
            cb = AsyncMock(return_value=True)
            with self.assertRaises(RuntimeError):
                await self.p.approval(self.client, self.event, cb)
            cb.assert_awaited_once()
            self.client.post.assert_not_awaited()

    async def test_no_implicit_permission_or_ambiguous_generation(self):
        cb = AsyncMock(return_value=True)
        for ambiguous in (
            {"execution_generation": True},
            {"execution_generation": "7"},
            {"pending_controls": self.state["pending_controls"] * 2},
        ):
            self.client.get.return_value = self.reply(**ambiguous)
            with self.assertRaises(RuntimeError):
                await self.p.approval(self.client, self.event, cb)
        self.client.get.return_value = self.reply()
        self.client.post.return_value = httpx.Response(200, json={"resolved": 1})
        await self.p.approval(self.client, self.event | {"choices": "once, deny"}, cb)
        cb.assert_not_awaited()
        self.assertEqual(self.client.post.await_args.kwargs["json"]["choice"], "deny")

    async def test_confirmation_must_match_generation(self):
        self.client.get.return_value = self.reply()
        self.client.post.return_value = httpx.Response(
            200, json={"resolved": 1, "execution_generation": 8}
        )
        with self.assertRaises(RuntimeError):
            await self.p.approval(self.client, self.event, AsyncMock(return_value=True))
