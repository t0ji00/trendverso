#!/bin/bash
cd "$(dirname "$0")/.."
( python3 scripts/eleven.py sfx > marca/eleven/log.txt 2>&1; echo FIN >> marca/eleven/log.txt ) &
echo "Creando efectos de sonido nuevos con ElevenLabs…"; sleep 3
