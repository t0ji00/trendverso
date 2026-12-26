# 24 dic 2026 (el autor): la MacBook Air no tiene ventilador. Entre un video y otro descansa 30 minutos para enfriarse.
# Lo carga «_Video con tema.command» solo cuando la cadena sigue sola. Minutos en logs/descanso_min (0 = sin descanso).
# Si se borra logs/DESCANSO (botón «Iniciar Cola»), el siguiente video arranca enseguida.
_haciendo_video() { ps -Ao pid=,command= | grep -qE '^ *[0-9]+ ([^ ]*/)?trendverso (--live|satisfactorio|partes|rerender)'; }
_ultimo_log() { local f; f=$(ls -t logs/corto-*.log logs/rehacer-*.log logs/rerender-*.log 2>/dev/null | head -1); [ -n "$f" ] && { stat -c %Y "$f" 2>/dev/null || stat -f %m "$f"; } || echo 0; }
descansar() {
  local min fin visto=0; min=$(cat logs/descanso_min 2>/dev/null); case "$min" in ''|*[!0-9]*) min=30;; esac
  [ -n "$(ls logs/temas/*.txt logs/rehacer/*.txt logs/rerender/*.txt 2>/dev/null)" ] || return 0
  command -v caffeinate >/dev/null && { caffeinate -is -w $$ >/dev/null 2>&1 & }     # que no se duerma esperando
  while [ ! -f logs/PAUSA ]; do
    if _haciendo_video; then rm -f logs/DESCANSO; visto=0; sleep "${TV_PASO:-20}"; continue; fi      # «Producir ahora» durante el descanso: espera a que termine
    [ $visto = 1 ] && [ ! -f logs/DESCANSO ] && return 0
    fin=$(( $(_ultimo_log) + min * 60 )); [ "$(date +%s)" -ge "$fin" ] && break
    echo "$$ $fin" > logs/DESCANSO; visto=1; sleep "${TV_PASO:-10}"
  done
  rm -f logs/DESCANSO; return 0
}
