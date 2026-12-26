#!/bin/bash
# Video LARGO de YouTube (5-10 min, 16:9), todo automático:
# debate de investigadores → guion de 8 piezas → tu voz → animación con Lemo → revisión.
# No publica: deja el video listo en output/ para que lo apruebes.
if [ -z "$TRENDVERSO_DESPIERTO" ] && command -v caffeinate >/dev/null; then
  export TRENDVERSO_DESPIERTO=1; exec caffeinate -dimsu /bin/bash "$0" "$@"
fi
set -uo pipefail
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:$PATH"
mkdir -p logs
LOG="logs/largo-$(date +%Y-%m-%d-%H%M).log"
echo "Trendverso · video largo · $(date)" | tee "$LOG"
echo "Puedes cerrar esta ventana: el trabajo sigue y el registro queda en $LOG" | tee -a "$LOG"
VIDEO_FORMAT=largo .venv/bin/python -m trendverso --live --until review >> "$LOG" 2>&1
code=$?
R=$(ls -td output/2026*/ 2>/dev/null | head -1)
if [ $code -eq 0 ]; then
  osascript -e "display notification \"Video largo listo para revisar: $R\" with title \"Trendverso\" sound name \"Glass\"" 2>/dev/null
else
  osascript -e "display notification \"El video largo falló. Mira $LOG\" with title \"Trendverso\" sound name \"Basso\"" 2>/dev/null
fi
echo "Terminado ($code). Carpeta: $R" | tee -a "$LOG"
