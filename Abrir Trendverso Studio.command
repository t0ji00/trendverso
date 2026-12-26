#!/bin/bash
[ -f "$(dirname "$0")/scripts/_cerrar.sh" ] && . "$(dirname "$0")/scripts/_cerrar.sh"   # cierra esta ventana al terminar
cd "$(dirname "$0")"
PORT="${STUDIO_PORT:-8766}"
mkdir -p logs

if ! lsof -iTCP:"$PORT" -sTCP:LISTEN -t >/dev/null 2>&1; then
  nohup .venv/bin/python studio/server.py >> logs/studio.log 2>&1 < /dev/null &
  sleep 2
fi

open "http://127.0.0.1:${PORT}"
