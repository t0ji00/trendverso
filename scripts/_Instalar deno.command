#!/bin/bash
# 16 dic 2026: yt-dlp necesita deno (intérprete de JavaScript) para bajar videos de YouTube.
cd "$(dirname "$0")/.."
LOG=logs/instalar-deno-$(date +%Y%m%d-%H%M).log
{
  if command -v brew >/dev/null; then brew install deno; else curl -fsSL https://deno.land/install.sh | sh -s -- -y; fi
  .venv-voz/bin/python -m pip install -q -U "yt-dlp[default]" && echo "yt-dlp actualizado"
  D=$(command -v deno || ls ~/.deno/bin/deno 2>/dev/null)
  echo "deno: $D"; "$D" --version
  .venv-voz/bin/python -m yt_dlp --js-runtimes "deno:$D" --simulate --print title "https://www.youtube.com/shorts/6TIs543-KNo" && echo "PRUEBA OK"
} > "$LOG" 2>&1
echo FIN >> "$LOG"
