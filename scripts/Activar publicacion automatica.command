#!/bin/bash
# Instala el despachador: cada hora de 7:00 a 22:00 publica la cola y arranca hasta 3 videos al día.
cd "$(dirname "$0")"
mkdir -p "$HOME/Library/LaunchAgents"
cp com.trendverso.publicar.plist "$HOME/Library/LaunchAgents/"
launchctl bootout "gui/$(id -u)/com.trendverso.publicar" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.trendverso.publicar.plist" && echo "LISTO: publicación automática activada (cada hora de 7:00 a 22:00: publica Facebook y arranca hasta 3 videos al día)."
launchctl print "gui/$(id -u)/com.trendverso.publicar" 2>/dev/null | grep -E "state|path" | head -3
