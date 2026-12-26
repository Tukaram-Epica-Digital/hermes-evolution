"""Build the portable paired comparison from the published CSV files. No JavaScript."""

import argparse
from dataclasses import dataclass
from html import escape
from pathlib import Path

if __package__:
    from .results import DATA, quality
else:
    from results import DATA, quality

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "comparacion.html"
STYLE = Path(__file__).with_suffix(".css")


@dataclass(frozen=True)
class Trial:
    slug: str
    question: str
    banks: tuple
    methods: tuple
    note: str


TRIALS = (
    Trial(
        "v25",
        "¿Sirve pedir más precisión?",
        ("v4", "v25"),
        ("control", "precision"),
        "V4 reúne ejercicios conocidos. V25 conserva las familias de tareas y cambia los textos. Las instrucciones de precisión se aplican antes de pedir la respuesta.",
    ),
    Trial(
        "v26",
        "¿Mejora si comprobamos los campos?",
        ("v4", "v25", "A", "B"),
        ("control", "precision", "contracts"),
        "A y B son las dos series nuevas. La aplicación conoce la operación y el documento autorizado. En los casos de herramienta puede entregar directamente el resultado validado.",
    ),
)
METHODS = {
    "control": ("Control", "Petición de referencia."),
    "precision": ("Precisión", "Instrucciones adicionales para la respuesta."),
    "contracts": ("Campos", "Validación y cálculo de la aplicación."),
    "evidence": ("Selección", "Elección entre los datos presentes en el texto."),
}
METRICS = (
    ("hits", "Aciertos", "Respuestas correctas de 100. La línea marca el objetivo de 94."),
    ("tools", "Herramientas", "Lecturas correctas de 10. Se comprueba también la respuesta final."),
    ("p95", "P95", "Segundos hasta completar el 95 % de las tareas. Menos es mejor."),
    (
        "cost",
        "s por acierto",
        "Tiempo de todos los intentos dividido por aciertos. Menos es mejor.",
    ),
)


def num(n, decimals=0):
    return "—" if n is None else f"{n:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def load(trial):
    with (DATA / (trial.slug + ".csv")).open(encoding="utf-8") as file:
        return quality(file, trial.banks, trial.methods)


def measures(row):
    hits, tools, _, _, _, p95, total = row
    return (hits, tools, p95, total / hits if hits else None)


def qualifies(row):
    return row[0] >= 94 and row[1] == 10 and row[3] == 0


def choice(group, key, name, checked):
    uid = f"{group}-{key}"
    active = " checked" if checked else ""
    return (
        f'<input type="radio" name="{group}" value="{key}" id="{uid}"{active}>'
        f'<label for="{uid}">{escape(name)}</label>'
    )


def totals(rows, method):
    selected = [r for k, r in rows.items() if k[2] == method]
    correct = sum(r[0] for r in selected)
    n = len(selected)
    ready = sum(map(qualifies, selected))
    tools = sum(r[1] for r in selected)
    requests = sum(r[2] for r in selected)
    seconds = sum(r[6] for r in selected)
    cost = num(seconds / correct if correct else None, 3)
    return (
        f'<article class="summary {method}"><h3>{METHODS[method][0]}</h3>'
        f'<p class="quantity">{num(correct)}<small> / {num(n * 100)} aciertos</small></p>'
        f'<p class="summary-info">{escape(METHODS[method][1])}</p>'
        f"<dl><div><dt>Herramientas</dt><dd>{tools} / {n * 10}</dd></div>"
        f"<div><dt>Objetivo de calidad</dt><dd>{ready} / {n}</dd></div>"
        f"<div><dt>Solicitudes</dt><dd>{num(requests)}</dd></div>"
        f"<div><dt>s por acierto</dt><dd>{cost}</dd></div></dl></article>"
    )


def bar(method, row, limits):
    ok = qualifies(row)
    title = "Cumple el criterio de calidad" if ok else "Falta algún requisito de calidad"
    icon = "✓" if ok else "·"
    out = [f'<div class="bar {method}"><span>{METHODS[method][0]}</span>']
    for i, ((key, label, _), value, maximum) in enumerate(
        zip(METRICS, measures(row), limits, strict=True)
    ):
        width = 100 * (value or 0) / maximum
        text = num(value, 0 if i < 2 else 3)
        out.append(
            f'<div class="gauge {key}"><span class="track" aria-hidden="true">'
            f'<i style="width:{width:.2f}%"></i></span><b><span class="sr">{label} </span>{text}</b></div>'
        )
    return (
        "".join(out)
        + f'<span class="criterion" title="{title}"><span class="sr">{title}</span><span aria-hidden="true">{icon}</span></span></div>'
    )


def card(trial, bank, engine, rows, limits):
    name = "Distribuido" if engine == "A" else "Réplica"
    group = [(method, rows[(bank, engine, method)]) for method in trial.methods]
    bars = "".join(bar(tag, r, limits) for tag, r in group)
    more = ""
    for tag, r in group:
        hits, tools, calls, errors, median, p95, total = r
        more += (
            f'<div class="readout"><strong>{METHODS[tag][0]}</strong><dl>'
            f"<div><dt>Aciertos</dt><dd>{hits} / 100</dd></div><div><dt>Herramientas</dt><dd>{tools} / 10</dd></div>"
            f"<div><dt>Mediana</dt><dd>{num(median, 3)} s</dd></div><div><dt>P95</dt><dd>{num(p95, 3)} s</dd></div>"
            f"<div><dt>Total</dt><dd>{num(total, 3)} s</dd></div><div><dt>Solicitudes</dt><dd>{calls}</dd></div>"
            f"<div><dt>Errores de transporte</dt><dd>{errors}</dd></div></dl></div>"
        )
    return (
        f'<article class="card"><h4>Banco {bank.upper()} <span>{name} · {engine}</span></h4>'
        f'{bars}<details><summary>Ver cifras<span class="sr"> del banco {bank.upper()}, motor {engine}</span></summary>{more}</details></article>'
    )


def section(trial, rows):
    s = trial.slug
    groups = [measures(r) for r in rows.values()]
    limits = (
        100,
        10,
        max(r[2] for r in groups),
        max((r[3] for r in groups if r[3] is not None), default=1),
    )
    first = trial.methods[0]
    best = trial.methods[-1]
    chunks = 2 * len(trial.banks)
    goals = sum(qualifies(r) for k, r in rows.items() if k[2] == best)
    correct = lambda tag: sum(r[0] for k, r in rows.items() if k[2] == tag)
    attempts = len(rows) * 100
    errors = sum(r[3] for r in rows.values())
    diff = correct(best) - correct(first)
    comparison = "más" if diff >= 0 else "menos"
    summary = "".join(totals(rows, m) for m in trial.methods)
    values = "".join(
        card(trial, bank, engine, rows, limits) for bank in trial.banks for engine in ("A", "B")
    )
    modes = "".join(choice(s, k, label, i == 0) for i, (k, label, _) in enumerate(METRICS))
    helptext = "".join(f'<p class="help {k}">{escape(note)}</p>' for k, _, note in METRICS)
    return f"""<section class="study {s}" aria-labelledby="heading-{s}">
<p class="eyebrow">{s.upper()} · {num(attempts)} tareas · {num(sum(r[2] for r in rows.values()))} solicitudes · {errors} errores de transporte</p>
<h2 id="heading-{s}">{escape(trial.question)}</h2>
<p class="note">{escape(trial.note)}</p>
<div class="summaries n{len(trial.methods)}">{summary}</div>
<p class="take"><strong>{METHODS[best][0]}</strong> consigue {abs(diff)} aciertos {comparison} que {METHODS[first][0]} sobre {num(chunks * 100)} tareas por perfil.
Alcanza el objetivo en <strong>{goals} de {chunks}</strong> combinaciones de banco y motor.</p>
<fieldset class="measures"><legend>Por banco y motor</legend>
{modes}
<div class="body">{helptext}
<p class="key"><span>✓</span> Al menos 94 aciertos, las diez lecturas correctas y cero errores de transporte.</p>
<div class="cards">{values}</div></div>
</fieldset></section>"""


def render(trials=TRIALS):
    css = STYLE.read_text(encoding="utf-8")
    selector = []
    sections = []
    options = []
    for trial in reversed(trials):
        rows = load(trial)
        sections.append(section(trial, rows))
        options.append(choice("test", trial.slug, trial.slug.upper(), trial == trials[-1]))
        selector.append(f"#test-{trial.slug}:checked ~ .{trial.slug}{{display:block}}")
    for key, _, _ in METRICS:
        selector.append(f'input[value="{key}"]:checked ~ .body .gauge.{key}{{display:grid}}')
        selector.append(f'input[value="{key}"]:checked ~ .body .help.{key}{{display:block}}')
    core = f"""<main class="he-report">
<div class="top"><div class="signature"><i></i><i></i><i></i></div>Hermes Evolution <span>Diciembre de 2026</span></div>
<h1>Calidad y tiempo por tarea</h1>
<p class="lead">Qwen4 · 35B · Dos DGX Spark · Ensayos cerrados</p>
<fieldset class="trials"><legend class="sr">Elegir ensayo</legend>
{"".join(options)}
{"".join(sections)}
</fieldset>
<aside><h2>Cómo leer las cifras</h2>
<p>El motor A reparte las capas entre las dos máquinas. El B trabaja en la segunda. Cada tarjeta recoge 100 primeros intentos por perfil, incluidos los diez casos de herramienta. Sus lecturas son simuladas y no tienen efectos externos.</p>
<p>Las barras de tiempo comparten escala dentro del ensayo elegido. Las solicitudes se alternan por pregunta. La caché puede modificar los tiempos. Los ensayos comparten algunos ejercicios y no deben sumarse como si fueran preguntas independientes.</p>
<p>Los bancos se generan a partir de plantillas. El objetivo por banco solo mide calidad. Para cambiar el servicio también importan los permisos, la conservación de la sesión y la latencia bajo carga.</p></aside>
</main>"""
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hermes Evolution · Comparación de ensayos</title><link rel="icon" href="data:,">
<style>{css}{chr(10).join(selector)}</style></head>
<body>{core}</body></html>
"""


def main():
    cli = argparse.ArgumentParser(description="Genera la comparación visual desde los CSV.")
    cli.add_argument("--check", action="store_true", help="Verifica el informe sin escribir.")
    args = cli.parse_args()
    page = render().encode()
    if args.check:
        if OUT.read_bytes() != page:
            raise SystemExit("El informe no corresponde a las tablas.")
    else:
        OUT.write_bytes(page)
    print("Comparación verificada" if args.check else "Comparación generada", len(page))


if __name__ == "__main__":
    main()
