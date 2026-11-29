"""Configuración leída de variables de entorno (y de un archivo .env si existe)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Carga KEY=VALUE de un .env sin pisar variables ya definidas en el entorno."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_list(name: str, default: str) -> list[str]:
    return [v.strip() for v in _env(name, default).split(",") if v.strip()]


def _env_bool(name: str, default: bool) -> bool:
    value = _env(name, "true" if default else "false").lower()
    return value in {"1", "true", "yes", "si", "sí", "on"}


@dataclass
class Settings:
    # "mock" corre todo sin claves ni red; "live" usa los servicios reales.
    mode: str = "mock"
    output_dir: Path = ROOT / "output"
    language: str = "es"

    # Agente 1: cazador de tendencias
    trend_geos: list[str] = field(default_factory=lambda: ["DO", "US", "MX"])
    youtube_api_key: str = ""
    enable_reddit: bool = False

    # Agente 2: guionista (Claude)
    claude_model: str = "claude-opus-5-5"
    target_seconds: int = 45

    # Agente 3: imágenes y video
    image_provider: str = "openai"  # openai | mock
    openai_image_model: str = "gpt-image-1"
    video_width: int = 1080
    video_height: int = 1920

    # Agente 4: voces
    voice_provider: str = "edge"  # edge | elevenlabs | mock
    narrator_voice: str = "es-DO-EmilioNeural"
    elevenlabs_model: str = "eleven_multilingual_v2"
    elevenlabs_narrator_voice_id: str = ""

    # Agente 5: publicación
    platforms: list[str] = field(default_factory=lambda: ["youtube", "tiktok", "instagram", "facebook"])
    publish_dry_run: bool = True
    youtube_client_secrets: str = "credentials/youtube_client_secret.json"
    youtube_token_file: str = "credentials/youtube_token.json"
    youtube_privacy: str = "private"
    meta_page_id: str = ""
    meta_page_token: str = ""
    instagram_user_id: str = ""
    tiktok_access_token: str = ""
    public_video_base_url: str = ""

    @property
    def is_mock(self) -> bool:
        return self.mode == "mock"


def load_settings(env_file: Path | None = None) -> Settings:
    _load_dotenv(env_file or ROOT / ".env")
    return Settings(
        mode=_env("TRENDVERSO_MODE", "mock").lower(),
        output_dir=Path(_env("OUTPUT_DIR", str(ROOT / "output"))),
        language=_env("CONTENT_LANGUAGE", "es"),
        trend_geos=_env_list("TREND_GEOS", "DO,US,MX"),
        youtube_api_key=_env("YOUTUBE_API_KEY"),
        enable_reddit=_env_bool("ENABLE_REDDIT", False),
        claude_model=_env("CLAUDE_MODEL", "claude-opus-5-5"),
        target_seconds=int(_env("TARGET_SECONDS", "45")),
        image_provider=_env("IMAGE_PROVIDER", "openai").lower(),
        openai_image_model=_env("OPENAI_IMAGE_MODEL", "gpt-image-1"),
        voice_provider=_env("VOICE_PROVIDER", "edge").lower(),
        narrator_voice=_env("NARRATOR_VOICE", "es-DO-EmilioNeural"),
        elevenlabs_model=_env("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
        elevenlabs_narrator_voice_id=_env("ELEVENLABS_NARRATOR_VOICE_ID"),
        platforms=_env_list("PUBLISH_PLATFORMS", "youtube,tiktok,instagram,facebook"),
        publish_dry_run=_env_bool("PUBLISH_DRY_RUN", True),
        youtube_client_secrets=_env("YOUTUBE_CLIENT_SECRETS", "credentials/youtube_client_secret.json"),
        youtube_token_file=_env("YOUTUBE_TOKEN_FILE", "credentials/youtube_token.json"),
        youtube_privacy=_env("YOUTUBE_PRIVACY", "private"),
        meta_page_id=_env("META_PAGE_ID"),
        meta_page_token=_env("META_PAGE_ACCESS_TOKEN"),
        instagram_user_id=_env("INSTAGRAM_USER_ID"),
        tiktok_access_token=_env("TIKTOK_ACCESS_TOKEN"),
        public_video_base_url=_env("PUBLIC_VIDEO_BASE_URL"),
    )
