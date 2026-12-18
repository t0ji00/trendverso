# Trendverso Studio · Fábrica multiagente de videos cortos

Trendverso automatiza la producción de videos verticales (**9:16**) y largos (**16:9**) para **YouTube Shorts, Facebook Reels, Instagram Reels y TikTok**: investiga tendencias y videos virales reales, redacta guiones verificados, genera voz natural, anima en código con [Remotion](https://www.remotion.dev), produce tomas 3D con Blender (y opcionalmente Veo/Nano Banana/Lyria), construye miniaturas por red y programa las publicaciones automáticamente en **YouTube** y **Meta** desde una interfaz gráfica centralizada.

> **Nunca publica en automático sin pasar por tu flujo ni expone secretos.** En modo seguro (`global_dry_run: true`), todas las programaciones se simulan primero.

---

## Arquitectura híbrida: Claude Code + Antigravity (`agy`)

Trendverso Studio combina tu suscripción de **Claude Code** (`claude`) y tu cuota de **Antigravity CLI** (`agy` · Gemini 4 Neon / Carbon / Hydrogen) a través de [trendverso/providers_router.py](trendverso/providers_router.py) y [studio/agents_config.json](studio/agents_config.json):

- **Asignación por rol (15 agentes):** desde la pestaña **Agentes y Tokens** puedes decidir qué proveedor, modelo y nivel de esfuerzo usa cada rol (`investigador`, `productor`, `guionista`, `verificador`, `pronunciacion`, `descripciones`, `revisor_guion`, `director_arte`, `director_escenas`, `toma3d`, `veo_director`, `animador`, `corrector_animacion`, `miniatura`, `revisor_visual`).
- **Failover automático:** si un proveedor alcanza su límite de cuota (`rate limit` / `usage limit`), el router cambia automáticamente al proveedor de respaldo para no frenar la producción y registra cada llamada en `logs/telemetry.jsonl`.
- **Reglas compartidas:** tanto Claude Code como Antigravity leen [AGENTS.md](AGENTS.md), [marca/pipeline.md](marca/pipeline.md), [marca/lecciones.md](marca/lecciones.md) y las skills de Remotion en `.agents/skills/` y `animador-remotion/.claude/skills/`.

| # | Equipo | Roles configurables | Qué hace |
|---|--------|---------------------|----------|
| 1 | **Investigación** | `investigador` | Tendencias (Google Trends, YouTube, Shorts virales, X, noticias, Wikipedia, efemérides), análisis de video viral (`viral_ref.py`) y verificación web. |
| 2 | **Producción** | `productor` | Plan de producción: estructura, tono, formato/estilo de animación, escenas, música y miniaturas por red. |
| 3 | **Guion** | `guionista`, `verificador`, `pronunciacion`, `descripciones` | Guion cercano al público, verificación factual, diccionario fonético (`[[en:...]]` y `marca/pronunciacion.txt`), copys < 400 chars en Meta y meme de Facebook. |
| 4 | **Revisión de guion** | `revisor_guion` | Corrige guion y pronunciación antes de grabar la voz. |
| 5 | **Edición y Animación** | `director_arte`, `director_escenas`, `toma3d`, `veo_director`, `animador`, `corrector_animacion` | Arte, storyboard con tiempos al milisegundo, tomas 3D en Blender, prompts/clips de Veo, animación Remotion/HyperFrames, revisión cuadro a cuadro y mezcla de sonido (`sonido.py`). |
| 6 | **Miniatura y Calidad** | `miniatura`, `revisor_visual` | Miniatura 3D por red en Blender, revisión visual y lecciones de mejora continua. |

---

## Trendverso Studio (Interfaz Web en `http://127.0.0.1:8766`)

Lanza el Studio con doble clic en `Abrir Trendverso Studio.command` (o `scripts/Ver panel.command`):

1. **Estudio en Vivo:** flujo de agentes en tiempo real, consola por SSE, estado de cola, métricas de llamadas/tokens y controles (**Iniciar Cola**, **Prueba Mock**, **Pausar**, **Detener**).
2. **Cola de Producción:** encola temas por red (`YouTube`, `Facebook`, `Instagram`, `TikTok`), animación, voz y reordenamiento de `temas`, `rehacer` y `rerender`.
3. **Agentes y Tokens:** prueba de conexión en vivo para Claude y Antigravity, presets (*Híbrido recomendado*, *Todo Claude*, *Todo Antigravity*), matriz editable de los 15 roles y registro de telemetría.
4. **Videos y Revisión:** galería de ejecuciones nuevas y archivo histórico de solo lectura (`../Redes Sociales/output` si existe), reproductor MP4, parches por línea de guion, subida de clips Veo y acceso directo a programar.
5. **Calendario y Publicación Automática (YouTube + Meta):**
   - **YouTube Data API v3:** programación nativa con `privacyStatus="private"` + `publishAt`, `containsSyntheticMedia=True`, miniatura automática (compresión JPEG < 1.9 MB si el PNG supera 2 MB) y subtítulos `.srt` cuando el token incluye `youtube.force-ssl`.
   - **Facebook Reels / Videos / Memes:** programación nativa en Meta Graph API v27 (`video_state="SCHEDULED"` / `scheduled_publish_time`), adjunto automático de miniatura y subtítulos cerrados (`subtitles.srt`).
   - **Instagram Reels:** cola automática local (`scheduled_local`) ejecutada a su hora por el bucle en segundo plano del Studio (o `scripts/ejecutar_programador.py`), con portada automática (`cover_url`).
   - **Checklist de Meta Insights integrado:** verifica duración `> 60 s` (+32% vistas en Reels), descripción `< 400` caracteres (con botón **Acortar a <400**), gancho + CTA para *Like rate*, presencia de `subtitles.srt` y miniatura por red.
6. **Marca y Herramientas:** editor directo de `marca/pipeline.md`, `marca/lecciones.md`, `marca/pronunciacion.txt`, `marca/ESTADO_ACTUAL.md`, `marca/temas.txt` y `marca/formatos_ganadores.md`, más diagnóstico de binarios y servidor **MCP** ([studio/mcp_server.py](studio/mcp_server.py)).

---

## Herramientas opcionales de Google (`Veo`, `Nano Banana`, `Lyria`)

Implementadas en [trendverso/google_media.py](trendverso/google_media.py), [trendverso/veo.py](trendverso/veo.py) y [trendverso/musica_gemini.py](trendverso/musica_gemini.py):

- **Por defecto en `manual` (\$0):** sin `GEMINI_API_KEY` el sistema no llama a ninguna API de pago. Deja listas las imágenes de partida (`veo/referencia_N.png`), los prompts en inglés (`veo/prompts.md`) y `musica_prompt.txt` para generar manualmente en Flow y subir desde el Studio.
- **Modo `auto` (opcional, de pago por uso en Google AI Studio):** activa `GOOGLE_VEO=auto`, `GOOGLE_IMAGENES=auto` o `GOOGLE_MUSICA=auto` con tu `GEMINI_API_KEY` en `.env`. Incluye topes diarios por herramienta (`VEO_MAX_DIA`, `IMAGENES_MAX_DIA`, `MUSICA_MAX_DIA`), tope global en dólares (`GOOGLE_MAX_USD_DIA=3.0` por defecto), validación visual previa y fallback automático a Blender/biblioteca/Pollinations si algo falla.

---

## Resumen de costos

| Componente | Modo por defecto | Costo |
|---|---|---|
| **Claude Code (`claude`)** | Suscripción | \$0 extra (usa tu plan actual) |
| **Antigravity CLI (`agy`)** | Cuota incluida | \$0 extra (sin overages PAYG activos) |
| **Trendverso Studio, MCP, Remotion, Blender, FFmpeg, Whisper** | Local en Mac | \$0 |
| **YouTube Data API v3 y Meta Graph API** | Programación oficial | \$0 |
| **Google Veo / Nano Banana / Lyria** | `manual` | \$0 (`auto` opcional usa `GEMINI_API_KEY` con tope USD) |
| **Voz (`VOICE_PROVIDER`)** | `elevenlabs` (o `edge`/`chatterbox` gratis) | Según tu plan de ElevenLabs (\$0 con `edge`/`chatterbox`) |

---

## Instalación rápida y pruebas

```bash
# 1. Entorno Python
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt fastapi "uvicorn[standard]" python-multipart pillow httpx pytest

# 2. Frontend del Studio
npm --prefix studio/web install
npm --prefix studio/web run build

# 3. Configuración (sin subir secretos)
cp .env.example .env
cp .agents/mcp_config.example.json .agents/mcp_config.json

# 4. Pruebas automáticas
.venv/bin/python -m pytest tests/test_providers_router.py tests/test_studio_api.py tests/test_social_scheduler.py tests/test_google_media.py -v

# 5. Iniciar Trendverso Studio (http://127.0.0.1:8766)
.venv/bin/python studio/server.py
```

### Flujo de control de versiones (Claude Code + Antigravity)
Ambos agentes siguen [AGENTS.md](AGENTS.md): cada cambio va como commit limpio en Git (sin carpetas `_to_delete/` ni respaldos `.bak`), pasando `pytest` antes de `git push`, y manteniendo `.env`, `credentials/`, `logs/`, `output/` y entornos fuera del repositorio.
