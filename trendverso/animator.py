"""Animador con Remotion: genera el video final desde la plantilla de `animador/`.

Si Remotion no está disponible (falta Node, `npm install` o Chrome) o el render falla,
el pipeline usa el montaje simple con ffmpeg, así que un día nunca se queda sin video.
"""

from __future__ import annotations

import hashlib
import json
import logging
import shutil
import subprocess
from pathlib import Path

from .config import ROOT, Settings
from .media import find_chrome
from .models import RunContext

log = logging.getLogger(__name__)

ANIMADOR_DIR = ROOT / "animador"

# Paletas para los fondos animados; se elige una según el título para que cada video cambie.
PALETTES = [
    ["#1b1464", "#7b2ff7", "#f107a3", "#ffb347"],
    ["#0f2027", "#2c5364", "#00c9a7", "#f9f871"],
    ["#200122", "#6f0000", "#ff512f", "#f09819"],
    ["#0b132b", "#1c2541", "#3a86ff", "#ff006e"],
    ["#10002b", "#5a189a", "#9d4edd", "#ffd60a"],
]


# Paleta fija de marca: todos los videos se reconocen como Trendverso.
BRAND_PALETTE = ["#120a2e", "#3d1a78", "#7b2ff7", "#ff7a1a"]


def available() -> bool:
    return bool(shutil.which("node") and shutil.which("npx")
                and (ANIMADOR_DIR / "node_modules" / "remotion").exists())


def palette_for(title: str) -> list[str]:
    return PALETTES[int(hashlib.sha1(title.encode()).hexdigest(), 16) % len(PALETTES)]


def build_props(ctx: RunContext, settings: Settings) -> dict:
    story = ctx.story

    def rel(p: str) -> str:
        path = Path(p)
        path = path if path.is_absolute() else ROOT / path
        return str(path.resolve().relative_to(ctx.run_dir.resolve()))

    return {
        "title": story.title, "fps": 30,
        "width": settings.video_width, "height": settings.video_height,
        "palette": BRAND_PALETTE,
        "scenes": [{
            "index": s.index, "image": rel(s.image_path),
            "audio": rel(s.audio_path) if s.audio_path else "",
            "duration": s.duration, "text": s.on_screen_text,
            "step": s.step, "keyword": s.keyword, "beat": s.beat,
            "lines": [{"speaker": l.speaker, "text": l.text} for l in s.lines],
        } for s in story.scenes],
    }


def render(ctx: RunContext, settings: Settings) -> Path:
    """Renderiza video.mp4 en la carpeta de la ejecución. Lanza excepción si falla."""
    props = ctx.run_dir / "remotion_props.json"
    props.write_text(json.dumps(build_props(ctx, settings), ensure_ascii=False), encoding="utf-8")
    out = ctx.run_dir / "video.mp4"
    cmd = ["npx", "remotion", "render", "src/index.ts", "Historia", str(out),
           f"--props={props}", f"--public-dir={ctx.run_dir}", "--gl=angle"]
    chrome = find_chrome()
    if chrome:
        cmd += [f"--browser-executable={chrome}", "--chrome-mode=chrome-for-testing"]
    log.info("Renderizando con Remotion (puede tardar unos minutos)…")
    subprocess.run(cmd, cwd=ANIMADOR_DIR, check=True, timeout=settings.remotion_timeout,
                   capture_output=True, text=True)
    if not out.exists() or out.stat().st_size < 50_000:
        raise RuntimeError("Remotion no produjo un video válido.")
    return out
