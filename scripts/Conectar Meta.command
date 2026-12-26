#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
cd "$(dirname "$0")/.."
.venv/bin/python scripts/conectar_meta.py 2>&1 | tee logs/conectar_meta.txt | grep -v "^   "
echo "Puedes cerrar esta ventana."
