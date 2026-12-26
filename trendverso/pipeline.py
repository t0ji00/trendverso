"""Orquestador: ejecuta los agentes en orden y guarda todo en output/<fecha>-<titulo>/."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from pathlib import Path

from .agents.equipo import Editor, Evaluador, Guionista, Investigador, Miniatura, Productor, RevisorGuion
from .agents.publisher import Publisher
from .config import Settings
from .models import RunContext

log = logging.getLogger("trendverso")

# Equipo v3 (7 dic 2026): 5 agentes, cada uno revisa su propio trabajo. Sin pasos opcionales: si uno falla, se para.
STEPS = {
    "investigador": Investigador,  # nicho viral + tema + datos verificados (Sonnet + web)
    "productor": Productor,        # plan de producción: estructura, tono, estilo, escenas, música, miniatura (Sonnet)
    "guionista": Guionista,        # guion contado al público + verificación + pronunciación + descripciones (Sonnet)
    "revisor_guion": RevisorGuion,  # corrector del guion ANTES de grabar la voz (10 dic 2026)
    "editor": Editor,              # voz, tiempos, arte, personajes, storyboard, 3D, sonido y montaje (Opus)
    "miniatura": Miniatura,        # miniaturas Blender por red + chequeo técnico local
    "evaluador": Evaluador,        # 10 dic 2026: sin tokens; junta la nota de los correctores. el autor revisa el video
    "publish": Publisher,          # solo con tu aprobación
}
# Nombres viejos que siguen funcionando en los .command
ALIAS = {"trends": "investigador", "story": "guionista", "video": "editor", "review": "evaluador", "plan": "productor", "voices": "editor", "voz": "editor"}   # 15 dic: «voices» lo pide _pending_run
OPTIONAL: set = set()


def _run_step(key: str, settings: Settings, ctx: RunContext) -> None:
    started = time.monotonic()
    try:
        STEPS[key](settings).run(ctx)
    except Exception:
        raise
    log.info("✓ %s (%.1f s)", key, time.monotonic() - started)


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.UNICODE)
    return re.sub(r"[\s_]+", "-", text).strip("-")[:40] or "run"


def _maybe_auto_schedule(ctx: RunContext, settings: Settings) -> None:
    """Agenda automáticamente el video al terminar Evaluador (nunca detiene el pipeline si falla)."""
    if settings.is_mock:
        return
    try:
        from studio.social_scheduler import auto_schedule_run
        auto_schedule_run(ctx.run_dir)
    except Exception as e:
        log.warning("Auto-agenda falló (%s); el video quedó listo igual.", str(e)[:200])


def run_pipeline(settings: Settings, until: str = "publish") -> RunContext:
    until = ALIAS.get(until, until)
    if until not in STEPS:
        raise ValueError(f"Paso desconocido: {until}. Opciones: {', '.join(STEPS)}")
    if settings.video_format == "largo":   # YouTube horizontal, 5-10 min
        settings.video_width, settings.video_height = 1920, 1080
        settings.target_seconds = int(sum(settings.long_minutes) / 2 * 60)
        settings.platforms = [p for p in settings.platforms if p in ("youtube", "facebook")]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = settings.output_dir / f"{stamp}-{settings.mode}"
    run_dir.mkdir(parents=True, exist_ok=True)
    import os as _os
    if _os.environ.get("TV_PLATAFORMA"):   # dos videos a la vez (9 dic 2026): cada uno marca su propia carpeta
        (run_dir / "plataforma.txt").write_text(_os.environ["TV_PLATAFORMA"] + "\n", encoding="utf-8")
    from . import partes   # 24 dic 2026 (el autor): películas y series en dos partes
    partes.iniciar(run_dir)
    ctx = RunContext(run_dir=run_dir)
    log.info("Modo %s → %s", settings.mode, run_dir)

    for key in STEPS:
        _run_step(key, settings, ctx)
        if key in ("guionista", "revisor_guion"):
            partes.titular(ctx.run_dir, ctx.story)
        if key == "guionista" and ctx.story:
            final = run_dir.with_name(f"{stamp}-{slugify(ctx.story.title)}")
            run_dir.rename(final)
            ctx.run_dir = run_dir = final
        if key == "evaluador":
            _maybe_auto_schedule(ctx, settings)
            partes.crear_segunda(ctx.run_dir)
        if key == until:
            break
    return ctx


def latest_run(output_dir: Path) -> Path | None:
    runs = sorted(p for p in output_dir.glob("*") if p.is_dir())
    return runs[-1] if runs else None


def resume_pipeline(settings: Settings, run_dir: Path, start: str = "editor", until: str = "review") -> RunContext:
    """Retoma una ejecución existente desde `start` (sin repetir tendencias, guion ni voces)."""
    import json as _json
    from .models import Story, TrendPick, Trend
    from . import partes
    partes.retomar(Path(run_dir))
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
    if start == "montaje":   # 22 dic 2026: falló solo la animación; no se repiten voz, arte, storyboard ni sonido
        from .agents.visual_creator import VideoEditor
        log.info("Retomo solo la animación y el montaje.")
        VideoEditor(settings).run(ctx)
        start = "miniatura"
    start, until = ALIAS.get(start, start), ALIAS.get(until, until)
    keys = list(STEPS)
    for key in keys[keys.index(start):keys.index(until) + 1]:
        _run_step(key, settings, ctx)
        if key in ("guionista", "revisor_guion"):
            partes.titular(ctx.run_dir, ctx.story)
        if key == "evaluador":
            _maybe_auto_schedule(ctx, settings)
            partes.crear_segunda(ctx.run_dir)
    return ctx
