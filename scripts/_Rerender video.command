#!/bin/bash
# Vuelve a renderizar (sin el agente) cada video listado en logs/rerender/*.txt (una carpeta output/... por archivo).
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p logs/rerender/hechos
for f in logs/rerender/*.txt; do
  [ -e "$f" ] || continue
  D=$(head -1 "$f"); LOG="logs/rerender-$(date +%H%M).log"
  caffeinate -dimsu .venv/bin/python scripts/rerender_libre.py "$D" > "$LOG" 2>&1; mv "$f" logs/rerender/hechos/
  tail -3 "$LOG"
done
sleep 3
