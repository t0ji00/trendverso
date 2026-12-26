# Lo cargan los accesos directos después de entrar en la carpeta del proyecto: deja en TV el programa y lo compila si hace falta.
export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:$PATH"
export TV=target/release/trendverso
mkdir -p logs
# Con cambios a medio hacer (sin guardar en Git) no se compila: se abre el programa que ya está aprobado.
a_medias() { [ -n "$(git status --porcelain -- src datos textos Cargo.toml Cargo.lock 2>/dev/null)" ]; }
if [ ! -x "$TV" ] || { [ -n "$(find src datos textos Cargo.toml -newer "$TV" -print -quit 2>/dev/null)" ] && ! a_medias; }; then
  if ! command -v cargo >/dev/null; then
    echo "Falta Rust. Corre antes: bash scripts/instalar.sh"; [ -x "$TV" ] || exit 1
  else
    echo "Preparando el programa (la primera vez tarda unos minutos)…"
    # Si no compila y ya hay un programa hecho, se sigue con ese
    if cargo build --release > logs/compilar.log 2>&1; then touch "$TV"; else echo "No se pudo preparar: mira logs/compilar.log"; [ -x "$TV" ] || exit 1; fi
  fi
fi
