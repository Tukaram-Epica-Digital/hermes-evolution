#!/usr/bin/env bash
# Optional large download. Only the two pinned shards.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
python3 scripts/doctor.py 35b
dest=.runtime/models/qwen4
mkdir -p "$dest"
rev=95e7771c7eddf10c46201b6f425bf03d353b175c
while read -r hash file; do
    if [[ ! -e $dest/$file ]]; then
        curl -fLsS --retry 3 -C - "https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF/resolve/$rev/$file" -o "$dest/$file.part"
        echo "$hash  $dest/$file.part" | sha256sum -c -
        mv -n "$dest/$file.part" "$dest/$file"
    fi
    echo "$hash  $dest/$file" | sha256sum -c -
done < data/qwen4.sha256
