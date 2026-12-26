"""One text-only turn using the pinned Hermes library in a dedicated profile."""

import os
import struct
import sys
from contextlib import suppress

from run_agent import AIAgent

url, model, *counters = sys.argv[1:]
descriptor = int(counters[0]) if counters else None
if descriptor is not None:
    with suppress(OSError):
        os.set_inheritable(descriptor, False)
agent = AIAgent(
    base_url=url,
    provider="custom",
    api_key="local",
    model=model,
    max_iterations=2,
    enabled_toolsets=[],
    quiet_mode=True,
    skip_context_files=True,
    skip_memory=True,
    skip_background_review=True,
    max_tokens=256,
    request_overrides={"temperature": 0},
)
try:
    if agent.tools:
        raise SystemExit("Perfil de texto con herramientas inesperadas")
    result = agent.run_conversation(sys.stdin.read())
    if result.get("error") or not result.get("final_response"):
        raise SystemExit(result.get("error") or "Sin respuesta final")
    print(result["final_response"])
    if descriptor is not None:
        pair = (
            getattr(agent, "session_prompt_tokens", None),
            getattr(agent, "session_completion_tokens", None),
        )
        if all(type(n) is int and 0 <= n < 2**31 for n in pair):
            with suppress(OSError):
                os.write(descriptor, struct.pack("!II", *pair))
finally:
    agent.close()
