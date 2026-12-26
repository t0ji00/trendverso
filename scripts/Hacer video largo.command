#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# Doble clic en Finder para hacer un video largo de YouTube. Todo es automático.
cd "$(dirname "$0")" && nohup /bin/bash ./largo.sh >/dev/null 2>&1 &
echo "Trendverso: el video largo se está haciendo en segundo plano (puede tardar varias horas)."
echo "Te llegará una notificación de la Mac cuando esté listo. Ya puedes cerrar esta ventana."
sleep 6
