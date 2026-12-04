# Trendverso · fábrica de videos cortos con agentes de IA

Trendverso hace videos verticales animados (9:16, 65-70 s) para TikTok, Reels, Shorts y Facebook **de forma automática**:
busca qué se está haciendo viral esta semana, escribe un guion propio con datos verificados, lo narra con una voz
natural, lo anima en código con [Remotion](https://www.remotion.dev) y deja listas la miniatura y las descripciones.
**Nunca publica solo**: el video queda para que tú lo revises y lo subas.

![Panel en vivo: los agentes trabajando](docs/panel.png)

*Panel en vivo (`scripts/Ver panel.command` → http://localhost:8765): cada estación de la espiral es un agente; a la
derecha, quién trabaja ahora, cuánto lleva, recomendaciones y la actividad en tiempo real.*

---

## Cómo funciona: 15 estaciones, 14 agentes de IA

Cada video pasa por esta cadena. Los agentes de IA corren con **Claude Code** (tu suscripción de Claude, sin pagar API);
los pasos marcados como *local* no gastan tokens.

| # | Estación | Quién | Qué hace |
|---|----------|-------|----------|
| 1 | **Scout + Investigadores** | Scout (Haiku) · Investigador A y B · Juez (Sonnet) | El scout revisa cientos de señales (Google Trends, YouTube, Shorts virales de la semana, Wikipedia, efemérides). Los dos investigadores buscan en la web el video viral, desglosan su estrategia (con **OpenMotion** si está conectado: tomas, tiempos, ganchos) y proponen una historia; se critican entre sí y el **juez** elige tema, formato de animación y música. |
| 2 | **Guionista** | Sonnet | Escribe NUESTRO guion por escenas (65-70 s, nunca más): gancho en los 2 primeros segundos, texto en pantalla y cierre en bucle. |
| 3 | **Verificador** | Haiku + web | Comprueba cada dato con fuentes y corrige lo dudoso o falso. |
| 4 | **Pronunciación** | Haiku | Escribe cómo se dice cada nombre, cifra y sigla (los subtítulos conservan la ortografía real). |
| 5 | **Arte** | Haiku | Elige estilo, color de acento y posición de la marca de agua. |
| 6 | **Imágenes y personajes** | Haiku + Wikimedia Commons | Busca referencias con licencia libre (con crédito). Nunca fotos de personas famosas dentro del video. |
| 7 | **Imágenes** | — | Solo para animadores que no dibujan en código. |
| 8 | **Voz + oído** | ElevenLabs + Whisper (*local*) | Una sola voz para todo el canal. Cada frase se graba con el contexto de las frases vecinas; Whisper la escucha, la compara con el guion y regraba la que falle. |
| 9 | **Tiempos** | Whisper (*local*) | Mide cada palabra al milisegundo y recorta silencios sin cortar finales de palabra. |
| 10 | **Director** | Sonnet | Storyboard con los tiempos reales: tomas, textos, efectos y momentos musicales. |
| 11 | **Sonido** | *local* | Música según la energía, efectos en cada corte y mezcla que no tapa la voz (-14 LUFS). |
| 12 | **Animador** | Opus + Remotion | Dibuja el video en código en el formato que eligió el juez, revisa cuadros de prueba, renderiza 1080×1920 y hace la **miniatura**. |
| 13 | **Descripciones** | Haiku | Textos para Facebook, Instagram, YouTube Shorts y TikTok, con hashtags. |
| 14 | **Revisor + QA** | Haiku + *local* | Revisa datos, audio, duración y ritmo; deja recomendaciones. |
| 15 | **Tú** | — | Nada se publica solo: tú decides cuándo subirlo. |

Después de cada video, el agente de **Mejora** junta lo que falló (revisor, oído, verificador y tus comentarios en
`marca/feedback.txt`) y actualiza `marca/lecciones.md` y `marca/pronunciacion.txt`, que leen los demás agentes en el
siguiente video.

### El método del canal
1. Buscar un video viral de la semana.
2. Revisarlo (OpenMotion) para replicar su **estrategia**, no su contenido.
3. Escribir nuestro guion con datos verificados.
4. Elegir la animación que mejor le caiga entre todas las opciones.
5. Reglas fijas: 65-70 s · una sola voz · personajes solo si hacen falta, variados, con escenarios variados · una miniatura por video.

## Formatos de animación

Seis formatos propios (en `marca/formatos/`, cada uno con `REGLAS.md` y su código) y una biblioteca externa de estilos:

| # | Formato | Para qué |
|---|---------|----------|
| 1 | Cómo funciona | Explicar algo cotidiano |
| 2 | Mapas | Lugares, distancias, rankings |
| 3 | Física + música | "¿Cuál sale primero?", relleno hipnótico |
| 4 | Chat de personajes | Noticias de entretenimiento con humor (ficción declarada) |
| 5 | Historia dibujada | Historias reales con giro, estilo tinta |
| 6 | Personajes y escenarios random | Estilo por defecto: noticias, cine, tops |
| + | Biblioteca (`herramientas/animacion/`) | 99 estilos de película (lemo-opuscar), 15 de motion graphics (mg-styles-15) y más de 700 prompts de videos virales |

Cuando el juez elige un estilo distinto al kit, el **animador libre** (`trendverso/libre.py`) le pasa a un agente de
Claude Code la guía de ese estilo y el plan con los tiempos de cada palabra; el agente escribe la escena en
`animador-remotion/src/libre/`, renderiza cuadros de prueba, los mira, corrige y renderiza el video. Si algo falla, el
video se hace con el kit (formato 6).

## Instalación (Mac)

Necesitas: una Mac, [Homebrew](https://brew.sh), una suscripción de Claude (para Claude Code) y, para la voz, una cuenta
de [ElevenLabs](https://elevenlabs.io).

```bash
git clone https://github.com/t0ji00/trendverso.git
cd trendverso
bash scripts/instalar_mac.sh
```

El instalador pone ffmpeg, Node y Claude Code, crea el entorno de Python, instala Remotion, descarga la biblioteca de
estilos (solo texto y código, sin ejecutar instaladores de terceros) y crea tu `.env` a partir de `.env.example`.

Después:
1. Abre una Terminal, escribe `claude` e inicia sesión (`/login`) una vez.
2. Pon tus claves en `.env` (al menos `ELEVENLABS_API_KEY`; `YOUTUBE_API_KEY` es opcional pero mejora la búsqueda de virales).
   **Nunca subas `.env` a GitHub** (ya está en `.gitignore`).
3. Opcional: conecta OpenMotion con doble clic en `scripts/Instalar OpenMotion.command` (abre el navegador para iniciar sesión).

## Uso

| Doble clic en `scripts/` | Qué hace |
|---|---|
| `Hacer video corto.command` | Hace el video del día de principio a fin (sin publicar). ~50-60 min. |
| `Ver panel.command` | Abre el panel en vivo de los agentes. |
| `Retomar video.command` | Retoma el último video desde el guion si algo se cortó. |
| `Rehacer video.command` | Vuelve a animar el último video sin rehacer guion ni voz. |
| `Hacer video largo.command` | Video largo de YouTube (horizontal). |
| `Instalar OpenMotion.command` | Conecta OpenMotion a Claude Code. |

O desde la Terminal: `.venv/bin/python -m trendverso --live --until review`

Temas propios: escribe uno por línea en `marca/temas.txt` (`tema || pregunta de cierre`) y se usan en orden.

El resultado queda en `output/<fecha>-<tema>/`: `video.mp4`, `miniatura.png`, `descripciones.md`, `subtitles.srt`,
`factcheck.json` (fuentes de cada dato) y `review.json`.

## Estructura

```
trendverso/            pipeline y agentes (Python)
  agents/              scout, investigadores, guionista, verificador, voz, director, revisor…
  kit.py · libre.py    animador kit (formato 6) y animador libre (cualquier estilo)
animador-remotion/     proyecto Remotion: kit de personajes, miniatura y composición «Libre»
marca/                 identidad del canal: formatos, logos, lecciones, pronunciación, feedback
herramientas/          biblioteca de estilos (se descarga con el instalador)
scripts/               lanzadores de doble clic, panel en vivo, música y utilidades
```

## Reglas que el pipeline respeta

- Datos reales y verificados; nada de citas inventadas; cifras estimadas se dicen como estimadas.
- Sin personajes, logos ni disfraces con derechos (Marvel, marcas, mascotas de empresas).
- Sin fotos de personas famosas dentro del video.
- Música y efectos solo con licencia comercial.
- Nunca publica sin tu aprobación.

## Créditos

Biblioteca de estilos: [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar),
[mg-styles-15](https://github.com/Vincentwei1021/mg-styles-15),
[ClaudeAnimationBase](https://github.com/JohnHeibel/ClaudeAnimationBase),
[opus-video-prompts](https://github.com/joeseesun/opus-video-prompts),
[awesome-opus5-5-videos](https://github.com/yihui-dev/awesome-opus5-5-videos),
[awesome-claude-5-5-videos](https://github.com/athemeroy/awesome-claude-5-5-videos)
— cada uno con su licencia (ver `herramientas/animacion/LEEME.md`). Fuentes: Poppins, Fredoka e Inter (SIL Open Font License).
