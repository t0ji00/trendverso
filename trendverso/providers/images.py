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


def _fit_vertical(src: Path, out: Path, w: int, h: int) -> Path:
    """Escala y recorta al tamaño vertical del video (1080x1920)."""
    from ..media import run_ffmpeg

    run_ffmpeg(["-i", str(src), "-vf",
                f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}",
                "-frames:v", "1", str(out)])
    return out


class PollinationsImages(ImageProvider):
    """Imágenes con IA gratis de pollinations.ai, sin clave.

    Sin cuenta salen pequeñas y con la marca de agua de Pollinations. Con una cuenta gratuita
    (auth.pollinations.ai) pon POLLINATIONS_TOKEN para obtener más calidad y sin marca.
    """

    URL = "https://image.pollinations.ai/prompt/"
    FREE_INTERVAL = 48.0  # segundos entre imágenes sin token
    _last_request = -1e9

    def __init__(self, model: str, token: str, width: int, height: int):
        import random

        self.model, self.token, self.w, self.h = model, token, width, height
        self.seed = random.randint(1, 10_000_000)  # misma semilla en todo el video: estilo más parecido

    def generate(self, prompt: str, out: Path) -> Path:
        import time
        import urllib.parse
        import urllib.request

        params = {"width": self.w, "height": self.h, "model": self.model,
                  "seed": self.seed, "nologo": "true", "enhance": "false"}
        url = self.URL + urllib.parse.quote(prompt[:1500]) + "?" + urllib.parse.urlencode(params)
        headers = {"User-Agent": "trendverso-bot/0.1"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        import re
        import urllib.error

        raw = out.with_name(out.stem + "_raw.jpg")
        for attempt in range(1, 13):
            # Sin token, el plan gratuito permite 1 imagen cada 45 s por IP.
            if not self.token:
                wait = self.FREE_INTERVAL - (time.monotonic() - PollinationsImages._last_request)
                if wait > 0:
                    time.sleep(wait)
            PollinationsImages._last_request = time.monotonic()
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=180) as r:
                    raw.write_bytes(r.read())
                break
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")
                if attempt == 12 or e.code not in {402, 429, 500, 502, 503, 504}:
                    raise RuntimeError(f"Pollinations respondió {e.code}: {body[:300]}") from e
                retry = re.search(r"Retry after (\d+)s", body)
                time.sleep(max(int(retry.group(1)) + 2 if retry else 0, min(10 * attempt, 90)))
            except (urllib.error.URLError, TimeoutError):
                if attempt == 12:
                    raise
                time.sleep(15 * attempt)
        return _fit_vertical(raw, out.with_suffix(".png"), self.w, self.h)


SVG_SCHEMA = {
    "type": "object",
    "properties": {"svg": {"type": "string", "description": "Documento SVG completo"}},
    "required": ["svg"],
    "additionalProperties": False,
}

SVG_SYSTEM = """Eres ilustrador de Trendverso. Dibujas UNA escena de una historia animada como un
SVG completo y válido, vertical, con width="1080" height="1920" viewBox="0 0 1080 1920".
Estilo: ilustración vectorial plana tipo motion graphics, formas redondeadas, sombras suaves con
degradados, fondo con profundidad (cielo, habitación, calle…), paleta de la marca: morado
#2A0E5E, violeta #8A2BFF, rosa #FF3D9A, cian #00E5FF, amarillo #FFD23F, más los colores que pida
la escena. Personajes grandes y expresivos en el tercio central, reconocibles por los rasgos que
te describen (mismo color, ropa y accesorios en todas las escenas). Deja libre el 20% inferior
para subtítulos. Prohibido: texto, letras, logos, imágenes externas (<image>), scripts y fuentes
externas. Usa solo formas SVG (path, circle, ellipse, rect, polygon, gradientes, filtros)."""


class ClaudeSVGImages(ImageProvider):
    """Claude dibuja cada escena como SVG (con tu suscripción) y Chrome la convierte a PNG."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def generate(self, prompt: str, out: Path) -> Path:
        from ..llm import ask_json
        from ..media import render_svg

        data = ask_json(self.settings, system=SVG_SYSTEM, prompt=f"Escena a dibujar:\n{prompt}",
                        schema=SVG_SCHEMA, effort="medium", role="director_arte")
        svg = data["svg"]
        if "<svg" not in svg or "<script" in svg.lower() or "<image" in svg.lower():
            raise RuntimeError("El SVG generado no es válido o trae elementos no permitidos.")
        svg_path = out.with_suffix(".svg")
        svg_path.write_text(svg, encoding="utf-8")
        return render_svg(svg_path, out.with_suffix(".png"),
                          self.settings.video_width, self.settings.video_height)


class GeminiImages(ImageProvider):
    """Imágenes con Nano Banana (Google) por la API de Gemini: IMAGE_PROVIDER=gemini y GOOGLE_IMAGENES=auto.
    Si no está activo o falla, cae en Pollinations para que el video nunca se quede sin imagen (18 dic 2026)."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def generate(self, prompt: str, out: Path) -> Path:
        from .. import google_media as gm
        try:
            return gm.generar_imagen(prompt + " Vertical 9:16, no text, no letters, no logos, no real people.",
                                     out.with_suffix(".png"))
        except Exception:
            s = self.settings
            return PollinationsImages(s.pollinations_model, s.pollinations_token,
                                      s.video_width, s.video_height).generate(prompt, out)


def make_image_provider(settings: Settings) -> ImageProvider:
    if settings.is_mock or settings.image_provider == "mock":
        return MockImages(settings.video_width, settings.video_height)
    if settings.image_provider == "pollinations":
        return PollinationsImages(settings.pollinations_model, settings.pollinations_token,
                                  settings.video_width, settings.video_height)
    if settings.image_provider == "claude_svg":
        return ClaudeSVGImages(settings)
    if settings.image_provider == "gemini":
        return GeminiImages(settings)
    if settings.image_provider == "openai":
        return OpenAIImages(settings.openai_image_model)
    raise ValueError(f"IMAGE_PROVIDER desconocido: {settings.image_provider} "
                     "(usa pollinations, claude_svg, openai o mock)")
