#!/bin/bash
# 18 dic 2026 (Freddy: «corrígelo»): regraba las 3 frases del dato de Experian del video de deudas, cambia las frases y deja el rerender en la cola.
cd "$(dirname "$0")/.."
D="output/20261217-192353-qué-deuda-pagas-primero-la-más-cara-o-la"
{
for n in 3 4 5; do .venv/bin/python scripts/_regrabar_linea.py "$D/audio/regrabar_s$n.json" || exit 1; done
.venv-voz/bin/python scripts/cambiar_lineas.py "$D" 3:0 4:0 5:0 || exit 1
rm -f "$D/retener.txt" 2>/dev/null || mv "$D/retener.txt" "$D/retener.resuelto.txt"
mkdir -p logs/rerender; echo "$D" > logs/rerender/a00-deuda.txt
echo "LISTO: rerender en cola"
} > logs/arreglar-deuda.txt 2>&1
