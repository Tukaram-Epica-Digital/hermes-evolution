"""Read-only local resource estimate. No download and no configuration changes."""

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

GIB = 1024**3
PROFILES = {
    # Conservative headroom, not hardware minima.
    "lite": (5, 10, "Qwen3.5 2B · 1,28 GB · CPU · dos hilos"),
    "cpu": (12, 20, "Qwen3.5 4B · 2,74 GB · CPU"),
    "cuda": (12, 20, "Qwen3.5 4B · 2,74 GB · NVIDIA"),
    "35b": (48, 65, "Qwen4 35B · unos 38 GB · una GPU"),
}


def available():
    fields = Path("/proc/meminfo").read_text().splitlines()
    ram = next(
        int(s.split()[1]) * 1024 for s in fields if s.startswith("MemAvailable:")
    )
    try:
        # A systemd or container memory limit may be below host RAM.
        line = next(
            s
            for s in Path("/proc/self/cgroup").read_text().splitlines()
            if s.startswith("0::")
        )
        base = Path("/sys/fs/cgroup")
        cg = base / line[3:].lstrip("/")
        while cg.is_relative_to(base):
            cap = (cg / "memory.max").read_text().strip()
            if cap != "max":
                ram = min(
                    ram, max(0, int(cap) - int((cg / "memory.current").read_text()))
                )
            cg = cg.parent
    except (OSError, StopIteration, ValueError):
        pass
    return ram / GIB


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES, nargs="?", default="cpu")
    name = parser.parse_args().profile
    memory, space, desc = PROFILES[name]
    print(f"{platform.system()} {platform.machine()} · {desc}")
    if platform.system() != "Linux" or sys.version_info < (3, 11):
        sys.exit("Se necesita Linux y Python 3.11 o posterior para esta instalación.")
    ram = available()
    disk = shutil.disk_usage(Path(__file__).resolve().parents[1]).free / GIB
    print(f"Disponibles {ram:.1f} GiB RAM y {disk:.1f} GiB de disco")
    if ram < memory or disk < space:
        print(
            f"AVISO · Margen recomendado para {name} de {memory} GiB libres de RAM y {space} GiB de disco."
        )
        print(
            "Prueba solo demo, usa lite o conecta otro servidor. Riesgo de intercambio o cierre por memoria."
        )
    if name == "lite":
        print(
            "AVISO · Menor precisión esperable. Para pruebas de texto, sin acciones autónomas."
        )
    if name == "35b":
        print(
            "AVISO · La RAM del sistema no equivale a VRAM dedicada. Verifica los pesos y la caché antes de cargar."
        )
    needed = ["git", "curl", "sha256sum", "cmake", "g++", "uv"]
    if name in ("cuda", "35b"):
        needed += ["nvcc", "nvidia-smi"]
        if shutil.which("nvidia-smi"):
            p = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            print(
                p.stdout.strip()
                or "AVISO · El controlador no informa de una GPU utilizable."
            )
            if p.returncode:
                sys.exit("Revisa el controlador o elige cpu.")
            print(
                "En GB10 la memoria es compartida. En tarjetas dedicadas comprueba la VRAM libre por separado."
            )
    missing = [c for c in needed if not shutil.which(c)]
    if missing:
        sys.exit("Faltan programas en PATH: " + ", ".join(missing))


if __name__ == "__main__":
    main()
