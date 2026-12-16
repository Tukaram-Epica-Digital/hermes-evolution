#!/usr/bin/env bash
# First local run. Leaves the model server in the foreground on success.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
profile=${1:-cpu}
mode=$profile
variant=standard
unset PORT GGUF CTX ALIAS
export ALIAS=evolution-4b
case "$profile" in
    cpu|cuda) ;;
    lite)
        mode=cpu
        variant=lite
        export JOBS=${JOBS:-2} THREADS=${THREADS:-2}
        export ALIAS=evolution-lite GGUF=.runtime/models/Qwen3.5-2B-Q4_K_M.gguf
        ;;
    *) echo "Use lite, cpu or cuda" >&2; exit 2 ;;
esac
python3 scripts/doctor.py "$profile"
bash scripts/install.sh demo
python3 - <<'PY'
import socket
with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.bind(("127.0.0.1",18231))
PY
bash scripts/install.sh agent
bash scripts/install.sh "$mode"
bash scripts/model.sh "$variant"
if [[ ${2:-} == prepare ]]; then exit 0; fi
bash scripts/serve.sh "$mode" >.runtime/server.log 2>&1 &
pid=$!
cleanup() { kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 130' INT TERM
for i in {1..120}; do
    kill -0 "$pid" 2>/dev/null || { tail -n 15 .runtime/server.log; exit 1; }
    if python3 evolution.py check --model "$ALIAS" --ports 18231 2>/dev/null; then break; fi
    sleep 1
done
python3 evolution.py check --model "$ALIAS" --ports 18231
python3 evolution.py eval --model "$ALIAS" --ports 18231 || {
    code=$?
    if [[ $code != 3 || $profile != lite ]]; then exit "$code"; fi
    echo "AVISO · La evaluación lite no alcanzó 4/4. Revisa cada resultado. El servidor solo se mantiene para probar texto." >&2
}
python3 evolution.py agent 'Responde solo con el resultado de 37 + 15.' --model "$ALIAS" --ports 18231
echo "Verifica el resultado de la suma. Usa --model $ALIAS. Motor activo hasta Ctrl+C."
wait "$pid"
