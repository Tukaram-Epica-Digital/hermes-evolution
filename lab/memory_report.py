"""Inspect the anonymous continuity trial receipts offline. No agent or server is contacted."""

import argparse
import csv
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data/memoria.csv"
STUDIES = {
    "v28": ("original", "short", "full", "window", "prepare", "local", "parallel"),
    "v47": ("bound", "handoff", "combined"),
    "v49": ("lean", "leanprep"),
    "v50": ("peer", "peerbrief", "peerprep"),
    "v53": ("wide", "widepeer", "soft", "softpeer"),
    "v51": ("direct", "directbrief", "fastpeer", "fastbrief"),
}
PRIMARY = {profile: v for v, group in STUDIES.items() for profile in group}
BITS = "extra done passed valid clean stopped fixture_stop recall route_verified summary_replica".split()
REQUESTS = "route_verified route_count route_ok summary_replica".split()
EXTENDED = "hits carried extra_s extra_peak_s extra_xml".split()
BROWSER = "other_tools pool_main pool_peer total_s peak_s peak_turn approved_s source_tokens written reads executions recall".split()
CORE = "run profile extra done passed valid clean summaries calls generated summary_s background_s prepared promoted rejected limited api_errors min_gib stopped fixture_stop".split()
HEADER = CORE + BROWSER + EXTENDED + REQUESTS + ["direct_requests"]
DECIMALS = "total_s peak_s approved_s summary_s background_s min_gib extra_s extra_peak_s".split()


def require(condition):
    if not condition:
        raise ValueError("Recibo incompleto o incoherente")


def parse(raw):
    require(set(raw) == set(HEADER) and raw["profile"] in PRIMARY)
    row = {"profile": raw["profile"]}
    for key in HEADER:
        if key == "profile":
            continue
        value = raw[key]
        require(isinstance(value, str))
        if not value:
            row[key] = None
            continue
        decimal = key in DECIMALS
        require(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,3})?" if decimal else r"[0-9]{1,10}", value))
        row[key] = float(value) if decimal else int(value)
        if key in BITS:
            require(row[key] in (0, 1))
    optional = set()
    profile = row["profile"]
    study = PRIMARY[profile]
    halted = row["stopped"] or row["fixture_stop"]
    if not row["extra"] or halted:
        optional.update(EXTENDED)
    if halted:
        optional.update([*BROWSER, "summaries"])
    if study not in ("v50", "v51", "v53"):
        optional.update(REQUESTS)
    if study not in ("v51", "v53"):
        optional.add("direct_requests")
    require({k for k, v in row.items() if v is None} == optional)
    require(row["done"] == 1 and row["run"] >= 1)
    require(row["calls"] >= row["rejected"] and row["calls"] >= row["limited"])
    require(row["summary_s"] >= row["background_s"] and row["min_gib"] > 0)
    require(row["promoted"] <= row["prepared"])
    if row["clean"]:
        require(not (row["api_errors"] or row["limited"] or row["rejected"]))
    require(row["calls"] > 0 or not (row["generated"] or row["summary_s"] or row["clean"]))
    if study in ("v50", "v51", "v53"):
        require(row["route_ok"] <= row["route_count"])
        require(
            row["summary_replica"]
            == int(
                study == "v50" or profile.startswith("fast") or profile in ("widepeer", "softpeer")
            )
        )
        if row["route_verified"]:
            require(row["route_count"] == row["route_ok"] == row["calls"] > 0)
        if study in ("v51", "v53"):
            require(row["direct_requests"] == row["route_count"])
    if halted:
        require(not row["passed"] and not (row["stopped"] and row["fixture_stop"]))
        if row["fixture_stop"]:
            require(not (row["valid"] or row["clean"] or row["calls"]))
        if row["stopped"]:
            require(profile in ("local", "parallel", "lean", "leanprep"))
        return row
    if row["extra"]:
        require(row["hits"] + row["extra_xml"] <= 3 and row["carried"] <= 3)
        require(0 < row["extra_peak_s"] <= row["extra_s"] <= 3 * row["extra_peak_s"] + 0.001)
    require(1 <= row["peak_turn"] <= 12)
    require(0 < row["peak_s"] <= row["total_s"] <= 12 * row["peak_s"] + 0.001)
    require(row["approved_s"] > 0)
    if row["passed"]:
        require(row["other_tools"] == 0)
        require(row["valid"] == row["reads"] == row["executions"] == row["recall"] == 1)
        require(row["route_verified"] != 0 and row["summaries"] > 0)
        if row["extra"]:
            require(row["hits"] == 3 and not row["extra_xml"])
    return row


def load(path=DATA):
    rows = []
    counter = defaultdict(int)
    with path.open(encoding="utf-8", newline="") as src:
        reader = csv.DictReader(src)
        require(reader.fieldnames is not None and sorted(reader.fieldnames) == sorted(HEADER))
        for raw in reader:
            row = parse(raw)
            key = (row["profile"], row["extra"])
            counter[key] += 1
            require(row["run"] == counter[key])
            rows.append(row)
    require(rows)
    return rows


def compare(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["profile"], row["extra"])].append(row)
    result = []
    for (profile, extra), items in groups.items():
        finished = [x for x in items if not x["stopped"] and not x["fixture_stop"]]
        peaks = [r["peak_s"] for r in finished]
        total = [r["total_s"] for r in finished]
        good = [r for r in finished if r["passed"] and r["clean"]]

        def wait(r):
            return max(r["peak_s"], r["approved_s"], r["extra_peak_s"] or 0)

        quick = [r for r in good if wait(r) < 30]
        result.append(
            dict(
                perfil=profile,
                referencias=3 * extra,
                sesiones=len(items),
                interrupciones=len(items) - len(finished),
                memoria=sum(x["stopped"] for x in items),
                control_previo=sum(x["fixture_stop"] for x in items),
                correctas=sum(x["passed"] for x in items),
                sin_incidencias=len(good),
                objetivo_30s=len(quick),
                mediana_total_s=round(statistics.median(total), 3) if total else None,
                mediana_peor_turno_s=round(statistics.median(peaks), 3) if peaks else None,
                max_turno_s=max(peaks, default=None),
                max_espera_s=max(map(wait, finished), default=None),
                max_confirmacion_s=max((r["approved_s"] for r in finished), default=None),
                max_extra_s=max((r["extra_peak_s"] for r in finished), default=None)
                if extra
                else None,
                preguntas_extra=3 * len(finished) if extra else None,
                en_resumen=sum(r["carried"] for r in finished) if extra else None,
                aciertos_extra=sum(r["hits"] for r in finished) if extra else None,
            )
        )
    return result


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Revisar el recuerdo, las interrupciones y el peor turno de cada perfil."
    )
    cli.add_argument(
        "--json", action="store_true", help="Guardar la comparación desde la salida estándar"
    )
    cli.add_argument(
        "--extended", action="store_true", help="Solo sesiones con tres preguntas adicionales"
    )
    cli.add_argument("--profile", choices=sorted(PRIMARY), help="Elegir una configuración")
    opts = cli.parse_args(args)
    try:
        result = compare(load())
    except (ValueError, OSError, csv.Error) as exc:
        print("No se pudo verificar el CSV.", type(exc).__name__, file=sys.stderr)
        return 2
    result = [
        r
        for r in result
        if (not opts.extended or r["referencias"])
        and (not opts.profile or r["perfil"] == opts.profile)
    ]
    if not result:
        print("Sin sesiones para ese filtro.", file=sys.stderr)
        return 1
    if opts.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    print("Perfil       Extra  Pasa  Limpia  <30s    Total    Peor  Máxima  Recuerdo")
    for group in result:

        def fmt(v):
            return f"{v:7.2f}" if v is not None else "      —"

        print(
            f"{group['perfil']:12} {group['referencias']:>5}  {group['correctas']:>2}/{group['sesiones']:<2} {group['sin_incidencias']:>5} {group['objetivo_30s']:>5}",
            fmt(group["mediana_total_s"]),
            fmt(group["mediana_peor_turno_s"]),
            fmt(group["max_espera_s"]),
            f" {group['aciertos_extra']}/{group['preguntas_extra']}"
            if group["preguntas_extra"]
            else "      —",
        )
    print(
        "Total y peor turno de los 12 envíos en segundos. Se muestran las medianas entre sesiones completas."
    )
    print(
        "Máxima incluye la confirmación y las consultas adicionales. Recuerdo cuenta solo esas consultas."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
