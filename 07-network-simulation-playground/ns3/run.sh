#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 1 ]]; then echo "Usage: bash ns3/run.sh /path/to/ns-3 [--scenario=bottleneck ...]" >&2; exit 2; fi
root=$(realpath "$1"); shift
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[[ -f "$root/ns3" && -d "$root/scratch" ]] || { echo "Invalid ns-3 root" >&2; exit 2; }
name=fltc-network-playground
# Refuse to overwrite a different scratch source.
target="$root/scratch/$name.cc"
if [[ -f "$target" ]] && ! cmp -s "$here/network-playground.cc" "$target"; then echo "Existing $target differs; remove or rename it before retrying" >&2; exit 2; fi
cp "$here/network-playground.cc" "$target"
cd "$root"
./ns3 run "$name" -- "$@"
