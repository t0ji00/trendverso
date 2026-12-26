#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Doble clic en Finder para hacer el video corto del día (sin publicar). Todo es automático.
cd "$(dirname "$0")/.." && nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --until evaluador > "logs/corto-$(date +%Y-%m-%d-%H%M).log" 2>&1 &
echo "Trendverso: el video corto se está haciendo en segundo plano. Ya puedes cerrar esta ventana."
sleep 6
