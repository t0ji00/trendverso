#!/bin/bash
# Doble clic: sube a GitHub (t0ji00/trendverso) el código y la configuración de Trendverso.
# No sube secretos (.env, credentials/), videos, logs ni archivos grandes: ver .gitignore.
cd "$(dirname "$0")/.."
LOG="logs/github-$(date +%Y-%m-%d-%H%M).txt"
mkdir -p logs
{
  echo "== Revisando que no se suba nada secreto"
  git add -A
  if git diff --cached --name-only | grep -E '(^|/)\.env($|\.)|^credentials/|marca/eleven/' | grep -v '\.env\.example$'; then
    echo "ALTO: hay archivos secretos en la lista. No subo nada."
    git reset -q
    exit 1
  fi
  echo "== Archivos que se suben: $(git diff --cached --name-only | wc -l | tr -d ' ')"
  git diff --cached --stat | tail -3
  MSG="${1:-Actualización de Trendverso ($(date '+%d/%m/%Y %H:%M'))}"
  [ -f logs/mensaje_commit.txt ] && MSG="$(cat logs/mensaje_commit.txt)" && mv logs/mensaje_commit.txt logs/mensaje_commit_usado.txt
  git commit -q -m "$MSG" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01WVorj7Ge2QmkyDXNUzvmqa" || echo "(No había cambios nuevos que guardar)"
  echo "== Subiendo a GitHub"
  git push origin main && echo "LISTO: subido a https://github.com/t0ji00/trendverso" || echo "ERROR al subir (mira el mensaje de arriba)."
} 2>&1 | tee "$LOG"
echo
echo "Ya puedes cerrar esta ventana."
sleep 8
