"""Public synthetic exercises. Does not execute text produced by a model."""

import argparse
import json
import time
from hashlib import sha256
from statistics import median

from evolution import choose, complete
from assisted import solve


def cases():
    for index in range(20):
        n = 21 + 2 * index
        price = 3 + index
        yield (
            "total",
            index,
            f"Son {n} piezas a {price} euros. El envío cuesta 4 euros en total. Devuelve solo el importe final como entero, sin unidades.",
            str(n * price + 4),
        )
        yield (
            "serie",
            index,
            f"Documentos GZ-{n} y RX-{price}. Devuelve solo el número del segundo, sin letras ni guion.",
            str(price),
        )
        yield (
            "orden",
            index,
            f"Valores {n + 5}, {n - 2}, {n - 4}, {n + 8}. Devuelve solo el segundo mayor.",
            str(n + 5),
        )
        yield (
            "codigo",
            index,
            f"Sin ejecutar, devuelve solo el entero que imprime Python con print(sum(range(2, {n}, 3))).",
            str(sum(range(2, n, 3))),
        )
        keys = [sha256(f"v1/{index}/{j}".encode()).hexdigest()[:8] for j in range(40)]
        target = (index * 13) % 40
        prompt = "\n".join(f"Registro {j} = {k}" for j, k in enumerate(keys))
        yield (
            "referencia",
            index,
            prompt + f"\nDevuelve solo el valor del registro {target}.",
            keys[target],
        )


def run(ports, model, assisted=False):
    operations = {}
    port = choose(ports, model)
    timings = []
    correct = 0
    for family, i, prompt, expected in cases():
        start = time.monotonic()
        if assisted:
            answer, op = solve(port, model, prompt)
            operations[op] = operations.get(op, 0) + 1
        else:
            answer = complete(port, model, prompt)
        elapsed = time.monotonic() - start
        timings.append(elapsed)
        ok = answer == expected
        correct += int(ok)
        print(
            json.dumps(
                {"id": f"{family}-{i:02}", "seconds": round(elapsed, 4), "correct": ok}
            ),
            flush=True,
        )
    print(
        json.dumps(
            {
                "model": model,
                "assisted": assisted,
                "operations": operations,
                "port": port,
                "n": len(timings),
                "correct": correct,
                "median": median(timings),
                "p95": sorted(timings)[94],
                "seconds_per_correct": sum(timings) / correct if correct else None,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="evolution-4b")
    parser.add_argument("--ports", nargs="+", type=int, default=[18231, 18232])
    parser.add_argument("--assisted", action="store_true")
    args = parser.parse_args()
    run(args.ports, args.model, args.assisted)
