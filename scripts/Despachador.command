#!/bin/bash
# Lo abre launchd cada hora (7:00-22:00): publica la cola de Facebook y arranca el siguiente video si toca.
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p logs
.venv/bin/python scripts/despachador.py 2>&1 | tee -a logs/publicar-cola.txt
sleep 5
osascript -e 'tell application "Terminal" to close (every window whose name contains "Despachador")' >/dev/null 2>&1 &
