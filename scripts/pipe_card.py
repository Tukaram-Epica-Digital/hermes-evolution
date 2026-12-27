"""Generate a self-contained, file-only, offline Pipe checker from a fixed set of digests."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

if __package__:
    from . import check_pipe
else:
    import check_pipe

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
OUTPUT = REPO / "docs" / "comprobar-pipe.html"
COPIES = {
    "3d53ed89ab53aeb7426224e0b304c29bb249e33bdc9fe2e012ca7b5a962dfe9f": "1.4.0",
    "5fcbf0502722a9f36be5475e86ac80cc2ec94f57a2f1a8f8b910aab155227320": "1.4.1",
    check_pipe.EXPECTED: check_pipe.VERSION,
}


def digest(part):
    return base64.b64encode(hashlib.sha256(part.encode("utf-8")).digest()).decode("ascii")


def render():
    pipe = REPO / "integrations" / "openwebui_pipe.py"
    if (
        hashlib.sha256(pipe.read_bytes()).hexdigest() != check_pipe.EXPECTED
        or check_pipe.VERSION != "1.5.0"
        or len(COPIES) != 3
    ):
        raise ValueError("Revisa las copias conocidas y la explicación de las versiones")

    def source(ext):
        return (HERE / f"pipe_card.{ext}").read_text(encoding="utf-8")

    page = source("html")
    js = (
        source("js")
        .replace("__KNOWN_PIPES__", json.dumps(COPIES, sort_keys=True))
        .replace("__LATEST_PIPE__", check_pipe.VERSION)
    )
    style = source("css")
    if "</script" in js.lower() or "</style" in style.lower():
        raise ValueError("Revisa el código incluido")
    for key, text in [
        ("SCRIPT_SHA", digest(js)),
        ("STYLE_SHA", digest(style)),
        ("SCRIPT", js),
        ("STYLE", style),
    ]:
        token = f"%{key}%"
        if page.count(token) != 1:
            raise ValueError("Revisa el documento")
        page = page.replace(token, text)
    return page.encode("utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Verifica el comprobador portátil de funciones Pipe."
    )
    parser.add_argument("--write", action="store_true", help="Volver a generar el archivo local")
    args = parser.parse_args()
    page = render()
    if args.write:
        OUTPUT.write_bytes(page)
    if OUTPUT.read_bytes() != page:
        raise SystemExit("El documento difiere de sus fuentes")
    print("Documento verificado ·", len(page), "bytes")


if __name__ == "__main__":
    main()
