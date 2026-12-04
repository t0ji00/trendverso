#!/bin/bash
# Instala Blender (3D, gratis y de código abierto) con Homebrew y deja una prueba en logs/blender.txt
cd "$(dirname "$0")/.."
LOG="logs/blender.txt"; export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
{
  echo "== $(date) =="
  if [ -x /Applications/Blender.app/Contents/MacOS/Blender ]; then echo "Blender ya estaba instalado."
  elif command -v brew >/dev/null; then brew install --cask blender
  else echo "ERROR: no hay Homebrew"; fi
  /Applications/Blender.app/Contents/MacOS/Blender --version 2>&1 | head -3
  echo "FIN"
} >> "$LOG" 2>&1
echo "Listo. Mira logs/blender.txt"
