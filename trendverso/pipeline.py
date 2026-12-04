"""Orquestador: ejecuta los agentes en orden y guarda todo en output/<fecha>-<titulo>/."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path

from .agents.crew import ArtDirector, Captioner, ImageScout, Director, FactChecker, Pronouncer, SoundDesigner
from .agents.publisher import Publisher
from .agents.reviewer import Reviewer
from .agents.story_writer import StoryWriter
from .agents.trend_hunter import TrendHunter
from .agents.visual_creator import ImageCreator, VideoEditor
from .agents.voice_generator import Timing, VoiceGenerator
from .config import Settings
from .models import RunContext

log = logging.getLogger("trendverso")

# Orden real: el video se monta después de las voces, porque su duración la marca el audio.
STEPS = {
    "trends": TrendHunter,      # scout + investigadores A/B + editor jefe
    "story": StoryWriter,       # guionista (Sonnet)
    "verify": FactChecker,      # verificador de datos (Haiku + web)
    "pronounce": Pronouncer,    # pronunciación (Haiku)
    "art": ArtDirector,         # estilo y mascota (Haiku)
    "refs": ImageScout,         # imágenes y personajes con licencia libre (Haiku + Wikimedia Commons)
    "images": ImageCreator,     # solo si no se usa Lemo
    "voices": VoiceGenerator,   # tu voz + oído (local)
    "timing": Timing,           # tiempo exacto de cada palabra (oído, local)
    "director": Director,       # storyboard con tiempos reales (Sonnet)
    "sound": SoundDesigner,     # música + efectos sin tapar la voz (local)
    "video": VideoEditor,       # animación (Opus)
    "captions": Captioner,      # descripciones para redes (Haiku) → descripciones.md
    "review": Reviewer,         # QA técnico (local) + revisor (Haiku)
    "publish": Publisher,       # solo con tu aprobación
}


OPTIONAL = {"verify", "pronounce", "art", "refs", "director", "captions"}  # si fallan, el video sigue (con menos detalle)


def _run_step(key: str, settings: Settings, ctx: RunContext) -> None:
    started = time.monotonic()
    try:
        STEPS[key](settings).run(ctx)
    except Exception as e:
        if key not in OPTIONAL:
            raise
        log.warning("%s falló (%s); sigo sin ese paso.", key, str(e)[:300])
        if key == "director":
            import json as _json
            t = _json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
            ctx.save("storyboard.json", {"duration": t["duration"], "shots": [], "sfx": [], "mascot": [], "music": [],
                                         "title_card": {"text": ctx.story.topic or ctx.story.title, "t0": 0, "t1": 1.8}})
    log.info("✓ %s (%.1f s)", key, time.monotonic() - started)


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.UNICODE)
    return re.sub(r"[\s_]+", "-", text).strip("-")[:40] or "run"


def run_pipeline(settings: Settings, until: str = "publish") -> RunContext:
    if until not in STEPS:
        raise ValueError(f"Paso desconocido: {until}. Opciones: {', '.join(STEPS)}")
    if settings.video_format == "largo":   # YouTube horizontal, 5-10 min
        settings.video_width, settings.video_height = 1920, 1080
        settings.target_seconds = int(sum(settings.long_minutes) / 2 * 60)
        settings.platforms = [p for p in settings.platforms if p in ("youtube", "facebook")]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = settings.output_dir / f"{stamp}-{settings.mode}"
    run_dir.mkdir(parents=True, exist_ok=True)
    ctx = RunContext(run_dir=run_dir)
    log.info("Modo %s → %s", settings.mode, run_dir)

    for key in STEPS:
        _run_step(key, settings, ctx)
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


def resume_pipeline(settings: Settings, run_dir: Path, start: str = "video", until: str = "review") -> RunContext:
    """Retoma una ejecución existente desde `start` (sin repetir tendencias, guion ni voces)."""
    import json as _json
    from .models import Story, TrendPick, Trend
    ctx = RunContext(run_dir=Path(run_dir))
    sj = ctx.run_dir / "story.json"          # al retomar desde el guion todavía no existe
    story = Story.from_dict(_json.loads(sj.read_text(encoding="utf-8"))) if sj.exists() else None
    ctx.story = story
    pk = ctx.run_dir / "pick.json"
    if pk.exists():
        d = _json.loads(pk.read_text(encoding="utf-8"))
        t = d.get("trend") or {}
        ctx.pick = TrendPick(trend=Trend(**{k: v for k, v in t.items() if k in Trend.__dataclass_fields__}),
                             angle=d.get("angle", ""), why_it_works=d.get("why_it_works", ""),
                             audience=d.get("audience", ""))
    if story is not None and story.format == "largo":
        settings.video_width, settings.video_height = 1920, 1080
        settings.platforms = [p for p in settings.platforms if p in ("youtube", "facebook")]
    keys = list(STEPS)
    for key in keys[keys.index(start):keys.index(until) + 1]:
        _run_step(key, settings, ctx)
    return ctx
