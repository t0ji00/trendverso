"""Al terminar un video aprobado, lo pone en la cola de publicación (2 por día: 12:00 y 19:00).

Facebook lo publica la Mac (scripts/publicar_cola.py, launchd). YouTube e Instagram los programa la tarea
«Programar en YouTube e Instagram» desde Chrome. Si el revisor rechazó el video, no se programa: queda para revisión.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("trendverso.programar")
ROOT = Path(__file__).resolve().parent.parent
COLA = ROOT / "logs" / "cola_publicacion.json"
HORAS = (8, 13, 19)   # 3 videos al día (desde el 6 dic 2026); solo para videos sin plataforma
# Desde el 9 dic 2026 (regla del autor): DOS videos al día por plataforma, a las horas de más interacción
# según nuestros datos (hora de RD). La primera hora de cada lista es la mejor.
HORA_PLATAFORMA = {"youtube": (8,), "instagram": (8,), "facebook": (9,)}  # 10 dic 2026 (el autor): solo temprano, lo de la mañana es lo más visto


def _siguiente_hueco(ocupados: set[str], desde: datetime) -> str:
    """Primer día con menos de 3 videos; usa una hora de HORAS a ≥3 h de las ya ocupadas
    (así los días viejos de 12:00/19:00 se completan con el de las 8:00)."""
    dia = desde.replace(hour=0, minute=0, second=0, microsecond=0)
    for _ in range(60):
        horas = [int(k[11:13]) for k in ocupados if k[:10] == dia.strftime("%Y-%m-%d")]
        if len(horas) < len(HORAS):
            for h in HORAS:
                t = dia.replace(hour=h)
                if t >= desde and all(abs(h - o) >= 3 for o in horas):
                    return t.strftime("%Y-%m-%d %H:%M")
        dia += timedelta(days=1)
    return (desde + timedelta(days=30)).strftime("%Y-%m-%d 12:00")


def avisar_descarte(run_dir: Path, motivo: str, nota=None, problemas: list | None = None) -> None:
    """Avisa al autor de un video rechazado/descartado: notificación del Mac + lista en videos/Para revisar/."""
    import subprocess
    run_dir = Path(run_dir)
    carpeta = ROOT / "videos" / "Para revisar"
    carpeta.mkdir(parents=True, exist_ok=True)
    titulo = run_dir.name[16:].replace("-", " ") or run_dir.name
    try:
        titulo = json.loads((run_dir / "story.json").read_text(encoding="utf-8")).get("title") or titulo
    except Exception:
        pass
    lineas = [f"## {datetime.now():%Y-%m-%d %H:%M} — {titulo}", f"- Motivo: {motivo}" + (f" (nota {nota}/10)" if nota is not None else ""),
              f"- Carpeta: {run_dir.relative_to(ROOT) if run_dir.is_relative_to(ROOT) else run_dir}"]
    for x in (problemas or [])[:6]:
        lineas.append(f"  - {str(x)[:300]}")
    lineas.append("- Para publicarlo igual, dile a Claude «prográmalo tal cual»; para descartarlo, no hagas nada.\n")
    lista = carpeta / "LEEME - videos para revisar.md"
    with open(lista, "a", encoding="utf-8") as fh:
        if fh.tell() == 0:
            fh.write("# Videos rechazados o descartados — para que el autor los revise\n\n")
        fh.write("\n".join(lineas) + "\n")
    enlace = carpeta / run_dir.name
    try:
        if not enlace.exists():
            import os as _os
            enlace.symlink_to(_os.path.relpath(run_dir, carpeta))
    except Exception:
        pass
    try:
        msg = f"{titulo[:60]} — {motivo[:80]}. Está en videos/Para revisar.".replace('"', "'")
        subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "Trendverso: video para revisar" sound name "Glass"'],
                       timeout=10, capture_output=True)
    except Exception:
        pass
    log.info("Aviso al autor: «%s» queda en videos/Para revisar (%s).", titulo[:60], motivo[:80])


def programar(run_dir: Path) -> str | None:
    import logging as _lg, pathlib as _pl
    if (_pl.Path(__file__).resolve().parents[1] / "logs" / "no_programar.flag").exists():
        _lg.info("Programar: desactivado (logs/no_programar.flag); queda para revisión.")
        return
    run_dir = Path(run_dir)
    rev = run_dir / "review.json"
    try:
        r = json.loads(rev.read_text(encoding="utf-8"))
    except Exception:
        log.info("Programar: no hay revisión; no lo programo.")
        return None
    if not r.get("approved"):
        log.info("Programar: el revisor lo rechazó (nota %s); queda para revisión, no se programa.", r.get("quality_score"))
        avisar_descarte(run_dir, "el revisor lo rechazó", r.get("quality_score"),
                        [f"[{i.get('severity', '')}] {i.get('area') or i.get('title') or ''}: {i.get('problem') or i.get('detail') or ''}"
                         if isinstance(i, dict) else str(i) for i in (r.get("issues") or [])])
        return None
    if (run_dir / "retener.txt").exists():
        log.info("Programar: retenido para revisión manual (%s).", (run_dir / "retener.txt").read_text(encoding="utf-8")[:120])
        avisar_descarte(run_dir, "retenido para revisión: " + (run_dir / "retener.txt").read_text(encoding="utf-8")[:120])
        return None
    if not (run_dir / "video.mp4").exists() or not (run_dir / "descripciones.md").exists():
        log.info("Programar: falta el video o las descripciones; no lo programo.")
        return None
    cola = json.loads(COLA.read_text(encoding="utf-8")) if COLA.exists() else []
    carpeta = str(run_dir.relative_to(ROOT)) if run_dir.is_relative_to(ROOT) else str(run_dir)
    if any(x["carpeta"] == carpeta for x in cola):
        return None
    pl = (run_dir / "plataforma.txt").read_text(encoding="utf-8").strip().lower() if (run_dir / "plataforma.txt").exists() else ""
    if pl in HORA_PLATAFORMA:
        usados = {x["cuando"] for x in cola if pl in x.get("redes", [])}
        t = datetime.now() + timedelta(hours=2)
        dia = t.replace(hour=0, minute=0, second=0, microsecond=0)
        cuando = None
        for _ in range(60):
            for h in sorted(HORA_PLATAFORMA[pl]):
                d = dia.replace(hour=h)
                if d >= t and d.strftime("%Y-%m-%d %H:%M") not in usados:
                    cuando = d.strftime("%Y-%m-%d %H:%M"); break
            if cuando: break
            dia += timedelta(days=1)
        redes = [pl]
    else:
        cuando, redes = _siguiente_hueco({x["cuando"] for x in cola}, datetime.now() + timedelta(hours=2)), ["youtube", "facebook", "instagram"]
    cola.append({"cuando": cuando, "carpeta": carpeta, "redes": redes})
    cola.sort(key=lambda x: x["cuando"])
    COLA.parent.mkdir(exist_ok=True)
    COLA.write_text(json.dumps(cola, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("Programado para %s (%s).", cuando, ", ".join(redes))
    return cuando
