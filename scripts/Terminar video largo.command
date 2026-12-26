#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Doble clic: retoma el último video (corto o largo) desde la animación (no repite debate, guion ni voz).
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:$PATH"
R=$(ls -d output/20[0-9][0-9][0-9][0-9][0-9][0-9]-*/ | sort | tail -1)  # el más nuevo según la fecha del nombre
LOG="logs/reanudar-$(date +%Y-%m-%d-%H%M).log"
nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --resume "$R" --from video --until review > "$LOG" 2>&1 &
echo "Trendverso: retomando $R desde la animación. Registro: $LOG"
echo "Ya puedes cerrar esta ventana."
sleep 6
