#!/bin/bash
# Instala todo lo que Trendverso necesita en una Mac (Apple Silicon o Intel).
# Uso:  bash scripts/instalar_mac.sh            (instala)
#       bash scripts/instalar_mac.sh --prueba   (instala y hace un video de prueba, sin publicar)
# Es seguro repetirlo: solo instala o descarga lo que falte.
if [ -z "$TRENDVERSO_DESPIERTO" ] && command -v caffeinate >/dev/null; then
  export TRENDVERSO_DESPIERTO=1; exec caffeinate -dimsu /bin/bash "$0" "$@"
fi
set -e
cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

echo "== 1/7 Herramientas del sistema (Homebrew)"
command -v brew >/dev/null || { echo "Falta Homebrew. Instálalo desde https://brew.sh y vuelve a correr este script."; exit 1; }
brew list ffmpeg >/dev/null 2>&1 || brew install ffmpeg
command -v node >/dev/null || brew install node
command -v git  >/dev/null || brew install git
command -v python3 >/dev/null || brew install python

echo "== 2/7 Claude Code (los agentes piensan con tu suscripción de Claude)"
if ! command -v claude >/dev/null; then
  npm install -g @anthropic-ai/claude-code
fi
claude --version || true
echo "   Si nunca has iniciado sesión: abre una Terminal, escribe  claude  y usa /login."

echo "== 3/7 Python (pipeline y agentes)"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "== 4/7 Animador Remotion"
(cd animador-remotion && npm install --no-audit --no-fund)

echo "== 5/7 Biblioteca de estilos de animación (repos públicos, solo archivos de texto y código)"
mkdir -p herramientas/animacion
clonar () {  # carpeta  url  [rutas a excluir...]
  local dir="herramientas/animacion/$1" url="$2"; shift 2
  if [ -d "$dir/.git" ]; then echo "   ✓ $1"; return; fi
  if [ $# -gt 0 ]; then
    git clone --depth 1 --filter=blob:none --no-checkout "$url" "$dir"
    git -C "$dir" sparse-checkout set --no-cone '/*' "$@"
    git -C "$dir" checkout
  else
    git clone --depth 1 "$url" "$dir"
  fi
}
clonar lemo-opuscar               https://github.com/lemomo-ai/lemo-opuscar.git '!/styles/*/demo/' '!/styleboard/' '!/docs/readme/' '!/styles/*/poster.jpg'
clonar mg-styles-15               https://github.com/Vincentwei1021/mg-styles-15.git '!/videos/' '!/site/' '!/assets/'
clonar ClaudeAnimationBase        https://github.com/JohnHeibel/ClaudeAnimationBase.git
clonar PDoomVideo                 https://github.com/JohnHeibel/PDoomVideo.git
clonar opus-video-prompts         https://github.com/joeseesun/opus-video-prompts.git
clonar awesome-opus5-5-videos     https://github.com/yihui-dev/awesome-opus5-5-videos.git
clonar awesome-claude-5-5-videos  https://github.com/athemeroy/awesome-claude-5-5-videos.git
echo "   Licencias y reglas de uso: herramientas/animacion/LEEME.md (no se ejecuta ningún instalador de esos repos)."

echo "== 6/7 Carpetas de trabajo y configuración"
mkdir -p output logs videos musica credentials marca/soundfonts
if [ ! -f .env ]; then
  cp .env.example .env
  echo "   Creé .env a partir de .env.example: ábrelo y pon tus claves (ELEVENLABS_API_KEY, YOUTUBE_API_KEY…)."
fi
[ -f marca/soundfonts/GeneralUser.sf2 ] || echo "   Opcional: para la música generada pon un soundfont .sf2 libre en marca/soundfonts/GeneralUser.sf2."
chmod +x scripts/*.command scripts/*.sh 2>/dev/null || true

echo "== 7/7 Revisión rápida"
.venv/bin/python -m unittest discover -s tests -q || echo "   Aviso: alguna prueba falló (revisa el mensaje de arriba)."

cat <<TXT

Listo. Próximos pasos:
  1. Pon tus claves en .env (nunca lo subas a GitHub).
  2. Opcional: conecta OpenMotion (análisis de videos virales) → doble clic en scripts/Instalar OpenMotion.command
  3. Haz un video: doble clic en scripts/Hacer video corto.command   (no publica nada)
  4. Mira a los agentes trabajar: doble clic en scripts/Ver panel.command  → http://localhost:8765
TXT

if [ "$1" = "--prueba" ]; then
  .venv/bin/python -m trendverso --live --until review
  echo "El video de prueba está en la última carpeta de output/."
fi
