#!/bin/bash
[ -f "$(dirname "$0")/_cerrar.sh" ] && . "$(dirname "$0")/_cerrar.sh"   # cierra esta ventana al terminar
# 10 dic 2026: la cadena se cortaba porque `ls a b c` devuelve error si UNA carpeta está vacía; ahora se mira si hay ALGÚN archivo.
# Encadena: al terminar, arranca solo el siguiente tema de logs/temas/. Arranca un video con el PRIMER tema de logs/temas/ (por orden de nombre) y lo saca de la cola; libera el tema cuando el Investigador ya lo eligió.
cd "$(dirname "$0")/.."
# 27 dic 2026 (el autor): con TV_ADELANTO=1 solo hace el guion y la voz del siguiente tema mientras otro video se dibuja (lo llama _adelanto.sh). No compila, no toca la cola y no arranca ningún video.
if [ -n "$TV_ADELANTO" ]; then export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:$PATH"; TV="${TV_ADELANTO_BIN:-target/release/trendverso}"; else . scripts/_programa.sh; fi
_SD="$TV_SIN_DESCANSO"; unset TV_SIN_DESCANSO   # la cadena descansa entre videos; si lo pide el autor desde Studio o con doble clic, arranca ya
[ -z "$TV_ADELANTO" ] && [ ! -t 1 ] && [ -z "$_SD" ] && [ -f scripts/_descanso.sh ] && { . scripts/_descanso.sh; descansar; }
# 10 dic 2026: si existe logs/PAUSA la cadena no arranca nada (pausa por tokens). Borrar/mover ese archivo para seguir.
[ -f logs/PAUSA ] && { echo "Cola en pausa (logs/PAUSA)."; exit 0; }
# Rehacer primero (9 dic 2026): si hay archivos en logs/rehacer/ (cada uno con la carpeta output/... de un video),
# se rehace ese video desde el Editor (voz nueva solo de las frases que cambiaron + montaje) antes del siguiente tema.
# Re-render sin agente (9 dic 2026): si hay logs/rerender/*.txt, se renderiza ese video ANTES del siguiente tema
# (va en la cadena para no pisar src/libre/Actual.tsx de otro video que se esté haciendo).
RR=""; R=""
[ -z "$TV_ADELANTO" ] && RR=$(ls logs/rerender/*.txt 2>/dev/null | sort | head -1)
if [ -n "$RR" ]; then
  D=$(head -1 "$RR"); mkdir -p logs/rerender/hechos; mv "$RR" logs/rerender/hechos/
  LOG="logs/rerender-$(date +%Y-%m-%d-%H%M).log"
  nohup bash -c "$(command -v caffeinate >/dev/null && echo caffeinate -dimsu) $TV rerender \"$D\" > \"$LOG\" 2>&1; bash \"scripts/_Video con tema.command\"" >/dev/null 2>&1 &
  exit 0
fi
[ -z "$TV_ADELANTO" ] && R=$(ls logs/rehacer/*.txt 2>/dev/null | sort | head -1)
if [ -n "$R" ]; then
  D=$(head -1 "$R"); DE=$(sed -n 2p "$R"); DE=${DE:-editor}; mkdir -p logs/rehacer/hechos; mv "$R" logs/rehacer/hechos/
  PL=$(cat "$D/plataforma.txt" 2>/dev/null); EXTRA=""
  case "$PL" in facebook) EXTRA="TV_PLATAFORMA=facebook TARGET_SECONDS=66 TV_RANGO=60-70 TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1";; instagram) EXTRA="TV_PLATAFORMA=instagram TARGET_SECONDS=66 TV_RANGO=60-70 TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1";; youtube) EXTRA="TV_PLATAFORMA=youtube TARGET_SECONDS=65 TV_RANGO=60-70 TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1";; esac   # 17 dic: YouTube con narración continua
  [ -f "$D/palitos.txt" ] && EXTRA="$(echo "$EXTRA" | sed 's/TV_PAUSA_GANCHO=[0-9.]*//; s/TV_INTRO_TRAILER=1//') TV_3D_COMPLETO=1 TV_PALITOS=1"   # palitos en 3D: sin silencio tras el gancho
  LOG="logs/rehacer-$(date +%Y-%m-%d-%H%M).log"
  nohup bash -c "env $EXTRA $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) $TV --live --resume \"$D\" --from $DE --until evaluador > \"$LOG\" 2>&1; bash \"scripts/_Video con tema.command\"" >/dev/null 2>&1 &
  exit 0
fi
T=""; [ -z "$TV_ADELANTO" ] && T=$(ls logs/temas/*.txt 2>/dev/null | sort | head -1)
# Cada video lleva su propio archivo de nicho (TV_NICHO_FILE), así pueden correr dos cadenas a la vez (9 dic 2026).
NF=""
if [ -n "$T" ]; then mkdir -p logs/temas/hechos logs/nichos; mv "$T" logs/temas/hechos/ || exit 0; NF="logs/nichos/$(basename "$T")"; cp "logs/temas/hechos/$(basename "$T")" "$NF"; fi
if [ -n "$TV_ADELANTO" ]; then NF=$("$TV" adelanto siguiente); [ -n "$NF" ] || exit 0; fi
LOG="logs/corto-$(date +%Y-%m-%d-%H%M%S).log"
# Un nicho por plataforma (regla del autor, 8 dic 2026): el tema empieza con [FACEBOOK], [INSTAGRAM] o [YOUTUBE]
# → duración de esa red y la carpeta se marca plataforma.txt para publicarla SOLO ahí.
EXTRA=""; MARCA=""; PL=""; MOD="--live --until evaluador"
if [ -n "$NF" ]; then
  L1=$(head -1 "$NF")
  case "$L1" in
    *"[FACEBOOK]"*)  PL=facebook;  EXTRA="TV_PLATAFORMA=facebook TARGET_SECONDS=66 TV_RANGO=60-70" ;;   # 23 dic 2026: guía de finanzas, narración continua
    *"[INSTAGRAM]"*) PL=instagram; EXTRA="TV_PLATAFORMA=instagram TARGET_SECONDS=66 TV_RANGO=60-70" ;;
    *"[YOUTUBE]"*)   PL=youtube;   EXTRA="TV_PLATAFORMA=youtube TARGET_SECONDS=58 TV_RANGO=60-70"   # 24 dic 2026 (el autor): dos partes de 60-70 s (trendverso/partes.py). «VIDEO ÚNICO» en el tema = una sola de 80-110 s
      grep -q "VIDEO ÚNICO" "$NF" && EXTRA="TV_PLATAFORMA=youtube TARGET_SECONDS=66 TV_RANGO=60-70"
      grep -q "PARTE 2 DE:" "$NF" && MOD="partes" ;;
    *"[SATISFACTORIO]"*) PL=satisfactorio; MOD="satisfactorio" ;;   # 23 dic 2026: My Marble World, en inglés y sin voz; sin agentes
    *"[CONSTRUCCIONES]"*) PL=construcciones; MOD="construye" ;;   # 27 dic 2026: construcciones de My Marble World, sin voz
  esac
  case "$PL-$L1" in facebook-*"SIN NARRADOR:"*|instagram-*"SIN NARRADOR:"*|youtube-*"SIN NARRADOR:"*) MOD="sinvoz" ;; esac   # 27 dic 2026 (el autor): «tanto con voces como sin voces», en todas las marcas con narrador
fi
[ -n "$NF" ] && EXTRA="$EXTRA TV_NICHO_FILE=$NF"
# 26 dic 2026 (el autor): al hablar, seguido. Ya no hay estilo «poca voz» por defecto ni huecos de 3 s entre escenas (era del 13 dic); queda solo en «_Video poca voz.command».
# 15 dic 2026 (el autor): YouTube (resúmenes de películas) NO es poca voz: narración continua de 80-110 s, con la misma intro tráiler.
if [ "$PL" = "youtube" ] || [ "$PL" = "instagram" ] || [ "$PL" = "facebook" ]; then EXTRA="$EXTRA TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1"   # 17 dic 2026 (el autor): narración continua, sin poca voz (no se entendía)
else EXTRA="$EXTRA TARGET_SECONDS=65 TV_RANGO=60-70 TV_PAUSA_GANCHO=5.0 TV_INTRO_TRAILER=1"; fi
# 24 dic 2026 (el autor): video 3D completo más seguido. Uno de cada N videos de marca (N en logs/cada_3d; 0 = apagado), o el tema que diga «ESTILO: 3D COMPLETO». «ESTILO: 2D» lo evita.
if [ -n "$NF" ] && { [ "$PL" = facebook ] || [ "$PL" = instagram ] || [ "$PL" = youtube ]; }; then
  N3=$(cat logs/cada_3d 2>/dev/null || echo 3); C3=$(cat logs/cuenta_3d 2>/dev/null || echo 0); D3=0
  if grep -q "PARTE 2 DE:" "$NF"; then D3=2; elif grep -q "ESTILO: 3D COMPLETO" "$NF"; then D3=1; elif ! grep -q "ESTILO: 2D" "$NF"; then D3=1; fi   # 24 dic 2026, 15:03 (el autor): TODAS las escenas en 3D con palitos
  grep -q "MOTOR 3D: BLENDER" "$NF" && EXTRA="$EXTRA VIDEO3D_MOTOR=blender"   # 26 dic 2026 (el autor): todos se dibujan con Three.js; esta línea en el tema vuelve a Blender
  SB="$(cd .. && pwd)/prueba-motores/para-probar/three/armado/blender.sh"
  grep -q "MOTOR 3D: SIN BLENDER" "$NF" && { [ -x "$SB" ] || { cp "$NF" logs/temas/; echo "Falta $SB: tema devuelto a la cola" > "$LOG"; exit 1; }; EXTRA="$EXTRA BLENDER=$SB"; }   # 27 dic 2026 (el autor): prueba sin Blender; quitar la línea del tema vuelve a Blender
  if [ $D3 = 1 ]; then echo 0 > logs/cuenta_3d; EXTRA="$(echo "$EXTRA" | sed 's/TV_PAUSA_GANCHO=[0-9.]*//; s/TV_INTRO_TRAILER=1//') TV_3D_COMPLETO=1"; elif [ $D3 = 2 ]; then EXTRA="$(echo "$EXTRA" | sed 's/TV_PAUSA_GANCHO=[0-9.]*//; s/TV_INTRO_TRAILER=1//')"; else echo $((C3 + 1)) > logs/cuenta_3d; fi   # la parte 2 copia el estilo de la 1 y no cuenta
fi
# 24 dic 2026 (el autor): «los demás también hagámoslos así»: TODOS los videos de marca van con palitos EN 3D para adultos (trendverso/palitos.py), salvo que el tema diga «ESTILO: 2D».
SV=""; case "$PL" in satisfactorio|construcciones) SV=1 ;; esac; [ "$MOD" = sinvoz ] && SV=1   # sin guion ni voz
[ -n "$NF" ] && [ -z "$SV" ] && [ -n "$PL" ] && ! grep -q "ESTILO: 2D" "$NF" && EXTRA="$EXTRA TV_PALITOS=1"
if [ -n "$TV_ADELANTO" ]; then
  mkdir -p logs/adelantos; env $EXTRA nice -n 10 "$TV" adelanto > "logs/adelantos/$(date +%Y-%m-%d-%H%M%S).log" 2>&1; exit
fi
# Si el guion y la voz de este tema ya se adelantaron, empieza por las escenas. Si algo no cuadra, «usar» no devuelve nada y se hace completo.
if [ -n "$NF" ] && [ -z "$SV" ]; then
  A=$("$TV" adelanto usar "$NF" 2>>logs/adelantos.txt); [ -n "$A" ] && [ "$MOD" != partes ] && MOD="--live --resume $A --from voz_lista --until evaluador"
fi
AD=""; [ -n "$NF" ] && { [ -z "$SV" ] || [ "$MOD" = sinvoz ]; } && AD="bash scripts/_adelanto.sh \"$LOG\" \$\$ &"
nohup bash -c "$AD env $EXTRA $(command -v caffeinate >/dev/null && echo caffeinate -dimsu) $TV $MOD > \"$LOG\" 2>&1 $MARCA; if grep -qiE \"hit your .{0,20}limit|usage limit\" \"$LOG\" && ! grep -q \"Resultado en\" \"$LOG\"; then [ -n \"$NF\" ] && cp \"$NF\" logs/temas/; echo \"Límite del plan: tema devuelto a la cola, espero 30 min\" >> \"$LOG\"; sleep 1800; elif grep -qE \"ERROR FATAL|panicked at\" \"$LOG\" && ! grep -q \"Resultado en\" \"$LOG\"; then [ -n \"$NF\" ] && cp \"$NF\" logs/temas/; echo \"Error: tema devuelto a la cola y la cadena se detiene (15 dic: evita gastar la cola en errores)\" >> \"$LOG\"; osascript -e 'display notification \"La cola se detuvo por un error. Mira el último logs/corto-*.log\" with title \"Trendverso\" sound name \"Basso\"' 2>/dev/null; exit 0; fi; { [ -n \"\$(ls logs/temas/*.txt logs/rehacer/*.txt logs/rerender/*.txt 2>/dev/null)\" ] && bash \"scripts/_Video con tema.command\"; }" >/dev/null 2>&1 &
sleep 2
