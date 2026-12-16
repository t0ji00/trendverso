#!/bin/bash
# 13 dic 2026: rehace SOLO el video «Subes reels...» desde el Editor: reutiliza la voz grabada y hace la animación,
# con los efectos nuevos (Earshot) y la música nueva (cine-*/Openverse). No encadena la cola (sigue en pausa).
cd "$(dirname "$0")/.."
D="output/20261210-160513-subes-reels-esperando-que-instagram-te-p"
rm -f "$D/retener.txt"
LOG="logs/rehacer-subes-$(date +%Y-%m-%d-%H%M).log"
nohup bash -c "env TV_PLATAFORMA=facebook TARGET_SECONDS=80 $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) .venv/bin/python -m trendverso --live --resume \"$D\" --from editor --until evaluador > \"$LOG\" 2>&1" >/dev/null 2>&1 &
echo "Rehaciendo: $LOG"; sleep 3
