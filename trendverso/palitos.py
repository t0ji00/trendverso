"""PALITOS EN 3D para adultos (el autor, 24 dic 2026: «todas las escenas serán 3D y con los nuevos personajes»). Es el estilo de TODOS los videos de marca.

Los dibuja trendverso/video3d.py con el personaje de herramientas/blender/video3d/palito3d.py. La marca queda en <video>/palitos.txt para que siga igual si se corta.
«ESTILO: 2D» en el tema lo evita. Reglas: marca/palitos/LEEME.md."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .config import ROOT

CARPETA = ROOT / "marca" / "palitos"


def activo(run: Path | None = None) -> bool:
    """¿Este video va con palitos en 3D? Si lo está, deja la marca en la carpeta y en el entorno (lo leen los agentes siguientes)."""
    si = os.getenv("TV_PALITOS", "").strip().lower() in ("1", "si", "sí")
    if run is not None:
        f = Path(run) / "palitos.txt"
        if f.exists():
            os.environ["TV_PALITOS"] = "1"
            return True
        if si and Path(run).is_dir():
            f.write_text("ESTILO: PALITOS 3D\n", encoding="utf-8")
    return si


def regla() -> str:
    f = CARPETA / "LEEME.md"
    return f.read_text(encoding="utf-8").strip() if activo() and f.exists() else ""


def miniaturas(run: Path) -> bool:
    """Reparte la portada (sale del mismo dibujo del video, con su título) a las cuatro redes, sin modelar nada nuevo."""
    base, d = run / "miniatura_palitos.png", run / "miniaturas"
    if not base.exists():
        return False
    d.mkdir(exist_ok=True)
    for k in ("tiktok", "facebook", "instagram"):
        shutil.copy(base, d / f"miniatura_{k}.png")
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    subprocess.run([ff, "-v", "error", "-y", "-i", str(base), "-filter_complex",
                    "[0]split[a][b];[a]scale=1280:-1,crop=1280:720,boxblur=24[f];[b]crop=1080:1350,scale=-1:720[p];[f][p]overlay=(W-w)/2:0", "-frames:v", "1",
                    str(d / "miniatura_youtube.png")], capture_output=True)
    return True
