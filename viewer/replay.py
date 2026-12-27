"""Reproduce the two measured loads using the bundled counter trace only."""

import argparse
import csv
import hashlib
import io
import json
import math
from itertools import groupby
from pathlib import Path

TRACE = Path(__file__).resolve().parents[1] / "data/swap.csv"
DIGEST = "673a3b135cbef5f9d0418cf6258b72ce87fadc9083bf99af3dc267e628802fb2"
MODELS = {0: None, 4: "Qwen3.5-4B-UD-Q4_K_XL", 35: "Qwen4-35B-A3B-UD-Q4_K_XL"}


def _number(value):
    if not value:
        return None
    return float(value) if "." in value else int(value)


def rows():
    raw = TRACE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("La captura local no coincide con la publicada")
    source = csv.DictReader(io.StringIO(raw.decode("ascii")))
    return [{k: _number(v) for k, v in row.items()} for row in source]


def _boundaries(samples):
    """The export has one process per model and no PID reuse. Never sum after ready."""
    if len(samples) != 120 or samples[0]["ms"] != 0 or samples[-1]["ms"] != 59519:
        raise ValueError("Captura incompleta")
    if any(not 400 <= b["ms"] - a["ms"] <= 600 for a, b in zip(samples, samples[1:], strict=False)):
        raise ValueError("Hueco en la secuencia")
    groups = [(code, list(seq)) for code, seq in groupby(samples, key=lambda row: row["size"])]
    if [code for code, _ in groups] != [0, 4, 0, 35]:
        raise ValueError("Cambio de modelo inesperado")
    limits = {}
    for code, group in groups:
        if not code:
            continue
        counter = [row["read_bytes"] for row in group]
        ready = [row["loaded"] for row in group]
        if counter != sorted(counter) or ready != sorted(ready) or ready[0] or not ready[-1]:
            raise ValueError("Contadores de proceso discontinuos")
        first = group[ready.index(1)]
        limits[code] = (group[0]["ms"], first["ms"], first["read_bytes"])
    return limits


def _node(row, index):
    suffix = str(index)
    return dict(
        stamp=row["ms"] / 1000,
        device="GB10",
        unified=True,
        by_process=True,
        ram_mib=round(row["ram_gib" + suffix] * 1024),
        used_mib=round(row["used_gib" + suffix] * 1024),
        disk_read=row["nvme_bps" + suffix],
        **{k: row[k + suffix] for k in ("cpu", "gpu", "temp", "watts", "gpu_mib")},
    )


def _link(row, index):
    return dict(
        speed=200000,
        rdma=True,
        **{k: row[k + str(index)] for k in ("tx", "rx", "rdma_tx", "rdma_rx")},
    )


def recording():
    samples = rows()
    limits = _boundaries(samples)
    frames = []
    previous = None
    for row in samples:
        code = row["size"]
        model = MODELS[code]
        linked = bool(row["rpc"])
        info = None
        a, b = _node(row, 1), _node(row, 2)
        a.update(model=model, version=code, phase="missing")
        if code:
            start, end, budget = limits[code]
            total = row["read_bytes"]
            gain = None
            if previous and previous["size"] == code:
                gain = row["primary_mib"] - previous["primary_mib"]
            phase = "init"
            if row["loaded"]:
                phase = "active" if row["active"] else "loaded"
                if gain is not None and gain < 0:
                    phase = "release"
            a.update(
                phase=phase,
                process_mib=row["primary_mib"],
                delta=gain,
                read=row["process_bps"],
                # The nine samples with slot telemetry all came from a single-slot process.
                count=1 if row["input_capacity"] is not None else None,
                ctx=row["input_capacity"],
                occupied=row["occupied"],
                active=row["active"],
                tps=row["tps"],
                progress=None if row["weights_ppm"] is None else row["weights_ppm"] / 1e6,
            )
            info = dict(
                size=code,
                start_ms=start,
                loaded_ms=end,
                read_bytes=total,
                at_load_bytes=budget,
                pending_bytes=max(0, budget - total),
                later_bytes=max(0, total - budget),
            )
        b.update(
            model=("RPC · " + model) if linked else "Trabajador RPC",
            phase="worker" if linked else "standby",
            version=1,
            process_mib=row["worker_mib"],
            delta=row["worker_mib"] - previous["worker_mib"] if previous else None,
        )
        frames.append(
            dict(
                ts=row["ms"] / 1000,
                demo=False,
                recording=True,
                nodes=[a, b],
                links=[_link(row, 1), _link(row, 2)],
                peer=True,
                linked=linked,
                load=info,
            )
        )
        previous = row
    return dict(recording=True, demo=False, frames=frames)


def at(seconds):
    """Choose the closest measured frame. Resolve exact ties towards the earlier sample."""
    frames = recording()["frames"]
    if not math.isfinite(seconds) or not 0 <= seconds <= frames[-1]["ts"]:
        raise ValueError("Elige un instante entre 0 y 59,519 segundos")
    return min(frames, key=lambda x: abs(round(x["ts"] * 1000) - seconds * 1000))


def main():
    parser = argparse.ArgumentParser(description="Consultar el cambio grabado de 4B a 35B")
    parser.add_argument(
        "--at",
        required=True,
        type=float,
        metavar="SEGUNDOS",
        help="Muestra más cercana al segundo indicado",
    )
    args = parser.parse_args()
    try:
        frame = at(args.at)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(frame, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
