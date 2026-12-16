#!/bin/bash
# 6 pistas lofi de 2 min con ElevenLabs Music → musica/lofi/ (para el en vivo de YouTube)
cd "$(dirname "$0")/.."
.venv/bin/python scripts/eleven.py lofi > logs/lofi.txt 2>&1
cat logs/lofi.txt; echo "LOFI LISTO"; sleep 3
