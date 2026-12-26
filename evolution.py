"""Portable preflight and routing for local, OpenAI-compatible llama.cpp servers."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from routing import DEFAULT, Policy, check_budget, flags, request, select, text_reply
from viewer.usage import counter_pipe, timing

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime"
CASES = [
    ("Calcula 37 + 15. Devuelve únicamente el número.", "52"),
    ("Factura FE-20. Devuelve solo la serie antes del guion.", "FE"),
    (
        "Informe A indica 84 euros. Informe B indica 115 euros. Devuelve solo el número de B, sin unidades.",
        "115",
    ),
    ("Devuelve solo el número que imprime Python con print(sum(range(4))).", "6"),
]


def choose(ports, model, probe=request, *, policy=DEFAULT):
    """Discovery is limited to engines that pass the requested checks."""
    return select(ports, model, policy, probe).port


def question(model, prompt, output=96):
    data = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": output,
        "temperature": 0,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    return data


def complete(port, model, prompt, *, output=96, route=None, policy=DEFAULT, stats=None):
    data = question(model, prompt, output)
    if policy.budget:
        if not route or route.port != port:
            raise RuntimeError("Se necesita una ruta verificada")
        check_budget(route, data, policy, request)
    result = request(port, "/v1/chat/completions", data)
    answer = text_reply(result, model)
    if stats is not None:
        stats["usage"] = result.get("usage")
    return answer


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
    parser.add_argument("action", choices=["demo", "check", "budget", "ask", "eval", "agent"])
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--ports", nargs="+", type=int, default=[18231, 18232])
    parser.add_argument("--model", default="evolution-4b")
    parser.add_argument(
        "--max-tokens", type=int, help="Reserva para ask o budget. Por defecto, 96."
    )
    flags(parser)
    args = parser.parse_args()
    if args.action == "demo":

        def fake(port, path):
            if port == 18231:
                raise ConnectionRefusedError()
            return {"status": "ok", "data": [{"id": "demo"}]}

        port = choose([18231, 18232], "demo", fake)
        print(f"SIMULACIÓN OK · principal caído → réplica {port} · cero peticiones reales")
        return 0
    if args.action in ("ask", "agent", "budget") and not args.prompt:
        parser.error("Se necesita una pregunta")
    if args.budget and args.action not in ("ask", "budget"):
        parser.error("La comprobación de tokens solo admite ask y budget")
    if args.max_tokens is not None and (
        args.action not in ("ask", "budget") or not 1 <= args.max_tokens <= 32768
    ):
        parser.error("Se requieren entre 1 y 32.768 tokens para ask o budget")
    if args.min_context < 0 or not args.model.strip():
        parser.error("Contexto o alias incorrecto")
    output = args.max_tokens or 96
    floor = max(
        args.min_context,
        64000
        if args.action == "agent" and (args.min_context or args.require_gpu or args.require_idle)
        else 0,
    )
    policy = Policy(
        floor, args.require_gpu, args.require_idle, args.budget or args.action == "budget"
    )
    route = select(args.ports, args.model, policy, request)
    port = route.port
    url = f"http://127.0.0.1:{port}/v1"
    print(f"Ruta verificada {args.model} → {url}", file=sys.stderr)
    if args.action == "budget":
        measured = check_budget(route, question(args.model, args.prompt, output), policy, request)
        print(json.dumps(measured, ensure_ascii=False))
        return 0
    if args.action == "check" and policy.enabled:
        print(json.dumps(route.public(), ensure_ascii=False))
    if args.action == "eval":
        return evaluate(port, args.model)
    if args.action == "ask":
        with timing("ask") as stats:
            print(
                complete(
                    port,
                    args.model,
                    args.prompt,
                    output=output,
                    route=route,
                    policy=policy,
                    stats=stats,
                )
            )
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
        with timing("agent") as stats, counter_pipe(stats) as counters:
            code = subprocess.run(
                [
                    str(agent),
                    "-IB",
                    str(ROOT / "scripts/agent.py"),
                    url,
                    args.model,
                    *map(str, counters),
                ],
                pass_fds=counters,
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
