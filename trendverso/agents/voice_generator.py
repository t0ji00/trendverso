"""Agente 4: genera las voces del narrador y de cada personaje."""

from __future__ import annotations

from pathlib import Path

from ..media import concat_audio, duration
from ..models import RunContext
from ..providers.voices import EdgeVoices, ElevenLabsVoices, make_voice_provider
from .base import Agent


class VoiceGenerator(Agent):
    name = "voice_generator"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        provider = make_voice_provider(self.settings)
        audio_dir = ctx.run_dir / "audio"
        audio_dir.mkdir(exist_ok=True)

        # Una voz distinta por personaje; el narrador tiene la suya fija.
        voices = {"Narrador": self._narrator_voice(provider)}
        taken = set(voices.values())
        for character in story.characters:
            character.voice_id = provider.voice_for(character.voice_style, taken)
            voices[character.name] = character.voice_id
            taken.add(character.voice_id)
        self.log.info("Voces: %s", voices)

        for scene in story.scenes:
            parts: list[Path] = []
            for n, line in enumerate(scene.lines):
                out = audio_dir / f"scene{scene.index:02}_line{n:02}{provider.extension}"
                parts.append(provider.speak(line.text, voices[line.speaker], out))
            if not parts:
                continue
            scene_audio = concat_audio(parts, audio_dir / f"scene{scene.index:02}")
            scene.audio_path = str(scene_audio)
            scene.duration = round(duration(scene_audio) + 0.4, 2)  # respiro al final de la escena

        ctx.save("story.json", story)
        total = sum(s.duration for s in story.scenes)
        self.log.info("Audio listo: %.1f s en total", total)

    def _narrator_voice(self, provider) -> str:
        if isinstance(provider, EdgeVoices):
            return self.settings.narrator_voice
        if isinstance(provider, ElevenLabsVoices) and self.settings.elevenlabs_narrator_voice_id:
            return self.settings.elevenlabs_narrator_voice_id
        return provider.voice_for("narrador hombre", set())
