#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
mkdir -p .runtime/models
cd .runtime/models
case "${1:-standard}" in
lite)
size=2B
file=Qwen3.5-2B-Q4_K_M.gguf
rev=f6d5376be1edb4d416d56da11e5397a961aca8ae
hash=aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223
;;
standard)
size=4B
file=Qwen3.5-4B-Q4_K_M.gguf
rev=e87f176479d0855a907a41277aca2f8ee7a09523
hash=00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4
;;
*) exit 2 ;;
esac
echo "Qwen3.5 $size · verifica espacio y memoria antes de iniciar el motor"
if [[ ! -e $file ]]; then
    tmp=$(mktemp "./$file.XXXXXXXX")
    trap 'rm -f -- "$tmp"' EXIT
    curl -fLsS --retry 3 "https://huggingface.co/unsloth/Qwen3.5-${size}-GGUF/resolve/$rev/$file" -o "$tmp"
    echo "$hash  $tmp" | sha256sum -c -
    mv -n "$tmp" "$file"
fi
echo "$hash  $file" | sha256sum -c -
