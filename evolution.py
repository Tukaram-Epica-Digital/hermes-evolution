"""Portable preflight and routing for local, OpenAI-compatible llama.cpp servers."""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request as http
from pathlib import Path

from viewer.usage import timing

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime"
CLIENT = http.build_opener(http.ProxyHandler({}))
CASES = [
    ("Calcula 37 + 15. Devuelve únicamente el número.", "52"),
    ("Factura FE-20. Devuelve solo la serie antes del guion.", "FE"),
    (
        "Informe A indica 84 euros. Informe B indica 115 euros. Devuelve solo el número de B, sin unidades.",
        "115",
    ),
    ("Devuelve solo el número que imprime Python con print(sum(range(4))).", "6"),
]


def request(port, path, body=None):
    if not 1 <= port <= 65535:
        raise ValueError("Puerto fuera de rango")
    url = f"http://127.0.0.1:{port}{path}"
    data = None if body is None else json.dumps(body).encode()
    req = http.Request(url, data, {"Content-Type": "application/json"})
    with CLIENT.open(req, timeout=3 if data is None else 240) as response:
        return json.load(response)


def choose(ports, model, probe=request):
    """Fail over before sending a prompt. Never replay a completion."""
    errors = []
    for port in ports:
        try:
            if probe(port, "/health").get("status") != "ok":
                raise ValueError("motor ocupado o cargando")
            ids = [row["id"] for row in probe(port, "/v1/models")["data"]]
            if model not in ids:
                raise ValueError("alias distinto")
            return port
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{port} ({exc})")
    raise RuntimeError("Sin ruta disponible para " + model + " en " + ", ".join(errors))


def complete(port, model, prompt):
    data = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 96,
        "temperature": 0,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    result = request(port, "/v1/chat/completions", data)
    choice = result["choices"][0]
    if choice["finish_reason"] != "stop":
        raise RuntimeError("Generación incompleta")
    return choice["message"]["content"].strip()


def evaluate(port, model):
    correct = 0
    for i, (prompt, expected) in enumerate(CASES, 1):
        start = time.monotonic()
        answer = complete(port, model, prompt)
        ok = answer == expected
        correct += int(ok)
        print(
            json.dumps(
                {
                    "case": i,
                    "correct": ok,
                    "seconds": round(time.monotonic() - start, 3),
                }
            )
        )
    print(f"{correct}/{len(CASES)}")
    return 0 if correct == len(CASES) else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["demo", "check", "ask", "eval", "agent"])
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--ports", nargs="+", type=int, default=[18231, 18232])
    parser.add_argument("--model", default="evolution-4b")
    args = parser.parse_args()
    if args.action == "demo":

        def fake(port, path):
            if port == 18231:
                raise ConnectionRefusedError()
            return {"status": "ok", "data": [{"id": "demo"}]}

        port = choose([18231, 18232], "demo", fake)
        print(
            f"SIMULACIÓN OK · principal caído → réplica {port} · cero peticiones reales"
        )
        return 0
    if args.action in ("ask", "agent") and not args.prompt:
        parser.error("Se necesita una pregunta")
    port = choose(args.ports, args.model)
    url = f"http://127.0.0.1:{port}/v1"
    print(f"Ruta verificada {args.model} → {url}", file=sys.stderr)
    if args.action == "eval":
        return evaluate(port, args.model)
    if args.action == "ask":
        with timing("ask"):
            print(complete(port, args.model, args.prompt))
    if args.action == "agent":
        agent = RUNTIME / "agent/.venv/bin/python"
        if not agent.exists():
            raise RuntimeError("Ejecuta bash scripts/install.sh agent")
        (RUNTIME / "profile-text").mkdir(mode=0o700, exist_ok=True)
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": str(RUNTIME / "profile-text"),
            "HERMES_HOME": str(RUNTIME / "profile-text"),
            "NO_PROXY": "localhost,127.0.0.1",
            "LANG": "C.UTF-8",
        }
        with timing("agent") as stats:
            code = subprocess.run(
                [str(agent), "-IB", str(ROOT / "scripts/agent.py"), url, args.model],
                input=args.prompt,
                text=True,
                check=False,
                env=env,
                cwd=RUNTIME / "profile-text",
            ).returncode
            stats["ok"] = code == 0
            return code
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as error:
        sys.exit(f"ERROR {error}")
