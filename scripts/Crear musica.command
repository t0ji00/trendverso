#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Instala FluidSynth + soundfont de instrumentos reales y compone la carpeta musica/
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:$PATH"
LOG=logs/musica.txt; mkdir -p logs marca/soundfonts musica
{
  echo "== $(date)"
  command -v fluidsynth >/dev/null || brew install fluid-synth
  command -v ffmpeg >/dev/null || brew install ffmpeg
  SF=marca/soundfonts/GeneralUser.sf2
  if [ ! -s "$SF" ] || [ $(stat -f%z "$SF") -lt 5000000 ]; then
    for U in "https://github.com/mrbumpy409/GeneralUser-GS/raw/main/GeneralUser-GS.sf2" \
             "https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/main/GeneralUser-GS.sf2"; do
      curl -L --fail -o "$SF" "$U" && [ $(stat -f%z "$SF") -gt 5000000 ] && break
    done
  fi
  ls -la "$SF"
  python3 scripts/compositor.py
  echo FIN
} > "$LOG" 2>&1 &
echo "Creando la carpeta de música (piano, cuerdas, metales…). Puedes cerrar esta ventana."; sleep 3
