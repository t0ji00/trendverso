#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Doble clic: reinicia el panel (localhost:8765) para que cargue los cambios.
cd "$(dirname "$0")/.."
lsof -ti tcp:8765 | xargs kill 2>/dev/null; sleep 1
nohup .venv/bin/python scripts/panel.py > logs/panel.txt 2>&1 &
sleep 2; open "http://localhost:8765"
echo "Panel reiniciado."; sleep 2
