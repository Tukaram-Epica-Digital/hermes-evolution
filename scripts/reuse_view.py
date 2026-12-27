"""Verify the three five-turn measurements and build the offline reuse viewer."""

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
DATA = ROOT / "data/reutilizacion.csv"
PAGE = ROOT / "docs/reutilizacion.html"
SHA = "dd3b2456187760cdd6546a3acb19d770d33d37ea75e57f7063b640176e699a60"
TRIAL = "70f7ba2b1686bc3ba6f929b798b137fdbd81107edb64ccdbad103d2e41efe084"
SIZES = ("largo", "medio", "corto")
STEPS = ("leer", "repetir", "centro", "cambiar", "volver")
FIELDS = "series step input_tokens cached new output reserve capacity first_us total_us stopped correct state_mib limit_mib".split()


def parse(data):
    reader = csv.reader(io.StringIO(data.decode("ascii")), strict=True)
    if next(reader, None) != FIELDS:
        raise ValueError("Cabecera incorrecta")
    plan = [(size, step) for size in SIZES for step in STEPS]
    groups = {size: [] for size in SIZES}
    for (size, step), line in zip(plan, reader, strict=True):
        if line[:2] != [size, step] or len(line) != len(FIELDS):
            raise ValueError("Turno fuera de orden")
        if not all(re.fullmatch(r"0|[1-9][0-9]{0,11}", v) for v in line[2:-2]):
            raise ValueError("Solo se admiten enteros")
        row = dict(zip(FIELDS[2:-2], map(int, line[2:-2]), strict=True))
        n = row["input_tokens"]
        if not (
            row["capacity"] == 262144
            and 0 < n <= row["capacity"] - row["reserve"]
            and row["reserve"] == (24 if step == "cambiar" else 96)
            and 0 < row["output"] <= row["reserve"]
            and row["cached"] + row["new"] == n
            and 0 < row["first_us"] <= row["total_us"]
            and row["correct"] <= row["stopped"] <= 1
        ):
            raise ValueError("Recuento incoherente")
        state, limit = line[-2:]
        if state or limit:
            if (
                not all(re.fullmatch(r"[1-9][0-9]{0,5}\.[0-9]{3}", v) for v in [state, limit])
                or not float(state) > float(limit) > 0
            ):
                raise ValueError("Aviso de capacidad inválido")
            row.update(state_mib=float(state), limit_mib=float(limit))
        groups[size].append(row)
    for size, series in groups.items():
        first, repeat, center, other, back = [r["input_tokens"] for r in series]
        if (
            first != repeat
            or center != back
            or not other < center < first
            or (size == "largo" and first != 262048)
            or (size == "corto" and first != 35584)
            or (size == "medio" and not 125000 <= first <= 135000)
        ):
            raise ValueError("Par no comparable")
    return list(groups.values())


TAPE = ROOT / "data/retorno.csv"
CAPTURE = "129a3daf9b203af82350f67b9ad3e1075f3cbfa4c8c3516009364ffa546fe899"
SENSORS = (
    "ms occupied cached processed reply active gpu temp power_cw mib output_centi used_dgib".split()
)


def read_tape(data, measures):
    reader = csv.reader(io.StringIO(data.decode("ascii")), strict=True)
    if next(reader, None) != SENSORS:
        raise ValueError("Cabecera de la captura incorrecta")
    rows = []
    for cells in reader:
        if len(cells) != len(SENSORS) or any(
            not (i == 10 and v == "") and not re.fullmatch(r"0|[1-9][0-9]{0,8}", v)
            for i, v in enumerate(cells)
        ):
            raise ValueError("Datos de muestra no válidos")
        row = [int(v) if v else None for v in cells]
        ms, n, cache, processed, reply, active, gpu, temp, power, allocation, rate, ram = row
        if not (
            (ms == 0 if not rows else 0 < ms - rows[-1][0] < 1600)
            and active <= 1
            and gpu <= 100
            and temp <= 130
            and power <= 50000
            and 21000 <= allocation <= 26500
            and 0 < ram <= 1280
            and 0 <= cache + processed <= n <= 262144
            and reply <= 96
            and (active or not (cache or processed or reply or rate))
            and (rate is None or rate <= 100000)
        ):
            raise ValueError("Lectura de telemetría incoherente")
        rows.append(row)
    if not 1200 < len(rows) < 2500 or rows[-1][0] < 600_000:
        raise ValueError("Duración incompleta")
    # Match the distinct active prefixes to the completed API calls. Seconds on this axis
    # refer to panel samples, not the timestamp of an HTTP event.
    first, repeat, center, change, back = measures

    def locate(test, after):
        pos = next((i for i in range(after + 1, len(rows)) if rows[i][5] and test(rows[i])), None)
        if pos is None:
            raise ValueError("No se encontró la transición")
        return pos

    a = locate(lambda r: r[1] >= first["input_tokens"] and r[2] == first["cached"], -1)
    b = locate(lambda r: r[2] == repeat["cached"] and r[1] >= repeat["input_tokens"], a)
    c = locate(lambda r: r[2] == center["cached"] and r[1] >= center["input_tokens"], b)
    d = locate(lambda r: r[1] == change["input_tokens"] and r[2] == change["cached"], c)
    e = locate(lambda r: r[1] > change["input_tokens"] and r[2] == back["cached"], d)
    f = locate(lambda r: r[1] >= back["input_tokens"] and r[2] == back["cached"], e)
    return dict(points=[a, b, c, d, e, f], rows=rows)


def component():
    data = DATA.read_bytes()
    tape = TAPE.read_bytes()
    if (
        hashlib.sha256(tape).hexdigest() != CAPTURE
        or hashlib.sha256(data).hexdigest() != SHA
        or hashlib.sha256((ROOT / "lab/vision_reuse.py").read_bytes()).hexdigest() != TRIAL
    ):
        raise ValueError("Han cambiado las medidas o el protocolo")
    js = (ROOT / "scripts/reuse_view.js").read_text(encoding="utf-8")
    css = (ROOT / "scripts/reuse_view.css").read_text(encoding="utf-8")
    series = parse(data)
    for marker, content in [
        ("__STYLES__", css),
        ("__MEASURES__", series),
        ("__TAPE__", read_tape(tape, series[0])),
    ]:
        if js.count(marker) != 1:
            raise ValueError("Plantilla incorrecta")
        js = js.replace(marker, json.dumps(content, separators=(",", ":"), ensure_ascii=False))
    cells = (ROOT / "viewer/cells.js").read_text(encoding="utf-8")
    target = "export function setupCapacityBoard("
    if cells.count("export ") != 1 or target not in cells or "import " in cells:
        raise ValueError("Revisa el módulo de proyección")
    return cells.replace(target, "function setupCapacityBoard(") + "\n" + js


def page():
    js = component() + "\nmountReuseStudy(document.querySelector('main'))\n"
    if "</script" in js.lower():
        raise ValueError("Cierre inesperado")
    digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    policy = f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<title>Reutilización de la entrada · Hermes Evolution</title>
<style>html{{background:#080e16;color:#e8f1fd;color-scheme:dark}}body{{margin:0}}</style></head>
<body><main></main><noscript>Activa JavaScript para consultar las quince mediciones.</noscript>
<script>{js}</script></body></html>
"""


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Verificar o reconstruir el visor de reutilización de entrada."
    )
    cli.add_argument("--write", action="store_true", help="Actualizar docs/reutilizacion.html")
    flags = cli.parse_args(args)
    data = page().encode("utf-8")
    if flags.write:
        if PAGE.is_symlink() or PAGE.resolve() != PAGE:
            raise ValueError("Ruta no válida")
        PAGE.write_bytes(data)
    if not PAGE.exists() or PAGE.read_bytes() != data:
        print("El visor no coincide con los datos y la plantilla.", file=sys.stderr)
        return 2
    print("3 registros · 15 peticiones · documento verificado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
