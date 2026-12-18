#!/bin/bash
cd "$(dirname "$0")/.."
.venv/bin/python scripts/_remezcla_sin_corte.py output/20261217-235211-bajar-la-cuota-de-tu-carro-puede-salirte output/20261217-192353-qué-deuda-pagas-primero-la-más-cara-o-la output/20261217-203840-te-resumo-dune-parte-dos-en-menos-de-tre output/20261215-120001-si-vas-a-ver-from-aquí-te-cuento-cómo-te > logs/remezcla-sin-corte.txt 2>&1
echo FIN >> logs/remezcla-sin-corte.txt
