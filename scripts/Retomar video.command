#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Retoma el último video que falló desde el guion (sin repetir la investigación). Usa el primer tema de
# marca/temas.txt (el que volvió como «(reintento)») para fijar tema y cierre, y lo quita de la lista.
cd "$(dirname "$0")/.."; . scripts/_programa.sh
RUN=$(ls -td output/*-live/ 2>/dev/null | head -1)
T=marca/temas.txt; N=$(grep -nvE '^[[:space:]]*(#|$)' "$T" | head -1 | cut -d: -f1)
if [ -n "$N" ]; then LINEA=$(sed -n "${N}p" "$T"); sed "${N}d" "$T" > "$T.tmp" && mv "$T.tmp" "$T"; fi
export TEMA_FIJO="$(echo "${LINEA%%||*}" | sed 's/(reintento)//')"
case "$LINEA" in *"||"*) export CIERRE_FIJO="${LINEA#*||}";; esac
nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) $TV --live --resume "$RUN" --from story --until review > "logs/corto-$(date +%Y-%m-%d-%H%M).log" 2>&1 &
echo "Trendverso: retomando $RUN desde el guion. Ya puedes cerrar esta ventana."
sleep 6
