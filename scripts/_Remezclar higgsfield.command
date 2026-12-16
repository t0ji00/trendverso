#!/bin/bash
# 10 dic 2026 (Freddy): stop de música en «en la nube pagas» (64.5 s) del video de Higgsfield; misma pista, sin tocar imagen ni voz.
cd "$(dirname "$0")/.."
RUN="$(pwd)/output/20261210-095332-higgsfield-gratis-ojo-con-la-letra-chica"
FF=$(command -v ffmpeg || echo /opt/homebrew/bin/ffmpeg)
{
[ -f "$RUN/video_antes_remezcla.mp4" ] || cp "$RUN/video.mp4" "$RUN/video_antes_remezcla.mp4"
TV_PISTA=eleven-alta-electro .venv-voz/bin/python scripts/sonido.py "{\"run_dir\": \"$RUN\", \"music\": {\"energy\": \"alta\", \"bpm\": 100, \"genre\": \"electronica tech con pulso de sintetizador\"}}" &&
"$FF" -y -v error -i "$RUN/video_antes_remezcla.mp4" -i "$RUN/audio/mix.wav" -map 0:v -map 1:a -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -ar 48000 -shortest "$RUN/video.mp4" &&
echo OK
} > logs/remezcla.txt 2>&1
sleep 2
