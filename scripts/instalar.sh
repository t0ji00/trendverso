#!/bin/bash
# Instala todo lo que Trendverso necesita en una Mac o en Linux / Windows (WSL2 con Ubuntu).
# Uso:  bash scripts/instalar.sh            (instala)
#       bash scripts/instalar.sh --prueba   (instala y hace un video de prueba, sin publicar)
# Es seguro repetirlo: solo instala o descarga lo que falte.
if [ "$(uname)" = "Darwin" ] && [ -z "$TRENDVERSO_DESPIERTO" ] && command -v caffeinate >/dev/null; then
  export TRENDVERSO_DESPIERTO=1; exec caffeinate -dimsu /bin/bash "$0" "$@"
fi
set -e
cd "$(dirname "$0")/.."
RAIZ="$(pwd)"

echo "== 1/7 Herramientas del sistema"
if [ "$(uname)" = "Darwin" ]; then
  command -v brew >/dev/null || { echo "Falta Homebrew. Instálalo desde https://brew.sh y vuelve a correr este script."; exit 1; }
  brew list ffmpeg >/dev/null 2>&1 || brew install ffmpeg
  command -v node >/dev/null || brew install node
  command -v git  >/dev/null || brew install git
  command -v cargo >/dev/null || brew install rust
  command -v python3 >/dev/null || brew install python
else
  # Linux / WSL2 (Ubuntu o Debian)
  FALTA=""
  for p in ffmpeg git build-essential cmake python3 python3-venv curl; do dpkg -s "$p" >/dev/null 2>&1 || FALTA="$FALTA $p"; done
  # Chrome headless de Remotion necesita estas librerías en Linux
  for p in libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 libgbm1 libpango-1.0-0 libasound2t64 fonts-noto-color-emoji; do
    dpkg -s "$p" >/dev/null 2>&1 || FALTA="$FALTA $p"; done
  if [ -n "$FALTA" ]; then
    echo "   Instalando:$FALTA (te pedirá tu contraseña de Ubuntu)"
    sudo apt-get update -qq
    sudo apt-get install -y $FALTA || sudo apt-get install -y ${FALTA/libasound2t64/libasound2}
  fi
  NODE_MAYOR=$(node -v 2>/dev/null | sed -E 's/v([0-9]+).*/\1/' || echo 0)
  if [ "${NODE_MAYOR:-0}" -lt 18 ]; then
    echo "Falta Node.js 18 o más nuevo. Instálalo con nvm y vuelve a correr este script:"
    echo "  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash"
    echo "  source ~/.bashrc && nvm install 22"
    exit 1
  fi
  if ! command -v cargo >/dev/null && [ ! -x "$HOME/.cargo/bin/cargo" ]; then
    echo "Falta Rust. Instálalo desde https://rustup.rs y vuelve a correr este script."; exit 1
  fi
fi

echo "== 2/7 Claude Code (los agentes piensan con tu suscripción de Claude)"
if ! command -v claude >/dev/null; then
  npm install -g @anthropic-ai/claude-code
fi
claude --version || true
echo "   Si nunca has iniciado sesión: abre una Terminal, escribe  claude  y usa /login."

echo "== 3/7 Trendverso (Rust; la primera vez tarda unos minutos)"
export PATH="$HOME/.cargo/bin:$PATH"
cargo build --release

echo "   Entorno de Python solo para el oído (Whisper) y bajar videos de referencia (yt-dlp)…"
[ -d .venv-voz ] || python3 -m venv .venv-voz
.venv-voz/bin/pip install -q --upgrade pip
.venv-voz/bin/pip install -q faster-whisper "yt-dlp[default]"

echo "   Página del Studio…"
npm --prefix studio/web install --no-audit --no-fund && npm --prefix studio/web run build

echo "== 4/7 Animador Remotion"
(cd animador-remotion && npm install --no-audit --no-fund)
for d in herramientas/three herramientas/canicas herramientas/construye; do (cd "$d" && npm ci --no-audit --no-fund); done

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
cargo test --release -q || echo "   Aviso: alguna prueba falló (revisa el mensaje de arriba)."

cat <<TXT

Listo. Próximos pasos:
  1. Pon tus claves en .env (nunca lo subas a GitHub).
  2. Opcional: conecta OpenMotion (análisis de videos virales):  bash "scripts/Instalar OpenMotion.command"
  3. Haz un video (no publica nada):
       Mac: doble clic en scripts/Hacer video corto.command
       Linux / WSL:  target/release/trendverso --live --until review
  4. Abre el Studio:  "Abrir Trendverso Studio.command" (Linux: target/release/trendverso studio) en http://127.0.0.1:8766
TXT

if [ "$1" = "--prueba" ]; then
  target/release/trendverso --live --until review
  echo "El video de prueba está en la última carpeta de output/."
fi
