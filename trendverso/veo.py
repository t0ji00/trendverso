"""Tomas de video con Google (Gemini Omni / Veo) dentro de cada video (18 dic 2026, el autor: modo mixto).

Se llama después de las tomas 3D de Blender y ANTES de que el animador escriba el código, así el video sale con
las tomas nuevas sin re-render.

- Siempre: por cada toma 3D deja en output/<video>/veo/ la referencia (primer cuadro limpio, 1080x1920) y un prompt
  en inglés listo para pegar en Flow o en la app de Gemini (veo/prompts.md y veo/pendientes.json). El agente
  «veo_director» escribe los prompts (una acción, un movimiento de cámara, sin texto ni objetos nuevos).
- GOOGLE_VEO=auto: además genera los clips por API (tope VEO_MAX_DIA), los revisa el «revisor_visual» y, si pasan,
  reemplazan a la toma de Blender (la de Blender queda como toma3d_N.blender.mp4).
- GOOGLE_VEO=auto y GOOGLE_IMAGENES=auto: puede sumar UNA toma extra en una escena fuerte sin 3D: primero una imagen
  con Nano Banana en el mismo estilo de las tomas 3D y luego el video. Va al animador como una toma más.
- Si algo falla, el video sigue con las tomas de Blender (nunca se detiene la cola por Google).
- Manual: el clip que generes a mano se sube desde el Studio (Videos → Subir clip Veo) o con scripts/veo_montar.py.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

from . import google_media as gm

log = logging.getLogger("trendverso.veo")

REGLAS_PROMPT = (
    "Each prompt animates the attached image (its first frame). Write it in English with: 'Animate this exact image. "
    "Same 3D toy-like style, same colors, lighting and composition. Vertical 9:16.' then ONE clear action that matches "
    "what the narration says in that moment, ONE camera move, and the rule line: 'Keep every existing object exactly as "
    "it is. No sparkles, no magic particles, no glitter, no text, no letters, no logos, no real people, no new objects "
    "except the ones in the action. Smooth natural motion, no morphing, no cuts. No dialogue, no music.' "
    "Never ask for real people, celebrities, brands, logos or copyrighted characters."
)

ESQUEMA = {
    "type": "object",
    "properties": {
        "tomas": {"type": "array", "items": {"type": "object", "properties": {
            "toma": {"type": "integer"},
            "prompt": {"type": "string"},
            "accion_es": {"type": "string"}},
            "required": ["toma", "prompt", "accion_es"]}},
        "extra": {"type": "object", "properties": {
            "usar": {"type": "boolean"},
            "escena": {"type": "integer"},
            "t0": {"type": "number"},
            "t1": {"type": "number"},
            "imagen_prompt": {"type": "string"},
            "video_prompt": {"type": "string"},
            "descripcion": {"type": "string"}},
            "required": ["usar"]},
    },
    "required": ["tomas", "extra"],
}

REVISION = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}, "problemas": {"type": "string"}},
    "required": ["ok", "problemas"],
}


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _dur(f: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def adaptar(clip: Path, destino: Path, dur: float, *, w: int = 1080, h: int = 1920, fps: str = "30") -> None:
    """Deja el clip igual que una toma 3D: mismo largo, fps y tamaño, sin audio y con el color un poco más vivo."""
    vf = (f"fps={fps},scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=increase,crop={w}:{h},"
          "unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.06")
    dc = _dur(clip)
    if dc and dc < dur:
        vf += f",tpad=stop_mode=clone:stop_duration={dur - dc + 0.1:.2f}"
    _ff("-i", str(clip), "-t", f"{dur:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destino))


def _hoja(clip: Path, out: Path) -> Path:
    _ff("-i", str(clip), "-vf", "fps=6/{:.2f},scale=270:480,tile=6x1".format(max(_dur(clip), 1.0)),
        "-frames:v", "1", str(out))
    return out


def _revisar(settings, clip: Path, referencia: Path, que: str) -> tuple[bool, str]:
    from .llm import ask_json

    hoja = _hoja(clip, clip.with_suffix(".hoja.jpg"))
    try:
        r = ask_json(settings, role="revisor_visual", effort="medium", tools="Read",
                     system="Eres el control de calidad de Trendverso. Revisas clips generados por IA antes de usarlos.",
                     prompt=(f"Abre con Read estas dos imágenes: la referencia {referencia} (primer cuadro esperado) y la hoja "
                             f"de 6 cuadros del clip {hoja}. El clip debía mostrar: {que}.\n"
                             "Responde ok=false si ves: manos, caras o cuerpos deformes; objetos que se derriten o "
                             "cambian de forma; texto o letras; logos; personas reales; objetos nuevos que no se pidieron; "
                             "un estilo distinto al de la referencia; parpadeos o cortes. Si está bien, ok=true. "
                             "En «problemas» explica en una frase en español."),
                     schema=REVISION)
        return bool(r.get("ok")), str(r.get("problemas", ""))[:300]
    except Exception as e:   # si la revisión falla, no se usa el clip (mejor la toma de Blender que un clip sin revisar)
        return False, f"no se pudo revisar: {str(e)[:150]}"


def _prompts(settings, ctx, hechas: list[dict], extra_ok: bool) -> dict:
    from .llm import ask_json

    escenas = []
    try:
        t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
        story = getattr(ctx, "story", None)
        for sc, s in zip(t.get("scenes", []), getattr(story, "scenes", []) or []):
            escenas.append({"escena": sc.get("index"), "inicio": sc.get("start"), "fin": sc.get("end"),
                            "voz": " ".join(l.text for l in s.lines)[:240]})
    except Exception:
        pass
    tomas = [{"toma": i, "escena": h.get("escena"), "t0": h["t0"], "t1": h["t1"], "descripcion": h.get("descripcion", "")}
             for i, h in enumerate(hechas, 1)]
    return ask_json(
        settings, role="veo_director", effort="medium",
        system="Eres el director de tomas de video con IA de Trendverso (Shorts animados en español, estilo 3D de juguete).",
        prompt=json.dumps({
            "tarea": ("1) Para cada toma 3D escribe el prompt de video. La imagen de partida es el PRIMER cuadro de esa "
                      "toma; la acción debe pasar al ritmo de la voz de esa escena. " + REGLAS_PROMPT +
                      (" 2) Si hay una escena fuerte (el gancho o el giro) SIN toma 3D, de 4 a 8 s, propón UNA toma extra: "
                       "escena, t0 y t1 (segundos absolutos dentro de esa escena), imagen_prompt (en inglés: la imagen de "
                       "partida en el mismo estilo 3D de juguete de la referencia, vertical, sin texto, sin personas reales "
                       "ni personajes con derechos) y video_prompt con las mismas reglas. Si no hay una clara, usar=false."
                       if extra_ok else " 2) No propongas toma extra: extra.usar=false.")),
            "titulo": getattr(getattr(ctx, "story", None), "title", ""),
            "tomas_3d": tomas,
            "escenas": escenas,
        }, ensure_ascii=False),
        schema=ESQUEMA)


def integrar(ctx, settings, slug: str, pub: Path, hechas: list[dict]) -> list[dict]:
    """Devuelve la lista de tomas para el animador (las 3D, con las de Blender cambiadas por Veo si pasaron, + la extra)."""
    if gm.modo("veo") == "off" or not hechas:
        return hechas
    d = ctx.run_dir / "veo"
    d.mkdir(exist_ok=True)
    auto = gm.modo("veo") == "auto"
    extra_ok = auto and gm.modo("imagen") == "auto" and os.getenv("VEO_TOMA_EXTRA", "1") not in ("0", "no")
    for i, h in enumerate(hechas, 1):
        src = pub / Path(h["src"]).name
        if src.exists():
            _ff("-i", str(src), "-frames:v", "1", str(d / f"referencia_{i}.png"))
    try:
        plan = _prompts(settings, ctx, hechas, extra_ok)
    except Exception as e:
        log.warning("Veo: no pude escribir los prompts (%s); sigo con las tomas de Blender.", str(e)[:200])
        return hechas
    por_toma = {int(p["toma"]): p for p in plan.get("tomas", [])}

    md = [f"# Tomas para Veo: {ctx.run_dir.name}\n",
          "Flow o app de Gemini → Video, formato 9:16, adjunta la referencia y pega el prompt.",
          "Después sube el clip en el Studio (Videos → Subir clip Veo) o usa scripts/veo_montar.py.\n"]
    pendientes = []
    for i, h in enumerate(hechas, 1):
        p = por_toma.get(i)
        if not p:
            continue
        md += [f"## Toma {i} · escena {h.get('escena')} · {h['t0']:.1f}–{h['t1']:.1f} s ({h['t1'] - h['t0']:.1f} s)\n",
               f"Imagen: `referencia_{i}.png`  ·  Qué debe pasar: {p.get('accion_es', '')}\n", "```", p["prompt"], "```\n"]
        pendientes.append({"toma": i, "referencia": f"referencia_{i}.png", "prompt": p["prompt"],
                           "t0": h["t0"], "t1": h["t1"], "estado": "pendiente"})
    (d / "prompts.md").write_text("\n".join(md), encoding="utf-8")

    if not auto:
        (d / "pendientes.json").write_text(json.dumps(pendientes, ensure_ascii=False, indent=1), encoding="utf-8")
        log.info("Veo (manual): %d referencias y prompts listos en veo/prompts.md.", len(pendientes))
        return hechas

    usar = int(os.getenv("VEO_MAX_TOMAS", "2"))
    for item in pendientes[:usar]:
        i, h = item["toma"], hechas[item["toma"] - 1]
        if gm.quedan_hoy("veo") <= 0:
            item["estado"] = "tope diario"
            break
        clip = d / f"veo_toma{i}.mp4"
        try:
            gm.generar_video(d / item["referencia"], item["prompt"], clip)
            ok, prob = _revisar(settings, clip, d / item["referencia"], por_toma[i].get("accion_es", ""))
            if not ok:
                item["estado"] = f"rechazado: {prob}"
                log.info("Veo: toma %d rechazada por el revisor (%s); queda la de Blender.", i, prob)
                continue
            dst = pub / Path(h["src"]).name
            resp = dst.with_name(dst.stem + ".blender.mp4")
            if not resp.exists():
                shutil.copy(dst, resp)
            adaptar(clip, dst, h["t1"] - h["t0"])
            shutil.copy(dst, ctx.run_dir / "toma3d" / dst.name) if (ctx.run_dir / "toma3d").is_dir() else None
            h["descripcion"] = (h.get("descripcion", "") + " [clip de video IA en lugar de Blender]").strip()
            item["estado"] = "usado"
            log.info("Veo: toma %d reemplazada por el clip de Google.", i)
        except Exception as e:
            item["estado"] = f"error: {str(e)[:150]}"
            log.warning("Veo: toma %d falló (%s); queda la de Blender.", i, str(e)[:200])

    ex = plan.get("extra") or {}
    if extra_ok and ex.get("usar") and ex.get("imagen_prompt") and ex.get("video_prompt"):
        try:
            t0, t1 = float(ex["t0"]), float(ex["t1"])
            if not (3.5 <= t1 - t0 <= 8.5):
                raise ValueError(f"duración fuera de rango ({t1 - t0:.1f} s)")
            if any(not (t1 <= hh["t0"] or t0 >= hh["t1"]) for hh in hechas):
                raise ValueError("se cruza con una toma 3D")
            ref_estilo = d / "referencia_1.png"
            img = gm.generar_imagen(ex["imagen_prompt"], d / "extra_inicio.png", referencia=ref_estilo)
            clip = gm.generar_video(img, ex["video_prompt"], d / "veo_extra.mp4")
            ok, prob = _revisar(settings, clip, img, ex.get("descripcion", ""))
            if ok:
                dst = pub / "tomaia_1.mp4"
                adaptar(clip, dst, t1 - t0)
                hechas = hechas + [{"src": f"runs/{slug}/{dst.name}", "t0": t0, "t1": t1, "escena": ex.get("escena"),
                                    "descripcion": "Toma de video IA: " + str(ex.get("descripcion", ""))}]
                pendientes.append({"toma": "extra", "estado": "usado", "t0": t0, "t1": t1})
                log.info("Veo: toma extra de %.1f a %.1f s lista.", t0, t1)
            else:
                pendientes.append({"toma": "extra", "estado": f"rechazado: {prob}"})
        except Exception as e:
            pendientes.append({"toma": "extra", "estado": f"error: {str(e)[:150]}"})
            log.warning("Veo: la toma extra falló (%s).", str(e)[:200])
    (d / "pendientes.json").write_text(json.dumps(pendientes, ensure_ascii=False, indent=1), encoding="utf-8")
    return hechas
