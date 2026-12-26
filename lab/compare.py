"""V27 paired comparison. Preview offline or send only the synthetic banks to local engines."""

import argparse
import json
import sys

from . import evidence
from .evaluate import LocalEngine, aggregate


def main(args=None):
    cli = argparse.ArgumentParser(description="Compara contratos V26 y selección de datos V27.")
    cli.add_argument(
        "--run",
        action="store_true",
        help="Enviar al modelo. Omitir para previsualizar sin conexión.",
    )
    cli.add_argument("--ports", nargs="+", type=int, default=[18231])
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--banks", nargs="+", choices=evidence.BANKS, default=evidence.BANKS)
    cli.add_argument("--limit", type=int, default=100)
    a = cli.parse_args(args)
    if not (1 <= a.limit <= 100 and 1 <= len(a.ports) <= 2 and a.model.strip()):
        cli.error("Elige uno o dos puertos, un modelo y entre 1 y 100 preguntas")
    if len(set(a.banks)) != len(a.banks) or len(set(a.ports)) != len(a.ports):
        cli.error("No repitas bancos o puertos")
    if any(not 1024 <= p <= 65535 for p in a.ports):
        cli.error("Se requiere un puerto local entre 1024 y 65535")
    plan = list(evidence.schedule(a.banks, len(a.ports), a.limit))
    info = dict(
        workload=evidence.fingerprint(), planned=len(plan), banks=list(a.banks), offline=not a.run
    )
    failed = False
    if a.run:
        clients = [LocalEngine(port, a.model) for port in a.ports]
        for client in clients:
            client.verify()
        rows = []
        for name, case, index, mode in plan:
            arm = evidence.evaluate(name, case, mode, a.model, clients[index].send)
            rows.append(dict(arm, node=index))
            if arm.get("error") == "transport":
                failed = True
                break
            if len(rows) % 20 == 0:
                print(f"{len(rows)}/{len(plan)}", file=sys.stderr, flush=True)
        info.update(completed=len(rows), transport_failure=failed, results=aggregate(rows))
    print(json.dumps(info, ensure_ascii=False, indent=2))
    if failed:
        print("Fallo de transporte. La serie queda interrumpida.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"No se pudo completar la comprobación. {exc}", file=sys.stderr)
        sys.exit(2)
