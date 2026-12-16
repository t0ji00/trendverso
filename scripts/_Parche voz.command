#!/bin/bash
# Graba con ElevenLabs solo las frases pendientes de output/_parche_pendiente/*.json (cada una una vez) y las pasa a hechos/.
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
LOG="logs/parche-voz-$(date +%H%M).log"
mkdir -p output/_parche_pendiente/hechos
{ for j in output/_parche_pendiente/*.json; do
  [ -e "$j" ] || continue
  .venv/bin/python scripts/_regrabar_linea.py "$j" && mv "$j" output/_parche_pendiente/hechos/ || echo "FALLO $j"
done; echo "PARCHE LISTO $(date)"; } > "$LOG" 2>&1
cat "$LOG"; sleep 3
