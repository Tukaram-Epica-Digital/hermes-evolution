"""Authenticated smoke test. Never write the token to logs."""

import json
from pathlib import Path
import urllib.request as http

key = Path(".runtime/gateway/token").read_text().strip()
client = http.build_opener(http.ProxyHandler({}))
with client.open("http://127.0.0.1:18231/v1/models", timeout=5) as r:
    model = json.load(r)["data"][0]["id"]
body = dict(
    model=model,
    messages=[dict(role="user", content="Responde solo con el resultado de 37 + 15.")],
)
req = http.Request(
    "http://127.0.0.1:18239/v1/chat/completions",
    json.dumps(body).encode(),
    {"Content-Type": "application/json", "Authorization": "Bearer " + key},
)
with client.open(req, timeout=240) as r:
    answer = json.load(r)["choices"][0]["message"]["content"].strip()
print("Gateway", model, "OK" if answer == "52" else "Respuesta incorrecta")
raise SystemExit(0 if answer == "52" else 3)
