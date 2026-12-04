"""Animador libre (3 dic 2026): Claude Code dibuja el video ENTERO en código siguiendo la animación que eligió el juez
(formatos 1-5 de marca/formatos o un estilo de la biblioteca herramientas/animacion: «lemo:<estilo>», «mg:<estilo>»).

Cómo funciona:
1. Prepara en animador-remotion/public/runs/<slug>/ el plan (frases, palabras con tiempos, escenas, duración) y el audio.
2. Copia la guía del estilo a animador-remotion/libre_ref/<slug>/ (para que el agente la lea).
3. Lanza Claude Code como agente dentro de animador-remotion/ con permisos limitados (leer/escribir archivos y SOLO
   `npx tsc` / `npx remotion still` en la terminal). El agente escribe src/libre/Actual.tsx, renderiza cuadros de prueba,
   los mira y corrige.
4. Renderiza la composición «Libre», hace la hoja de contacto, la miniatura y la marca de agua.
5. Siempre deja src/libre/Actual.tsx como estaba (plantilla vacía), para que un error nunca rompa el kit.
Si algo falla, visual_creator vuelve al kit (formato 6).
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

from .config import ROOT, Settings
from .models import RunContext

log = logging.getLogger("trendverso.libre")
KIT = ROOT / "animador-remotion"
ACTUAL = KIT / "src" / "libre" / "Actual.tsx"
PLANTILLA = '''// Plantilla vacía del animador libre. El agente la reemplaza en cada video y el pipeline la restaura al terminar.
import React from "react";
import { AbsoluteFill } from "remotion";
export const Libre: React.FC<{ plan: any }> = () => <AbsoluteFill style={{ background: "#000" }} />;
'''
FORMATOS = {"como_funciona": "1 - Como funciona", "mapa": "2 - Mapas", "fisica": "3 - Fisica",
            "chat": "4 - Chat de personajes", "historia_dibujada": "5 - Historia dibujada"}


def animacion_elegida(ctx: RunContext) -> str:
    """La animación que eligió el juez (o ANIMACION=… para forzarla)."""
    forzada = os.getenv("ANIMACION", "").strip()
    if forzada:
        return forzada
    resumen = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
    m = re.search(r"Formato de animación sugerido:\s*([^\n]+)", resumen)
    return (m.group(1).strip().strip("«»\"' .") if m else "kit") or "kit"


def _guia(anim: str, destino: Path) -> list[str]:
    """Copia la guía del estilo (y su código de referencia) a destino. Devuelve los archivos copiados."""
    destino.mkdir(parents=True, exist_ok=True)
    fuentes: list[Path] = []
    if anim.startswith("lemo:"):
        base = ROOT / "herramientas" / "animacion" / "lemo-opuscar"
        slug = anim.split(":", 1)[1].strip()
        st = base / "styles" / slug
        if not (st / "STYLE.md").exists():
            raise FileNotFoundError(f"No existe el estilo lemo «{slug}»")
        fuentes += [st / "STYLE.md"] + [base / n for n in ("DIRECTOR.md", "TECHNIQUE.md") if (base / n).exists()]
    elif anim.startswith("mg:"):
        base = ROOT / "herramientas" / "animacion" / "mg-styles-15" / "prompts"
        nombre = anim.split(":", 1)[1].strip().lower()
        hits = [p for p in sorted(base.glob("*.md")) if nombre in p.stem.lower()]
        if not hits:
            raise FileNotFoundError(f"No existe el estilo mg «{nombre}»")
        fuentes.append(hits[0])
    elif anim in FORMATOS:
        carpeta = ROOT / "marca" / "formatos" / FORMATOS[anim]
        fuentes.append(carpeta / "REGLAS.md")
        fuentes += sorted((carpeta / "codigo").glob("*.tsx"))
    else:
        raise ValueError(f"Animación desconocida: {anim}")
    copiados = []
    for f in fuentes:
        if f.exists():
            shutil.copy(f, destino / f.name)
            copiados.append(f.name)
    return copiados


def _plan(ctx: RunContext, slug: str, pub: Path) -> dict:
    t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
    pal = [{"w": w["w"], "t0": round(float(w["t0"]), 3), "t1": round(float(w["t1"]), 3)} for w in t.get("words", [])]
    from .media import duration as _d
    dur = round(max(float(t.get("duration") or 0), _d(ctx.run_dir / "audio" / "mix.wav"),
                    (pal[-1]["t1"] + 1.2) if pal else 0), 2)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ctx.run_dir / "audio" / "mix.wav"), "-b:a", "192k",
                    str(pub / "mix.mp3")], check=True)
    story = ctx.story
    plan = {"duracion": dur, "audio": f"runs/{slug}/mix.mp3", "titulo": story.title, "gancho": story.hook,
            "lineas": [{"escena": l["scene"], "t0": l["start"], "t1": l["end"], "texto": l["text"]} for l in t.get("lines", [])],
            "escenas": [{"indice": s["index"], "t0": s["start"], "t1": s["end"],
                         "texto_en_pantalla": next((sc.on_screen_text for sc in story.scenes if sc.index == s["index"]), "")}
                        for s in t.get("scenes", [])],
            "palabras": pal}
    (pub / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    return plan


def _encargo(anim: str, guias: list[str], slug: str, plan: dict) -> str:
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    fr = [int(plan["duracion"] * 30 * k) for k in (0.03, 0.18, 0.35, 0.5, 0.68, 0.85, 0.97)]
    return f"""Eres el animador de Trendverso. Vas a dibujar UN video vertical completo, todo en código, en el estilo «{anim}».

ARCHIVOS:
- Guía del estilo (léela COMPLETA antes de escribir código): {', '.join('libre_ref/' + slug + '/' + g for g in guias)}
- Plan del video: public/runs/{slug}/plan.json → duracion (s), audio, titulo, gancho, lineas (texto y tiempos de cada frase),
  escenas (con texto_en_pantalla) y palabras (cada palabra con t0/t1 en segundos).
- Fuentes disponibles: public/fonts/ (cárgalas con FontFace + staticFile).

TU TAREA: escribe src/libre/Actual.tsx (puedes crear más archivos dentro de src/libre/) que exporte
`export const Libre: React.FC<{{ plan: any }}>` para Remotion (useCurrentFrame, AbsoluteFill, Audio, staticFile, delayRender
para las fuentes). Ya existe la composición «Libre» (1080x1920, 30 fps, duración = plan.duracion) que le pasa el plan.

REGLAS:
1. Sigue el estilo de la guía (paleta, trazo, texturas, tipo de movimiento, transiciones), adaptado a vertical 1080x1920.
2. Incluye <Audio src={{staticFile(plan.audio)}} />. La imagen va sincronizada con la voz: cada frase (plan.lineas) tiene
   su imagen; las palabras clave aparecen cuando se dicen (plan.palabras).
3. Algo cambia cada 2-3 s; la cámara nunca está quieta; transición en cada cambio de escena; arranca con acción en el cuadro 0.
4. Subtítulos de 1-3 palabras (de plan.palabras, tal como están escritas) en amarillo con borde oscuro, grandes, en la franja
   y 1400-1650, sin tapar lo importante.
5. Personajes SOLO si la historia los necesita, variados (edad, piel, ropa) y en el estilo de la guía; escenarios variados.
6. Todo dibujado en código (SVG/Canvas 2D/CSS). Sin imágenes ni fuentes de internet, sin WebGL. Nada de Clawd, logos,
   marcas, personajes con derechos (Marvel, etc.) ni caras de personas reales.
7. Determinista: todo depende del número de cuadro (si usas azar, con semilla). Que cada cuadro se dibuje rápido.
8. Solo puedes tocar archivos dentro de src/libre/. No modifiques nada más.

COMPRUEBA TU TRABAJO (obligatorio):
- `npx tsc --noEmit -p .` sin errores.
- Renderiza cuadros de prueba y MÍRALOS (léelos con Read): para cada F en {fr}:
  `npx remotion still src/index.ts Libre out/libre_{slug}_F.png --frame=F --props='{props}'`
  Revisa: que el estilo se note, que nada quede cortado ni encimado, que el subtítulo se lea, que no haya cuadros vacíos.
  Subtítulos: máximo 3 palabras por grupo y el ancho del texto nunca pasa de 820 px, con 130 px de margen a cada lado
  (tamaño de letra según el largo: fontSize = min(120, 820/(letras*0.64))). Comprueba en los cuadros de prueba que ningún subtítulo toque el borde.
  Deja libre la franja de abajo (y > 1450) para los subtítulos: ningún cartel o fecha ahí. Deja libre la esquina de arriba a la derecha
  (x > 640, y < 200): ahí va la marca de agua. Los textos dentro de carteles deben caber en su cartel.
  Datos: cifras estimadas se rotulan como estimadas; no llames a personas reales con insultos (usa «desmentido», «falso», etc.).
- Corrige y vuelve a comprobar hasta que se vea bien (máximo 4 rondas).
Al final responde en 2-3 líneas qué hiciste."""


def _agente(settings: Settings, encargo: str) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("No encuentro el comando `claude`.")
    permitidas = ("Read,Write,Edit,Glob,Grep,Bash(npx tsc:*),Bash(npx remotion still:*),Bash(ls:*),Bash(mkdir:*)")
    cmd = [exe, "-p", encargo, "--output-format", "json", "--model", settings.claude_code_model, "--effort", "high",
           "--tools", "Read,Write,Edit,Glob,Grep,Bash", "--allowedTools", permitidas,
           "--strict-mcp-config", "--no-session-persistence"]
    r = subprocess.run(cmd, cwd=KIT, capture_output=True, text=True, timeout=int(os.getenv("LIBRE_TIMEOUT", "3600")))
    try:
        return str(json.loads(r.stdout).get("result", ""))[:600]
    except Exception:
        return (r.stdout or r.stderr)[-600:]


def render(ctx: RunContext, settings: Settings) -> Path:
    anim = animacion_elegida(ctx)
    if anim in ("", "kit"):
        raise ValueError("kit")
    slug = ctx.run_dir.name[:40]
    pub = KIT / "public" / "runs" / slug
    pub.mkdir(parents=True, exist_ok=True)
    ref = KIT / "libre_ref" / slug
    guias = _guia(anim, ref)
    plan = _plan(ctx, slug, pub)
    log.info("Animador libre: estilo «%s» (%s); %.1f s. El agente dibuja y revisa (puede tardar 20-40 min)…",
             anim, ", ".join(guias), plan["duracion"])
    ACTUAL.parent.mkdir(parents=True, exist_ok=True)
    respaldo = ACTUAL.read_text(encoding="utf-8") if ACTUAL.exists() else PLANTILLA
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    out = ctx.run_dir / "video.mp4"
    try:
        resumen = _agente(settings, _encargo(anim, guias, slug, plan))
        log.info("Agente: %s", resumen.replace("\n", " ")[:300])
        (ctx.run_dir / "libre_Actual.tsx").write_text(ACTUAL.read_text(encoding="utf-8"), encoding="utf-8")  # copia
        try:  # guarda también los archivos auxiliares que escribió el agente (escenas, subtítulos…)
            dst = ctx.run_dir / "libre_src"; dst.mkdir(exist_ok=True)
            for f in ACTUAL.parent.glob("*.ts*"):
                shutil.copy(f, dst / f.name)
        except Exception:
            pass
        tmp = KIT / "out" / f"{slug}_libre.mp4"
        tmp.parent.mkdir(exist_ok=True)
        props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
        for conc in ("3", "1"):
            r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Libre", str(tmp), f"--props={props}",
                                f"--concurrency={conc}", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=5400)
            (ctx.run_dir / "libre_render.log").write_text((r.stdout or "")[-20000:] + "\n--- stderr ---\n" + (r.stderr or "")[-20000:])
            if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 100000:
                break
        else:
            raise RuntimeError(f"Render libre falló: {(r.stderr or r.stdout)[-300:]}")
        shutil.move(str(tmp), str(out))
    finally:
        ACTUAL.write_text(PLANTILLA if "plantilla vacía" in respaldo.lower() else respaldo, encoding="utf-8")
    (ctx.run_dir / "animacion.txt").write_text(anim + "\n", encoding="utf-8")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", "fps=1/4,scale=216:384,tile=8x3",
                        "-frames:v", "1", str(ctx.run_dir / "hoja_contacto.jpg")], check=True)
    except Exception:
        pass
    try:
        from .kit import miniaturas
        miniaturas(ctx, settings, {"titulo": ctx.story.title, "reparto": {}}, npx)
    except Exception as e:
        log.warning("Miniatura: %s", e)
    try:
        from .lemo import watermark
        watermark(ctx, out)
    except Exception as e:
        log.warning("Marca de agua: %s", e)
    return out
