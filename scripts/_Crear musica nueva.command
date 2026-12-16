#!/bin/bash
# 10 pistas nuevas con ElevenLabs Music (192 kbps, 45 s): 5 virales EE. UU. + 5 reguetón romántico → musica/<estado>/
cd "$(dirname "$0")/.."
.venv/bin/python scripts/eleven.py musica_nueva > logs/musica_nueva.txt 2>&1
cat logs/musica_nueva.txt; sleep 3
