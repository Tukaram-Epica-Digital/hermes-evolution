"""Verify a saved Open WebUI turn offline. Never send a request or print message data."""

import argparse
import json
import sys

from . import tool_stream

LIMIT = 2 * 1024 * 1024


def require(ok):
    if not ok:
        raise ValueError("Invalid test record")


def text(value):
    require(type(value) is str)
    value.encode("utf-8")
    return value


def reference(value):
    require(0 < len(text(value).strip()) <= 256 and value == value.strip())
    return value


def saved(chat):
    """Select the active branch by ID, never by order in the object."""
    require(type(chat) is dict)
    history = chat.get("history")
    require(type(history) is dict)
    messages = history.get("messages")
    require(type(messages) is dict)
    key = reference(history.get("currentId"))
    reply = messages.get(key)
    require(type(reply) is dict and reply.get("id", key) == key)
    parent = reference(reply.get("parentId"))
    question = messages.get(parent)
    require(
        parent != key
        and type(question) is dict
        and question.get("id", parent) == parent
    )
    require(reply.get("role") == "assistant" and question.get("role") == "user")
    return (
        key,
        parent,
        text(question.get("content")),
        text(reply.get("content", "")),
        reply.get("done") is True,
        bool(reply.get("error")),
    )


def inspect(record):
    """Inspect one captured pair, optionally comparing it to a reload and a simple text UI."""
    require(type(record) is dict)
    require(set(record) <= {"chat", "expect", "reload", "screen", "pending", "busy"})
    expected = record.get("expect")
    require(
        type(expected) is dict and set(expected) == {"parentId", "prompt", "answer"}
    )
    wanted = reference(expected["parentId"])
    question, answer = text(expected["prompt"]), text(expected["answer"])
    require(question.strip() and answer.strip())
    mid, pid, prompt, output, done, failed = saved(record.get("chat"))
    for name in ("pending", "busy"):
        require(name not in record or type(record[name]) is bool)
    exact = question == prompt
    hard_breaks = not exact and prompt == question.replace("\n", "  \n")
    same_turn = pid == wanted and (exact or hard_breaks)
    issues = []
    if not same_turn:
        issues.append("other_turn")
    if record.get("pending"):
        issues.append("pending_approval")
    if record.get("busy") or not done:
        issues.append("incomplete")
    if failed:
        issues.append("error")
    if not output.strip():
        issues.append("empty")
    elif output != answer:
        issues.append("different_answer")
    marker = tool_stream.has_marker([output])
    if "screen" in record:
        screen = text(record["screen"])
        marker |= tool_stream.has_marker([screen])
        if screen != answer:
            issues.append("different_screen")
    if "reload" in record:
        new = saved(record["reload"])
        marker |= tool_stream.has_marker([new[3]])
        if new[:2] != (mid, pid):
            issues.append("other_branch")
        elif new[2:] != (prompt, output, True, False):
            issues.append("changed_after_reload")
    if marker:
        issues.append("markup")
    return {
        "ok": not issues,
        "same_turn": same_turn,
        "markdown_breaks": hard_breaks,
        "done": done,
        "screen_checked": "screen" in record,
        "reload_checked": "reload" in record,
        "issues": issues,
    }


def audit(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
    return inspect(tool_stream.decode(raw.decode("utf-8-sig")))


def main():
    parser = argparse.ArgumentParser(
        description="Comprueba un turno de prueba guardado en Open WebUI."
    )
    parser.parse_args()
    try:
        result = audit(sys.stdin.buffer.read(LIMIT + 1))
    except (ValueError, RecursionError, OSError):
        print('{"ok":false,"issues":["invalid_record"]}')
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
