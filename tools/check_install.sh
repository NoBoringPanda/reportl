#!/usr/bin/env bash
set -euo pipefail
dist=$(cd -- "${1:-$PWD/dist}" && pwd -P)
check="$PWD/tools/check_wheels.py"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
for mode in online offline; do
    uv venv "$mode"
    python="$mode/bin/python"
    if [[ -f "$mode/Scripts/python.exe" ]]; then python="$mode/Scripts/python.exe"; fi
    uv pip install --python "$python" "$dist"/reportl-*.whl
    if [[ "$mode" == offline ]]; then
        uv pip install --link-mode copy --python "$python" --no-index --find-links "$dist" 'reportl[offline]'
    fi
    "$python" -I "$check" "$mode" "$dist"
done
mkdir -p "$dist/../build/comparison"
cp *.png "$dist/../build/comparison/"
