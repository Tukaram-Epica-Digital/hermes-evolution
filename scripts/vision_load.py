"""Build the portable Qwen3-VL context trace using only the measured CSV and local assets."""

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/vision-load.csv"
PAGE = ROOT / "docs/carga-256k.html"
SHA = "22470fb5b07ba4bfa8b976cfa65f9c1a11ba6eceed79f4cea01e4c77c557fa81"
FIELDS = "us mib gpu active changed reading capacity occupied cache processed n tps prefill".split()


def read(raw):
    rows = csv.reader(io.StringIO(raw.decode("ascii")))
    if next(rows, None) != FIELDS:
        raise ValueError("Cabecera incorrecta")
    frames = []
    for values in rows:
        point = []
        for k, value in zip(FIELDS, values, strict=True):
            optional = k in ("tps", "prefill")
            if optional and not value:
                number = None
            elif re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?" if optional else r"[0-9]{1,9}", value):
                number = float(value) if "." in value else int(value)
            else:
                raise ValueError("Contador no válido")
            point.append(number)
        t, mib, gpu, busy, change, reading, capacity, used, reused, processed, n, _, _ = point
        if (
            (not frames and t != 0)
            or (frames and not 0 < t - frames[-1][0] <= 1_600_000)
            or mib != 24788
            or gpu > 100
            or capacity != 262144
            or not reused <= used <= capacity
            or processed + reused > capacity
            or not {busy, change, reading} <= {0, 1}
            or (not busy and (n or processed or reused or change or reading))
            # A half-second sample can cover both prefill and the first generated tokens.
            or (n and processed + reused + n > capacity)
            or bool(change) != bool(busy and (not frames or not frames[-1][3]))
        ):
            raise ValueError("Muestra no válida")
        frames.append(point)
    if len(frames) != 962 or hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Se necesita la serie completa verificada")
    return frames


def component():
    marks = read(DATA.read_bytes())
    js = (ROOT / "scripts/vision_load.js").read_text(encoding="utf-8")
    cells = (ROOT / "viewer/cells.js").read_text(encoding="utf-8")
    binding = "export function setupCapacityBoard("
    if cells.count(binding) != 1 or cells.count("export ") != 1 or "import " in cells:
        raise ValueError("Revisa el módulo de proyección")
    # Keep the downloadable document offline. It has no module loader.
    js = cells.replace(binding, "function setupCapacityBoard(") + "\n" + js
    css = (ROOT / "scripts/vision_load.css").read_text(encoding="utf-8")
    for marker, content in (("__SAMPLES__", marks), ("__STYLES__", css)):
        if js.count(marker) != 1:
            raise ValueError("Plantilla incorrecta")
        js = js.replace(marker, json.dumps(content, separators=(",", ":"), ensure_ascii=False))
    if "</script" in js.lower():
        raise ValueError("Cierre inesperado")
    return js


def page():
    js = component() + "\nmountVisionTrace(document.querySelector('main'))\n"
    sig = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    policy = f"default-src 'none'; script-src 'sha256-{sig}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<title>Visión a 256k · Hermes Evolution</title>
<style>html{{background:#080e16;color:#e8f1fd;color-scheme:dark}}body{{margin:0}}</style></head>
<body><main></main><noscript>Activa JavaScript para explorar las 962 muestras del motor de visión.</noscript>
<script>{js}</script></body></html>
"""


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verificar o reconstruir el registro portátil de visión."
    )
    cli.add_argument("--write", action="store_true", help="Actualizar docs/carga-256k.html")
    flags = cli.parse_args(args)
    data = page().encode("utf-8")
    if flags.write:
        if PAGE.is_symlink() or PAGE.resolve() != PAGE:
            raise ValueError("Ruta no válida")
        PAGE.write_bytes(data)
    if not PAGE.exists() or PAGE.read_bytes() != data:
        print("El registro no coincide con los datos y la plantilla.", file=sys.stderr)
        return 2
    print("962 muestras · 262.144 posiciones · documento verificado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
