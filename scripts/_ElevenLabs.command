#!/bin/bash
cd "$(dirname "$0")/.."
ARGS=$(cat marca/eleven/siguiente.txt 2>/dev/null || echo info)
( python3 scripts/eleven.py $ARGS > marca/eleven/log.txt 2>&1; echo FIN >> marca/eleven/log.txt ) &
echo "ElevenLabs: $ARGS"; sleep 3
