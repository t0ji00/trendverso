#!/bin/bash
# Medidor de viralidad REAL de YouTube (10 dic 2026): vistas/día vs mediana del canal; guarda formatos ganadores.
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
.venv/bin/python scripts/viralidad_real.py 2>&1 | tee logs/viralidad_real.txt
sleep 3
