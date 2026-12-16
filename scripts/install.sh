#!/usr/bin/env bash
# Instalación aislada, repetible y sin sudo. Linux, Bash y Git.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
root=$PWD/.runtime
mkdir -p "$root"
checkout() {
    local repo=$1 tag=$2 rev=$3 dst=$4
    if [[ ! -e $dst ]]; then
        git clone --quiet --depth 1 --branch "$tag" "https://github.com/$repo.git" "$dst"
    fi
    if [[ $(git -C "$dst" rev-parse HEAD) != "$rev" || -n $(git -C "$dst" status --porcelain --untracked-files=no) ]]; then
        echo "Revisión o cambios locales inesperados en $dst. Conservo el árbol." >&2
        exit 1
    fi
}
case "${1:-demo}" in
    managed) exec bash scripts/managed.sh "${2:-cpu}" ;;
    demo)
        python3 -B -m unittest discover -s tests -v
        python3 -B evolution.py demo
        ;;
    agent)
        command -v uv >/dev/null || { echo "Falta uv en PATH" >&2; exit 1; }
        checkout NousResearch/hermes-agent v0.23.6 a6d60eda2aa6d0bf59189a79647ca8e35600a141 "$root/agent"
        cd "$root/agent"
        unset VIRTUAL_ENV UV_PROJECT_ENVIRONMENT
        uv sync --frozen --no-dev --python 3.14.9
        mkdir -p "$root/profile-text"
        .venv/bin/python -c "import hermes_cli, openai"
        echo "Hermes Agent v0.23.6 listo"
        ;;
    cpu|cuda)
        checkout ggml-org/llama.cpp b12977 1579b02545274244eb159d204218d8dfab37baf0 "$root/llama"
        opts=(-DGGML_CUDA=OFF)
        if [[ $1 == cuda ]]; then opts=(-DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=native); fi
        cmake -S "$root/llama" -B "$root/$1" "${opts[@]}" -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
        cmake --build "$root/$1" --target llama-server -j "${JOBS:-4}"
        "$root/$1/bin/llama-server" --version
        ;;
    *) echo "Uso: bash scripts/install.sh demo|agent|cpu|cuda|managed" >&2; exit 2 ;;
esac
