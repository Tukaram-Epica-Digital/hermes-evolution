"""One text-only turn using the pinned Hermes library in a dedicated profile."""

import sys

from run_agent import AIAgent

url, model = sys.argv[1:]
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
finally:
    agent.close()
