"""V27 and V29 paired comparisons. Preview offline or send only the synthetic banks to local engines."""

import argparse
import json
import sys

from . import evidence, intent
from .evaluate import LocalEngine, aggregate


def main(args=None):
    cli = argparse.ArgumentParser(
        description="Compara dos perfiles en los bancos sintéticos de V27 o V29."
    )
    cli.add_argument(
        "--run",
        action="store_true",
        help="Enviar al modelo. Omitir para previsualizar sin conexión.",
    )
    cli.add_argument("--ports", nargs="+", type=int, default=[18231])
    cli.add_argument("--model", default="evolution-4b")
    cli.add_argument("--trial", choices=("v27", "v29"), default="v27")
    cli.add_argument(
        "--events", action="store_true", help="Limitar V29 a las preguntas de cronología."
    )
    cli.add_argument("--banks", nargs="+", choices=intent.BANKS)
    cli.add_argument("--limit", type=int, default=100)
    a = cli.parse_args(args)
    if not (1 <= a.limit <= 100 and 1 <= len(a.ports) <= 2 and a.model.strip()):
        cli.error("Elige uno o dos puertos, un modelo y entre 1 y 100 preguntas")
    method = intent if a.trial == "v29" else evidence
    if a.events and method is not intent:
        cli.error("--events requiere --trial v29")
    a.banks = a.banks or method.BANKS
    if not set(a.banks) <= set(method.BANKS):
        cli.error("E y F solo están disponibles en V29")
    if len(set(a.banks)) != len(a.banks) or len(set(a.ports)) != len(a.ports):
        cli.error("No repitas bancos o puertos")
    if any(not 1024 <= p <= 65535 for p in a.ports):
        cli.error("Se requiere un puerto local entre 1024 y 65535")
    options = {"only_events": True} if a.events else {}
    plan = list(method.schedule(a.banks, len(a.ports), a.limit, **options))
    info = dict(
        trial=a.trial,
        only_events=a.events,
        workload=method.fingerprint(),
        planned=len(plan),
        banks=list(a.banks),
        offline=not a.run,
    )
    failed = False
    if a.run:
        clients = [LocalEngine(port, a.model) for port in a.ports]
        for client in clients:
            client.verify()
        rows = []
        for name, case, index, mode in plan:
            arm = method.evaluate(name, case, mode, a.model, clients[index].send)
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
