"""Qué música y qué escenas hay, y qué se usó ya. Reglas del autor (23 dic 2026): ninguna melodía se repite y cada video trae una escena nueva,
más compleja que la última."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent.parent
CANCIONES = ROOT / "musica" / "satisfactorio"          # canciones de Flow Music: entran solas a la cola, de la más vieja a la más nueva
ESCENAS = AQUI / "escenas"                              # eNN_nombre.h + eNN_nombre.json
HISTORIAL = ROOT / "marca" / "satisfactorio_historial.json"

# Título del video si esa escena va primero · título del clip · (las nuevas lo traen en su .json)
TITULOS = {0: ("This marble plays every step of the staircase", "One marble, one musical staircase"), 1: ("Every wall bounce is a note", "Zigzag drop, perfectly on beat"),
           2: ("Two marbles play a duet on the marimba", "Marble duet on a giant marimba"), 3: ("Dominoes that fall in perfect rhythm", "Wait for the last domino"),
           4: ("Building a tower one beat at a time", "Every block lands on the beat"), 5: ("Every note makes a wave", "One marble, a sea of light"),
           6: ("A flower made of marbles", "Wait for the final jump")}


def historial() -> list[dict[str, Any]]:
    try:
        return json.loads(HISTORIAL.read_text(encoding="utf-8"))
    except Exception:
        return []


def anotar(dato: dict[str, Any]) -> None:
    h = [x for x in historial() if x.get("musica") != dato["musica"]] + [{**dato, "fecha": datetime.now().isoformat(timespec="minutes")}]
    HISTORIAL.parent.mkdir(exist_ok=True)
    HISTORIAL.write_text(json.dumps(h, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def clave(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", nombre.lower().replace("ü", "u")).strip("-")


def musica_libre() -> list[dict[str, Any]]:
    """Música sin usar, en orden: primero las canciones propias; después las obras clásicas de reserva."""
    from .musica import PIEZAS
    usadas = {x.get("musica") for x in historial()}
    out = [{"clave": clave(f.stem), "titulo": f.stem.replace("-", " ").replace("_", " ").title(), "archivo": f}
           for f in sorted((f for e in ("wav", "mp3", "m4a") for f in CANCIONES.glob(f"*.{e}")), key=lambda f: f.stat().st_mtime)]
    out += [{"clave": k, "titulo": p["titulo"], "archivo": None, "autor": p["autor"]} for k, p in PIEZAS.items()]
    return [m for m in out if m["clave"] not in usadas]


def elegir_musica(tema: str) -> dict[str, Any] | None:
    libres = musica_libre()
    return next((m for m in libres if m["titulo"].lower() in tema.lower()), libres[0] if libres else None)


def escenas_nuevas() -> dict[int, dict[str, Any]]:
    out = {}
    for f in sorted(ESCENAS.glob("e*_*.h")):
        k = int(re.match(r"e(\d+)_", f.name)[1])
        try:
            meta = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
        except Exception:
            meta = {}
        out[k] = {"archivo": f, "textura": int(meta.get("textura", 0)), "titulo": meta.get("titulo") or f"Marble machine number {k}", "clip": meta.get("clip") or meta.get("titulo") or f"Machine {k}",
                  "puntos": float(meta.get("puntos", 0)), "nombre": meta.get("nombre", f.stem),
                  "mundo": bool(meta.get("mundo")), "lugar": meta.get("lugar", ""), "paleta": int(meta.get("paleta", 0)), "clips": meta.get("clips", [])}
    return out


LUGARES_VIEJOS = ["ciudad de juguete", "ciudad de noche", "taller con lápices", "jardín con árboles", "sala de piano", "montañas nevadas", "corazón de canicas con ascensores", "puerto con faro (es el ejemplo)"]


def mundos() -> dict[int, dict[str, Any]]:
    """Mundos continuos: un solo escenario para todo el video (el autor, 24 dic 2026). Cada uno sale una sola vez."""
    return {k: e for k, e in escenas_nuevas().items() if e["mundo"]}


def lugares() -> list[str]:
    return LUGARES_VIEJOS + [e["lugar"] for e in mundos().values() if e["lugar"]]


def titulo(k: int, clip: bool = False) -> str:
    if k in TITULOS: return TITULOS[k][int(clip)]
    e = escenas_nuevas().get(k, {})
    return e.get("clip" if clip else "titulo", f"Marble machine {k}")


def unir(destino: Path, extra: Path | None = None, k_extra: int = 0) -> Path:
    """Escribe el archivo que incluye todas las escenas nuevas (y, si se pide, una en prueba)."""
    L = [f'#include "{e["archivo"]}"' for e in escenas_nuevas().values()]
    casos = "".join(f"if(e.k=={k})esc_{k}(e,t,s,todo,u);else " for k in escenas_nuevas())
    if extra: L.append(f'#include "{extra}"'); casos += f"if(e.k=={k_extra})esc_nueva(e,t,s,todo,u);else "
    destino.write_text("\n".join(L) + "\nstatic void nueva(Esc e,float t,int s,int todo,float u){" + casos + "(void)0;}\n", encoding="utf-8")
    return destino
