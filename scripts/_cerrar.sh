# 23 dic 2026 (el autor): cada script cierra SU ventana de Terminal al terminar, para que no se acumulen.
# Se carga en la 2.ª línea de cada .command. Un «exit» solo termina el shell; la ventana seguiría abierta.
# - Solo actúa si el script se abrió con doble clic (Terminal). Desde Studio o la cola no hace nada.
# - Si el script termina con error, la ventana se queda abierta para poder leerlo.
# - Lo que el script deja corriendo de fondo sigue vivo al cerrarse la ventana (se ignora HUP).
if [ "$TERM_PROGRAM" = "Apple_Terminal" ] && [ -t 1 ] && [ -z "$TV_CERRAR" ]; then
  export TV_CERRAR=1
  _CERRAR_LOG=/dev/null; [ -d logs ] && _CERRAR_LOG="$PWD/logs/cerrar.log"; [ -d "$(dirname "$0")/../logs" ] && _CERRAR_LOG="$(cd "$(dirname "$0")/../logs" && pwd)/cerrar.log"
  trap '' HUP
  _cerrar_ventana() {
    local c=$? id
    if [ "$c" -ne 0 ]; then echo; echo "Terminó con error ($c). Esta ventana se queda abierta."; exit "$c"; fi
    # Solo la ventana de este script, y solo si no tiene otras pestañas.
    id=$(osascript - "$(tty)" 2>/dev/null <<'AS'
on run argv
  tell application "Terminal"
    repeat with w in windows
      try
        if (count of tabs of w) is 1 and (tty of selected tab of w) is (item 1 of argv) then return id of w
      end try
    end repeat
  end tell
end run
AS
)
    [ -n "$id" ] || echo "no encontré la ventana de $(tty)" > "$_CERRAR_LOG"
    [ -n "$id" ] && nohup osascript -e 'delay 1' -e 'tell application "Terminal" to set antes to count of (every window whose visible is true)' -e "tell application \"Terminal\" to close (every window whose id is $id) saving no" -e 'delay 1' -e "tell application \"Terminal\" to return \"ventana $id a la vista: \" & ((count of (every window whose id is $id and visible is true)) > 0) & \"; ventanas a la vista antes: \" & antes & \", despues: \" & (count of (every window whose visible is true))" > "$_CERRAR_LOG" 2>&1 < /dev/null &
    exit 0
  }
  trap _cerrar_ventana EXIT
fi
