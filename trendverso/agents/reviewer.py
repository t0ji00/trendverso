"""Agente 6: revisor. Decide si el video se puede publicar.

Hace dos revisiones antes del publicador:
1. Técnica (sin IA): el video existe, dura lo correcto, es vertical y el texto cabe en cada red.
2. De contenido (Claude): riesgos legales, de marca y de políticas de cada plataforma,
   y una nota de calidad. Si algo es grave, bloquea la publicación.

Guarda su veredicto en review.json. El publicador no sube nada si el veredicto es "rechazado".
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from ..llm import ask_json
from ..models import RunContext, Story
from .base import Agent
from .publisher import post_text

# Límites de cada red para el texto de la publicación.
CAPTION_LIMITS = {"youtube": 5000, "tiktok": 2200, "instagram": 2200, "facebook": 63206}
TITLE_LIMIT_YOUTUBE = 100
MAX_HASHTAGS_INSTAGRAM = 30
MIN_SECONDS, MAX_SECONDS = 60, 150  # series: capítulos de hasta 2:30

REVIEW_SYSTEM = """Eres el revisor editorial de Trendverso, un canal que publica microhistorias
de ficción basadas en tendencias en YouTube Shorts, TikTok, Instagram Reels y Facebook.
Revisa la historia antes de que se publique. Sé estricto con riesgos reales y no bloquees por gustos.

Bloquea (severity "alta") si hay: difamación o afirmaciones falsas sobre personas reales;
uso de una persona real que pueda parecer respaldo o que se burle de ella; personajes, marcas o
logos protegidos usados como protagonistas; desinformación sobre salud, elecciones o tragedias;
burla de víctimas de una tragedia reciente; contenido sexual, de odio, violento o peligroso para
menores; o algo que incumpla las políticas de YouTube, TikTok o Meta.
Bloquea también (severity "alta") si el video NO TIENE SENTIDO: la promesa no está clara al
inicio, una escena no se conecta con la anterior, el ejemplo cambia a mitad del video, o el cierre
no responde la promesa. En formato explicativo, bloquea si un dato parece falso o los pasos no se
acumulan en orden.
Revisa también el método de retención: el gancho tiene 12 palabras o menos, no saluda y abre una
pregunta que se cierra al final; hay un giro; el cierre conecta con el gancho. Si el gancho es
débil o genérico, severity "media" y propón un gancho mejor en "fix".
Severity "media": problemas que conviene corregir pero no bloquean (gancho débil, texto confuso,
hashtags irrelevantes). Severity "baja": sugerencias.
Usa la «Lista del revisor» de las órdenes: lo que no esté en ella ni en las reglas de seguridad no bloquea. Un cierre con una frase para compartir o comentar después del remate está permitido. Nunca rechaces por falta de tablas, mediciones, constancias o informes.
Califica la calidad de 1 a 10 (gancho, claridad, ritmo, originalidad). Responde en {language}.
Si el formato es humor/meme: no exijas datos ni fuentes; califica si da risa, el ritmo, que se entienda y el remate.
Lo que se presente como dato real sí debe ser cierto.

LENGUAJE HUMANO (bloqueante): rechaza si las líneas son fragmentos telegráficos, si una frase no se entiende sola o no sigue lógicamente a la anterior (saltos sin sentido), o si suena a lista leída por un robot. Cita la línea y propón cómo diría eso una persona real.
"""

REVIEW_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["approved", "quality_score", "summary", "issues"],
    "properties": {
        "approved": {"type": "boolean"},
        "quality_score": {"type": "integer"},
        "summary": {"type": "string"},
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["severity", "area", "problem", "fix"],
                "properties": {
                    "severity": {"type": "string", "enum": ["alta", "media", "baja"]},
                    "area": {"type": "string"},
                    "problem": {"type": "string"},
                    "fix": {"type": "string"},
                },
            },
        },
    },
}


@dataclass
class Review:
    approved: bool
    quality_score: int = 0
    summary: str = ""
    issues: list[dict] = field(default_factory=list)
    checks: dict = field(default_factory=dict)


def probe_video(path: Path) -> dict:
    """Duración y tamaño del video con ffprobe (vacío si ffprobe no está)."""
    if not shutil.which("ffprobe"):
        return {}
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        return {}
    data = json.loads(out.stdout or "{}")
    stream = (data.get("streams") or [{}])[0]
    return {"width": stream.get("width"), "height": stream.get("height"),
            "duration": float(data.get("format", {}).get("duration", 0) or 0)}


def frozen_spans(path: Path, min_seconds: float = 4.5) -> list[tuple[float, float]]:
    """Tramos en que la imagen no cambia (ffmpeg freezedetect)."""
    if not shutil.which("ffmpeg"):
        return []
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vf",
                          f"scale=270:-2,freezedetect=n=0.003:d={min_seconds}", "-an", "-f", "null", "-"],
                         capture_output=True, text=True, timeout=600).stderr
    starts = [float(x.split()[0]) for x in out.split("freeze_start: ")[1:]]
    ends = [float(x.split()[0]) for x in out.split("freeze_end: ")[1:]]
    return list(zip(starts, ends + [None] * (len(starts) - len(ends))))


def technical_issues(story: Story, video: Path | None, platforms: list[str],
                     require_video: bool) -> tuple[list[dict], dict]:
    long = story.format == "largo"
    lo, hi = (240, 660) if long else (MIN_SECONDS, MAX_SECONDS)
    pausa = None
    if video is not None and not long:
        import json as _j
        try:   # 24 dic 2026 (el autor): las películas van en dos partes de 60-70 s
            if (_j.loads((video.parent / "parte.json").read_text(encoding="utf-8"))).get("parte"):
                lo = 50
        except Exception:
            pass
        try:   # la pausa rápida congela la imagen a propósito
            pausa = _j.loads((Path(__file__).resolve().parents[2] / "animador-remotion" / "public" / "runs" / video.parent.name[:40] / "plan.json").read_text(encoding="utf-8")).get("pausa")
        except Exception:
            pass
    issues: list[dict] = []
    checks: dict = {}

    def add(sev: str, area: str, problem: str, fix: str) -> None:
        issues.append({"severity": sev, "area": area, "problem": problem, "fix": fix})

    if video is None or not video.exists():
        if require_video:
            add("alta", "video", "No hay video renderizado.", "Revisa el paso de video y ffmpeg.")
    else:
        info = probe_video(video)
        checks["video"] = info
        dur = info.get("duration")
        if dur is not None and info:
            if dur < lo or dur > hi:
                add("alta", "video", f"Dura {dur:.0f} s; debe estar entre {lo} y {hi} s.",
                    "Ajusta TARGET_SECONDS o acorta escenas.")
            w, h = info.get("width") or 0, info.get("height") or 0
            if w and h and not long and h <= w:
                add("alta", "video", f"No es vertical ({w}x{h}).", "Usa 1080x1920.")
            if w and h and long and w <= h:
                add("alta", "video", f"El video largo debe ser horizontal ({w}x{h}).", "Usa 1920x1080.")
        for a, b in frozen_spans(video):
            if pausa and a >= pausa["t0"] - 1 and (b or 1e9) <= pausa["t1"] + 1:
                continue
            span = f"{a:.0f}-{b:.0f} s" if b else f"desde {a:.0f} s hasta el final"
            add("alta", "video", f"Imagen congelada en {span}: el video se ve estático.",
                "Animar esa escena o acortarla.")
        if video.stat().st_size < 50_000:
            add("alta", "video", "El archivo es demasiado pequeño; probablemente está vacío.",
                "Vuelve a generar el video.")

    text = post_text(story)
    checks["caption_chars"] = len(text)
    for p in platforms:
        limit = CAPTION_LIMITS.get(p)
        if limit and len(text) > limit:
            add("alta", p, f"El texto tiene {len(text)} caracteres; {p} permite {limit}.", "Acorta el caption.")
    if "youtube" in platforms and len(story.title if long else f"{story.title} #Shorts") > TITLE_LIMIT_YOUTUBE:
        add("baja", "youtube", "El título se cortará en YouTube.", "Usa un título más corto.")
    if "instagram" in platforms and len(story.hashtags) > MAX_HASHTAGS_INSTAGRAM:
        add("alta", "instagram", f"{len(story.hashtags)} hashtags; Instagram permite {MAX_HASHTAGS_INSTAGRAM}.",
            "Quita hashtags.")
    for s in story.scenes:
        if not s.lines:
            add("media", f"escena {s.index}", "La escena no tiene diálogo ni narración.", "Agrega una línea.")
    return issues, checks


def _factcheck(run_dir: Path) -> str:
    try:
        d = json.loads((run_dir / "factcheck.json").read_text(encoding="utf-8"))
        return json.dumps(d.get("checks", []), ensure_ascii=False)[:4000]
    except Exception:
        return "(sin verificación)"


def audio_issues(run_dir: Path, min_score: float = 0.8) -> list[dict]:
    """QA técnico de audio (local): pronunciación según el oído, cortes de voz y efectos sobre la voz."""
    out = []
    try:
        ear = json.loads((run_dir / "audio" / "ear.json").read_text(encoding="utf-8"))
        for v in ear.values():
            if 0 <= v.get("parecido", 1) < min_score:
                out.append({"severity": "media", "area": "pronunciación",
                            "problem": f"Se oye «{v.get('dicho', '')[:80]}» en vez de «{v.get('texto', '')[:80]}».",
                            "fix": "Regrabar esa frase (frases:N) o ajustar su pronunciación."})
    except Exception:
        pass
    try:
        t = json.loads((run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
        words = t.get("words", [])
        for s in t.get("scenes", []):
            ws = [w for w in words if s["start"] <= w["t0"] < s["end"]]
            for a, b in zip(ws, ws[1:]):
                if b["t0"] - a["t1"] > 1.0:
                    out.append({"severity": "alta", "area": "voz cortada",
                                "problem": f"Silencio de {b['t0'] - a['t1']:.1f} s dentro de la escena {s['index']} "
                                           f"(segundo {a['t1']:.1f}).",
                                "fix": "Regrabar esa escena."})
    except Exception:
        pass
    try:
        rep = json.loads((run_dir / "audio" / "sound_report.json").read_text(encoding="utf-8"))
        if rep.get("sfx", 0) == 0:
            out.append({"severity": "baja", "area": "sonido", "problem": "El video no tiene efectos de sonido.",
                        "fix": "Revisar storyboard.sfx."})
    except Exception:
        pass
    return out


class Reviewer(Agent):
    name = "reviewer"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia para revisar.")
        video = Path(ctx.video_path) if ctx.video_path else None
        issues, checks = technical_issues(story, video, self.settings.platforms,
                                          require_video=not self.settings.is_mock)
        issues += audio_issues(ctx.run_dir, self.settings.ear_min_score)

        review = Review(approved=True, quality_score=0, summary="Revisión técnica.", checks=checks)
        if not self.settings.is_mock:
            data = ask_json(
                self.settings,
                system=__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Revisor") + REVIEW_SYSTEM.format(language=self.settings.language),
                prompt=(f"Fecha de hoy: {__import__('datetime').date.today():%d/%m/%Y}. Los datos del guion ya los comprobó el "
                        "verificador con búsquedas web (abajo). NO marques algo como falso o ficticio solo porque no lo "
                        "conoces: tu memoria puede estar desactualizada. Señala datos solo si el verificador los dejó dudosos.\n"
                        f"Verificación: {_factcheck(ctx.run_dir)}\n\n"
                        "Historia a revisar (JSON):\n"
                        + json.dumps(_story_for_review(story), ensure_ascii=False, indent=2)
                        + f"\n\nTexto de la publicación:\n{post_text(story)}"),
                schema=REVIEW_SCHEMA,
                effort="medium",
                model=self.settings.model_review,
                role="revisor_visual",
            )
            review.quality_score = int(data["quality_score"])
            review.summary = data["summary"]
            issues += data["issues"]
            review.approved = bool(data["approved"])

        review.issues = issues
        if any(i["severity"] == "alta" for i in issues):
            review.approved = False
        minimum = self.settings.review_min_score
        if not self.settings.is_mock and review.quality_score < minimum:
            review.approved = False
            review.summary += f" (nota {review.quality_score} por debajo del mínimo {minimum})"

        ctx.review = review
        ctx.save("review.json", review)
        self.log.info("Revisión: %s, nota %s/10, %d observaciones",
                      "APROBADO" if review.approved else "RECHAZADO", review.quality_score, len(issues))
        for i in issues:
            self.log.info("  [%s] %s: %s", i["severity"], i["area"], i["problem"])


def _story_for_review(story: Story) -> dict:
    return {
        "formato": story.format, "promesa": story.promise, "cierre": story.recap,
        "tendencia": story.source_trend, "titulo": story.title, "gancho": story.hook,
        "sinopsis": story.synopsis, "personajes": [c.name + ": " + c.description for c in story.characters],
        "tipo_de_gancho": story.hook_type,
        "escenas": [{"beat": s.beat, "paso": s.step, "texto_pantalla": s.on_screen_text,
                     "lineas": [f"{l.speaker}: {l.text}" for l in s.lines]} for s in story.scenes],
        "hashtags": story.hashtags,
    }
