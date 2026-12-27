"""Hermes Evolution edition entry point."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


def load_profile(path):
    p = Path(path).resolve(strict=True)
    if p.is_relative_to(ROOT) or not p.is_file():
        raise ValueError("use an external profile")
    if p.stat().st_uid != os.getuid() or p.stat().st_mode & 0o077:
        raise ValueError("use an owner-only file")
    conf = json.loads(p.read_text())
    if conf["version"] != 1 or not conf["engines"]:
        raise ValueError("invalid profile")
    for engine in conf["engines"]:
        url = urlsplit(engine["url"])
        if (url.scheme not in ("http", "https") or not url.hostname
                or url.username is not None or url.query or url.fragment or url.path):
            raise ValueError("expected an origin without credentials")
    return conf


def check(conf):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    failed = False
    for index, engine in enumerate(conf["engines"], 1):
        try:
            with client.open(engine["url"] + "/health", timeout=5) as response:
                ok = json.load(response)["status"] == "ok"
            with client.open(engine["url"] + "/v1/models", timeout=5) as response:
                ok &= any(m["id"] == engine["model"] for m in json.load(response)["data"])
        except (OSError, KeyError, ValueError, TypeError):
            ok = False
        print("Motor", index, "OK" if ok else "ERROR")
        failed |= not ok
    for index, path in enumerate(conf.get("resources", []), 1):
        ok = Path(path).exists()
        print("Recurso", index, "OK" if ok else "ERROR")
        failed |= not ok
    return int(failed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["demo", "lite", "cpu", "cuda", "check"])
    parser.add_argument("--private")
    args = parser.parse_args()
    if args.action == "check":
        if not args.private:
            parser.error("check requires --private")
        try:
            return check(load_profile(args.private))
        except (OSError, ValueError, TypeError, KeyError):
            sys.exit("Perfil privado no válido o inaccesible")
    if args.private:
        parser.error("private profiles support check only")
    script = "install.sh" if args.action == "demo" else "quickstart.sh"
    return subprocess.call(["bash", "scripts/" + script, args.action], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
