#!/bin/bash
cd "$(dirname "$0")/.."
.venv/bin/python scripts/yt_reemplazar.py doC_t6fydeI output/20261207-173719-antes-de-borrarlo-o-enviarlo-prueba-tres > logs/yt_reemplazo.txt 2>&1
cat logs/yt_reemplazo.txt; sleep 3
