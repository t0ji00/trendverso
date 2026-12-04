#!/bin/bash
# Voz de prueba GRATIS (voz del Mac) para la prueba de animación "tinta"
cd "$(dirname "$0")/.."
D=marca/pruebas/tinta
V="Eddy (Spanish (Mexico))"
while IFS='|' read -r n texto; do say -v "$V" -r 178 -o "$D/$n.aiff" "$texto"; done < $D/guion.txt
echo FIN > $D/listo.txt
