#!/bin/bash
# 13 dic 2026 (Freddy): video de PRUEBA con poca voz: la animación, la música y los efectos son los protagonistas.
# Toma el PRIMER tema de logs/temas/ (no mira logs/PAUSA y no encadena la cola).
cd "$(dirname "$0")/.."
T=$(ls logs/temas/*.txt 2>/dev/null | sort | head -1)
[ -z "$T" ] && { echo "No hay temas"; exit 0; }
mkdir -p logs/temas/hechos logs/nichos; mv "$T" logs/temas/hechos/; NF="logs/nichos/$(basename "$T")"; cp "logs/temas/hechos/$(basename "$T")" "$NF"
L1=$(head -1 "logs/temas/hechos/$(basename "$T")"); PL=instagram
case "$L1" in *"[FACEBOOK]"*) PL=facebook;; *"[YOUTUBE]"*) PL=youtube;; esac
LOG="logs/poca-voz-$(date +%Y-%m-%d-%H%M).log"
nohup bash -c "env TV_POCA_VOZ=1 SCENE_PAUSE=3.0 TARGET_SECONDS=48 TV_PLATAFORMA=$PL TV_NICHO_FILE=$NF $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --until evaluador > \"$LOG\" 2>&1" >/dev/null 2>&1 &
echo "Video poca voz: $(basename "$T") → $LOG"; sleep 3
