#!/usr/bin/env bash
# Explicit opt-in. User services are scoped to this checkout.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
profile=${1:-cpu}
[[ $profile =~ ^(lite|cpu|cuda|remove|check)$ ]] || exit 2
[[ $PWD =~ ^[a-zA-Z0-9_./+-]+$ ]] || { echo "Usa una ruta sencilla sin espacios"; exit 2; }
name=evolution-$(printf %s "$PWD" | sha256sum | cut -c1-12)
dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
units=("$name-engine.service" "$name-gateway.service")
if [[ $profile == remove ]]; then
    for u in "${units[@]}"; do
        [[ -f $dir/$u ]] || continue
        grep -Fxq "WorkingDirectory=$PWD" "$dir/$u"
        systemctl --user disable --now "$u"
        rm "$dir/$u"
    done
    systemctl --user daemon-reload
    exit
fi
if [[ $profile == check ]]; then
    systemctl --user is-active "${units[@]}"
    exec python3 scripts/check_gateway.py
fi
systemctl --user show-environment >/dev/null
mkdir -p "$dir"
for u in "${units[@]}"; do
    [[ ! -e $dir/$u && ! -L $dir/$u ]] || { echo "Ya existe $u. Usa check o remove."; exit 1; }
done
python3 - <<'PY'
import socket
for port in (18231,18239):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind(("127.0.0.1",port))
PY
bash scripts/quickstart.sh "$profile" prepare
alias=evolution-4b
[[ $profile != lite ]] || alias=evolution-lite
for u in "${units[@]}"; do
    command="/bin/bash scripts/managed_engine.sh $profile"
    if [[ $u == *gateway.service ]]; then
        command="/usr/bin/python3 -B gateway.py --model $alias --ports 18231"
        [[ ${EVOLUTION_REPLICA:-0} != 1 ]] || command+=" 18232"
    fi
    cat > "$dir/$u" <<UNIT
[Unit]
Description=Hermes Evolution $u
[Service]
WorkingDirectory=$PWD
ExecStart=$command
Restart=on-failure
RestartSec=10
UMask=0077
[Install]
WantedBy=default.target
UNIT
    systemd-analyze --user verify "$dir/$u"
done
systemctl --user daemon-reload
systemctl --user enable --now "${units[@]}"
for i in {1..120}; do
    if python3 evolution.py check --ports 18231 --model "$alias" 2>/dev/null; then break; fi
    sleep 1
done
python3 evolution.py check --ports 18231 --model "$alias"
python3 evolution.py eval --ports 18231 --model "$alias" || {
    code=$?
    [[ $profile == lite && $code == 3 ]] || exit "$code"
    echo "AVISO · Exactitud limitada en lite" >&2
}
python3 evolution.py agent 'Responde solo con el resultado de 37 + 15.' --ports 18231 --model "$alias"
python3 scripts/check_gateway.py
