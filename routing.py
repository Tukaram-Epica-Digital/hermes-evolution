"""Opt-in per-sequence limits for the portable loopback client. Never retry a generation."""

import http.client
import json
import subprocess
from dataclasses import dataclass

from viewer import probe as telemetry

MAX_RESPONSE = 8 * 1024 * 1024
COUNT_PATH = "/v1/chat/completions/input_tokens"


class ContextLimit(RuntimeError):
    """The selected engine cannot hold the rendered conversation plus the reply."""


@dataclass(frozen=True)
class Policy:
    min_context: int = 0
    gpu: bool = False
    idle: bool = False
    budget: bool = False

    def __post_init__(self):
        if type(self.min_context) is not int or not 0 <= self.min_context <= 2**31 - 1:
            raise ValueError("Mínimo de contexto incorrecto")
        if not all(type(v) is bool for v in (self.gpu, self.idle, self.budget)):
            raise ValueError("Política de selección incorrecta")

    @property
    def enabled(self):
        return bool(self.min_context or self.gpu or self.idle or self.budget)


DEFAULT = Policy()


@dataclass(frozen=True)
class Route:
    port: int
    model: str
    capacity: int | None = None
    sequences: int | None = None
    available: int | None = None
    gpu_mib: int | None = None
    rpc_connections: int | None = None
    identity: tuple | None = None

    def public(self):
        return dict(
            port=self.port,
            model=self.model,
            per_sequence=self.capacity,
            sequences=self.sequences,
            available=self.available,
            process_gpu_mib=self.gpu_mib,
            rpc_connections=self.rpc_connections,
        )


def request(port, path, body=None):
    """Only direct loopback HTTP. Block redirects even for discovery and token counting."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Puerto fuera de rango")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ValueError("Se necesita una ruta local")
    timeout = 3 if body is None else 20 if path == COUNT_PATH else 240
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        if body is None:
            conn.request("GET", path)
        else:
            conn.request(
                "POST",
                path,
                body=json.dumps(body, allow_nan=False).encode(),
                headers={"Content-Type": "application/json"},
            )
        with conn.getresponse() as res:
            if res.status != 200:
                raise ConnectionError(f"El motor respondió HTTP {res.status}")
            raw = res.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ConnectionError("Respuesta demasiado larga")
            data = json.loads(raw)
            if not isinstance(data, (dict, list)):
                raise ConnectionError("Tipo de respuesta inesperado")
            return data
    except (http.client.HTTPException, ValueError, RecursionError) as err:
        raise ConnectionError("Respuesta HTTP o JSON no válida") from err
    finally:
        conn.close()


def slots(data):
    """No slot ID is fixed on submission. Use the smallest single slot, never their sum."""
    if not isinstance(data, list) or not 1 <= len(data) <= 1024:
        raise ValueError("Faltan las secuencias")
    caps = {}
    available = 0
    for row in data:
        if not isinstance(row, dict):
            raise ValueError("Secuencia incorrecta")
        i, n, active = row.get("id"), row.get("n_ctx"), row.get("is_processing")
        if (
            type(i) is not int
            or i < 0
            or i in caps
            or type(n) is not int
            or not 1 <= n < 2**31
            or type(active) is not bool
        ):
            raise ValueError("Identidad, límite o actividad desconocidos")
        caps[i] = n
        available += int(not active)
    return min(caps.values()), len(caps), available


def placement(port, model):
    """One local llama-server, an owned listener, a GPU allocation and declared RPC peers."""
    proc = telemetry.process(port)
    if not proc.get("pid") or not proc.get("start") or proc.get("cpu_only"):
        raise ValueError("No se pudo identificar un proceso GPU local")
    if proc.get("alias") and proc["alias"] != telemetry.label(model):
        raise ValueError("El alias del proceso es distinto")
    pid = proc["pid"]
    try:
        text = subprocess.check_output(
            ["ss", "-Hltnp", f"sport = :{port}"], stderr=subprocess.DEVNULL, text=True, timeout=1
        )
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError("No se pudo comprobar el puerto del proceso") from exc
    if not any(
        len(fields := line.split()) > 4
        and fields[3] in {f"127.0.0.1:{port}", f"0.0.0.0:{port}", f"*:{port}"}
        and f"pid={pid}," in line
        for line in text.splitlines()
    ):
        raise ValueError("La escucha local no pertenece al motor")
    mib = telemetry.gpu(pid).get("process_mib")
    if type(mib) is not int or mib <= 0:
        raise ValueError("Falta memoria GPU atribuible al proceso")
    peers = proc.get("remote")
    expected = set()
    if peers:
        expected = set(peers.split(","))
        if any(not p.rsplit(":", 1)[-1].isdecimal() or ":" not in p for p in expected):
            raise ValueError("Dirección RPC desconocida")
        try:
            for peer in expected:
                remote_port = int(peer.rsplit(":", 1)[-1])
                if not 1 <= remote_port <= 65535:
                    raise ValueError("Puerto RPC incorrecto")
                active = subprocess.check_output(
                    ["ss", "-Htnp", "state", "established", f"dport = :{remote_port}"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=1,
                )
                if not any(
                    len(fields := line.split()) > 4 and fields[3] == peer and f"pid={pid}," in line
                    for line in active.splitlines()
                ):
                    raise ValueError("Falta un enlace RPC del motor")
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError("No se pudo comprobar el enlace RPC") from exc
    current = telemetry.process(port)
    if any(current.get(k) != proc.get(k) for k in ("pid", "start", "alias", "remote", "weights")):
        raise ValueError("El proceso cambió durante la comprobación")
    return mib, len(expected), (pid, proc["start"])


def inspect(port, model, policy=DEFAULT, probe=request):
    if probe(port, "/health").get("status") != "ok":
        raise ValueError("Motor ocupado o cargando")
    advertised = probe(port, "/v1/models")["data"]
    if not isinstance(advertised, list) or model not in [r["id"] for r in advertised]:
        raise ValueError("Alias distinto")
    if not policy.enabled:
        return Route(port, model)
    if len(advertised) != 1:
        raise ValueError("Se requiere un motor con un solo alias")
    capacity, count, available = slots(probe(port, "/slots"))
    if capacity < policy.min_context:
        raise ValueError(f"Contexto por secuencia {capacity} < {policy.min_context}")
    if policy.idle and available == 0:
        raise ValueError("Todas las secuencias están ocupadas")
    values = placement(port, model) if policy.gpu else (None, None, None)
    return Route(port, model, capacity, count, available, *values)


def select(ports, model, policy=DEFAULT, probe=request):
    errors = []
    for port in ports:
        try:
            return inspect(port, model, policy, probe)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(f"{port} ({exc})")
    raise RuntimeError("Sin ruta disponible para " + model + " en " + ", ".join(errors))


def check_budget(route, body, policy, probe=request):
    """Count the exact outgoing payload once. Never send the text to a second route."""
    if not policy.budget or route.capacity is None or body.get("model") != route.model:
        raise ValueError("Presupuesto sin contexto o alias verificado")
    output = body.get("max_tokens")
    if type(output) is not int or output < 1:
        raise ValueError("Falta la reserva de respuesta")
    if output >= route.capacity:
        raise ContextLimit("La salida reservaría toda la secuencia")
    reply = probe(route.port, COUNT_PATH, body)
    n = reply.get("input_tokens") if isinstance(reply, dict) else None
    if type(n) is not int or n < 1 or reply.get("model", route.model) != route.model:
        raise RuntimeError("No se pudo verificar el recuento del motor")
    left = route.capacity - n - output
    if left < 0:
        raise ContextLimit(
            f"Contexto insuficiente. Entrada {n}, salida {output}, límite {route.capacity}"
        )
    try:
        current = inspect(route.port, route.model, policy, probe)
    except (ValueError, TypeError, KeyError, AttributeError) as err:
        raise RuntimeError("No se pudo confirmar la ruta tras contar la entrada") from err
    if (
        current.identity != route.identity
        or current.capacity != route.capacity
        or current.sequences != route.sequences
    ):
        raise RuntimeError("El proceso o la capacidad cambiaron durante el recuento")
    return dict(**current.public(), input_tokens=n, output_reserve=output, remaining=left)


def flags(cli):
    cli.add_argument(
        "--min-context", type=int, default=0, help="Mínimo de tokens en una sola secuencia."
    )
    cli.add_argument(
        "--require-gpu",
        action="store_true",
        help="Exigir memoria GPU local del proceso y RPC si se declaró.",
    )
    cli.add_argument(
        "--require-idle", action="store_true", help="Exigir al menos una secuencia libre."
    )
    cli.add_argument(
        "--budget", action="store_true", help="Verificar entrada y salida antes de generar texto."
    )


def text_reply(data, model):
    """Verify one completed text reply before displaying or storing it."""
    if type(data) is not dict or data.get("model", model) != model:
        raise RuntimeError("Respuesta de un modelo distinto")
    choices = data.get("choices")
    if type(choices) is not list or len(choices) != 1 or type(choices[0]) is not dict:
        raise RuntimeError("Respuesta ausente o ambigua")
    item = choices[0]
    message = item.get("message")
    if (
        item.get("finish_reason") != "stop"
        or type(item.get("index", 0)) is not int
        or item.get("index", 0) != 0
        or type(message) is not dict
        or message.get("role") != "assistant"
        or message.get("tool_calls")
        or message.get("function_call")
        or type(message.get("content")) is not str
        or not message["content"].strip()
    ):
        raise RuntimeError("Se necesita una respuesta de texto completa")
    return message["content"].strip()
