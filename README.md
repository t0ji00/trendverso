# Trendverso Studio

Fábrica multiagente de videos cortos (9:16) y largos (16:9). Investiga tendencias, escribe guiones verificados, genera la voz, anima en código con [Remotion](https://www.remotion.dev), produce tomas 3D con Blender, crea miniaturas y programa las publicaciones.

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
3. **Agentes y Tokens:** proveedor, modelo y esfuerzo de cada rol, con respaldo automático si uno llega a su límite.
4. **Videos y Revisión:** reproductor, nota del evaluador, miniaturas, corrección del guion por línea y botones para rehacer, volver a renderizar o aprobar.
5. **Programador:** programa en YouTube, Facebook e Instagram con miniatura y subtítulos, y revisa duración, descripción y portada antes de subir.
6. **Calendario:** cada marca y cada red por separado, por canales, mes o lista, con los huecos libres.
7. **Comunidad:** lee los comentarios, sugiere respuestas, pasa buenas ideas al guionista, resume los resultados por cuenta y recomienda qué cambiar.
8. **Conexiones:** estado de cada cuenta por marca, última y próxima publicación, reconexión y alta de marcas nuevas.
9. **Marca y Herramientas:** edita las reglas, lecciones, pronunciación y formatos que leen los agentes, y revisa los programas instalados y el servidor MCP.

## Formatos de video

- **Animación en código** con Remotion, con voz, subtítulos y sonido sincronizados.
- **Video completo en 3D** con Blender (`herramientas/blender/video3d/`): personajes de palitos, mundos y lugares propios, movimientos y un revisor cuadro a cuadro.
- **Resúmenes de películas y series** en dos partes.
- **Videos satisfactorios de canicas** en 3D (`trendverso/satisfactorio/`).

## Cómo está organizado

| Carpeta | Qué contiene |
|---|---|
| `trendverso/` | Pipeline y agentes: investigador, productor, guionista, corrector, editor, miniatura y evaluador |
| `studio/` | Panel web (FastAPI + React) en `http://127.0.0.1:8766` y servidor MCP |
| `animador-remotion/` | Animación en React/Remotion |
| `herramientas/` | Motor de video 3D en Blender, mundos, personajes y manos |
| `scripts/` | Instalador, cola, sonido, voz y publicación |
| `marca/` | Plantillas de tus reglas, lecciones y pronunciación |
| `tests/` | Pruebas |

## Instalación

```bash
bash scripts/instalar.sh
.venv/bin/pip install fastapi "uvicorn[standard]" python-multipart pillow httpx pytest
npm --prefix studio/web install && npm --prefix studio/web run build
.venv/bin/python studio/server.py
```

Copia `.env.example` a `.env` y pon tus claves. Tus canales van en `studio/cuentas.json`; los tokens, en `credentials/`, que git ignora. El programador automático de macOS sale de `scripts/com.trendverso.studio-scheduler.plist.example`.

Las skills de Remotion no se incluyen: instálalas desde su proyecto oficial. Los logotipos de `marca/logos-y-banners/` los pones tú (`marca_agua.png`, `mascota.svg`, `logo.png`).

## Seguridad al publicar

`PUBLISH_DRY_RUN=true` simula las publicaciones. Cámbialo solo cuando hayas revisado tus cuentas.

## Pruebas

```bash
.venv/bin/python -m pytest tests
```

Tres pruebas de `tests/test_pipeline.py` corresponden a una versión anterior del pipeline y hoy fallan.

## Licencia

[PolyForm Noncommercial 1.0.0](LICENSE.md): puedes usarlo y modificarlo para fines no comerciales. Las guías de `herramientas/blender/guias/` son de terceros y conservan su propia licencia MIT. Las fuentes Inter, Poppins, Anton y Fredoka usan la SIL Open Font License.
