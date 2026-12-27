#!/bin/bash
# 27 dic 2026 (el autor): espera a que el video de este registro empiece a dibujarse y entonces adelanta el guion y la voz del siguiente.
# Uso: _adelanto.sh REGISTRO PID_DE_LA_CADENA. Va aparte: si falla, el video que se dibuja no se entera. Se apaga con logs/SIN_ADELANTO.
cd "$(dirname "$0")/.."
while kill -0 "$2" 2>/dev/null; do
  grep -q "Video 3D: dibujando" "$1" 2>/dev/null && { TV_ADELANTO=1 bash "scripts/_Video con tema.command"; exit 0; }
  grep -qE "Resultado en|ERROR FATAL|panicked at" "$1" 2>/dev/null && exit 0
  sleep "${TV_PASO:-20}"
done
