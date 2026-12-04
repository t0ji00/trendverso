#!/bin/bash
# Conecta OpenMotion (servicio en la nube de OpenDesign) a Claude Code, para que los investigadores
# puedan desglosar videos virales (orden de tomas, tiempos, transiciones: su Motion.md).
# Necesita una cuenta gratis de OpenDesign: el inicio de sesión lo haces TÚ en el navegador.
cd "$(dirname "$0")/.."
CLAUDE=$(command -v claude || ls "$HOME/.claude/local/claude" "$HOME/.local/bin/claude" /opt/homebrew/bin/claude /usr/local/bin/claude 2>/dev/null | head -1)
[ -x "$CLAUDE" ] || { echo "No encuentro Claude Code (comando claude)."; read -p "Enter para cerrar"; exit 1; }
ORIGIN=$(curl -fsS https://releases.open-design.ai/open-motion/desktop/config/stable.json | /usr/bin/python3 -c 'import json,sys;print(json.load(sys.stdin)["payload"]["studioUrl"].rstrip("/"))')
case "$ORIGIN" in https://*) echo "OpenMotion oficial: $ORIGIN";; *) echo "No pude obtener la dirección oficial de OpenMotion."; read -p "Enter para cerrar"; exit 1;; esac
"$CLAUDE" mcp remove openmotion -s user >/dev/null 2>&1
"$CLAUDE" mcp add --transport http --scope user openmotion "$ORIGIN/mcp" || { read -p "Falló. Enter para cerrar"; exit 1; }
echo
echo "Ahora se abrirá el navegador: inicia sesión en OpenDesign y pulsa «Allow / Permitir»."
if "$CLAUDE" mcp login openmotion; then
  echo ok > marca/openmotion.ok
  echo "OpenMotion conectado. Los investigadores ya lo usarán."
else
  echo "No se completó el inicio de sesión. Alternativa: abre Terminal, escribe  claude  y luego  /mcp  → openmotion → Authenticate."
  echo "Cuando funcione, vuelve a abrir este archivo."
fi
read -p "Enter para cerrar"
