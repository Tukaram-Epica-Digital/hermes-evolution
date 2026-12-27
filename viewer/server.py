"""Read-only local dashboard. The second probe is optional and reached through loopback."""

import argparse
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import demo, probe, reading, usage
from .recent import counter

STATIC = {
    "/": ("index.html", "text/html"),
    "/budget.js": ("budget.js", "text/javascript"),
    "/cells.js": ("cells.js", "text/javascript"),
    "/context.js": ("context.js", "text/javascript"),
    "/front.js": ("front.js", "text/javascript"),
    "/playback.js": ("playback.js", "text/javascript"),
    "/app.js": ("app.js", "text/javascript"),
    "/scene.js": ("scene.js", "text/javascript"),
    "/three181.js": ("three181.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
ROOT = Path(__file__).parent
NUMBERS = "cpu gpu temp watts gpu_total gpu_mib process_mib ram_mib used_mib count active tps queued decode generated prompt read disk_read disk_write stamp sample_s version progress last_n last_tps last_seconds last_age".split()
PHASES = (
    "missing",
    "init",
    "busy",
    "observed",
    "active",
    "changed",
    "unknown",
    "cpu",
    "no_gpu",
    "no_slots",
    "no_http",
    "release",
)


def recent_counts(raw):
    """Only return a consistent numeric group to the browser, including on an SSH peer."""
    seconds = raw.get("recent_s")
    if type(seconds) not in (int, float) or not 0.05 <= seconds <= 60:
        return None
    diff = raw.get("recent_output")
    if not counter(diff) or not counter(raw.get("generated")) or diff > raw["generated"]:
        return None
    result = dict(recent_s=seconds, recent_output=diff, recent_rate=round(diff / seconds, 3))
    for label in ("prompt", "cached"):
        key = "recent_" + label
        value = raw.get(key)
        if counter(value) and counter(raw.get(label)) and value <= raw[label]:
            result[key] = value
            result[label] = raw[label]
    return result


def clean(raw):
    """No passthrough of arbitrary remote metadata, request bodies, paths or model output."""
    if not isinstance(raw, dict) or raw.get("phase") not in PHASES:
        return None
    data = {name: probe.number(raw.get(name)) for name in NUMBERS}
    data.update({name: probe.label(raw.get(name)) for name in ("model", "alias", "device")})
    data.update(
        {
            name: raw[name] if type(raw.get(name)) is bool else None
            for name in ("cpu_only", "unified", "by_process")
        }
    )
    data.update(delta=probe.number(raw.get("delta"), -1e9), phase=raw["phase"])
    data.update(reading.context(raw))
    data.update(reading.clean(raw))
    recent = recent_counts(raw)
    if recent:
        data.update(recent)
    data["uses_rpc"] = raw.get("uses_rpc") is True
    data["rpc_net"] = (
        raw.get("rpc_net") if type(raw.get("rpc_net")) is int and raw["rpc_net"] in (0, 1) else None
    )
    data["rpc_mib"] = probe.number(raw.get("rpc_mib"))
    data["rpc_delta"] = probe.number(raw.get("rpc_delta"), -1e9)
    ids = raw.get("rpc_ids")
    data["rpc_ids"] = (
        [s for s in ids[:8] if isinstance(s, str) and re.fullmatch(r"[a-f0-9]{24}", s)]
        if isinstance(ids, list)
        else []
    )
    if not data["stamp"] or abs(time.time() - data["stamp"]) > 5:
        return None
    return data


def correlate(nodes, required):
    first, second = nodes
    left, right = [set(n.pop("rpc_ids", ())) if n else set() for n in nodes]
    if not required and (not first or not first.get("uses_rpc")):
        return None
    if not required or not second or not first:
        return "unverified"
    if not left.intersection(right):
        return "disconnected"
    if not second.get("rpc_mib") or not first.get("process_mib"):
        return "unverified"
    if first.get("phase") not in ("observed", "active"):
        return "pending"
    return "observed"


class Samples:
    def __init__(self, args):
        self.args = args
        if args.replay:
            from .replay import recording

            self.recording = recording()
            return
        self.sampler = probe.Probe(
            args.engine,
            args.link,
            args.require_gpu,
            args.rpc,
            args.probe_only,
            args.use_bind,
            args.timings,
        )
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.local = self.peer = None
        self.links = []
        self.refreshed = self.peered = None

    def snapshot(self, node_only=False):
        if self.args.replay:
            return None if node_only else self.recording
        if self.args.demo:
            return (
                demo.sample(time.monotonic() - self.start, time.time()) if not node_only else None
            )
        with self.lock:
            now = time.monotonic()
            if self.refreshed is None or now - self.refreshed >= 0.40:
                try:
                    node, links = self.sampler.observe()
                    self.local = clean(node)
                    self.links = links
                except (ValueError, OSError, TypeError, KeyError, OverflowError):
                    self.local = None
                    self.links = []
                self.refreshed = time.monotonic()
            if node_only:
                return dict(schema=1, node=self.local)
            if self.args.peer and (self.peered is None or now - self.peered >= 0.40):
                code, data = probe.get(self.args.peer, "/node", timeout=1.8)
                self.peer = (
                    clean(data.get("node"))
                    if code == 200 and isinstance(data, dict) and data.get("schema") == 1
                    else None
                )
                self.peered = time.monotonic()
            nodes = [clean(self.local), clean(self.peer)]
            signal = correlate(nodes, self.args.rpc)
            return dict(
                ts=time.time(),
                rpc=signal,
                demo=False,
                nodes=nodes,
                links=self.links,
                usage=usage.report(),
                peer=bool(self.args.peer),
            )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            host = urlsplit("//" + self.headers.get("Host", ""))
            if (
                host.hostname not in ("127.0.0.1", "localhost")
                or host.username
                or host.path
                or host.query
                or host.fragment
            ):
                return self.send_error(403)
            if self.headers.get("Sec-Fetch-Site", "") not in ("", "same-origin", "none"):
                return self.send_error(403)
            path = urlsplit(self.path).path
            if (self.server.probe_only and path != "/node") or path not in {
                *STATIC,
                "/sample",
                "/node",
            }:
                return self.send_error(404)
            if path in STATIC:
                name, mime = STATIC[path]
                raw = (ROOT / name).read_bytes()
            else:
                value = self.server.samples.snapshot(path == "/node")
                if value is None:
                    return self.send_error(404)
                raw = json.dumps(value, separators=(",", ":"), allow_nan=False).encode()
                mime = "application/json"
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (OSError, ValueError):
            self.send_error(503)


def options(argv=None):
    cli = argparse.ArgumentParser(description="Panel 3D de solo lectura y de acceso local.")
    cli.add_argument("--port", default=18290, type=int, help="Puerto del panel")
    cli.add_argument("--engine", type=int, help="Puerto local de llama-server")
    cli.add_argument(
        "--peer", type=int, help="Puerto local de la sonda remota a través del túnel SSH"
    )
    cli.add_argument(
        "--link", action="append", default=[], help="Interfaz a representar, hasta dos"
    )
    cli.add_argument(
        "--replay", action="store_true", help="Reproducir la carga grabada de 4B a 35B"
    )
    cli.add_argument("--demo", action="store_true", help="Solo señales sintéticas")
    cli.add_argument("--probe-only", action="store_true", help="Solo métricas del equipo local")
    cli.add_argument(
        "--require-gpu",
        action="store_true",
        help="Marcar la ausencia de asignación GPU del proceso",
    )
    cli.add_argument(
        "--rpc", type=int, help="Puerto del trabajador RPC, el mismo en las dos sondas"
    )
    cli.add_argument(
        "--use-bind",
        action="store_true",
        help="Consultar la dirección privada local verificada del proceso",
    )
    cli.add_argument(
        "--timings",
        action="store_true",
        help="Leer tiempos numéricos del registro propio del motor",
    )
    args = cli.parse_args(argv)
    if args.replay and any(
        (
            args.engine is not None,
            args.demo,
            args.timings,
            args.use_bind,
            args.peer is not None,
            args.link,
            args.probe_only,
            args.rpc is not None,
            args.require_gpu,
        )
    ):
        cli.error("La grabación solo admite elegir el puerto del panel")
    if args.engine is None:
        args.engine = 18231
    if args.demo and args.timings:
        cli.error("La demostración no utiliza registros")
    if args.demo and args.use_bind:
        cli.error("La demostración no utiliza motores")
    if args.rpc is not None and (
        not 1024 <= args.rpc <= 65535 or args.demo or not (args.probe_only or args.peer)
    ):
        cli.error("Para RPC indica un puerto válido y una segunda sonda")
    ports = (
        [args.port]
        if args.replay
        else [args.port, args.engine] + ([] if args.peer is None else [args.peer])
    )
    if len(set(ports)) != len(ports) or not all(1024 <= p <= 65535 for p in ports):
        cli.error("Usa puertos distintos de 1024 a 65535")
    if len(args.link) > 2 or len(set(args.link)) != len(args.link):
        cli.error("Indica hasta dos interfaces distintas")
    if (args.demo and (args.probe_only or args.peer or args.link or args.require_gpu)) or (
        args.probe_only and args.peer
    ):
        cli.error("La demostración y la sonda remota son modos independientes")
    for iface in args.link:
        try:
            if probe.link(iface) is None:
                cli.error("Sin contadores para la interfaz seleccionada")
        except ValueError as exc:
            cli.error(str(exc))
    return args


def serve(args):
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.samples = Samples(args)
        server.probe_only = args.probe_only
        label = (
            "GRABACIÓN"
            if args.replay
            else "DEMOSTRACIÓN"
            if args.demo
            else "Sonda"
            if args.probe_only
            else "Panel"
        )
        print(f"{label} · http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
