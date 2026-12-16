# Trendverso · fábrica de videos cortos con agentes de IA

Trendverso hace videos verticales animados (9:16) para YouTube Shorts, Facebook Reels, Instagram y TikTok **de forma automática**:
busca qué se está haciendo viral esta semana, escribe un guion propio con datos verificados, lo narra con una voz
natural, lo anima en código con [Remotion](https://www.remotion.dev) y deja listas la miniatura y las descripciones.
**Nunca publica sin revisión**: cada video se muestra antes de programarlo, y se programa solo de mañana (YouTube e Instagram 8:00, Facebook 9:00 y 11:00).

![Panel en vivo: los agentes trabajando](docs/panel.png)

*Panel en vivo (`scripts/Ver panel.command` → http://localhost:8765): cada estación de la espiral es un agente; a la
derecha, quién trabaja ahora, cuánto lleva, recomendaciones y la actividad en tiempo real.*

---

## Cómo funciona: 15 estaciones, 14 agentes de IA

Cada video pasa por esta cadena. Los agentes de IA corren con **Claude Code** (tu suscripción de Claude, sin pagar API);
los pasos marcados como *local* no gastan tokens.

| # | Estación | Quién | Qué hace |
|---|----------|-------|----------|
| 1 | **Scout + Investigadores** | Scout (Haiku) · Investigador A y B · Juez (Sonnet) | El scout revisa cientos de señales (Google Trends, YouTube, Shorts virales de la semana, Wikipedia, efemérides). Los dos investigadores buscan en la web el video viral, desglosan su estrategia (tomas, tiempos, ganchos) y proponen una historia; se critican entre sí y el **juez** elige tema, formato de animación y música. |
| 2 | **Guionista** | Sonnet | Escribe NUESTRO guion por escenas (duración según la red: 60-90 s en Facebook, 110-170 s en los resúmenes de YouTube): gancho en los 2 primeros segundos, texto en pantalla y cierre en bucle. |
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
2. Desglosarlo para replicar su **estrategia**, no su contenido.
3. Escribir nuestro guion con datos verificados.
4. Elegir la animación que mejor le caiga entre todas las opciones.
5. Reglas fijas: duración según la red · una sola voz · personajes solo si hacen falta, variados, con escenarios variados · una miniatura por video.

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

---

## Novedades (diciembre de 2026)

**Nichos y calendario (desde el lunes 21 de diciembre)**

| Red | Qué publica | Hora |
|---|---|---|
| YouTube | 1 resumen de película o serie en español, con final y sin avisos de spoilers (110-170 s) | 8:00 |
| TikTok | el mismo resumen, en inglés (voz y textos) | — |
| Facebook | 2 videos de finanzas personales con tono profesional (sin jerga regional) + un post tipo meme por video | 9:00 y 11:00 (memes 10:00 y 12:00) |
| Instagram | los 3 videos en español del día (2 de finanzas + el resumen), con su historia si existe | 8:00, 9:00 y 11:00 |

**Producción**
- **Poca voz**: frases cortas con huecos de 2,5-3 s donde cuentan la animación, la música y los efectos.
- **Intro tráiler** (`scripts/intro_trailer.py`): gancho → ~5 s de cortes rápidos con el título y música épica → sigue el video.
- **Tomas 3D en Blender** (`trendverso/toma3d.py`) para las escenas clave, y animación con las skills de HyperFrames.
- **Referencia viral** (`trendverso/viral_ref.py`): baja el video viral que se replica y mide cortes y ritmo; solo acepta enlaces directos a un video.
- **Órdenes por red**: cada agente recibe el nicho y las reglas de su red (`marca/pipeline.md`).
- **Música** con licencia CC BY de Openverse; el crédito va en la descripción (`creditos_musica.txt`).

**Voz**
- **Pronunciación** en `marca/pronunciacion.txt` (por ejemplo «san → sán»); se corrigió el error que decía «número una» en vez de «número uno».
- **Re-grabar una frase** sin rehacer el video: `scripts/_regrabar_linea.py` + `scripts/parche_voz.py`.
- **Oído sobre el video final** (`scripts/_oido_video.py`): transcribe con Whisper y marca las palabras dudosas.

**Posts e imágenes**
- **Post de Facebook tipo meme** (`scripts/post_meme.py`): una imagen con un personaje del video, frase corta en primera persona («Yo cuando…»), situación universal y una invitación a etiquetar a alguien. La tarjeta de datos (`scripts/post_facebook.py`) se usa para las historias.

**Cola y panel**
- **Cola de temas** en `logs/temas/` (por orden de nombre), lanzada con `scripts/_Video con tema.command`. Si existe `logs/PAUSA`, no arranca nada; si un video falla, devuelve el tema a la cola y se detiene; si se acaba el límite del plan, espera 30 min y reintenta.
- **Parar el video en curso**: `scripts/_Parar video.command`.
- **Calendario** de lo programado en el panel: http://localhost:8765/calendario (`logs/calendario.json`).
- **Subir a GitHub** sin secretos: `scripts/_Subir a GitHub.command`.

## Instalación en Mac

Necesitas: una Mac, [Homebrew](https://brew.sh), una suscripción de Claude (para Claude Code) y, para la voz, una cuenta
de [ElevenLabs](https://elevenlabs.io).

```bash
git clone https://github.com/t0ji00/trendverso.git
cd trendverso
bash scripts/instalar.sh
```

El instalador pone ffmpeg, Node y Claude Code, crea el entorno de Python, instala Remotion, descarga la biblioteca de
estilos (solo texto y código, sin ejecutar instaladores de terceros) y crea tu `.env` a partir de `.env.example`.

Después:
1. Abre una Terminal, escribe `claude` e inicia sesión (`/login`) una vez.
2. Pon tus claves en `.env` (al menos `ELEVENLABS_API_KEY`; `YOUTUBE_API_KEY` es opcional pero mejora la búsqueda de virales).
   **Nunca subas `.env` a GitHub** (ya está en `.gitignore`).

## Instalación en Windows (con WSL2)

Trendverso está hecho y probado en Mac. En Windows funciona dentro de **WSL2**, un Linux (Ubuntu) que viene con
Windows 10 y 11, porque todos sus scripts son de Linux/Mac. El video, el panel y los agentes funcionan igual; lo
único que cambia es que los lanzadores de doble clic (`.command`) se reemplazan por un comando en la terminal.

**1. Instala WSL2 con Ubuntu.** Abre **PowerShell como administrador** y escribe:

```powershell
wsl --install -d Ubuntu
```

Reinicia la PC. Al abrir «Ubuntu» desde el menú Inicio por primera vez, te pide crear un usuario y una contraseña de Linux.

**2. Instala Node.js 22 (con nvm)**, dentro de la terminal de Ubuntu:

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
source ~/.bashrc
nvm install 22
```

**3. Descarga Trendverso e instálalo.** Clónalo dentro de la carpeta de Linux (`~`), no en `C:\`: dentro de Linux
Remotion y ffmpeg van varias veces más rápido.

```bash
cd ~
git clone https://github.com/t0ji00/trendverso.git
cd trendverso
bash scripts/instalar.sh
```

El instalador pone con `apt` ffmpeg, Python y las librerías que necesita el Chrome de Remotion (te pedirá tu contraseña
de Ubuntu), y después hace lo mismo que en la Mac: Claude Code, entornos de Python, Remotion, la biblioteca de estilos y
tu `.env`.

**4. Inicia sesión en Claude Code y pon tus claves:**

```bash
claude            # dentro, escribe /login; se abre el navegador de Windows
nano .env         # pon ELEVENLABS_API_KEY y, si quieres, YOUTUBE_API_KEY (Ctrl+O para guardar, Ctrl+X para salir)
```

**5. Úsalo:**

| En Mac (doble clic) | En Windows (terminal de Ubuntu, dentro de `~/trendverso`) |
|---|---|
| `Hacer video corto.command` | `.venv/bin/python -m trendverso --live --until review` |
| `Ver panel.command` | `.venv/bin/python scripts/panel.py` y abre http://localhost:8765 en tu navegador de Windows |
| `Retomar video.command` / `Rehacer video.command` | `bash "scripts/Retomar video.command"` / `bash "scripts/Rehacer video.command"` |

Los videos quedan en `~/trendverso/output/`. Para verlos desde Windows, escribe `explorer.exe output` en la terminal o
abre `\\wsl$\Ubuntu\home\<tu usuario>\trendverso\output` en el Explorador de archivos.

Consejos para Windows:
- Deja la PC enchufada y sin suspenderse mientras se hace el video (unos 50-60 min): Configuración → Sistema → Energía.
- Si Remotion dice que le faltan librerías del navegador, vuelve a correr `bash scripts/instalar.sh`.
- WSL usa por defecto la mitad de la RAM. Si los renders se cortan, crea `C:\Users\<tu usuario>\.wslconfig` con
  `[wsl2]` y `memory=8GB` en la línea de abajo, y reinicia WSL con `wsl --shutdown`.

## Uso

| Doble clic en `scripts/` | Qué hace |
|---|---|
| `Hacer video corto.command` | Hace el video del día de principio a fin (sin publicar). ~50-60 min. |
| `Ver panel.command` | Abre el panel en vivo de los agentes. |
| `Retomar video.command` | Retoma el último video desde el guion si algo se cortó. |
| `Rehacer video.command` | Vuelve a animar el último video sin rehacer guion ni voz. |
| `Hacer video largo.command` | Video largo de YouTube (horizontal). |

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
