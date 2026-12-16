#!/bin/bash
# 10 dic 2026 (Freddy): efectos y cortes de música fuera de la palabra «Ronda» (video GTA); misma pista, sin tocar imagen ni voz.
cd "$(dirname "$0")/.."
RUN="$(pwd)/output/20261210-141406-gta-5-contra-gta-6-de-cuál-escapas-de-la"
FF=$(command -v ffmpeg || echo /opt/homebrew/bin/ffmpeg)
{
[ -f "$RUN/video_antes_remezcla.mp4" ] || cp "$RUN/video.mp4" "$RUN/video_antes_remezcla.mp4"
TV_PISTA=cine-cuerdas-que-crecen .venv-voz/bin/python scripts/sonido.py "{\"run_dir\": \"$RUN\", \"music\": {\"energy\": \"alta\", \"bpm\": 100, \"genre\": \"electronica tech con pulso de sintetizador\"}}" &&
"$FF" -y -v error -i "$RUN/video_antes_remezcla.mp4" -i "$RUN/audio/mix.wav" -map 0:v -map 1:a -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -shortest "$RUN/video.mp4" &&
echo OK
} > logs/remezcla.txt 2>&1
sleep 2
