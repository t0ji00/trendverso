"""Datos que pasan de un agente al siguiente. Todo es serializable a JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Trend:
    title: str
    source: str  # google_trends | youtube | reddit
    url: str = ""
    region: str = ""
    score: float = 0.0  # popularidad normalizada 0-1 dentro de su fuente
    summary: str = ""


@dataclass
class TrendPick:
    """Tendencia elegida por el cazador, con el ángulo para la historia."""
    trend: Trend
    angle: str
    why_it_works: str
    audience: str


@dataclass
class Character:
    name: str
    description: str  # aspecto físico, para mantener coherencia entre imágenes
    voice_style: str  # p. ej. "mujer joven, enérgica"
    voice_id: str = ""  # lo asigna el agente de voces


@dataclass
class DialogueLine:
    speaker: str  # "Narrador" o el nombre de un personaje
    text: str
    say: str = ""  # cómo se pronuncia (lo que lee la voz); el texto original va a subtítulos


@dataclass
class Scene:
    index: int
    visual_prompt: str
    lines: list[DialogueLine]
    on_screen_text: str = ""
    beat: str = ""  # gancho | contexto | desarrollo | giro | recompensa | cierre
    chapter: str = ""  # capítulo de YouTube (formato largo)
    step: str = ""  # contador de pasos en formato explicativo, p. ej. "2/5"
    keyword: str = ""  # palabra que se resalta en los subtítulos
    image_path: str = ""
    audio_path: str = ""
    duration: float = 0.0
    start: float = 0.0  # segundo en que empieza la escena en la pista final


@dataclass
class Story:
    title: str
    hook: str
    synopsis: str
    art_style: str
    characters: list[Character]
    scenes: list[Scene]
    caption: str
    hashtags: list[str]
    source_trend: str = ""
    format: str = "historia"  # historia | explicativo
    hook_type: str = ""
    promise: str = ""  # la pregunta o promesa que el video responde
    recap: str = ""  # cierre que responde la promesa
    topic: str = ""  # nombre corto del tema, en letras grandes al inicio ("STAR WARS")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Story":
        return cls(
            title=data["title"],
            hook=data["hook"],
            synopsis=data["synopsis"],
            art_style=data["art_style"],
            characters=[Character(**c) for c in data["characters"]],
            scenes=[
                Scene(
                    index=s["index"],
                    visual_prompt=s["visual_prompt"],
                    lines=[DialogueLine(speaker=l["speaker"], text=l["text"], say=l.get("say", ""))
                           for l in s["lines"]],
                    on_screen_text=s.get("on_screen_text", ""),
                    beat=s.get("beat", ""),
                    step=s.get("step", ""),
                    chapter=s.get("chapter", ""),
                    keyword=s.get("keyword", ""),
                    image_path=s.get("image_path", ""),
                    audio_path=s.get("audio_path", ""),
                    duration=s.get("duration", 0.0),
                    start=s.get("start", 0.0),
                )
                for s in data["scenes"]
            ],
            caption=data["caption"],
            hashtags=data["hashtags"],
            source_trend=data.get("source_trend", ""),
            format=data.get("format", "historia"),
            hook_type=data.get("hook_type", ""),
            promise=data.get("promise", ""),
            recap=data.get("recap", ""),
            topic=data.get("topic", ""),
        )


@dataclass
class PublishResult:
    platform: str
    ok: bool
    dry_run: bool
    url: str = ""
    detail: str = ""


@dataclass
class RunContext:
    """Carpeta y estado de una ejecución del pipeline."""
    run_dir: Path
    trends: list[Trend] = field(default_factory=list)
    pick: TrendPick | None = None
    story: Story | None = None
    video_path: str = ""
    published: list[PublishResult] = field(default_factory=list)
    review: Any = None  # Review del agente revisor

    def save(self, name: str, obj: Any) -> Path:
        path = self.run_dir / name
        if hasattr(obj, "__dataclass_fields__"):
            data = asdict(obj)
        elif isinstance(obj, dict):
            data = obj
        else:
            data = [asdict(o) if hasattr(o, "__dataclass_fields__") else o for o in obj]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return path
