# Trendverso Studio — Instrucciones compartidas para agentes (Claude Code & Antigravity)

Este proyecto genera videos verticales (9:16) y horizontales (16:9) con un pipeline multiagente: Claude Code hace casi todo y Gemini (Antigravity `agy` y la API de Gemini) solo investiga y genera imágenes, video y música.

## Fuentes de verdad obligatorias
1. **Reglas del pipeline y nichos por red**: lee `marca/pipeline.md`.
2. **Lecciones aprendidas de videos anteriores**: lee `marca/lecciones.md`.
3. **Estado actual y convenciones vigentes**: lee `marca/ESTADO_ACTUAL.md`.
4. **Diccionario de pronunciación**: consulta `marca/pronunciacion.txt`.
5. **Skills de Remotion y HyperFrames**: disponibles en `.agents/skills/` y `animador-remotion/.claude/skills/` (además de `animador-remotion/.claude/guias/`).

## Reglas clave de ejecución
- Cuando animes en `animador-remotion/`, trabaja dentro de `src/libre/` (especialmente `src/libre/Actual.tsx`) siguiendo las prácticas de Remotion (`interpolate`/`spring`, sin CSS transitions ni `setTimeout`) y los principios de HyperFrames.
- Respeta siempre la zona segura de marca de agua (arriba a la derecha: nada de texto en `x > 640, y < 200`).
- No inventes cifras ni citas; verifica cada dato con fuentes reales.
- Nunca uses personajes o logos con derechos de autor ni fotos de personas reales dentro del video.

## Herramientas de Google (18 dic 2026)
- `trendverso/google_media.py`: video (Gemini Omni/Veo), imágenes (Nano Banana) y música (Lyria) por la API de Gemini, con interruptores `GOOGLE_VEO`, `GOOGLE_IMAGENES`, `GOOGLE_MUSICA` (manual/auto/off) y topes diarios en `.env`. Gasto en `logs/gasto_google.json`.
- `trendverso/veo.py`: después de las tomas 3D y antes del animador. Manual: deja `output/<video>/veo/referencia_N.png` + `prompts.md`. Auto: genera, revisa (revisor_visual) y reemplaza la toma de Blender; puede sumar una toma extra con imagen + video.
- `trendverso/musica_gemini.py`: en el diseñador de sonido. Manual: `musica_prompt.txt` para Flow Music. Auto: pista propia `musica/<energía>/cine-gem-*.mp3`.
- Investigador en Antigravity (Gemini) y Verificador en Claude: ambos deben buscar en la web y abrir las páginas antes de afirmar un dato.
- Nunca: personas reales, logos, personajes con derechos, texto dentro de clips o imágenes generadas.


## Control de versiones (Git y GitHub — obligatorio para Claude y Antigravity)
- Este repositorio usa `https://github.com/t0ji00/trendverso` en `main`.
- **Prohibido crear carpetas `_to_delete/` o copias `.bak` dentro del repo.** Git guarda el historial completo de cada cambio.
- **Trabajo ordenado por cambios:** cada tarea nueva o mejora debe hacerse en un commit limpio con mensaje descriptivo (o en una rama `claude/<tema>` / `agy/<tema>` si es experimental) indicando qué se tocó.
- **Antes de hacer commit o push:**
  1. Ejecuta las pruebas: `.venv/bin/python -m pytest tests/test_providers_router.py tests/test_studio_api.py tests/test_social_scheduler.py tests/test_google_media.py -v`
  2. Si tocaste `studio/web/`, compila con `npm --prefix studio/web run build`.
  3. Verifica `git status` y `git diff --cached`: **NUNCA** incluyas `.env`, `credentials/`, tokens, `logs/`, `output/`, `.venv*`, ni `node_modules/`.
- **Sincroniza documentación:** si agregas variables en `.env` o un agente/herramienta nueva, actualiza `.env.example` y `README.md` en el mismo commit.

## Reparto Claude / Gemini (Freddy, 18 dic 2026, 17:05)
- Gemini SOLO para: **investigar** (rol `investigador`, con búsqueda en Google), **generar imágenes** (Nano Banana), **generar videos** (Veo/Omni) y **generar música** (Lyria).
- Todo lo demás en Claude: productor, guionista, verificador, pronunciación, descripciones, corrector de guion, director de arte, director de escenas, tomas 3D (Blender), animador, corrector de animación, miniaturas, revisor visual y el director de tomas IA (escribe los prompts de Veo).
- Los roles de Claude no tienen respaldo en Gemini: si Claude llega a su límite, el tema vuelve a la cola (no se anima a medias con otro modelo).
- Configuración: `studio/agents_config.json` (también desde Trendverso Studio → Agentes). No cambiar este reparto sin que Freddy lo pida.
