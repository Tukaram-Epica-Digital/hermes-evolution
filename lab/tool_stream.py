"""Inspect one completed Chat Completions SSE stream offline. Never print its contents."""

import argparse
import html
import json
import re
import sys

from . import contracts, tool_audit

LIMIT = 2 * 1024 * 1024
MAX_FRAMES = 8192
MAX_CALLS = 32


def require(ok):
    if not ok:
        raise ValueError("Flujo no admitido o incompleto")


def decode(value):
    return json.loads(
        value, object_pairs_hook=contracts.unique, parse_constant=tool_audit.reject_constant
    )


def frames(raw):
    """SSE dispatches on an empty line, including for the final sentinel."""
    require(isinstance(raw, bytes) and 0 < len(raw) <= LIMIT)
    lines = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    data = []
    done = False
    for line in lines.split("\n")[:-1]:
        if line.startswith(":"):
            continue
        if not line:
            if data:
                payload = "\n".join(data)
                data.clear()
                if payload == "[DONE]":
                    done = True
                else:
                    yield decode(payload)
            continue
        field, _, value = line.partition(":")
        value = value.removeprefix(" ")
        require(not done)
        if field == "data":
            data.append(value)
        elif field == "event":
            require(value in ("", "message", "chunk"))
        else:
            require(field in ("id", "retry"))
    require(done and not data and lines.endswith("\n"))


def has_marker(pieces):
    # Decode once after concatenation. Escaped examples can trigger the same flag.
    return bool(tool_audit.MARK.search(html.unescape("".join(pieces))))


def arguments_ok(call):
    if not call["id"] or not any(call["name"]):
        return False
    try:
        return type(decode("".join(call["arguments"]))) is dict
    except (ValueError, RecursionError):
        return False


def extend(calls, fragment):
    require(type(fragment) is dict)
    i = fragment.get("index")
    require(type(i) is int and 0 <= i <= len(calls) and i < MAX_CALLS)
    if i == len(calls):
        calls.append(dict(id=None, name=[], arguments=[]))
    call = calls[i]
    if fragment.get("id") is not None:
        cid = fragment["id"]
        require(type(cid) is str and cid and (call["id"] is None or call["id"] == cid))
        require(all(other is call or other["id"] != cid for other in calls))
        call["id"] = cid
    require(fragment.get("type") in (None, "function"))
    fn = fragment.get("function", {})
    require(type(fn) is dict)
    for field in ("name", "arguments"):
        s = fn.get(field)
        if s is not None:
            require(type(s) is str)
            call[field].append(s)


def inspect(raw):
    """Return bounded counts and flags. No IDs, bodies, file names or arguments."""
    visible, reasoning, calls = [], [], []
    finish = None
    count = 0
    stream_id = None
    for event in frames(raw):
        count += 1
        require(count <= MAX_FRAMES and type(event) is dict and event.get("error") is None)
        if event.get("id") is not None:
            cid = event["id"]
            require(type(cid) is str and cid and (stream_id is None or stream_id == cid))
            stream_id = cid
        choices = event.get("choices")
        if choices == [] and isinstance(event.get("usage"), dict) and finish:
            continue
        require(finish is None and type(choices) is list and len(choices) == 1)
        ch = choices[0]
        require(type(ch) is dict and type(ch.get("index")) is int and ch["index"] == 0)
        delta = ch.get("delta")
        require(type(delta) is dict and delta.get("role") in (None, "assistant"))
        require(delta.get("function_call") is None and delta.get("refusal") is None)
        for key, out in (
            ("content", visible),
            ("reasoning_content", reasoning),
            ("reasoning", reasoning),
        ):
            value = delta.get(key)
            if value is not None:
                require(type(value) is str)
                out.append(value)
        if delta.get("tool_calls") is not None:
            parts = delta["tool_calls"]
            require(type(parts) is list)
            for part in parts:
                extend(calls, part)
        finish = ch.get("finish_reason")
        require(finish in (None, "tool_calls", "stop", "length", "content_filter"))
    require(bool(finish))
    tag = re.search(r"<\s*/?\s*think\s*>", "".join(visible), re.IGNORECASE)
    return dict(
        frames=count,
        finish=finish,
        native_calls=len(calls),
        call_objects=all(arguments_ok(c) for c in calls) if calls else None,
        visible=bool("".join(visible).strip()),
        visible_markup=has_marker(visible),
        visible_think_tag=tag is not None,
        reasoning=bool("".join(reasoning).strip()),
        reasoning_markup=has_marker(reasoning),
        executed=False,
    )


def main(args=None):
    parser = argparse.ArgumentParser(
        description="Diagnóstico local de tramas SSE. No ejecuta llamadas."
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        required=True,
        help="Lee un único flujo por la entrada estándar.",
    )
    parser.parse_args(args)
    try:
        result = inspect(sys.stdin.buffer.read(LIMIT + 1))
    except (OSError, ValueError, RecursionError, OverflowError):
        print(
            "Se necesita un flujo SSE completo de una única respuesta, de hasta 2 MiB.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
