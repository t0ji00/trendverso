"""Agente 2: escribe la historia, los personajes, las escenas y los diálogos."""

from __future__ import annotations

from ..llm import ask_json
from ..models import RunContext, Story
from .base import Agent

STORY_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "hook": {"type": "string", "description": "Primera frase, engancha en menos de 2 segundos"},
        "synopsis": {"type": "string"},
        "art_style": {"type": "string", "description": "Estilo visual común a todas las imágenes"},
        "characters": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "voice_style": {"type": "string"},
                },
                "required": ["name", "description", "voice_style"],
                "additionalProperties": False,
            },
        },
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "visual_prompt": {"type": "string"},
                    "on_screen_text": {"type": "string"},
                    "lines": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "speaker": {"type": "string"},
                                "text": {"type": "string"},
                            },
                            "required": ["speaker", "text"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["index", "visual_prompt", "on_screen_text", "lines"],
                "additionalProperties": False,
            },
        },
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "hook", "synopsis", "art_style", "characters", "scenes", "caption", "hashtags"],
    "additionalProperties": False,
}

STORY_SYSTEM = """Eres el guionista de Trendverso ("Lo viral, convertido en historia").
Escribes microhistorias ORIGINALES inspiradas en una tendencia: no repites la noticia ni copias
videos, memes, personajes, canciones ni marcas de terceros. Los personajes son inventados; nunca
uses ni imites a personas reales.

Formato: video vertical 9:16 de unos {seconds} segundos, entre 5 y 8 escenas.
- La escena 1 abre con el gancho: una frase que obligue a seguir mirando.
- Cada escena: 1-3 líneas habladas cortas (máximo ~20 palabras cada una). El orador es
  "Narrador" o el nombre exacto de un personaje.
- Final con giro o remate, y una invitación natural a seguir el canal.
- visual_prompt: descripción en inglés para un generador de imágenes, una sola toma vertical,
  que repita la descripción física de los personajes que aparecen y el art_style. Sin texto
  dentro de la imagen.
- on_screen_text: 2-5 palabras para el subtítulo grande de la escena (puede ir vacío).
- caption: texto para la publicación, con 1-2 emojis. hashtags: 5-8 sin el símbolo #.
Idioma de diálogos, caption y on_screen_text: {language}."""


class StoryWriter(Agent):
    name = "story_writer"

    def run(self, ctx: RunContext) -> None:
        if ctx.pick is None:
            raise RuntimeError("No hay tendencia elegida.")
        if self.settings.is_mock:
            data = MOCK_STORY
        else:
            pick = ctx.pick
            data = ask_json(
                self.settings,
                system=STORY_SYSTEM.format(seconds=self.settings.target_seconds,
                                           language=self.settings.language),
                prompt=(
                    f"Tendencia: {pick.trend.title}\n"
                    f"Contexto: {pick.trend.summary}\n"
                    f"Ángulo propuesto: {pick.angle}\n"
                    f"Público: {pick.audience}\n\n"
                    "Escribe la historia."
                ),
                schema=STORY_SCHEMA,
                effort="high",
            )
        story = Story.from_dict({**data, "source_trend": ctx.pick.trend.title})
        self._validate(story)
        ctx.story = story
        ctx.save("story.json", story)
        self.log.info("Historia: %s (%d escenas)", story.title, len(story.scenes))

    @staticmethod
    def _validate(story: Story) -> None:
        names = {c.name for c in story.characters} | {"Narrador"}
        for scene in story.scenes:
            for line in scene.lines:
                if line.speaker not in names:
                    line.speaker = "Narrador"  # orador desconocido: lo lee el narrador
        if not story.scenes:
            raise RuntimeError("La historia no tiene escenas.")


MOCK_STORY = {
    "title": "Michi quiere ser viral",
    "hook": "Este gato juró que hoy se hacía famoso…",
    "synopsis": "Un gato naranja intenta un reto de baile para ser viral y termina famoso por otra razón.",
    "art_style": "3D animated movie style, soft lighting, vibrant purple and cyan palette",
    "characters": [
        {"name": "Michi", "description": "chubby orange tabby cat with big green eyes and a tiny gold chain",
         "voice_style": "hombre joven, dramático y vanidoso"},
        {"name": "Luna", "description": "small grey kitten with a pink bow",
         "voice_style": "niña alegre y sarcástica"},
    ],
    "scenes": [
        {"index": 1, "visual_prompt": "chubby orange tabby cat with a tiny gold chain staring at a smartphone on a tripod, determined face",
         "on_screen_text": "HOY SOY VIRAL",
         "lines": [{"speaker": "Narrador", "text": "Este gato juró que hoy se hacía famoso…"},
                   {"speaker": "Michi", "text": "Un millón de vistas. Mínimo."}]},
        {"index": 2, "visual_prompt": "orange tabby cat trying a dance move and slipping on a rug, motion blur",
         "on_screen_text": "INTENTO #1",
         "lines": [{"speaker": "Michi", "text": "¡Paso uno: el giro perfecto!"}]},
        {"index": 3, "visual_prompt": "small grey kitten with a pink bow laughing next to the fallen orange cat",
         "on_screen_text": "", "lines": [{"speaker": "Luna", "text": "Eso no fue un giro, fue un aterrizaje."}]},
        {"index": 4, "visual_prompt": "orange cat tangled in fairy lights, phone still recording, comedic",
         "on_screen_text": "INTENTO #47",
         "lines": [{"speaker": "Narrador", "text": "Cuarenta y siete intentos después…"}]},
        {"index": 5, "visual_prompt": "smartphone screen glowing with notifications, both cats amazed",
         "on_screen_text": "¿¡2 MILLONES!?",
         "lines": [{"speaker": "Luna", "text": "Michi… subiste los fallos por error."},
                   {"speaker": "Michi", "text": "Lo planeé todo. Obviamente."}]},
        {"index": 6, "visual_prompt": "orange cat wearing sunglasses posing like a star, confetti",
         "on_screen_text": "SÍGUENOS",
         "lines": [{"speaker": "Narrador", "text": "Lo viral, convertido en historia. Síguenos para la próxima."}]},
    ],
    "caption": "Michi solo quería un baile perfecto… 😼✨",
    "hashtags": ["trendverso", "gatos", "humor", "viral", "historias", "animacion"],
}
