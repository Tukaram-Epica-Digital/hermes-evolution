#!/usr/bin/env bash
set -euo pipefail
unset GGUF ALIAS CTX PORT THREADS
if [[ $1 == lite ]]; then
    export ALIAS=evolution-lite GGUF=.runtime/models/Qwen3.5-2B-Q4_K_M.gguf THREADS=2
    exec bash scripts/serve.sh cpu
fi
exec bash scripts/serve.sh "$1"
