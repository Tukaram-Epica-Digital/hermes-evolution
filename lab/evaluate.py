"""Reproduce the serial comparison on explicit loopback engines. Offline by default."""

import argparse
import collections
import http.client
import json
import random
import sys

from . import measure as m

MAX_BODY = 8 * 1024 * 1024


def checked_banks():
    banks = {name: m.cases.bank(name) for name in m.BANKS}
    for name, items in banks.items():
        keys = {(kind, i) for kind, i, *_ in items}
        count = collections.Counter(row[0] for row in items)
        if len(items) != 100 or len(keys) != 100 or len(count) != 10 or set(count.values()) != {10}:
            raise ValueError(f"Banco incompleto {name}")
    if len({item[2] for group in banks.values() for item in group}) != 400:
        raise ValueError("Hay preguntas repetidas")
    return banks


def schedule(banks, engines, modes, limit):
    """For six arms use the same balanced sequence as the two-node lab run."""
    arms = [(node, mode) for mode in modes for node in range(engines)]
    random.Random(26).shuffle(arms)
    order = [0, 1, 5, 2, 4, 3] if len(arms) == 6 else list(range(len(arms)))
    for name, cases in banks.items():
        work = cases[:]
        random.Random("v26/" + name).shuffle(work)
        for pos, case in enumerate(work[:limit]):
            for k in order:
                node, mode = arms[(k + pos) % len(arms)]
                yield name, case, node, mode


class LocalEngine:
    """Direct HTTP. No proxy, redirects, file access or replay after a failed POST."""

    def __init__(self, port, model, timeout=150):
        if type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError("Puerto fuera de rango")
        self.port = port
        self.model = model
        self.timeout = timeout

    def request(self, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            if body is None:
                conn.request("GET", path)
            else:
                conn.request(
                    "POST",
                    path,
                    body=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json"},
                )
            with conn.getresponse() as reply:
                if reply.status != 200:
                    raise ConnectionError(f"El motor respondió HTTP {reply.status}")
                raw = reply.read(MAX_BODY + 1)
                if len(raw) > MAX_BODY:
                    raise ConnectionError("Respuesta demasiado larga")
                data = json.loads(raw)
                if type(data) is not dict:
                    raise ConnectionError("Respuesta no válida")
                return data
        except (http.client.HTTPException, ValueError, RecursionError) as err:
            raise ConnectionError("Respuesta HTTP o JSON no válida") from err
        finally:
            conn.close()

    def verify(self):
        names = self.request("/v1/models").get("data")
        if not isinstance(names, list) or not any(
            isinstance(v, dict) and v.get("id") == self.model for v in names
        ):
            raise ValueError(f"El puerto {self.port} no anuncia el modelo solicitado")

    def send(self, body):
        data = self.request("/v1/chat/completions", body)
        if "model" in data and data["model"] != self.model:
            raise ConnectionError("Ha cambiado el modelo")
        return data


def aggregate(rows):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[(row["bank"], row["node"], row["mode"])].append(row)
    result = []
    for (bank, node, mode), items in sorted(groups.items()):
        stats = m.summary(items)
        failures = collections.Counter(r["kind"] for r in items if not r["ok"])
        eligible = (
            stats["n"] == 100
            and stats["correct"] >= 94
            and stats["tools"] == 10
            and not stats["errors"]
        )
        result.append(
            dict(
                bank=bank,
                engine="AB"[node],
                mode=mode,
                **stats,
                failed=dict(sorted(failures.items())),
                total=round(sum(r["seconds"] for r in items), 6),
                meets_target=eligible,
            )
        )
    return result


def compare(plan, clients, model):
    for client in clients:
        client.verify()
    rows = []
    for name, case, node, mode in plan:
        item = m.evaluate(name, case, mode, model, clients[node].send)
        rows.append(dict(item, node=node))
        if item.get("error") == "transport":
            break
        if len(rows) % 30 == 0:
            print(f"{len(rows)}/{len(plan)}", file=sys.stderr, flush=True)
    return rows


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Compara cuatro bancos sintéticos. Sin --run solo valida los ejercicios."
    )
    cli.add_argument(
        "--run", action="store_true", help="Enviar tareas sintéticas a llama-server local"
    )
    cli.add_argument("--ports", nargs="+", type=int, default=[18231], metavar="PORT")
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--banks", nargs="+", choices=m.BANKS, default=m.BANKS)
    cli.add_argument("--modes", nargs="+", choices=m.MODES, default=m.MODES)
    cli.add_argument(
        "--limit", type=int, default=100, help="Preguntas por banco y condición (1–100)"
    )
    a = cli.parse_args(args)
    if not (1 <= a.limit <= 100 and 1 <= len(a.ports) <= 2 and a.model.strip()):
        cli.error("Elige uno o dos puertos, un modelo y entre 1 y 100 preguntas")
    if any(len(set(v)) != len(v) for v in (a.ports, a.banks, a.modes)):
        cli.error("No repitas puertos, bancos ni perfiles")
    banks = checked_banks()
    selected = {key: banks[key] for key in a.banks}
    plan = list(schedule(selected, len(a.ports), a.modes, a.limit))
    info = dict(
        workload=m.fingerprint(), planned=len(plan), banks=list(selected), offline=not a.run
    )
    if a.run:
        clients = [LocalEngine(port, a.model) for port in a.ports]
        rows = compare(plan, clients, a.model)
        failed = any(row.get("error") == "transport" for row in rows)
        info.update(completed=len(rows), transport_failure=failed, results=aggregate(rows))
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if a.run and failed:
        print(
            "Comparación interrumpida. Verifica el motor antes de volver a intentarlo.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(f"No se pudo completar la comprobación. {exc}", file=sys.stderr)
        sys.exit(2)
