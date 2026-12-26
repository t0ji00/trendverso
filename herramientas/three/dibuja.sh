#!/bin/bash
# dibuja.sh /ruta/video3d [--muestras 32] : deja video3d/cuadros/fNNNNN.jpg (ver dibuja.py)
export PATH="/opt/homebrew/bin:$PATH"; cd "$(dirname "$0")" || exit 2
[ -x node_modules/.bin/remotion ] || npm ci --no-audit --no-fund >&2 || exit 3
exec python3 dibuja.py "$@"
