#!/bin/bash
# 10 dic 2026: la cadena se cortaba porque `ls a b c` devuelve error si UNA carpeta está vacía; ahora se mira si hay ALGÚN archivo.
# Encadena: al terminar, arranca solo el siguiente tema de logs/temas/. Arranca un video con el PRIMER tema de logs/temas/ (por orden de nombre) y lo saca de la cola; libera el tema cuando el Investigador ya lo eligió.
cd "$(dirname "$0")/.."
# 10 dic 2026: si existe logs/PAUSA la cadena no arranca nada (pausa por tokens). Borrar/mover ese archivo para seguir.
[ -f logs/PAUSA ] && { echo "Cola en pausa (logs/PAUSA)."; exit 0; }
# Rehacer primero (9 dic 2026): si hay archivos en logs/rehacer/ (cada uno con la carpeta output/... de un video),
# se rehace ese video desde el Editor (voz nueva solo de las frases que cambiaron + montaje) antes del siguiente tema.
# Re-render sin agente (9 dic 2026): si hay logs/rerender/*.txt, se renderiza ese video ANTES del siguiente tema
# (va en la cadena para no pisar src/libre/Actual.tsx de otro video que se esté haciendo).
RR=$(ls logs/rerender/*.txt 2>/dev/null | sort | head -1)
if [ -n "$RR" ]; then
  D=$(head -1 "$RR"); mkdir -p logs/rerender/hechos; mv "$RR" logs/rerender/hechos/
  LOG="logs/rerender-$(date +%Y-%m-%d-%H%M).log"
  nohup bash -c "$(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python scripts/rerender_libre.py \"$D\" > \"$LOG\" 2>&1; bash \"scripts/_Video con tema.command\"" >/dev/null 2>&1 &
  exit 0
fi
R=$(ls logs/rehacer/*.txt 2>/dev/null | sort | head -1)
if [ -n "$R" ]; then
  D=$(head -1 "$R"); mkdir -p logs/rehacer/hechos; mv "$R" logs/rehacer/hechos/
  PL=$(cat "$D/plataforma.txt" 2>/dev/null); EXTRA=""
  case "$PL" in facebook) EXTRA="TV_PLATAFORMA=facebook TARGET_SECONDS=80";; instagram) EXTRA="TV_PLATAFORMA=instagram TARGET_SECONDS=50";; youtube) EXTRA="TV_PLATAFORMA=youtube TARGET_SECONDS=140 TV_RANGO=110-160 TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1";; esac   # 17 dic: YouTube con narración continua
  LOG="logs/rehacer-$(date +%Y-%m-%d-%H%M).log"
  nohup bash -c "env $EXTRA $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --resume \"$D\" --from editor --until evaluador > \"$LOG\" 2>&1; bash \"scripts/_Video con tema.command\"" >/dev/null 2>&1 &
  exit 0
fi
T=$(ls logs/temas/*.txt 2>/dev/null | sort | head -1)
# Cada video lleva su propio archivo de nicho (TV_NICHO_FILE), así pueden correr dos cadenas a la vez (9 dic 2026).
NF=""
if [ -n "$T" ]; then mkdir -p logs/temas/hechos logs/nichos; mv "$T" logs/temas/hechos/ || exit 0; NF="logs/nichos/$(basename "$T")"; cp "logs/temas/hechos/$(basename "$T")" "$NF"; fi
LOG="logs/corto-$(date +%Y-%m-%d-%H%M%S).log"
# Un nicho por plataforma (regla de Freddy, 8 dic 2026): el tema empieza con [FACEBOOK], [INSTAGRAM] o [YOUTUBE]
# → duración de esa red y la carpeta se marca plataforma.txt para publicarla SOLO ahí.
EXTRA=""; MARCA=""; PL=""
if [ -n "$T" ]; then
  L1=$(head -1 "logs/temas/hechos/$(basename "$T")")
  case "$L1" in
    *"[FACEBOOK]"*)  PL=facebook;  EXTRA="TV_PLATAFORMA=facebook TARGET_SECONDS=80" ;;
    *"[INSTAGRAM]"*) PL=instagram; EXTRA="TV_PLATAFORMA=instagram TARGET_SECONDS=65" ;;
    *"[YOUTUBE]"*)   PL=youtube;   EXTRA="TV_PLATAFORMA=youtube TARGET_SECONDS=140 TV_RANGO=110-160" ;;   # 15 dic 2026: resúmenes de películas, más largos
  esac
fi
[ -n "$NF" ] && EXTRA="$EXTRA TV_NICHO_FILE=$NF"
# 13 dic 2026 (Freddy): estilo POCA VOZ por defecto (la animación, la música y los efectos mandan). Crear logs/VOZ_NORMAL para volver al de antes.
# 15 dic 2026 (Freddy): YouTube (resúmenes de películas) NO es poca voz: narración continua de 110-140 s, con la misma intro tráiler.
if [ "$PL" = "youtube" ]; then EXTRA="$EXTRA TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1"   # 17 dic 2026 (Freddy): narración continua, sin poca voz (no se entendía)
else [ -f logs/VOZ_NORMAL ] || EXTRA="$EXTRA TV_POCA_VOZ=1 SCENE_PAUSE=3.0 TARGET_SECONDS=$( [ "$PL" = facebook ] && echo 80 || echo 65 ) TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1"; fi   # 18 dic 2026: >60s sweet spot Meta Insights (+32% vistas)
nohup bash -c "env $EXTRA $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --until evaluador > \"$LOG\" 2>&1 $MARCA; if grep -qiE \"hit your .{0,20}limit|usage limit\" \"$LOG\" && ! grep -q \"Resultado en\" \"$LOG\"; then [ -n \"$NF\" ] && cp \"$NF\" logs/temas/; echo \"Límite del plan: tema devuelto a la cola, espero 30 min\" >> \"$LOG\"; sleep 1800; elif grep -q \"Traceback\" \"$LOG\" && ! grep -q \"Resultado en\" \"$LOG\"; then [ -n \"$NF\" ] && cp \"$NF\" logs/temas/; echo \"Error: tema devuelto a la cola y la cadena se detiene (15 dic: evita gastar la cola en errores)\" >> \"$LOG\"; osascript -e 'display notification \"La cola se detuvo por un error. Mira el último logs/corto-*.log\" with title \"Trendverso\" sound name \"Basso\"' 2>/dev/null; exit 0; fi; { [ -n \"\$(ls logs/temas/*.txt logs/rehacer/*.txt logs/rerender/*.txt 2>/dev/null)\" ] && bash \"scripts/_Video con tema.command\"; }" >/dev/null 2>&1 &
sleep 2
