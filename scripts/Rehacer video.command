#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Vuelve a renderizar el último video (mismo plan de animación, sin volver a dirigir) y sigue hasta la revisión.
# Úsalo después de corregir subtítulos o tiempos en audio/timing.json.
cd "$(dirname "$0")/.."
RUN=$(ls -td output/*/ 2>/dev/null | head -1)
export REUSAR_PLAN=1
nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --resume "$RUN" --from video --until review > "logs/rehacer-$(date +%Y-%m-%d-%H%M).log" 2>&1 &
echo "Trendverso: re-renderizando $RUN. Ya puedes cerrar esta ventana."
sleep 6
