#!/bin/bash
# 16 dic 2026: sube a GitHub lo nuevo (secretos, salidas y carpetas locales quedan fuera por .gitignore).
cd "$(dirname "$0")/.."
LOG=logs/github-$(date +%Y%m%d-%H%M).log
{
  rm -f .git/stale-index-lock-*
  git add -A
  echo "== Archivos en el commit:"; git diff --cached --stat | tail -5
  if git diff --cached --name-only | grep -vx '.env.example' | grep -qE '(^|/)\.env($|\.)|credentials/'; then echo "ALTO: hay secretos en el commit"; git reset -q; exit 1; fi
  MSG=$(cat logs/github_mensaje.txt 2>/dev/null || echo "Actualización de Trendverso"); git commit -q -m "$MSG" && echo "commit ok"
  git push origin main && echo "PUSH OK"
} > "$LOG" 2>&1
echo FIN >> "$LOG"
