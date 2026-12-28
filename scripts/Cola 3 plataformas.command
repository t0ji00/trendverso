#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Pone en cola 3 videos, uno por plataforma (YouTube, Instagram, Facebook), y arranca el primero si no hay otro produciéndose.
cd "$(dirname "$0")/.."
mkdir -p logs/temas; n=$(date +%H%M)
SRC_TPL="marca/plantillas_temas"
[ -d "$SRC_TPL" ] || SRC_TPL="logs/temas_plantillas"
cp "$SRC_TPL/1-youtube.txt"   "logs/temas/${n}-1-youtube.txt"
cp "$SRC_TPL/2-instagram.txt" "logs/temas/${n}-2-instagram.txt"
cp "$SRC_TPL/3-facebook.txt"  "logs/temas/${n}-3-facebook.txt"
if ! pgrep -f "trendverso (--live|satisfactorio|construye|partes|sinvoz)" >/dev/null; then bash "scripts/_Video con tema.command"; fi
echo "En cola: YouTube, Instagram y Facebook."
