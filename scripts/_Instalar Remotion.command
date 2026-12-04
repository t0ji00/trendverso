#!/bin/bash
cd "$(dirname "$0")/../animador-remotion"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
( npm install > instalar.log 2>&1 && npx remotion browser ensure >> instalar.log 2>&1; echo FIN >> instalar.log ) &
echo "Instalando el kit de animación (Remotion)…"; sleep 3
