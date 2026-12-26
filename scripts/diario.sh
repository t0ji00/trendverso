#!/bin/bash
# Corre Trendverso completo: tendencias → historia → imágenes → voces → video → revisor → publicación.
# El revisor bloquea la publicación si encuentra algo grave. YouTube sube como privado y TikTok a borradores.
# Mantiene la Mac despierta (sin dormir pantalla, disco ni sistema) mientras este script trabaja.
if [ -z "$TRENDVERSO_DESPIERTO" ] && command -v caffeinate >/dev/null; then
  export TRENDVERSO_DESPIERTO=1; exec caffeinate -dimsu /bin/bash "$0" "$@"
fi
set -euo pipefail
cd "$(dirname "$0")/.."
# Con el servicio «tv» instalado, el video diario solo se pone en la cola (el trabajador lo hace).
if launchctl print "gui/$(id -u)/com.trendverso.worker" >/dev/null 2>&1; then
  echo "(libre)" >> marca/temas.txt; exit 0
fi
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:$PATH"
source .venv/bin/activate
mkdir -p logs
python -m trendverso --live --until review >> "logs/$(date +%Y-%m-%d).log" 2>&1
