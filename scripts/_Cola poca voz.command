#!/bin/bash
# Arranca la cola de videos con poca voz en segundo plano (espera a que termine el video en curso).
cd "$(dirname "$0")/.."
nohup $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) bash scripts/cola_poca_voz.sh > logs/cola-poca-voz.log 2>&1 &
echo "Cola poca voz en marcha (espera al video actual)."; sleep 2
