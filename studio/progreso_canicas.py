"""Pasos de los videos de canicas (My Marble World) en Estudio en Vivo. No pasan por Investigador ni Guionista:
sin esto, Studio los mostraba «en Investigador» y avisaba que se había bloqueado (el autor, 23 dic 2026)."""
from __future__ import annotations
import re
from datetime import datetime, timedelta
from typing import Any

PASOS = [("musica", "Música", 60), ("escena", "Mundo nuevo", 4800), ("imagen", "Imagen 3D", 3900), ("montaje", "Video y clips", 420), ("publish", "Publicación", 5)]


def es_canicas(ev: list[dict[str, Any]]) -> bool:
    return any("satisfactorio" in str(e.get("who") or "") for e in ev[:20])


def ajustar(res: dict[str, Any], ev: list[dict[str, Any]], inicio: datetime, ahora: datetime) -> dict[str, Any]:
    def ultimo(pat: str):
        return next((e for e in reversed(ev) if re.search(pat, e["msg"])), None)
    creando, elegida = ultimo(r"^Escena nueva \d+"), ultimo(r"^Música: ")
    lista, parte, video = ultimo(r"^Música lista"), ultimo(r"^Imagen: \d+ de \d+"), ultimo(r"^Video listo")
    acabado, error, vivo = bool(res.get("finished")), bool(res.get("error")), bool(res.get("alive"))
    n = tot = 0
    if parte:
        n, tot = (int(x) for x in re.search(r"(\d+) de (\d+)", parte["msg"]).groups())
    if acabado: actual = None
    elif video: actual = "publish"
    elif tot and n >= tot: actual = "montaje"
    elif lista: actual = "imagen"
    elif creando and not elegida: actual = "escena"
    else: actual = "musica"
    desde = {"musica": elegida["t"] if elegida else inicio, "escena": creando["t"] if creando else inicio, "imagen": lista["t"] if lista else inicio,
             "montaje": parte["t"] if parte else inicio, "publish": video["t"] if video else inicio}
    claves = [k for k, _, _ in PASOS]; pasos, resta, frac = [], 0, 0.0
    for i, (k, nombre, media) in enumerate(PASOS):
        s: dict[str, Any] = {"key": k, "label": nombre, "avg": media, "n": 0}
        if acabado or (actual and i < claves.index(actual)):
            s["state"] = "omitido" if k == "escena" and not creando else "listo"
        elif k == actual:
            seg = max(0, round((ahora - desde[k]).total_seconds())); s["state"] = "error" if error else ("en_curso" if vivo else "pausa"); s["secs"] = seg
            if k == "imagen" and tot:
                s["label"] = f"Imagen 3D ({n}/{tot})"; frac = n / tot
                if n: s["avg"] = round((parte["t"] - desde[k]).total_seconds() / n * tot)
            s.update(expected_s=s["avg"], overtime_s=0, overdue=False)
            resta += max(30, s["avg"] - seg)
        else:
            s["state"] = "pendiente"
            if k != "publish" and not (k == "escena" and not creando): resta += media
        pasos.append(s)
    pct = 100 if acabado else {"musica": 2, "escena": 6, "imagen": 10 + round(80 * frac), "montaje": 92, "publish": 98}[actual]
    titulo = re.search(r"^Música: (.+?) · ", elegida["msg"])[1] if elegida else "canción nueva"
    recs = [r for r in res.get("recs", []) if "Investigador" not in r.get("txt", "")]
    if vivo and not acabado and not error:
        recs.insert(0, {"lvl": "ok", "txt": "Video de canicas: no usa Investigador ni Guionista. Avanza por partes de imagen."})
    info = {"title": f"My Marble World · {titulo}", "platform": "satisfactorio"} if not acabado else res.get("info", {})
    res.update(steps=pasos, current=actual, overdue_step=None, progress_pct=pct, remaining=round(resta),
               eta=(ahora + timedelta(seconds=resta)).isoformat() if actual and vivo else None, info=info, recs=recs)
    return res
