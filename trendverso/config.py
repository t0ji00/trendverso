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
    llm_backend: str = "claude_code"  # claude_code (suscripción) | api (ANTHROPIC_API_KEY)
    claude_code_model: str = "opus"
    claude_code_timeout: int = 600
    claude_model: str = "claude-opus-5-5"
    target_seconds: int = 75
    video_format: str = "auto"  # auto (alterna por día) | explicativo | historia | largo
    research_debate: bool = True  # dos investigadores con búsqueda web debaten el tema
    long_minutes: tuple = (5, 10)

    # Agente 3: imágenes y video
    image_provider: str = "pollinations"  # pollinations | claude_svg | openai | mock
    pollinations_model: str = "flux"
    pollinations_token: str = ""
    openai_image_model: str = "gpt-image-1"
    video_width: int = 1080
    video_height: int = 1920
    animator: str = "auto"  # auto | remotion | lemo | ffmpeg
    lemo_style_explainer: str = "dark-keynote"
    lemo_style_story: str = "paper-popup"
    lemo_style_long: str = "auto"
    lemo_model: str = "opus"
    single_voice: bool = True     # todas las frases con la voz del narrador (tu voz)
    debate_model: str = "sonnet"   # investigadores A/B (búsquedas); el juez usa CLAUDE_CODE_MODEL
    lemo_timeout: int = 3600
    remotion_timeout: int = 2400  # segundos máximos de render

    # Agente 4: voces
    voice_provider: str = "edge"  # edge | elevenlabs | mock
    narrator_voice: str = "es-DO-EmilioNeural"
    elevenlabs_model: str = "eleven_multilingual_v2"
    elevenlabs_narrator_voice_id: str = ""
    voice_sample: str = "marca/mi_voz.wav"  # grabación para clonar tu voz (Chatterbox)
    chatterbox_exaggeration: float = 0.5
    chatterbox_cfg: float = 0.5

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

    # Agente 6: revisor
    review_min_score: int = 6

    # Arquitectura v2: un modelo por agente (los tokens fuertes van a la animación)
    model_scout: str = "haiku"
    model_editor: str = "sonnet"
    model_writer: str = "sonnet"
    model_verify: str = "haiku"
    model_pronounce: str = "haiku"
    model_art: str = "haiku"
    model_director: str = "sonnet"
    model_review: str = "haiku"
    scene_pause: float = 0.6      # respiro entre escenas (s)
    line_pause: float = 0.22      # respiro entre frases de una escena (s)
    whisper_model: str = "small"  # el "oído" que verifica la pronunciación
    ear_min_score: float = 0.8    # parecido mínimo entre lo que se oye y el guion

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
        llm_backend=_env("LLM_BACKEND", "claude_code").lower(),
        claude_code_model=_env("CLAUDE_CODE_MODEL", "opus"),
        claude_code_timeout=int(_env("CLAUDE_CODE_TIMEOUT", "600")),
        claude_model=_env("CLAUDE_MODEL", "claude-opus-5-5"),
        target_seconds=int(_env("TARGET_SECONDS", "75")),
        video_format=_env("VIDEO_FORMAT", "auto").lower(),
        research_debate=_env("RESEARCH_DEBATE", "1") not in ("0", "false", "no"),
        image_provider=_env("IMAGE_PROVIDER", "pollinations").lower(),
        pollinations_model=_env("POLLINATIONS_MODEL", "flux"),
        pollinations_token=_env("POLLINATIONS_TOKEN"),
        openai_image_model=_env("OPENAI_IMAGE_MODEL", "gpt-image-1"),
        animator=_env("ANIMATOR", "auto").lower(),
        lemo_style_explainer=_env("LEMO_STYLE_EXPLICATIVO", "dark-keynote"),
        lemo_style_story=_env("LEMO_STYLE_HISTORIA", "paper-popup"),
        lemo_style_long=_env("LEMO_STYLE_LARGO", "auto"),
        lemo_model=_env("LEMO_MODEL", "opus"),
        model_scout=_env("MODEL_SCOUT", "haiku"),
        model_editor=_env("MODEL_EDITOR", "sonnet"),
        model_writer=_env("MODEL_WRITER", "sonnet"),
        model_verify=_env("MODEL_VERIFY", "haiku"),
        model_pronounce=_env("MODEL_PRONOUNCE", "haiku"),
        model_art=_env("MODEL_ART", "haiku"),
        model_director=_env("MODEL_DIRECTOR", "sonnet"),
        model_review=_env("MODEL_REVIEW", "haiku"),
        scene_pause=float(_env("SCENE_PAUSE", "0.6")),
        line_pause=float(_env("LINE_PAUSE", "0.22")),
        whisper_model=_env("WHISPER_MODEL", "small"),
        ear_min_score=float(_env("EAR_MIN_SCORE", "0.8")),
        debate_model=_env("DEBATE_MODEL", "sonnet"),
        single_voice=_env("SINGLE_VOICE", "true").lower() in ("1", "true", "si", "sí", "yes"),
        lemo_timeout=int(_env("LEMO_TIMEOUT", "3600")),
        remotion_timeout=int(_env("REMOTION_TIMEOUT", "2400")),
        voice_provider=_env("VOICE_PROVIDER", "edge").lower(),
        narrator_voice=_env("NARRATOR_VOICE", "es-DO-EmilioNeural"),
        elevenlabs_model=_env("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
        elevenlabs_narrator_voice_id=_env("ELEVENLABS_NARRATOR_VOICE_ID"),
        voice_sample=_env("VOICE_SAMPLE", str(ROOT / "marca" / "mi_voz.wav")),
        chatterbox_exaggeration=float(_env("CHATTERBOX_EXAGGERATION", "0.5")),
        chatterbox_cfg=float(_env("CHATTERBOX_CFG", "0.5")),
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
        review_min_score=int(_env("REVIEW_MIN_SCORE", "6")),
    )
