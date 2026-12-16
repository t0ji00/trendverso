#!/bin/bash
# Rehace solo la mezcla de sonido (efectos nuevos) del último video y la pone en video.mp4, sin tocar imagen ni voz.
cd "$(dirname "$0")/.."
RUN="$(pwd)/output/20261206-195453-qué-cae-primero-en-la-luna-un-martillo-o"
FF=$(command -v ffmpeg || echo /opt/homebrew/bin/ffmpeg)
{
[ -f "$RUN/video_antes_remezcla.mp4" ] || cp "$RUN/video.mp4" "$RUN/video_antes_remezcla.mp4"
TV_PISTA=acustica-groove .venv-voz/bin/python scripts/sonido.py "{\"run_dir\": \"$RUN\", \"music\": {\"energy\": \"media\", \"bpm\": 104, \"genre\": \"electro-pop juguetón con pizzicato y percusión ligera, con un corte seco antes de cada resultado\"}}" &&
"$FF" -y -v error -i "$RUN/video_antes_remezcla.mp4" -i "$RUN/audio/mix.wav" -map 0:v -map 1:a -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -shortest "$RUN/video.mp4" &&
echo OK
} > logs/remezcla.txt 2>&1
sleep 2
