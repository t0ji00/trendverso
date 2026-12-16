#!/bin/bash
# 13 dic 2026: primera tanda de música y efectos reales con licencia comercial (Openverse). Créditos en creditos.json.
cd "$(dirname "$0")/.."
{
for q in "cinematic trap" "dark trap instrumental" "lofi hip hop" "cinematic piano" "synthwave" "latin guitar instrumental"; do python3 scripts/openverse.py musica "$q" 2; done
for q in "whoosh" "impact cinematic" "riser" "camera shutter" "cash register" "notification ding"; do python3 scripts/openverse.py sfx "$q" 2; done
} > logs/openverse.txt 2>&1
cat logs/openverse.txt; sleep 3
