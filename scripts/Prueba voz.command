#!/bin/bash
cd "$(dirname "$0")/.."
( .venv-voz/bin/python scripts/voz_chatterbox.py output/prueba-voz/job.json > output/prueba-voz/log.txt 2>&1; echo FIN >> output/prueba-voz/log.txt ) &
echo "Probando la voz mixta (español + inglés)…"; sleep 2
