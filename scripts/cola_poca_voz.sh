#!/bin/bash
# 13 dic 2026 (el autor): cola de videos de prueba con POCA VOZ (logs/temas_poca_voz/). Espera a que termine el video en curso,
# hace uno a la vez y sigue solo. Para pararla: crear logs/PAUSA_POCA_VOZ. No mira logs/PAUSA (esa es la cola normal).
cd "$(dirname "$0")/.."; . scripts/_programa.sh
while pgrep -f "trendverso (--live|satisfactorio|construye|partes|sinvoz)" >/dev/null; do sleep 60; done
while true; do
  [ -f logs/PAUSA_POCA_VOZ ] && { echo "Cola poca voz en pausa"; exit 0; }
  T=$(ls logs/temas_poca_voz/*.txt 2>/dev/null | sort | head -1)
  [ -z "$T" ] && { echo "Cola poca voz terminada"; exit 0; }
  mkdir -p logs/temas_poca_voz/hechos logs/nichos
  mv "$T" logs/temas_poca_voz/hechos/; NF="logs/nichos/$(basename "$T")"; cp "logs/temas_poca_voz/hechos/$(basename "$T")" "$NF"
  L1=$(head -1 "$NF"); PL=instagram
  case "$L1" in *"[FACEBOOK]"*) PL=facebook;; *"[YOUTUBE]"*) PL=youtube;; esac
  LOG="logs/poca-voz-$(date +%Y-%m-%d-%H%M).log"
  env TV_POCA_VOZ=1 SCENE_PAUSE=3.0 TARGET_SECONDS=48 TV_PLATAFORMA=$PL TV_NICHO_FILE=$NF $TV --live --until evaluador > "$LOG" 2>&1
  if grep -qiE "hit your .{0,20}limit|usage limit" "$LOG" && ! grep -q "Resultado en" "$LOG"; then
    cp "$NF" logs/temas_poca_voz/; echo "Límite del plan: tema devuelto, espero 30 min" >> "$LOG"; sleep 1800
  fi
done
