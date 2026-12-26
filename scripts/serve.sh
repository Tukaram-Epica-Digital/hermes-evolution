#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:-cpu}
[[ $mode == cpu || $mode == cuda ]] || exit 2
port=${PORT:-18231}
[[ $port =~ ^[1-9][0-9]{0,4}$ && $port -le 65535 ]] || exit 2
model=${GGUF:-.runtime/models/Qwen3.5-4B-Q4_K_M.gguf}
[[ -s $model ]] || { echo "Falta el GGUF. Ejecuta bash scripts/model.sh" >&2; exit 1; }
layers=0
if [[ $mode == cuda ]]; then layers=all; fi
exec ".runtime/$mode/bin/llama-server" -m "$model" --alias "${ALIAS:-evolution-4b}" \
  --host 127.0.0.1 --port "$port" -ngl "$layers" -c "${CTX:-65536}" -np 1 \
  --metrics --jinja --reasoning off --threads "${THREADS:-6}"
