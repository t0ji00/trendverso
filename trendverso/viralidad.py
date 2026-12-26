"""Medidor de viralidad (10 dic 2026, el autor). Local y sin tokens.
predecir(run_dir): índice 0-100 ANTES de publicar, con desglose (gancho, ritmo, movimiento, duración, guion, animación, técnico).
Ideas tomadas de OpenMontage / video-talkcraft / bang-motion (cortes medidos, segmentos estáticos, ritmo del viral real)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

IDEAL = {"instagram": (60, 100), "facebook": (40, 90), "youtube": (60, 110)}


def _j(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _ff(v: Path, args: list[str]) -> str:
    return subprocess.run(["ffmpeg", "-hide_banner", "-i", str(v), *args, "-f", "null", "-"],
                          capture_output=True, text=True, timeout=600).stderr


def _cambios_visuales(v: Path, umbral: float = 10.0) -> int:
    """Cambios de imagen fuertes (cortes Y movimientos de cámara/transiciones): diferencia media entre cuadros a 2 fps.
    10 dic 2026: el detector de escenas de ffmpeg no veía los movimientos suaves del estilo isométrico (decía 1 cambio en 94 s)."""
    W, H = 48, 85
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-vf", f"fps=2,scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, timeout=600).stdout
    n = W * H
    fr = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    return sum(1 for i in range(1, len(fr)) if sum(abs(a - b) for a, b in zip(fr[i], fr[i - 1])) / n > umbral)


def predecir(r: Path) -> dict:
    v = r / "video.mp4"
    if not v.exists():
        return {}
    plat = (r / "plataforma.txt").read_text().strip() if (r / "plataforma.txt").exists() else "youtube"
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                        capture_output=True, text=True)
    dur = float(pr.stdout.strip() or 0)
    cortes = [float(x) for x in re.findall(r"pts_time:([\d.]+)", _ff(v, ["-vf", "select='gt(scene,0.12)',showinfo", "-an"]))]
    quietos = [(float(a), float(b)) for a, b in re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_end: ([\d.]+)",
                                                         _ff(v, ["-vf", "freezedetect=n=0.003:d=2", "-an"]))]
    story = _j(r / "story.json")
    g, a, ev, ref = _j(r / "revision_guion.json"), _j(r / "revision_animacion.json"), _j(r / "evaluacion.json"), _j(r / "viral_ref" / "analisis.json")
    notas, pts = [], {}

    # 1. Gancho (20): acción en el primer segundo y medio + frase corta que habla al espectador
    primera = ""
    try:
        primera = story["scenes"][0]["lines"][0]["text"]
    except Exception:
        pass
    palabras = len(primera.split())
    g1 = 10 if any(c <= 1.5 for c in cortes) or not any(q[0] < 1.5 for q in quietos) else 4
    g2 = 10 if 0 < palabras <= 14 else (6 if palabras <= 20 else 2)
    if re.search(r"\b(tú|tu|te|si |¿)", primera.lower()):
        g2 = min(10, g2 + 2)
    pts["gancho"] = g1 + g2
    if g2 < 8:
        notas.append(f"gancho largo ({palabras} palabras): «{primera[:70]}»")

    # 2. Ritmo (20): un cambio de plano cada 1.5-3 s, o el ritmo medido del viral real
    plano = dur / (max(len(cortes), _cambios_visuales(v)) + 1) if dur else 99
    objetivo = float(ref.get("plano_medio_s") or 2.5)
    desvio = abs(plano - objetivo) / max(objetivo, 0.5)
    pts["ritmo"] = round(max(0, 20 - desvio * 14))
    if desvio > 0.5:
        notas.append(f"ritmo: un corte cada {plano:.1f} s (objetivo {objetivo:.1f} s{' del viral real' if ref else ''})")

    # 3. Movimiento (15): sin tramos quietos (anti-diapositivas)
    quieto = sum(b - a for a, b in quietos)
    pts["movimiento"] = round(max(0, 15 - quieto * 2))
    if quietos:
        notas.append("imagen quieta: " + ", ".join(f"{a:.0f}-{b:.0f} s" for a, b in quietos[:4]))

    # 4. Duración (10): la ideal de cada red
    lo, hi = IDEAL.get(plat, (30, 60))
    pts["duracion"] = 10 if lo <= dur <= hi else (6 if lo * 0.8 <= dur <= hi * 1.25 else 2)
    if pts["duracion"] < 10:
        notas.append(f"duración {dur:.0f} s (ideal en {plat}: {lo}-{hi} s)")

    # 5-6. Calidad de guion y animación (15 + 15): notas de los correctores
    pts["guion"] = round(1.5 * int(g.get("nota") or 6))
    pts["animacion"] = round(1.5 * int(a.get("nota") or 6))

    # 7. Técnico (5)
    tecnico = [m for m in ev.get("mejoras", []) if m.get("agente") == "Técnico"]
    pts["tecnico"] = 0 if tecnico else 5

    total = sum(pts.values())
    res = {"indice": total, "plataforma": plat, "duracion": round(dur, 1), "cortes": len(cortes),
           "plano_medio_s": round(plano, 2), "quieto_s": round(quieto, 1), "puntos": pts, "a_mejorar": notas,
           "veredicto": "alto" if total >= 75 else ("medio" if total >= 55 else "bajo")}
    (r / "viralidad.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res
