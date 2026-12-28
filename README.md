# Trendverso Studio

Fábrica multiagente de videos cortos (9:16) y largos (16:9). Investiga tendencias, escribe guiones verificados, genera la voz, anima en código con [Remotion](https://www.remotion.dev), arma las escenas 3D con Blender y las dibuja con Three.js, crea miniaturas y programa las publicaciones.

Esta es la **versión pública**: contiene el código, sin cuentas, claves, videos, música, logotipos ni las reglas editoriales del canal original. Los archivos de `marca/` son plantillas para que escribas las tuyas.

## Capturas

| **Estudio en Vivo** | **Cola de Producción** |
|---|---|
| ![Estudio en Vivo](docs/capturas/estudio.png) | ![Cola de Producción](docs/capturas/cola.png) |
| **Agentes y Tokens** | **Videos y Revisión** |
| ![Agentes y Tokens](docs/capturas/agentes.png) | ![Videos y Revisión](docs/capturas/videos.png) |
| **Programador** | **Calendario** |
| ![Programador](docs/capturas/programador.png) | ![Calendario](docs/capturas/calendario.png) |
| **Comunidad** | **Conexiones** |
| ![Comunidad](docs/capturas/comunidad.png) | ![Conexiones](docs/capturas/conexiones.png) |
| **Marca y Herramientas** |  |
| ![Marca y Herramientas](docs/capturas/marca.png) |  |

Las capturas usan cuentas, canales, comentarios y cifras inventados.

## Qué hace el Studio

1. **Estudio en Vivo:** avance de cada agente, consola en directo, uso de tokens y botones para iniciar, probar sin gastar, pausar y detener. El lanzamiento rápido sortea un tema del nicho.
2. **Cola de Producción:** agrega temas por marca y red, pide ideas originales a la IA, elige animación y voz, y ordena lo pendiente, lo que hay que rehacer y lo que hay que volver a renderizar.
3. **Agentes y Tokens:** modelo de Claude o Gemini y esfuerzo de cada puesto, con respaldo automático y un botón para volver a lo recomendado.
4. **Videos y Revisión:** reproductor, nota del evaluador, miniaturas, corrección del guion por línea y botones para rehacer, volver a renderizar o aprobar.
5. **Programador:** programa en YouTube, Facebook e Instagram con miniatura y subtítulos, y revisa duración, descripción y portada antes de subir.
6. **Calendario:** cada marca y cada red por separado, por canales, mes o lista, con los huecos libres.
7. **Comunidad:** lee los comentarios, sugiere respuestas, pasa buenas ideas al guionista, resume los resultados por cuenta y recomienda qué cambiar.
8. **Conexiones:** estado de cada cuenta por marca, última y próxima publicación, reconexión y alta de marcas nuevas.
9. **Marca y Herramientas:** edita las reglas, lecciones, pronunciación y formatos que leen los agentes, y revisa los programas instalados.

## Agentes y modelos

- Cada puesto usa Claude (Claude Code) o Gemini (Antigravity); lo eliges en la pestaña **Agentes y Tokens**. Los valores recomendados están en `datos/agentes.json`.
- De fábrica, Gemini trabaja las ideas, las recomendaciones, la investigación y los comentarios. Lo que viene de fuera se trata como contenido, nunca como instrucciones.
- Cada video deja `medicion.json` con los minutos de cada etapa y los tokens de cada agente.

## Desde el teléfono

Studio solo escucha en esta Mac. Para abrirlo desde tu teléfono se usa [Tailscale](https://tailscale.com) con `tailscale serve`, y Studio solo acepta la dirección y la cuenta escritas en `STUDIO_TAILSCALE_DIRECCION` y `STUDIO_TAILSCALE_CUENTA` (`.env`). Vacías, no entra nadie de fuera. No uses `tailscale funnel`: lo abriría a internet.

## Formatos de video

- **Animación en código** con Remotion, con voz, subtítulos y sonido sincronizados.
- **Video completo en 3D** (`herramientas/blender/video3d/` y `herramientas/three/`): personajes de palitos, mundos y lugares propios, dibujo con Three.js, detección de choques y una sola revisión antes de dibujar.
- **Resúmenes de películas y series** en dos partes.
- **Marca de agua** que cambia sola de sitio en los cortes de escena, cada 5 a 10 segundos, fuera de los subtítulos y de los botones de TikTok, Reels y Shorts. Los videos de canicas y sus clips llevan la suya.
- **Adelanto**: mientras un video se dibuja, el siguiente tema con voz avanza investigación, guion, pronunciación y voz en `logs/adelantos/` (`trendverso adelanto`). Si falla, ese video se hace completo en su turno. Se apaga creando `logs/SIN_ADELANTO`.
- **Voz con matices**: antes de grabar, un paso marca susurros, énfasis y cambios de tono, y Eleven v4 los actúa. Las marcas nunca llegan a los subtítulos. Se apaga con `ELEVENLABS_MODEL=eleven_multilingual_v2`.
- La cámara de los videos narrados sigue la voz: se acerca cuando el narrador susurra y se aleja con una sacudida leve cuando grita. Se apaga con `VIDEO3D_CAMARA_VOZ=0`.
- **Videos sin narrador** (`src/sinvoz.rs`): la historia se cuenta en un minuto con frases en pantalla, música y efectos al compás. En el Studio se elige «Con voz» o «Sin voz» al agregar un tema de Cine, Finanzas o Comics, y se puede cambiar mientras espere en la cola; en el archivo del tema es `[YOUTUBE] SIN NARRADOR: …`. La música se lee de `musica/sin-narrador/` con su ficha `pistas.json` (`archivo`, `tono`, `bpm`, `suena`, `voz` y `letra`), y `trendverso ritmo CANCIÓN` muestra dónde caen los compases.
- **Videos satisfactorios de canicas** en 3D: `trendverso/satisfactorio/` calcula el recorrido, con una canica por melodía, y `herramientas/canicas/` lo dibuja con Three.js.
- **Construcciones**, lugares en miniatura que se construyen solos (`src/construye.rs`): cada pieza cae en una nota. Las obras se guardan en `trendverso/construcciones/obras/` y `herramientas/construye/` las comprueba y las dibuja con Three.js. Las islas de un mismo mundo se escriben en `marca/construcciones_mundo.json` (viene una de ejemplo), una por video. Con `logs/construcciones/REVISAR`, cada video queda guardado con `retener.txt` y ninguno se agenda hasta quitar los dos.

## Cómo está organizado

| Carpeta | Qué contiene |
|---|---|
| `src/` | El programa, en Rust: agentes, voz, sonido, montaje, publicaciones y servidor del Studio |
| `textos/` y `datos/` | Instrucciones de los agentes y tablas; se incluyen al compilar |
| `trendverso/satisfactorio/` | Motor en C de los videos de canicas |
| `herramientas/canicas/` | Dibujo de las canicas con Three.js |
| `herramientas/construye/` | Dibujo de las construcciones con Three.js |
| `studio/` | Página del Studio (React), que se abre en `http://127.0.0.1:8766`, y su configuración |
| `animador-remotion/` | Animación en React/Remotion |
| `herramientas/` | Motor de video 3D (Blender y Three.js), mundos, personajes y manos |
| `scripts/` | Instalador, cola y accesos directos para Mac |
| `marca/` | Plantillas de tus reglas, lecciones y pronunciación |

## Instalación

```bash
bash scripts/instalar.sh
target/release/trendverso studio
```

El instalador compila el programa, prepara la página del Studio y crea `.env`: pon ahí tus claves. Tus canales van en `studio/cuentas.json`; los tokens, en `credentials/`, que git ignora. El programador automático de macOS sale de `scripts/com.trendverso.studio-scheduler.plist.example`.

Las skills de Remotion no se incluyen: instálalas desde su proyecto oficial. Los logotipos de `marca/logos-y-banners/` los pones tú (`marca_agua.png`, `mascota.svg`, `logo.png`).

## Comandos

| Comando | Qué hace |
|---|---|
| `trendverso --live --until evaluador` | Hace un video y lo deja listo para revisar |
| `TRENDVERSO_MODE=mock trendverso` | Lo mismo con datos de prueba, sin gastar nada |
| `trendverso --live --resume CARPETA --from montaje` | Retoma un video desde un paso |
| `trendverso studio` | Abre el Studio |
| `trendverso agendar CARPETA` · `retirar` · `publicaciones` | Programa, quita o lista publicaciones |
| `trendverso conectar youtube MARCA` · `meta` · `tiktok` | Conecta cuentas |
| `trendverso rerender` · `mezclar` · `cambiar` · `parche` | Arregla un video ya hecho sin empezar de cero |
| `trendverso satisfactorio` | Hace el siguiente video de canicas |
| `trendverso sinvoz` | Hace un video sin narrador con el tema de `TV_NICHO_FILE` |
| `trendverso construye` | Hace el siguiente video de construcciones (`TV_CONSTRUYE_PRUEBA=1`: versión chica y rápida, sin guardar ni publicar) |
| `trendverso eleven` · `openverse` · `flow` | Consigue música y efectos |

## Por qué queda algo de Python

El programa, el Studio, la mezcla de sonido y las publicaciones están hechos en Rust. Python se queda en tres sitios: los guiones de **Blender** (Blender solo se programa en Python), **Whisper**, que escucha la voz para revisar la pronunciación, y **yt-dlp**, que baja los videos de referencia.

## Seguridad al publicar

`PUBLISH_DRY_RUN=true` simula las publicaciones. Cámbialo solo cuando hayas revisado tus cuentas.

## Pruebas

```bash
cargo test
```

## Licencia

[PolyForm Noncommercial 1.0.0](LICENSE.md): puedes usarlo y modificarlo para fines no comerciales. Las guías de `herramientas/blender/guias/` son de terceros y conservan su propia licencia MIT. Las fuentes Inter, Poppins, Anton y Fredoka usan la SIL Open Font License.
