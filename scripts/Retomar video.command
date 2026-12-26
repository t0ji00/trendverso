#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Retoma el último video que falló desde el guion (sin repetir la investigación). Usa el primer tema de
# marca/temas.txt (el que volvió como «(reintento)») para fijar tema y cierre, y lo quita de la lista.
cd "$(dirname "$0")/.."
RUN=$(ls -td output/*-live/ 2>/dev/null | head -1)
LINEA=$(.venv/bin/python - <<'PY'
from pathlib import Path
f = Path("marca/temas.txt"); L = f.read_text(encoding="utf-8").splitlines()
i = next((k for k, l in enumerate(L) if l.strip() and not l.lstrip().startswith("#")), None)
if i is not None:
    print(L.pop(i)); f.write_text("\n".join(L) + "\n", encoding="utf-8")
PY
)
export TEMA_FIJO="$(echo "${LINEA%%||*}" | sed 's/(reintento)//')"
case "$LINEA" in *"||"*) export CIERRE_FIJO="${LINEA#*||}";; esac
nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --resume "$RUN" --from story --until review > "logs/corto-$(date +%Y-%m-%d-%H%M).log" 2>&1 &
echo "Trendverso: retomando $RUN desde el guion. Ya puedes cerrar esta ventana."
sleep 6
