"""Loopback chat gateway. Serial, text-only and opt-in per-session memory."""

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from evolution import RUNTIME, choose, request
from routing import (
    DEFAULT,
    ContextLimit,
    Policy,
    check_budget,
    flags,
    select,
    text_reply,
)
from viewer.usage import timing


class Conflict(Exception):
    pass


def turn(db, body, ports, model, session="", key="", *, policy=DEFAULT):
    if (
        not isinstance(body, dict)
        or body.get("model") != model
        or body.get("stream")
        or body.get("tools")
    ):
        raise ValueError()
    msgs = body.get("messages")
    if not isinstance(msgs, list) or not 1 <= len(msgs) <= 64:
        raise ValueError()
    for msg in msgs:
        if (
            not isinstance(msg, dict)
            or msg.get("role") not in ("system", "user", "assistant")
            or msg.get("tool_calls")
            or msg.get("function_call")
            or not isinstance(msg.get("content"), str)
        ):
            raise ValueError()
    if bool(session) != bool(key) or any(
        not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", x) for x in (session, key) if x
    ):
        raise ValueError()
    limit = body.get("max_tokens", 256)
    if type(limit) is not int or not 1 <= limit <= 2048:
        raise ValueError()
    prior = []
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if session:
        if len(msgs) != 1 or msgs[0]["role"] != "user":
            raise ValueError()
        db.execute(
            "CREATE TABLE IF NOT EXISTS turns (sid TEXT, rid TEXT, digest TEXT, prompt TEXT, reply TEXT, PRIMARY KEY(sid,rid))"
        )
        row = db.execute(
            "SELECT digest,reply FROM turns WHERE sid=? AND rid=?", (session, key)
        ).fetchone()
        if row:
            if row[0] != digest:
                raise Conflict()
            with timing("replay"):
                return json.loads(row[1])
        history = db.execute(
            "SELECT prompt,reply FROM turns WHERE sid=? ORDER BY rowid DESC LIMIT 6",
            (session,),
        ).fetchall()
        for prompt, reply in reversed(history):
            prior.extend(
                [
                    dict(role="user", content=prompt),
                    json.loads(reply)["choices"][0]["message"],
                ]
            )
    with timing("api") as stats:
        payload = dict(
            model=model,
            messages=prior + msgs,
            max_tokens=limit,
            temperature=0,
            stream=False,
            chat_template_kwargs={"enable_thinking": False},
        )
        if policy.enabled:
            route = select(ports, model, policy, request)
            port = route.port
            if policy.budget:
                check_budget(route, payload, policy, request)
        else:
            port = choose(ports, model)
        result = request(port, "/v1/chat/completions", payload)
        text_reply(result, model)
        stats["usage"] = result.get("usage")
        if session:
            with db:
                db.execute(
                    "INSERT INTO turns VALUES (?,?,?,?,?)",
                    (session, key, digest, msgs[0]["content"], json.dumps(result)),
                )
        return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send(404, {})
        if not hmac.compare_digest(
            self.headers.get("Authorization", "").encode(), self.server.auth
        ):
            return self.send(401, {})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 32768:
                return self.send(413, {})
            body = json.loads(self.rfile.read(n))
            result = turn(
                self.server.db,
                body,
                self.server.ports,
                self.server.model,
                self.headers.get("X-Session", ""),
                self.headers.get("Idempotency-Key", ""),
                policy=self.server.policy,
            )
        except ContextLimit:
            return self.send(413, {"error": "context_limit"})
        except Conflict:
            return self.send(409, {})
        except (ValueError, RecursionError):
            return self.send(400, {})
        except (OSError, RuntimeError, sqlite3.Error, KeyError, TypeError, IndexError):
            return self.send(503, {})
        self.send(200, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18239)
    parser.add_argument("--ports", type=int, nargs="+", default=[18231])
    parser.add_argument("--model", default="evolution-4b")
    parser.add_argument("--state", type=Path, default=RUNTIME / "gateway")
    flags(parser)
    args = parser.parse_args()
    policy = Policy(args.min_context, args.require_gpu, args.require_idle, args.budget)
    if args.port in args.ports:
        parser.error("El gateway requiere un puerto propio")
    os.umask(0o077)
    args.state.mkdir(parents=True, exist_ok=True)
    key = args.state / "token"
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        if not key.exists():
            with key.open("x") as f:
                f.write(secrets.token_hex(32))
        token = key.read_text().strip()
        if not re.fullmatch("[0-9a-f]{64}", token):
            raise ValueError("Token inválido")
        server.auth = ("Bearer " + token).encode()
        server.ports, server.model, server.policy = args.ports, args.model, policy
        server.db = sqlite3.connect(args.state / (args.model.encode().hex() + ".sqlite"))
        server.serve_forever()


if __name__ == "__main__":
    main()
