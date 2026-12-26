"""Tiempo estimado de los videos 3D completos (palitos) en Estudio en Vivo. El «Editor» de antes duraba 1 h 10; ahora son cuatro partes
y casi 4 h, así que Studio decía que terminaba mucho antes (el autor, 24 dic 2026). La parte larga se calcula con los cuadros ya dibujados."""
from __future__ import annotations
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

FPS = 30
POR_CUADRO = 3.2        # segundos por cuadro medidos el 24 dic en la M3 (dos tomas a la vez)
PARTES = [("voz3d", "Voz y plan", 780), ("escenas3d", "Escenas 3D", 3300), ("dibujo3d", "Dibujo 3D", 8900), ("montaje3d", "Montaje", 900)]


def es_3d(ev: list[dict[str, Any]], procs: list[dict[str, Any]] = ()) -> bool:
    return any("Video 3D" in str(e.get("msg") or "") for e in ev) or any("TV_3D_COMPLETO=1" in str(p.get("cmd") or "") for p in procs)


def cuadros(run: Path | None, desde: datetime | None) -> dict[str, Any]:
    """Cuadros dibujados, total y los hechos desde que empezó este dibujo (si se retoma, los viejos no cuentan para el ritmo)."""
    r: dict[str, Any] = {"hechos": 0, "total": 0, "nuevos": 0, "ultimo": None}
    try:
        d = Path(run) / "video3d"
        r["total"] = sum(round((b - a) * FPS) for a, b in json.loads((d / "tomas.json").read_text(encoding="utf-8")).values())
        t = [p.stat().st_mtime for p in (d / "cuadros").glob("f*.jpg")]
        r["hechos"] = len(t)
        if t:
            r["ultimo"] = datetime.fromtimestamp(max(t))
        if desde:
            r["nuevos"] = sum(x >= desde.timestamp() for x in t)
    except Exception:
        pass
    return r


def ajustar(res: dict[str, Any], ev: list[dict[str, Any]], inicio: datetime, ahora: datetime, run: Path | None = None) -> dict[str, Any]:
    def ultimo(pat: str):
        return next((e for e in reversed(ev) if re.search(pat, e["msg"])), None)
    pasos = res.get("steps") or []
    i = next((k for k, s in enumerate(pasos) if s["key"] == "editor"), None)
    if i is None:
        return res
    ed = pasos[i]
    partes = [{"key": k, "label": n, "avg": m, "n": 0, "state": "pendiente"} for k, n, m in PARTES]
    escribe, dibuja, tope = ultimo(r"^Video 3D completo"), ultimo(r"^Video 3D: dibujando"), None
    c = cuadros(run, dibuja["t"] if dibuja else None)
    if dibuja and c["total"]:
        partes[2]["avg"] = round(c["total"] * POR_CUADRO)
    if ed["state"] in ("listo", "omitido"):
        for s in partes:
            s["state"] = ed["state"]
        if ed.get("resumed"):
            [s.update(resumed=True) for s in partes]
        elif ed.get("secs"):
            marcas = [ev and (ultimo(r"^Editor → ") or ev[0])["t"], escribe and escribe["t"], dibuja and dibuja["t"]]
            if marcas[1] and marcas[2]:
                partes[1]["secs"] = round((marcas[2] - marcas[1]).total_seconds())
    elif ed["state"] in ("en_curso", "error", "pausa"):
        empezo = ahora - timedelta(seconds=ed.get("secs") or 0)
        desde = [empezo, escribe["t"] if escribe else None, dibuja["t"] if dibuja else None, None]
        n = 0
        if escribe: n = 1
        if dibuja: n = 2
        if dibuja and c["total"] and c["hechos"] >= c["total"]:
            n = 3; desde[3] = c["ultimo"]
        for k in range(n):
            partes[k]["state"] = "listo"
            if desde[k] and desde[k + 1]:
                partes[k]["secs"] = max(0, round((desde[k + 1] - desde[k]).total_seconds()))
        s = partes[n]; seg = max(0, round((ahora - (desde[n] or empezo)).total_seconds()))
        if n == 2 and c["total"]:
            s["label"] = f"Dibujo 3D ({round(100 * c['hechos'] / c['total'])} %)"
            ritmo = seg / c["nuevos"] if c["nuevos"] >= 60 else POR_CUADRO
            s["avg"] = round(seg + (c["total"] - c["hechos"]) * ritmo * 1.04)      # al final queda una sola toma dibujándose
        esperado = max(s["avg"], 60); parado = n == 2 and c["ultimo"] and (ahora - c["ultimo"]) > timedelta(minutes=20)
        s.update(state=ed["state"], secs=seg, expected_s=esperado, overtime_s=max(0, seg - esperado), overdue=bool(res.get("alive") and seg > esperado * 1.25))
        if parado and res.get("alive"):
            tope = {"lvl": "alta", "txt": "⚠️ Hace más de 20 minutos que no sale un cuadro nuevo del dibujo 3D. Revisa la consola en vivo."}
        elif s["overdue"]:
            tope = {"lvl": "media", "txt": f"⏱️ {s['label']} lleva más de lo normal ({seg // 60} min; suele tardar {round(esperado / 60)})."}
        res["current"] = s["key"]
    res["steps"] = pasos = pasos[:i] + partes + pasos[i + 1:]
    if ed.get("overdue"):
        res["overdue_step"] = None
        res["recs"] = [r for r in res.get("recs", []) if not re.search(r"(Editor) lleva", r.get("txt", ""))]
    if tope:
        res.setdefault("recs", []).insert(0, tope)
    hecho = resta = 0.0
    for s in pasos:
        if s["key"] == "publish":
            continue
        if s["state"] == "pendiente":
            resta += s["avg"]
        elif s["state"] in ("en_curso", "error", "pausa"):
            hecho += s.get("secs", 0); resta += max(60, s["avg"] - s.get("secs", 0))
        elif s["state"] == "listo":
            hecho += s.get("secs") or s["avg"]
    if not res.get("finished"):
        res["remaining"] = round(resta)
        res["progress_pct"] = min(99, max(1, round(100 * hecho / max(1.0, hecho + resta))))
        res["eta"] = (ahora + timedelta(seconds=resta)).isoformat() if res.get("alive") and res.get("current") else None
    return res
