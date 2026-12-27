"""Read numeric Linux counters and local llama.cpp metadata. No model completions."""

import csv
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import subprocess as sp
import time
from pathlib import Path

from . import timing
from .reading import Reading
from .recent import Recent, counter

PROC = Path("/proc")
SYS = Path("/sys")
MIB = 1024**2
GIB = 1024**3


def number(x, minimum=0):
    if isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (ValueError, TypeError, OverflowError):
        return None
    return (
        (int(v) if v.is_integer() else round(v, 4))
        if math.isfinite(v) and minimum <= v < 1e18
        else None
    )


def label(text):
    if not isinstance(text, str):
        return None
    bare = text.replace("\\", "/").rsplit("/", 1)[-1]
    result = re.sub(r"[^a-zA-Z0-9._+ -]", "", bare)[:98].strip(" .")
    return result or None


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ""


def memory():
    values = {}
    for line in read(PROC / "meminfo").splitlines():
        if line.startswith(("MemTotal:", "MemAvailable:")):
            key, kib, *_ = line.split()
            values[key[:-1]] = int(kib) / 1024
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    return total, total - available if total is not None and available is not None else None


def cpu():
    lines = read(PROC / "stat").splitlines()
    if not lines or not lines[0].startswith("cpu "):
        return None
    parts = [int(v) for v in lines[0].split()[1:9]]
    return sum(parts), sum(parts[3:5])


def devices():
    rows = []
    for disk in (SYS / "block").glob("nvme*n*"):
        stats = read(disk / "stat").split()
        if len(stats) >= 7 and stats[2].isdecimal() and stats[6].isdecimal():
            rows.append((disk.name, int(stats[2]) * 512, int(stats[6]) * 512))
    return sorted(rows)


def link(device):
    if not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,31}", device):
        raise ValueError("Nombre de interfaz no válido")
    path = SYS / "class/net" / device
    up = read(path / "operstate")
    stats = path / "statistics"
    rx, tx = number(read(stats / "rx_bytes")), number(read(stats / "tx_bytes"))
    if rx is None or tx is None:
        return None
    item = dict(up=up == "up", speed=number(read(path / "speed")), rx=rx, tx=tx)
    if (path / "device/driver").resolve().name == "mlx5_core":
        try:
            rows = sp.check_output(
                ["ethtool", "-S", device], timeout=0.45, text=True, stderr=sp.DEVNULL
            )
            fields = dict(
                re.findall(r"^\s*((?:tx|rx)(?:_vport_rdma_unicast)?_bytes):\s*(\d+)$", rows, re.M)
            )
            if len(fields) == 4:
                for key in ("tx", "rx"):
                    item[key] = int(fields[key + "_bytes"])
                    item["rdma_" + key] = int(fields[key + "_vport_rdma_unicast_bytes"])
        except (OSError, sp.SubprocessError, ValueError):
            pass
    return item


def nvidia(query):
    try:
        rows = sp.check_output(
            ["nvidia-smi", query, "--format=csv,noheader,nounits"],
            timeout=1.5,
            text=True,
            stderr=sp.DEVNULL,
        )
        return list(csv.reader(rows.splitlines(), skipinitialspace=True))
    except (sp.SubprocessError, OSError, UnicodeError):
        return []


def gpu(pid, worker=None):
    units = nvidia(
        "--query-gpu=name,utilization.gpu,temperature.gpu,power.draw,memory.total,memory.used"
    )
    if len(units) != 1 or len(units[0]) != 6:
        return {}
    name, util, temp, watts, total, used = units[0]
    apps = nvidia("--query-compute-apps=pid,used_gpu_memory")
    processes = [(number(row[0]), number(row[1])) for row in apps if len(row) == 2]
    selected = [m for p, m in processes if p is not None and p == pid]
    rpc = [m for p, m in processes if p is not None and p == worker]
    allocated = number(used)
    by_process = allocated is None
    if by_process and processes and all(m is not None for _, m in processes):
        allocated = sum(m for _, m in processes)
    return dict(
        device=label(name),
        gpu=number(util),
        temp=number(temp),
        watts=number(watts),
        gpu_total=number(total),
        gpu_mib=allocated,
        process_mib=sum(selected) if selected and None not in selected else None,
        rpc_mib=sum(rpc) if rpc and None not in rpc else None,
        unified="GB10" in name.upper(),
        by_process=by_process,
    )


def argument(values, *names):
    for i, value in enumerate(values):
        for name in names:
            if value == name and i + 1 < len(values):
                return values[i + 1]
            if value.startswith(name + "="):
                return value[len(name) + 1 :]
    return None


def process(port, worker=False):
    """Match only the current user's llama-server and an explicit port. Never export argv or PID."""
    matches = []
    for folder in PROC.glob("[0-9]*"):
        try:
            if folder.stat().st_uid != os.getuid() or read(folder / "comm") not in (
                ("ggml-rpc-server", "rpc-server") if worker else ("llama-server",)
            ):
                continue
            args = (folder / "cmdline").read_bytes().decode(errors="replace").split("\0")
            if argument(args, "--port", "-p") != str(port):
                continue
            stat = read(folder / "stat").rsplit(")", 1)[-1].split()
            if len(stat) < 20:
                continue
            physical = None
            for line in read(folder / "io").splitlines():
                if line.startswith("read_bytes:"):
                    physical = number(line.split()[-1])
            matches.append(
                dict(
                    pid=int(folder.name),
                    bind=argument(args, "--host"),
                    start=stat[19],
                    remote=argument(args, "--rpc"),
                    weights=label(argument(args, "-m", "--model")),
                    alias=label(argument(args, "--alias", "-a")),
                    read=physical,
                    cpu_only=argument(args, "-ngl", "--gpu-layers", "--n-gpu-layers") == "0",
                )
            )
        except (OSError, UnicodeError, IndexError):
            continue
    return matches[0] if len(matches) == 1 else {}


def get(port, path, timeout=0.35, as_json=True, host="127.0.0.1"):
    """Read an explicit local target. No proxy or redirects. Never forward a raw response."""
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request("GET", path)
        with conn.getresponse() as r:
            if r.status != 200:
                return r.status, None
            raw = r.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                return r.status, None
            return r.status, json.loads(raw) if as_json else raw.decode()
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return None, None
    finally:
        conn.close()


def slots(data):
    """Keep only numbers. Some llama-server builds include prompts in the /slots payload."""
    if not isinstance(data, list) or not data or len(data) > 1024:
        return None
    busy, ids = {}, set()
    entry = None
    ctx = used = 0
    for s in data:
        if not isinstance(s, dict) or type(s.get("is_processing")) is not bool:
            return None
        slot, cap = s.get("id"), s.get("n_ctx")
        if not counter(slot) or slot in ids or not counter(cap) or not cap:
            return None
        ids.add(slot)
        ctx += cap
        occupied = s.get("n_prompt_tokens")
        used = (
            used + occupied if used is not None and counter(occupied) and occupied <= cap else None
        )
        if s["is_processing"]:
            tid = s.get("id_task")
            if not counter(tid):
                tid = None
            token = s.get("next_token")
            n = (
                token[0].get("n_decoded")
                if isinstance(token, list) and len(token) == 1 and isinstance(token[0], dict)
                else None
            )
            busy[(slot, tid)] = n if tid is not None and counter(n) else None
            done, reuse = s.get("n_prompt_tokens_processed"), s.get("n_prompt_tokens_cache")
            if busy[(slot, tid)] == 0 and counter(done) and counter(reuse) and done + reuse <= cap:
                entry = (slot, tid, cap, reuse, done)
    return dict(
        active=len(busy),
        count=len(data),
        ctx=ctx,
        ctx_min=min(s["n_ctx"] for s in data),
        occupied=used,
        entry=entry if len(busy) == 1 else None,
        busy=busy,
        ceiling=max(
            (number(s.get("id_task")) for s in data if number(s.get("id_task")) is not None),
            default=None,
        ),
    )


def metrics(text):
    found = {}
    for line in (text or "").splitlines():
        m = re.fullmatch(
            r"llamacpp:(tokens_predicted_total|prompt_tokens_total|prompt_tokens_cached_total|predicted_tokens_seconds|requests_deferred)\s+([0-9.eE+-]+)",
            line,
        )
        if m:
            found[m[1]] = number(m[2]) if m[1] not in found else None
    return dict(
        generated=found.get("tokens_predicted_total"),
        prompt=found.get("prompt_tokens_total"),
        cached=found.get("prompt_tokens_cached_total"),
        decode=found.get("predicted_tokens_seconds"),
        queued=found.get("requests_deferred"),
    )


def bound_address(proc, port):
    """Only a private address already assigned to a listener owned by this llama-server."""
    address = proc.get("bind")
    if not address or address in ("127.0.0.1", "0.0.0.0", "localhost", "::"):
        return "127.0.0.1"
    if not proc.get("pid"):
        return None
    try:
        ip = ipaddress.ip_address(address)
        if not ip.is_private or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            return None
        local = json.loads(
            sp.check_output(
                ["ip", "-j", "address", "show"], timeout=0.55, stderr=sp.DEVNULL, text=True
            )
        )
        if address not in {a.get("local") for item in local for a in item["addr_info"]}:
            return None
        text = sp.check_output(
            ["ss", "-Hltnp", f"sport = :{port}"], timeout=0.5, stderr=sp.DEVNULL, text=True
        )
        for row in text.splitlines():
            parts = row.split()
            if (
                len(parts) > 4
                and f"pid={proc['pid']}," in row
                and parts[3].rsplit(":", 1)[0].strip("[]") == address
            ):
                return address
    except (OSError, sp.SubprocessError, ValueError, TypeError, KeyError):
        pass
    return None


def engine(port, proc, card, require_gpu, use_bind=False):
    host = bound_address(proc, port) if use_bind else "127.0.0.1"
    if not host:
        return dict(model=proc.get("weights"), alias=proc.get("alias"), busy={}, phase="no_http")
    status, health = get(port, "/health", host=host)
    result = {
        "alias": proc.get("alias"),
        "model": proc.get("weights"),
        "busy": {},
        "phase": "no_http" if proc else "missing",
    }
    if not isinstance(health, dict) or health.get("status") != "ok":
        if status == 503:
            result["phase"] = "busy"
            if proc:
                result["progress"] = timing.progress(host, port)
                if result["progress"] is not None:
                    result["phase"] = "init"
        return result
    _, models = get(port, "/v1/models", host=host)
    entries = models.get("data") if isinstance(models, dict) else None
    if not isinstance(entries, list) or len(entries) != 1 or not isinstance(entries[0], dict):
        result["phase"] = "unknown"
        return result
    alias = label(entries[0].get("id"))
    if not alias:
        result["phase"] = "unknown"
        return result
    if proc.get("alias") and proc["alias"] != alias:
        result.update(phase="changed", model=None, alias=alias)
        return result
    result.update(alias=alias, model=proc.get("weights") or alias)
    _, data = get(port, "/slots", host=host)
    slot_at = time.monotonic()
    observed = slots(data)
    if not observed:
        result["phase"] = "no_slots"
        return result
    result.update(observed, slot_at=slot_at)
    _, content = get(port, "/metrics", as_json=False, host=host)
    result.update(metrics(content))
    result["phase"] = "active" if result["active"] else "observed"
    if require_gpu and (proc.get("cpu_only") or not card.get("process_mib")):
        result["phase"] = "cpu" if proc.get("cpu_only") else "no_gpu"
    return result


def delta(a, b):
    if a is None or b is None or a < b:
        return None
    return a - b


def link_rates(current, old, dt):
    # mlx5 exposes a separate RDMA unicast counter per vport.
    # A reset, changed source or down interval breaks the observation.
    rdma = "rdma_tx" in current
    v = dict(up=current["up"], speed=current["speed"], rdma=rdma)
    valid = old and current["up"] and old["up"] and ("rdma_tx" in old) == rdma and 0.05 <= dt <= 3
    for key in ("tx", "rx"):
        net = delta(current[key], old[key]) if valid else None
        name = "rdma_" + key
        direct = delta(current[name], old[name]) if valid and rdma else None
        v[name] = round(direct / dt, 2) if direct is not None else None
        v[key] = (
            round((net + (direct or 0)) / dt, 2)
            if net is not None and (not rdma or direct is not None)
            else None
        )
    return v


class Probe:
    def __init__(
        self,
        port,
        links=(),
        require_gpu=False,
        rpc=None,
        worker=False,
        use_bind=False,
        timings=False,
    ):
        self.timings = timings
        self.use_bind = use_bind
        self.rpc = rpc
        self.worker = worker
        self.port = port
        self.links = links
        self.require_gpu = require_gpu
        self.prev = None
        self.recent = Recent()
        self.reading = Reading()
        self.version = 0

    def observe(self):
        proc = process(self.port)
        worker = process(self.rpc, True) if self.rpc and self.worker else {}
        card = gpu(proc.get("pid"), worker.get("pid"))
        net, connected = rpc_signals(
            worker if self.worker else proc, self.rpc, self.worker, self.links
        )
        point = engine(self.port, proc, card, self.require_gpu, self.use_bind)
        metrics_at = time.monotonic()
        ceiling = point.pop("ceiling", None)
        if self.timings:
            point.update(timing.completed(proc, ceiling))
        now = time.monotonic()
        disks = devices()
        total, used = memory()
        raw = dict(
            at=now,
            metrics_at=metrics_at,
            identity=(proc.get("pid"), proc.get("start"), point["model"], point["alias"]),
            read=proc.get("read"),
            mib=card.get("process_mib"),
            rpc_id=(worker.get("pid"), worker.get("start")),
            rpc_mib=card.get("rpc_mib"),
            cpu=cpu(),
            disks=disks,
            links=[link(iface) for iface in self.links],
            busy=point.pop("busy"),
            slot_at=point.pop("slot_at", None),
            entry=point.pop("entry", None),
        )
        node = dict(
            **card,
            **point,
            rpc_ids=connected,
            rpc_net=net,
            uses_rpc=bool(proc.get("remote")),
            ram_mib=total,
            used_mib=used,
            cpu_only=proc.get("cpu_only"),
            stamp=time.time(),
        )
        return self.derive(raw, node)

    def derive(self, raw, node):
        prev = self.prev
        self.prev = raw
        dt = raw["at"] - prev["at"] if prev else 0
        valid = 0.05 <= dt <= 3
        same = prev and raw["identity"] == prev["identity"]
        if not same:
            self.version += 1
        node["version"] = self.version
        node.update(self.recent.observe(raw.get("metrics_at", raw["at"]), raw["identity"], node))
        node.update(self.reading.observe(raw.get("slot_at"), raw["identity"], raw.get("entry")))
        node["sample_s"] = round(dt, 3) if valid else None

        def rate(a, b):
            diff = delta(a, b)
            return round(diff / dt, 2) if valid and diff is not None else None

        node["tps"] = None
        if (
            valid
            and prev.get("rpc_id") == raw.get("rpc_id")
            and prev.get("rpc_mib") is not None
            and raw.get("rpc_mib") is not None
        ):
            node["rpc_delta"] = raw["rpc_mib"] - prev["rpc_mib"]
        if valid and same:
            node["read"] = rate(raw["read"], prev["read"])
            if raw["mib"] is not None and prev["mib"] is not None:
                node["delta"] = raw["mib"] - prev["mib"]
            active = raw["busy"]
            if active and active.keys() == prev["busy"].keys():
                values = [rate(v, prev["busy"][k]) for k, v in active.items()]
                if None not in values:
                    node["tps"] = round(sum(values), 2)
            elif node.get("active") == 0:
                node["tps"] = 0
        if valid and raw["cpu"] and prev["cpu"]:
            total, idle = (delta(a, b) for a, b in zip(raw["cpu"], prev["cpu"], strict=True))
            if total and idle is not None and idle <= total:
                node["cpu"] = round(100 * (total - idle) / total, 1)
        if valid and raw["disks"] and [d[0] for d in raw["disks"]] == [d[0] for d in prev["disks"]]:
            for i, key in ((1, "disk_read"), (2, "disk_write")):
                diffs = [
                    delta(d[i], old[i]) for d, old in zip(raw["disks"], prev["disks"], strict=True)
                ]
                if None not in diffs:
                    node[key] = round(sum(diffs) / dt, 2)
        if node.get("phase") in ("no_http", "busy") and (
            node.get("read") or (node.get("delta") or 0) > 0
        ):
            node["phase"] = "init"
        links = []
        for i, current in enumerate(raw["links"]):
            old = prev["links"][i] if valid else None
            if current is None:
                links.append(None)
                continue
            v = link_rates(current, old, dt)
            links.append(v)
        return node, links


def rpc_signals(proc, port, worker, interfaces):
    """Match both ends of an established, owned socket. No outgoing probe is sent."""
    if not proc.get("pid") or not port:
        return None, []
    if not worker and not any(
        item.rsplit(":", 1)[-1] == str(port) for item in (proc.get("remote") or "").split(",")
    ):
        return None, []
    try:
        selector = "sport" if worker else "dport"
        text = sp.check_output(
            ["ss", "-Htnp", "state", "established", f"{selector} = :{port}"],
            timeout=0.6,
            text=True,
            stderr=sp.DEVNULL,
        )
    except (OSError, sp.SubprocessError, UnicodeError):
        return None, []
    ids = []
    net = None
    for line in text.splitlines():
        if f"pid={proc['pid']}," not in line:
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        source, target = parts[2:4]
        pair = (target, source) if worker else (source, target)
        ids.append(hashlib.sha256(" ".join(pair).encode()).hexdigest()[:24])
        if not worker and net is None:
            for index, name in enumerate(interfaces):
                try:
                    addresses = json.loads(
                        sp.check_output(
                            ["ip", "-j", "address", "show", "dev", name],
                            timeout=0.45,
                            text=True,
                            stderr=sp.DEVNULL,
                        )
                    )
                    if source.rsplit(":", 1)[0].strip("[]") in {
                        a.get("local") for item in addresses for a in item["addr_info"]
                    }:
                        net = index
                        break
                except (OSError, sp.SubprocessError, ValueError, TypeError, KeyError):
                    continue
    return net, ids[:8]
