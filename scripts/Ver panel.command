#!/bin/bash
# Doble clic: abre el panel en vivo de los agentes de Trendverso en el navegador.
cd "$(dirname "$0")/.."
if ! curl -s -o /dev/null http://localhost:8765/api/estado; then
  nohup .venv/bin/python scripts/panel.py > logs/panel.txt 2>&1 &
  sleep 2
fi
open "http://localhost:8765"
echo "Panel abierto en http://localhost:8765 — ya puedes cerrar esta ventana."
sleep 3
