"""Build the portable paired comparison from the published CSV files. No JavaScript."""

import argparse
from dataclasses import dataclass
from html import escape
from pathlib import Path

if __package__:
    from . import pairs
    from .results import DATA, quality
else:
    import pairs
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
    Trial(
        "v27",
        "¿Mejora elegir datos de la fuente?",
        ("v4", "v25", "A", "B", "C", "D"),
        ("contracts", "evidence"),
        "C y D añaden dos series de prueba. Selección restringe los valores al texto de origen en 210 tareas. Las demás conservan la función de V26. Las diez lecturas de cada grupo tienen permiso previo.",
    ),
    Trial(
        "v29",
        "¿Ayuda separar la pregunta de las filas?",
        ("v4", "v25", "A", "B", "C", "D", "E", "F"),
        ("evidence", "intent"),
        "E y F incorporan nuevas preguntas. Consulta envía solo la pregunta al modelo en los registros. La aplicación filtra y ordena los eventos. Las otras nueve familias usan el mismo método en ambos perfiles.",
    ),
    Trial(
        "v52",
        "¿Ayuda ocultar las cifras al modelo?",
        ("v4", "v25", "A", "B", "C", "D", "E", "F", "I", "J"),
        ("intent", "positions"),
        "I y J añaden dos bancos. Posiciones oculta las cifras de carga e inventario y pide su función. En partes con separadores, recibe solo la pregunta de prioridad. En V52 se exigen los campos correctos en ambos perfiles, incluso si un error da el mismo resultado final.",
    ),
    Trial(
        "v64",
        "¿Qué mejora al leer directamente los campos etiquetados?",
        ("K", "L"),
        ("intent", "receipts"),
        "K y L son dos series nuevas. Partes resolvió localmente 30 de 100 preguntas de K y 17 de 100 de L por motor. Las demás siguieron la ruta Consulta. El reloj incluye la decisión local. Solicitudes cuenta los envíos al modelo. Los aciertos se miden sobre las cien preguntas.",
    ),
)
METHODS = {
    "control": ("Control", "Petición de referencia."),
    "precision": ("Precisión", "Instrucciones adicionales para la respuesta."),
    "contracts": ("Campos", "Validación y cálculo de la aplicación."),
    "receipts": ("Partes", "Lectura local de campos inequívocos."),
    "positions": ("Posiciones", "Orden de los campos y búsqueda de prioridad."),
    "intent": ("Consulta", "Categoría y orden a partir de la pregunta."),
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


FAMILIES = {
    "es": "Idioma",
    "python": "Python",
    "orden": "Orden",
    "estado": "Estado",
    "tool": "Lectura",
    "json": "JSON",
    "prioridad": "Prioridad",
    "inventario": "Inventario",
    "nvme": "NVMe",
    "continuidad": "Continuidad",
    "log": "Registros",
    "recuerdo": "Recuerdo",
    "factura": "Factura",
    "capacidad": "Capacidad",
}
OUTCOMES = ("Ambos aciertan", "Aciertos nuevos", "Aciertos perdidos", "Ambos fallan")


def load_pairs(trial, rows):
    with (DATA / (trial.slug + "-pairs.csv")).open(encoding="utf-8") as file:
        return pairs.load_pairs(file, trial.banks, trial.methods, rows)


def movement(selected, first, last):
    summary = pairs.combine(pairs.combine(group.values()) for group in selected.values())
    fields = []
    for name, value, tag in zip(OUTCOMES, summary, ("same", "gain", "loss", "miss"), strict=True):
        fields.append(f'<div class="{tag}"><dt>{name}</dt><dd>{num(value)}</dd></div>')
    return f'<div class="movement"><h3>Pregunta a pregunta · {METHODS[first][0]} → {METHODS[last][0]}</h3><dl>{"".join(fields)}</dl></div>'


def comparison(group, first, last):
    def change(tag, value):
        return f'<td class="{tag if value else ""}">{value}</td>'

    rows = []
    for family, values in sorted(
        group.items(), key=lambda kv: (-kv[1].loss, -kv[1].gain, -kv[1].miss, FAMILIES[kv[0]])
    ):
        rows.append(
            f'<tr><th scope="row">{FAMILIES[family]}</th><td>{values.both}</td>'
            f"{change('gain', values.gain)}{change('loss', values.loss)}<td>{values.miss}</td></tr>"
        )
    headings = "".join(
        f'<th scope="col" aria-label="{label}">{short}</th>'
        for label, short in zip(OUTCOMES, ("Ambos", "Gana", "Pierde", "Fallan"), strict=True)
    )
    return (
        f'<table class="paired"><caption>{METHODS[first][0]} → {METHODS[last][0]} · 10 por tarea</caption>'
        f'<thead><tr><th scope="col">Tarea</th>{headings}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
    )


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
    local = (
        f"<div><dt>Sin modelo</dt><dd>{n * 100 - requests}</dd></div>"
        if method == "receipts"
        else ""
    )
    return (
        f'<article class="summary {method}"><h3>{METHODS[method][0]}</h3>'
        f'<p class="quantity">{num(correct)}<small> / {num(n * 100)} aciertos</small></p>'
        f'<p class="summary-info">{escape(METHODS[method][1])}</p>'
        f"<dl><div><dt>Herramientas</dt><dd>{tools} / {n * 10}</dd></div>"
        f"<div><dt>Objetivo de calidad</dt><dd>{ready} / {n}</dd></div>"
        f"<div><dt>Solicitudes</dt><dd>{num(requests)}</dd></div>{local}"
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


def card(trial, bank, engine, rows, limits, group_pairs):
    name = "Distribuido" if engine == "A" else "Réplica"
    group = [(method, rows[(bank, engine, method)]) for method in trial.methods]
    bars = "".join(bar(tag, r, limits) for tag, r in group)
    more = ""
    for tag, r in group:
        hits, tools, calls, errors, median, p95, total = r
        local = (
            f"<div><dt>Sin modelo</dt><dd>{100 - calls}</dd></div>" if tag == "receipts" else ""
        )
        more += (
            f'<div class="readout"><strong>{METHODS[tag][0]}</strong><dl>'
            f"<div><dt>Aciertos</dt><dd>{hits} / 100</dd></div><div><dt>Herramientas</dt><dd>{tools} / 10</dd></div>"
            f"<div><dt>Mediana</dt><dd>{num(median, 3)} s</dd></div><div><dt>P95</dt><dd>{num(p95, 3)} s</dd></div>"
            f"<div><dt>Total</dt><dd>{num(total, 3)} s</dd></div><div><dt>Solicitudes</dt><dd>{calls}</dd></div>{local}"
            f"<div><dt>Errores de transporte</dt><dd>{errors}</dd></div></dl></div>"
        )
    more += comparison(group_pairs, trial.methods[0], trial.methods[-1])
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
    selected = pairs.subset(load_pairs(trial, rows), first, best)
    changes = movement(selected, first, best)
    summary = "".join(totals(rows, m) for m in trial.methods)
    values = "".join(
        card(trial, bank, engine, rows, limits, selected[bank, engine])
        for bank in trial.banks
        for engine in ("A", "B")
    )
    modes = "".join(choice(s, k, label, i == 0) for i, (k, label, _) in enumerate(METRICS))
    helptext = "".join(f'<p class="help {k}">{escape(note)}</p>' for k, _, note in METRICS)
    return f"""<section class="study {s}" aria-labelledby="heading-{s}">
<p class="eyebrow">{s.upper()} · {num(attempts)} tareas · {num(sum(r[2] for r in rows.values()))} solicitudes · {errors} errores de transporte</p>
<h2 id="heading-{s}">{escape(trial.question)}</h2>
<p class="note">{escape(trial.note)}</p>
<div class="summaries n{len(trial.methods)}">{summary}</div>
{changes}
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
<p>La comparación por pregunta usa el mismo ejercicio en el mismo motor. Gana si solo acierta el segundo perfil y pierde si solo acierta el primero. Abre cada tarjeta para revisar las diez familias. Algunos ejercicios usan el mismo código en ambos perfiles. Una diferencia observada en ellos puede aparecer al repetir el cálculo.</p>
<p>Las barras de tiempo comparten escala dentro del ensayo elegido. Las solicitudes se alternan por pregunta. La caché puede modificar los tiempos. Los ensayos comparten algunos ejercicios y no deben sumarse como si fueran preguntas independientes.</p>
<p>Los bancos se generan a partir de plantillas. El objetivo por banco solo mide calidad. Para cambiar el servicio también importan los permisos, la conservación de la sesión y la latencia bajo carga.</p></aside>
</main>"""
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hermes Evolution · Comparación de ensayos</title><link rel="icon" href="data:,">
<style>{css}{chr(10).join(selector)}</style></head>
<body>{core}</body></html>
"""


def print_pairs(trial):
    from itertools import combinations

    data = load_pairs(trial, load(trial))
    for before, after in combinations(trial.methods, 2):
        groups = pairs.by_family(pairs.subset(data, before, after))
        print(f"\n{trial.slug} · {before} → {after} · ambos motores")
        print(
            f"{'Familia':14s} {'Casos':>6s} {'Ambos':>7s} {'Gana':>6s} {'Pierde':>6s} {'Fallan':>6s}"
        )
        for family, values in [
            *((FAMILIES[k], v) for k, v in sorted(groups.items())),
            ("Total", pairs.combine(groups.values())),
        ]:
            print(
                f"{family:14s} {sum(values):6d} {values.both:7d} {values.gain:6d} {values.loss:6d} {values.miss:6d}"
            )


def main():
    cli = argparse.ArgumentParser(description="Genera la comparación visual desde los CSV.")
    cli.add_argument("--check", action="store_true", help="Verifica el informe sin escribir.")
    cli.add_argument(
        "--pairs",
        choices=[t.slug for t in TRIALS],
        help="Compara los perfiles por familia sin escribir archivos.",
    )
    args = cli.parse_args()
    if args.pairs:
        if args.check:
            cli.error("Elige --check o --pairs")
        for trial in TRIALS:
            if trial.slug == args.pairs:
                print_pairs(trial)
        return
    page = render().encode()
    if args.check:
        if OUT.read_bytes() != page:
            raise SystemExit("El informe no corresponde a las tablas.")
    else:
        OUT.write_bytes(page)
    print("Comparación verificada" if args.check else "Comparación generada", len(page))


if __name__ == "__main__":
    main()
