#!/bin/bash
# Voces de prueba GRATIS (voces del Mac) para las 5 carpetas de formatos
cd "$(dirname "$0")/../marca/formatos"
rm -f listo.txt
while IFS='|' read -r f v texto; do
  say -v "$v (Spanish (Mexico))" -r 180 -o "$f.aiff" "$texto" 2>/dev/null || say -v "$v" -r 180 -o "$f.aiff" "$texto"
done < _voces.txt
echo FIN > listo.txt
