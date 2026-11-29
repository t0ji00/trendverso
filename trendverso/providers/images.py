"""Generadores de imágenes. Para añadir otro proveedor, implementa `generate`."""

from __future__ import annotations

import base64
import html
from pathlib import Path

from ..config import Settings


class ImageProvider:
    def generate(self, prompt: str, out: Path) -> Path:  # pragma: no cover - interfaz
        raise NotImplementedError


class MockImages(ImageProvider):
    """Escribe un SVG de prueba con el texto del prompt (sin red ni claves)."""

    def __init__(self, width: int, height: int):
        self.w, self.h = width, height

    COLORS = ["0x2A0E5E", "0x5B1E8C", "0x1B3A8C", "0x8C1E5B", "0x0E5E5A", "0x3A1BD6"]

    def generate(self, prompt: str, out: Path) -> Path:
        from ..media import has_ffmpeg, run_ffmpeg

        if has_ffmpeg():  # PNG de color liso: permite probar el montaje real del video
            out = out.with_suffix(".png")
            color = self.COLORS[sum(map(ord, out.stem)) % len(self.COLORS)]
            run_ffmpeg(["-f", "lavfi", "-i", f"color=c={color}:s={self.w}x{self.h}",
                        "-frames:v", "1", str(out)])
            return out
        out = out.with_suffix(".svg")
        words, lines, line = prompt.split(), [], ""
        for w in words:
            if len(line) + len(w) > 32:
                lines.append(line)
                line = ""
            line += w + " "
        lines.append(line)
        tspans = "".join(
            f'<tspan x="80" dy="64">{html.escape(t.strip())}</tspan>' for t in lines[:14]
        )
        out.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}">'
            f'<rect width="100%" height="100%" fill="#1a0b3d"/>'
            f'<text x="80" y="600" fill="#C9B8FF" font-family="Arial" font-size="44">{tspans}</text></svg>',
            encoding="utf-8",
        )
        return out


class OpenAIImages(ImageProvider):
    """Imágenes verticales con la API de imágenes de OpenAI (necesita OPENAI_API_KEY)."""

    def __init__(self, model: str):
        from openai import OpenAI

        self.client = OpenAI()
        self.model = model

    def generate(self, prompt: str, out: Path) -> Path:
        result = self.client.images.generate(model=self.model, prompt=prompt, size="1024x1536")
        out = out.with_suffix(".png")
        out.write_bytes(base64.b64decode(result.data[0].b64_json))
        return out


def make_image_provider(settings: Settings) -> ImageProvider:
    if settings.is_mock or settings.image_provider == "mock":
        return MockImages(settings.video_width, settings.video_height)
    if settings.image_provider == "openai":
        return OpenAIImages(settings.openai_image_model)
    raise ValueError(f"IMAGE_PROVIDER desconocido: {settings.image_provider}")
