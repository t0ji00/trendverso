#!/bin/bash
# Prueba de animación 3D con Blender (la mascota low-poly diciendo una frase). Espera a que no haya un video en producción.
cd "$(dirname "$0")/.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
LOG="logs/blender.txt"; OUT="output/prueba-blender"; mkdir -p "$OUT"
{
  echo "== Prueba Blender $(date) =="
  while pgrep -f "python.* -m trendverso" >/dev/null; do echo "esperando a que termine el video en curso…"; sleep 60; done
  A="output/20261201-195503-camino-a-doomsday-ep1-por-qué-iron-man-v/audio"
  ffmpeg -v error -y -i "$A/scene01_line00.wav" -i "$A/scene01_line01.wav" -filter_complex "[0:a]apad=pad_dur=0.35[a];[a][1:a]concat=n=2:v=0:a=1" "$OUT/voz.wav"
  START=$(date +%s)
  blender -b -P scripts/blender/prueba_blender.py -- "$PWD/$OUT/voz.wav" "$PWD/$OUT/prueba.mp4" 2>&1 | grep -E "PRUEBA_OK|Error|Traceback|Fra:1 |Fra:100 " | head -40
  ffmpeg -v error -y -framerate 24 -i "$OUT/prueba_frames/f_%04d.png" -itsoffset 0.6 -i "$OUT/voz.wav" -map 0:v -map 1:a -c:v libx264 -pix_fmt yuv420p -crf 18 -c:a aac -shortest "$OUT/prueba.mp4" && rm -rf "$OUT/prueba_frames"
  echo "render: $(( $(date +%s) - START )) s"; ls -la "$OUT"
  echo "FIN"
} >> "$LOG" 2>&1 &
echo "Prueba de Blender en marcha (mira logs/blender.txt)."
sleep 3
