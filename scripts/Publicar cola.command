#!/bin/bash
# Publica en Facebook e Instagram lo que toca de la cola (logs/cola_publicacion.json).
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p logs
.venv/bin/python scripts/publicar_cola.py 2>&1 | tee -a logs/publicar-cola.txt
sleep 5
osascript -e 'tell application "Terminal" to close (every window whose name contains "Publicar cola")' >/dev/null 2>&1 &
