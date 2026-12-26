# Trendverso Studio

Fábrica multiagente de videos cortos (9:16) y largos (16:9). Investiga tendencias, escribe guiones verificados, genera la voz, anima en código con [Remotion](https://www.remotion.dev), produce tomas 3D con Blender, crea miniaturas y programa las publicaciones.

Esta es la **versión pública**: contiene el código, sin cuentas, claves, videos, música, logotipos ni las reglas editoriales del canal original. Los archivos de `marca/` son plantillas para que escribas las tuyas.

## Cómo está organizado

| Carpeta | Qué contiene |
|---|---|
| `trendverso/` | Pipeline y agentes: investigador, productor, guionista, corrector, editor, miniatura y evaluador |
| `studio/` | Panel web (FastAPI + React) en `http://127.0.0.1:8766` y servidor MCP |
| `animador-remotion/` | Animación en React/Remotion |
| `herramientas/` | Ayudas para Blender y manos en 3D |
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
