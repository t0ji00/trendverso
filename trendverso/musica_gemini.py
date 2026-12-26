"""Música propia por video con Lyria (Google) — 18 dic 2026, el autor.

Se llama desde el diseñador de sonido, antes de scripts/sonido.py.
- GOOGLE_MUSICA=manual (defecto): deja output/<video>/musica_prompt.txt para generarla a mano en Flow Music.
  Si la generas, guárdala como musica/<energía>/cine-gem-<lo-que-quieras>.mp3 y entra sola a la biblioteca.
- GOOGLE_MUSICA=auto: la genera por API (tope MUSICA_MAX_DIA), la guarda en musica/<energía>/cine-gem-<fecha>-<video>.mp3
  y la fuerza como pista principal del video (TV_PISTA). Con el nombre «cine-» queda en la biblioteca para otros videos.
- Si algo falla, sonido.py elige de la biblioteca como siempre. Las pistas propias no necesitan créditos CC BY.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import time
import unicodedata
from pathlib import Path

from . import google_media as gm
from .config import ROOT

log = logging.getLogger("trendverso.musica")

ENERGIA_EN = {
    "suspenso": "dark suspense, tense pulse, subtle sonar-like pings",
    "epica": "epic cinematic, building drums and strings",
    "tranquila": "calm, warm, soft piano and pads",
    "inspirador": "uplifting, hopeful, warm strings and piano",
    "alta": "energetic, modern electronic pop beat",
    "media": "modern cinematic pop with a light trap beat",
}


def _slug(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:28] or "video"


def _dur(ctx) -> float:
    try:
        t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
        return float(t.get("duration") or 60)
    except Exception:
        return 60.0


def prompt_para(ctx, music: dict) -> str:
    energia = str(music.get("energy") or "media")
    plan = ""
    try:
        plan = json.loads((ctx.run_dir / "plan.json").read_text(encoding="utf-8")).get("musica", "") or ""
    except Exception:
        pass
    dur = int(round(_dur(ctx))) + 6
    return (f"Create a {dur}-second INSTRUMENTAL background track for a vertical short video narrated in Spanish. "
            f"Mood: {ENERGIA_EN.get(energia, ENERGIA_EN['media'])}. Around {int(music.get('bpm') or 100)} BPM. "
            f"Producer notes (Spanish): {plan[:300]}. "
            "No vocals, no singing, no lyrics, no spoken words, no choir. Steady energy that sits under a voice-over, "
            "a clear rhythmic pulse, no long silences, no sudden ending (it will be cut and looped). "
            "No brass, no trumpets, no horns. Original music; do not imitate any existing song or artist.")


def preparar(ctx, music: dict) -> dict[str, str]:
    """Devuelve variables de entorno extra para sonido.py (vacío si se usa la biblioteca)."""
    m = gm.modo("musica")
    if m == "off":
        return {}
    prompt = prompt_para(ctx, music)
    (ctx.run_dir / "musica_prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    if m != "auto":
        return {}
    energia = str(music.get("energy") or "media")
    carpeta = ROOT / "musica" / ("epica" if energia == "epica" else energia)
    nombre = f"cine-gem-{time.strftime('%Y%m%d')}-{_slug(ctx.run_dir.name[16:])}"
    out = carpeta / f"{nombre}.mp3"
    try:
        gm.generar_musica(prompt, out)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(out)], capture_output=True, text=True).stdout.strip() or 0)
        if dur < 20:
            raise RuntimeError(f"la pista dura {dur:.0f} s")
        log.info("Música propia con Lyria: %s (%.0f s).", out.name, dur)
        return {"TV_PISTA": nombre}
    except Exception as e:
        log.warning("Música con Lyria falló (%s); uso la biblioteca.", str(e)[:200])
        if out.exists() and out.stat().st_size < 50_000:
            out.rename(out.with_suffix(".mp3.fallida"))
        return {}
