"""Síntesis de voz. Cada personaje recibe su propia voz."""

from __future__ import annotations

import asyncio
import json
import urllib.request
import wave
from pathlib import Path

from ..config import Settings

# Voces neuronales gratuitas de Microsoft Edge (edge-tts). Se reparten entre personajes.
EDGE_VOICES = {
    "male": ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-CO-GonzaloNeural"],
    "female": ["es-DO-RamonaNeural", "es-MX-DaliaNeural", "es-ES-ElviraNeural"],
}
FEMALE_HINTS = ("mujer", "niña", "chica", "señora", "femen", "woman", "girl", "female")


def guess_gender(voice_style: str) -> str:
    style = voice_style.lower()
    return "female" if any(h in style for h in FEMALE_HINTS) else "male"


class VoiceProvider:
    extension = ".mp3"

    def voice_for(self, voice_style: str, taken: set[str]) -> str:  # pragma: no cover
        raise NotImplementedError

    def speak(self, text: str, voice: str, out: Path) -> Path:  # pragma: no cover
        raise NotImplementedError


class MockVoices(VoiceProvider):
    """Escribe silencio con la duración aproximada de la frase (≈2.6 palabras/s)."""

    extension = ".wav"

    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        return f"mock-{guess_gender(voice_style)}-{len(taken)}"

    def speak(self, text: str, voice: str, out: Path) -> Path:
        seconds = max(1.0, len(text.split()) / 2.6)
        rate = 16000
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(b"\x00\x00" * int(rate * seconds))
        return out


class EdgeVoices(VoiceProvider):
    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        pool = EDGE_VOICES[guess_gender(voice_style)]
        free = [v for v in pool if v not in taken]
        return (free or pool)[0]

    def speak(self, text: str, voice: str, out: Path) -> Path:
        import edge_tts

        asyncio.run(edge_tts.Communicate(text, voice).save(str(out)))
        return out


class ElevenLabsVoices(VoiceProvider):
    """Voces de ElevenLabs. Define en ELEVENLABS_VOICES un JSON {"male": [...], "female": [...]}
    con IDs de voces de tu biblioteca."""

    def __init__(self, api_key: str, model: str, pools: dict[str, list[str]]):
        self.api_key, self.model, self.pools = api_key, model, pools

    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        pool = self.pools.get(guess_gender(voice_style)) or sum(self.pools.values(), [])
        free = [v for v in pool if v not in taken]
        return (free or pool)[0]

    def speak(self, text: str, voice: str, out: Path) -> Path:
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            data=json.dumps({"text": text, "model_id": self.model}).encode(),
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json",
                     "Accept": "audio/mpeg"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            out.write_bytes(resp.read())
        return out


def make_voice_provider(settings: Settings) -> VoiceProvider:
    import os

    if settings.is_mock or settings.voice_provider == "mock":
        return MockVoices()
    if settings.voice_provider == "edge":
        return EdgeVoices()
    if settings.voice_provider == "elevenlabs":
        pools = json.loads(os.environ.get("ELEVENLABS_VOICES", "{}"))
        if not pools:
            raise ValueError("Define ELEVENLABS_VOICES con los IDs de voces.")
        return ElevenLabsVoices(os.environ["ELEVENLABS_API_KEY"], settings.elevenlabs_model, pools)
    raise ValueError(f"VOICE_PROVIDER desconocido: {settings.voice_provider}")
