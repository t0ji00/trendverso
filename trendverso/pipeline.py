"""Orquestador: ejecuta los agentes en orden y guarda todo en output/<fecha>-<titulo>/."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path

from .agents.publisher import Publisher
from .agents.story_writer import StoryWriter
from .agents.trend_hunter import TrendHunter
from .agents.visual_creator import ImageCreator, VideoEditor
from .agents.voice_generator import VoiceGenerator
from .config import Settings
from .models import RunContext

log = logging.getLogger("trendverso")

# Orden real: el video se monta después de las voces, porque su duración la marca el audio.
STEPS = {
    "trends": TrendHunter,     # 1. cazador de tendencias
    "story": StoryWriter,      # 2. guionista
    "images": ImageCreator,    # 3a. imágenes
    "voices": VoiceGenerator,  # 4. voces
    "video": VideoEditor,      # 3b. montaje del video
    "publish": Publisher,      # 5. publicación
}


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.UNICODE)
    return re.sub(r"[\s_]+", "-", text).strip("-")[:40] or "run"


def run_pipeline(settings: Settings, until: str = "publish") -> RunContext:
    if until not in STEPS:
        raise ValueError(f"Paso desconocido: {until}. Opciones: {', '.join(STEPS)}")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = settings.output_dir / f"{stamp}-{settings.mode}"
    run_dir.mkdir(parents=True, exist_ok=True)
    ctx = RunContext(run_dir=run_dir)
    log.info("Modo %s → %s", settings.mode, run_dir)

    for key, agent_cls in STEPS.items():
        started = time.monotonic()
        agent_cls(settings).run(ctx)
        log.info("✓ %s (%.1f s)", key, time.monotonic() - started)
        if key == "story" and ctx.story:
            final = run_dir.with_name(f"{stamp}-{slugify(ctx.story.title)}")
            run_dir.rename(final)
            ctx.run_dir = run_dir = final
        if key == until:
            break
    return ctx


def latest_run(output_dir: Path) -> Path | None:
    runs = sorted(p for p in output_dir.glob("*") if p.is_dir())
    return runs[-1] if runs else None
