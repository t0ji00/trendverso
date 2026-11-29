# Trendverso

**Lo viral, convertido en historia.** Un pipeline de 5 agentes que encuentra lo que está en
tendencia, escribe una microhistoria original sobre ello, la ilustra, le pone voces y la publica
como video vertical en YouTube Shorts, TikTok, Instagram Reels y Facebook.

![Banner](marca/portada-facebook.png)

## Los agentes

| # | Agente | Qué hace | Servicio |
|---|--------|----------|----------|
| 1 | **Cazador de tendencias** (`trend_hunter.py`) | Junta tendencias de Google Trends y videos más vistos de YouTube, y Claude elige la que más se presta para una historia, con su ángulo creativo | Google Trends RSS, YouTube Data API, Claude |
| 2 | **Guionista** (`story_writer.py`) | Escribe título, gancho, personajes, 5-8 escenas con diálogos, texto en pantalla, caption y hashtags | Claude (`claude-opus-5-5`) |
| 3 | **Creador visual** (`visual_creator.py`) | Genera una imagen vertical por escena y monta el video: zoom suave, voces y subtítulos | OpenAI Images + ffmpeg |
| 4 | **Voces** (`voice_generator.py`) | Da una voz distinta al narrador y a cada personaje | Edge TTS (gratis) o ElevenLabs |
| 5 | **Publicador** (`publisher.py`) | Sube el video a cada red | YouTube Data API, TikTok Content Posting API, Meta Graph API |

Orden de ejecución: `tendencias → historia → imágenes → voces → video → publicación`.
El montaje del video va después de las voces porque la duración de cada escena la marca el audio.

Cada ejecución guarda todo en `output/<fecha>-<titulo>/`: `trends.json`, `pick.json`,
`story.json`, `images/`, `audio/`, `subtitles.srt`, `video.mp4` y `publish.json`.

## Probarlo sin claves (modo simulado)

```bash
python3 -m trendverso
python3 -m unittest discover -s tests
```

El modo simulado no usa la red ni gasta dinero: escribe una historia de ejemplo, imágenes de
prueba y audio en silencio, y no publica nada.

## Modo real

1. Instala ffmpeg y las dependencias:
   ```bash
   brew install ffmpeg
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Copia `.env.example` a `.env` y rellena al menos `ANTHROPIC_API_KEY` y `OPENAI_API_KEY`.
3. Genera un video sin publicar:
   ```bash
   python -m trendverso --live --until video
   ```
4. Revísalo en `output/…/video.mp4`. Si te gusta, publícalo:
   ```bash
   python -m trendverso --live --publish
   ```

### Seguridad al publicar

- Sin `--publish` (o con `PUBLISH_DRY_RUN=true`) el agente 5 solo escribe lo que publicaría.
- YouTube sube como **privado** (`YOUTUBE_PRIVACY`) y marca el video como contenido sintético.
- TikTok deja el video en tus **borradores** para que lo termines desde la app.
- Instagram necesita el video en una URL pública (`PUBLIC_VIDEO_BASE_URL`).

### Credenciales de cada red

- **YouTube:** en Google Cloud Console activa *YouTube Data API v3*, crea un cliente OAuth de tipo
  *Desktop app* y guarda el JSON en `credentials/youtube_client_secret.json`. La primera
  publicación abre el navegador para autorizar el canal.
- **Facebook e Instagram:** crea una app en developers.facebook.com, vincula tu página de Facebook
  con la cuenta profesional de Instagram y genera un token de página con permisos
  `pages_manage_posts`, `instagram_content_publish` e `instagram_basic`.
- **TikTok:** crea una app en developers.tiktok.com con *Content Posting API* y el scope
  `video.upload`.

## Automatización

`.github/workflows/daily.yml` genera un video cada día a las 9:00 (hora de RD) y lo deja como
artefacto descargable en GitHub Actions. No publica solo. Agrega `ANTHROPIC_API_KEY`,
`OPENAI_API_KEY` y `YOUTUBE_API_KEY` en *Settings → Secrets and variables → Actions*.

## Cambiar de proveedor

- Imágenes: implementa `ImageProvider.generate` en `trendverso/providers/images.py`.
- Voces: implementa `VoiceProvider` en `trendverso/providers/voices.py`.
- Para generar video con IA (Runway, Veo, Kling…) en vez de imágenes con movimiento, reemplaza
  la fase de clips en `VideoEditor`.

## Marca

Logo, banner de YouTube y portada de Facebook en `marca/` (PNG listos para subir y SVG editables).
