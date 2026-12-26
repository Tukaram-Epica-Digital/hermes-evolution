"""
title: Hermes Evolution
version: 1.5.0
description: Conversaciones privadas con aprobaciones explícitas y deduplicación del Gateway.
"""

import asyncio
import hashlib
import hmac
import json
import re
import threading
import time
from collections import OrderedDict
from contextlib import aclosing
from pathlib import Path
from typing import AsyncIterator
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, SecretStr


def literal_reference(text):
    """Recognize only unambiguous single-identifier copy instructions."""
    if not isinstance(text, str) or len(text) > 400:
        return None
    match = re.fullmatch(
        r"\s*(?:(?:devuelve|copia|repite) (?:solo|únicamente) (?:la referencia|el código|el identificador)"
        r"|(?:return|copy|repeat) only the (?:reference|code|identifier))"
        r"(?: literal)?[ :]+([a-z0-9][a-z0-9_-]{1,126}[a-z0-9])"
        r"(?:\.\s*(?:no uses herramientas|do not use tools|no tools))?\.?\s*",
        text,
        flags=re.IGNORECASE | re.ASCII,
    )
    if match and any(c.isdigit() for c in match[1]):
        return match[1]
    return None


UNCONFIRMED = (
    "Hermes devolvió una llamada de herramienta como texto. "
    "Revisa la actividad del agente antes de repetir la petición."
)


def original_user(messages):
    """Admit only complete Open WebUI automatic lookups after the last user turn.

    None of their arguments or results can become part of a local tool request.
    A trailing assistant turn, mixed client tools or a missing ID fails closed.
    """
    if not isinstance(messages, list) or not messages:
        raise ValueError("Falta el mensaje de usuario")
    entries = []
    for message in reversed(messages):
        if not isinstance(message, dict):
            raise ValueError("Mensaje no válido")
        if message.get("role") == "user":
            break
        entries.append(message)
        if len(entries) > 4:
            raise ValueError("Demasiadas consultas automáticas")
    else:
        raise ValueError("Se esperaba un mensaje del usuario")
    waiting = {}
    seen = set()
    names = set()
    for entry in reversed(entries):
        if entry.get("role") == "assistant" and not waiting:
            calls = entry.get("tool_calls")
            if (
                entry.get("content") not in (None, "")
                or not isinstance(calls, list)
                or not 1 <= len(calls) <= 2
            ):
                raise ValueError("Turno automático no válido")
            for call in calls:
                if not isinstance(call, dict) or call.get("type") != "function":
                    raise ValueError("Tipo de llamada desconocido")
                cid, fn = call.get("id"), call.get("function")
                name = fn.get("name") if isinstance(fn, dict) else None
                if (
                    not isinstance(cid, str)
                    or not cid.strip()
                    or len(cid) > 256
                    or cid in seen
                    or name not in ("list_available_skills", "recall_memories")
                    or name in names
                ):
                    raise ValueError("Consulta automática no reconocida")
                names.add(name)
                seen.add(cid)
                waiting[cid] = name
        elif entry.get("role") == "tool":
            cid = entry.get("tool_call_id")
            if (
                not isinstance(cid, str)
                or cid not in waiting
                or entry.get("name", waiting[cid]) != waiting[cid]
            ):
                raise ValueError("Resultado automático sin llamada asociada")
            del waiting[cid]
        else:
            raise ValueError("Secuencia de consultas no válida")
    if waiting:
        raise ValueError("Falta un resultado de Open WebUI")
    if message.get("tool_calls") or message.get("function_call"):
        raise ValueError("El mensaje de usuario contiene una llamada ajena")
    body = message.get("content")
    if not isinstance(body, (str, list)) or not body:
        raise ValueError("Falta el contenido")
    if isinstance(body, list) and any(
        not isinstance(part, dict) or part.get("type") not in ("text", "image_url") for part in body
    ):
        raise ValueError("Formato de contenido no admitido")
    return {"role": "user", "content": body}


def normal_marker(value):
    """Normalize only the *candidate*. Never rewrite text or Markdown shown to the user."""
    head = value.casefold().replace("\ufeff", "").replace("\u200b", "")
    head = head.replace("&lt;", "<").replace("&gt;", ">")
    # Keep a split entity pending. An ordinary ampersand is released on mismatch.
    head = re.sub(r"&(?:[lg]t?)?$", "", head)
    return re.sub(r"[ \t]+(?=[=>]|$)", "", head)


def marker_status(value, beginning, structured=False):
    """Distinguish a generated envelope from an inline mention of the tag."""
    head = normal_marker(value)
    wrapper = "<tool_call>"
    calls = ("<function=", "<parameter=")
    if head in calls or (beginning and head == wrapper):
        return "stop"
    if any(tag.startswith(head) for tag in (wrapper, *calls)):
        return "wait"
    if head.startswith(wrapper):
        child = head[len(wrapper) :].lstrip()
        if structured and child and child[0] in "0123456789-+(":
            if re.match(r"[+(\-]?\s*\d+(?:[.,]\d+)?\s*[-+*/%>=^]", child):
                return "stop"
            if re.fullmatch(r"[+(\-]?\s*(?:\d+(?:[.,]\d*)?)?\s*", child):
                return "wait"
        signals = calls + ('{"',)
        if structured:
            signals += ('{\\"',)
        if child in signals:
            return "stop"
        if any(tag.startswith(child) for tag in signals):
            return "wait"
    return "text"


def truncated_marker(pending, beginning, structured):
    if not pending or pending[0] not in "<&":
        return False
    head = normal_marker(pending)
    return (
        head.startswith(("<function", "<parameter"))
        or ((beginning or structured) and head.startswith("<tool_ca"))
        or (
            head.startswith("<tool_call>")
            and head[len("<tool_call>") :].strip().startswith(("<", "{"))
        )
    )


async def visible_text(source):
    """Filter split protocol envelopes without dispatching model text.

    Keep Markdown examples and isolated inline mentions. Only the candidate
    marker is held back, including lookahead for a nested inline envelope.
    """
    pending = ""
    fence = None
    beginning = True
    inline = False
    structured = None
    array_prefix = False
    deferred = []
    held = 0
    released = False
    async with aclosing(source):
        async for piece in source:
            if not isinstance(piece, str):
                raise ValueError("Respuesta de texto no válida")
            output = []
            for ch in piece:
                if structured is None and ch not in " \t\r\n\ufeff\u200b":
                    structured = ch in "{["
                    array_prefix = ch == "["
                elif array_prefix and ch not in " \t\r\n":
                    array_prefix = False
                    if ch not in '[{"':
                        # A Markdown link beginning with '[' need not wait for EOF.
                        structured = False
                        if deferred:
                            yield "".join(deferred)
                            deferred.clear()
                            held = 0
                if pending:
                    if pending[0] in "<&":
                        verdict = marker_status(pending + ch, beginning, structured)
                        if verdict == "stop" or (verdict == "wait" and len(pending) >= 128):
                            if structured and not released:
                                yield UNCONFIRMED
                            else:
                                yield "".join(output) + ("" if beginning else "\n\n") + UNCONFIRMED
                            return
                        if verdict == "wait":
                            pending += ch
                            continue
                    elif ch == pending[0]:
                        pending += ch
                        if len(pending) == 3:
                            fence = None if fence else ch
                            output.append(pending)
                            pending = ""
                            inline = beginning = False
                        continue
                    elif not fence and pending == chr(96):
                        inline = True
                    output.append(pending)
                    pending = ""
                    beginning = False
                if beginning and ch in (chr(96), "~") and fence in (None, ch):
                    pending = ch
                elif not fence and not inline and ch in "<&":
                    pending = ch
                else:
                    output.append(ch)
                    if ch in "\r\n":
                        beginning = True
                        inline = False
                    elif ch not in " \t\ufeff\u200b":
                        beginning = False
                        if not fence and ch == chr(96):
                            inline = not inline
                # Keep only a small initial JSON object atomic. Text and fenced
                # examples stream as before. Large objects keep marker filtering.
                if structured and not released and held + len(output) >= 4096:
                    yield "".join(deferred) + "".join(output)
                    deferred.clear()
                    output.clear()
                    released = True
            if output:
                if structured and not released:
                    deferred.append("".join(output))
                    held += len(output)
                else:
                    yield "".join(output)
    if truncated_marker(pending, beginning, structured):
        yield ("" if beginning or (structured and not released) else "\n\n") + UNCONFIRMED
    elif deferred or pending:
        yield "".join(deferred) + pending


class Pipe:
    class Valves(BaseModel):
        BASE_URL: str = "http://127.0.0.1:18642/v1"
        API_KEY: SecretStr = SecretStr("")
        MODEL: str = "hermes-auto"

    _cache = OrderedDict()
    _guard = threading.Lock()
    _inflight = set()

    def __init__(self):
        self.valves = self.Valves()

    async def pending(self, client, event, run, req):
        """Check authority again after a modal. A decision is valid for one generation."""
        state = await client.get("runs/" + run)
        state.raise_for_status()
        status = state.json()
        generation = status.get("execution_generation")
        reported = event.get("execution_generation", generation)
        prompts = status.get("pending_controls")
        if (
            status.get("run_id") != run
            or type(generation) is not int
            or type(reported) is not int
            or generation < 0
            or generation != reported
            or not isinstance(prompts, list)
        ):
            raise RuntimeError("No se pudo identificar la ejecución pendiente")
        matched = [v for v in prompts if isinstance(v, dict) and v.get("prompt_id") == req]
        if len(matched) != 1 or matched[0].get("kind") != "approval":
            raise RuntimeError("Solicitud caducada o no identificada")
        return generation

    async def approval(self, client, event, callback):
        run = event.get("run_id")
        if not isinstance(run, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,180}", run):
            raise ValueError("Identificador de ejecución no válido")
        req = event.get("request_id") or event.get("prompt_id")
        if (
            not isinstance(req, str)
            or not req.strip()
            or len(req) > 256
            or any(key in event and event[key] != req for key in ("request_id", "prompt_id"))
        ):
            raise RuntimeError("No se pudo identificar la solicitud pendiente")
        generation = await self.pending(client, event, run, req)
        text = event.get("command") or event.get("description")
        choices = event.get("choices")
        choice = "deny"
        if (
            callback
            and isinstance(text, str)
            and text.strip()
            and isinstance(choices, list)
            and "once" in choices
            and "deny" in choices
        ):
            prompt = {
                "type": "confirmation",
                "data": {
                    "title": "Hermes · ¿Autorizar una vez?",
                    "message": json.dumps(text, ensure_ascii=False),
                },
            }
            try:
                if await asyncio.wait_for(callback(prompt), timeout=120) is True:
                    choice = "once"
            except Exception:
                choice = "deny"
        if choice == "once" and await self.pending(client, event, run, req) != generation:
            raise RuntimeError("La ejecución ha cambiado durante la confirmación")
        payload = {
            "choice": choice,
            "execution_generation": generation,
            "request_id": req,
        }
        resp = await client.post("runs/" + run + "/approval", json=payload)
        if not resp.is_success:
            raise RuntimeError(f"El Gateway rechazó la decisión (HTTP {resp.status_code})")
        reply = resp.json()
        for field, expected in (
            ("prompt_id", req),
            ("request_id", req),
            ("run_id", run),
            ("execution_generation", generation),
        ):
            if field in reply and (
                type(reply[field]) is not type(expected) or reply[field] != expected
            ):
                raise RuntimeError("La confirmación pertenece a otra solicitud")
        if not (
            (type(reply.get("resolved")) is int and reply["resolved"] == 1)
            or (reply.get("status") == "resolved" and reply.get("prompt_id") == req)
        ):
            raise RuntimeError("No se pudo confirmar la decisión")

    async def pipe(
        self, body: dict, __user__: dict, __metadata__: dict, __event_call__=None
    ) -> AsyncIterator[str]:
        key = self.valves.API_KEY.get_secret_value()
        if not key and self.valves.BASE_URL.rstrip("/") == "http://127.0.0.1:18642/v1":
            secret = Path("/run/secrets/hermes_lab_gateway")
            if secret.is_file():
                key = secret.read_text().strip()
        base = self.valves.BASE_URL.rstrip("/") + "/"
        parsed = urlparse(base)
        if (
            not parsed.hostname
            or parsed.query
            or parsed.fragment
            or parsed.username is not None
            or parsed.password is not None
            or any(ch.isspace() for ch in base)
            or "\\" in base
        ):
            raise ValueError("Dirección del Gateway no válida")
        if not (
            parsed.scheme == "https"
            or (parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"))
        ):
            raise ValueError("El acceso remoto al Gateway requiere HTTPS")
        user = __user__.get("id")
        chat = __metadata__.get("chat_id")
        mid = __metadata__.get("message_id")
        if not all(
            isinstance(item, str) and item.strip()
            for item in (key, user, chat, mid, self.valves.MODEL)
        ):
            raise ValueError("Faltan clave, usuario, conversación o mensaje")

        def ident(*values):
            return hmac.new(key.encode(), json.dumps(values).encode(), hashlib.sha256).hexdigest()

        headers = {
            "Authorization": "Bearer " + key,
            "X-Hermes-Session-Id": "owui-" + ident(user, chat),
            "Idempotency-Key": ident(user, chat, mid),
        }
        msg = original_user(body.get("messages"))
        payload = {"model": self.valves.MODEL, "messages": [msg], "stream": True}
        token = (base, headers["Idempotency-Key"])
        fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).digest()
        with self._guard:
            now = time.monotonic()
            while self._cache and (
                now - next(iter(self._cache.values()))[0] > 300 or len(self._cache) > 64
            ):
                self._cache.popitem(last=False)
            if token in self._inflight:
                raise RuntimeError("Mensaje en curso. No se repite la operación.")
            cached = self._cache.get(token)
            if not cached:
                self._inflight.add(token)
        if cached:
            if cached[1] != fingerprint or cached[2] is None:
                raise RuntimeError("Identificador ya usado. Comprueba el historial de la sesión.")
            yield cached[2]
            return
        answer = None
        try:
            expected = literal_reference(msg.get("content"))
            pieces = []
            length = 0
            async for text in visible_text(self._send(base, headers, payload, __event_call__)):
                pieces.append(text)
                length += len(text)
                if expected is None:
                    yield text
                elif length > 512:
                    raise RuntimeError("Respuesta demasiado larga para una copia literal.")
            full = "".join(pieces)
            if expected is not None:
                if full.strip() != expected:
                    raise RuntimeError("La referencia devuelta no coincide con la solicitada.")
                full = full.strip()
                yield full
            if not full.strip():
                raise RuntimeError("Respuesta vacía. Comprueba la actividad del agente.")
            if len(full) <= 65536:
                answer = full
        finally:
            with self._guard:
                self._inflight.discard(token)
                self._cache[token] = (time.monotonic(), fingerprint, answer)
                while len(self._cache) > 64:
                    self._cache.popitem(last=False)

    async def _send(self, base, headers, payload, __event_call__):
        async with httpx.AsyncClient(
            base_url=base,
            headers={"Authorization": headers["Authorization"]},
            timeout=httpx.Timeout(420.0, read=7500 if len(json.dumps(payload)) >= 196608 else 420),
            trust_env=False,
        ) as client:
            async with client.stream(
                "POST", "chat/completions", headers=headers, json=payload
            ) as stream:
                stream.raise_for_status()
                if "application/json" in stream.headers.get("content-type", "").casefold():
                    event = json.loads(await stream.aread())
                    item = single_choice(event)
                    yield response_part(item, "message")
                    return
                handled = set()
                async for kind, data in events(stream):
                    if data == "[DONE]":
                        return
                    event = json.loads(data)
                    if event.get("error"):
                        raise RuntimeError("El Gateway devolvió un error")
                    if "approval.request" in (kind, event.get("type"), event.get("event")):
                        token = (
                            event.get("run_id"),
                            event.get("request_id") or event.get("prompt_id"),
                        )
                        if token not in handled:
                            await self.approval(client, event, __event_call__)
                            handled.add(token)
                        continue
                    if not event.get("choices"):
                        # Metadata, status and usage are not reply content.
                        continue
                    content = response_part(single_choice(event), "delta")
                    if content:
                        yield content
                        if content == UNCONFIRMED:
                            return
                raise RuntimeError("Flujo interrumpido antes del cierre")


def single_choice(event):
    choices = event.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise RuntimeError("Respuesta ausente o ambigua")
    item = choices[0]
    if item.get("index", 0) != 0:
        raise RuntimeError("El Gateway cambió de respuesta")
    return item


def response_part(item, field):
    reason = item.get("finish_reason")
    part = item.get(field) or {}
    if (
        reason in ("tool_calls", "function_call")
        or part.get("tool_calls")
        or part.get("function_call")
    ):
        return UNCONFIRMED
    if reason not in (None, "stop"):
        raise RuntimeError(
            "Respuesta incompleta. Revisa la actividad del agente antes de repetirla."
        )
    content = part.get("content")
    if content is not None and not isinstance(content, str):
        raise RuntimeError("Formato de respuesta inesperado")
    return content or ""


async def events(stream):
    """SSE joins all data lines in a frame. A closed socket is not a successful receipt."""
    kind = None
    data = []
    size = 0
    async for line in stream.aiter_lines():
        if line == "":
            if data:
                yield kind, "\n".join(data)
            data = []
            kind = None
            size = 0
        elif line.startswith("event:"):
            kind = line[6:].strip()
        elif line.startswith("data:"):
            value = line[5:].removeprefix(" ")
            size += len(value) + 1
            if size > 8388608:
                raise RuntimeError("Evento demasiado grande")
            data.append(value)
