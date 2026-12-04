"""Panel en vivo de Trendverso: qué hace cada agente, cuánto lleva, cuánto falta y recomendaciones.

Uso: .venv/bin/python scripts/panel.py   →   http://localhost:8765
Solo lee archivos (logs/ y output/); no cambia nada ni publica nada.
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT = ROOT / "output"
PORT = 8765

ORDER = ["trends", "story", "verify", "pronounce", "art", "refs", "images", "voices", "timing", "director", "sound", "video", "captions",
         "review", "publish"]
DEFAULT_AVG = {  # segundos, por si todavía no hay historial
    "corto": {"trends": 500, "story": 60, "verify": 120, "pronounce": 30, "art": 20, "refs": 30, "images": 1, "voices": 900, "timing": 60,
              "director": 90, "sound": 40, "video": 900, "captions": 20, "review": 40, "publish": 5},
    "largo": {"trends": 900, "story": 200, "verify": 300, "pronounce": 60, "art": 30, "refs": 40, "images": 1, "voices": 2400, "timing": 120,
              "director": 240, "sound": 120, "video": 5400, "captions": 30, "review": 60, "publish": 5},
}
LINE = re.compile(r"^(\d\d):(\d\d):(\d\d) (\S+)\s+(.*)$")


# ───────────────────────── lectura de logs ─────────────────────────
def _log_start(path: Path) -> datetime:
    m = re.search(r"(\d{4})-(\d\d)-(\d\d)-(\d\d)(\d\d)", path.name)
    if m:
        y, mo, d, h, mi = map(int, m.groups())
        return datetime(y, mo, d, h, mi)
    return datetime.fromtimestamp(path.stat().st_mtime)


def parse_log(path: Path) -> list[dict]:
    base = _log_start(path)
    day = base.replace(hour=0, minute=0, second=0, microsecond=0)
    events, last = [], None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE.match(raw)
        if m:
            h, mi, s = int(m[1]), int(m[2]), int(m[3])
            t = day + timedelta(hours=h, minutes=mi, seconds=s)
            while t < base - timedelta(hours=1):  # el log empezó antes de medianoche
                t += timedelta(days=1)
            last = t
            events.append({"t": t, "who": m[4], "msg": m[5]})
        elif raw.strip():
            events.append({"t": last or base, "who": "", "msg": raw.strip()})
    return events


def kind_of(path: Path) -> str:
    return "largo" if "largo" in path.name else "corto"


def averages() -> dict:
    data: dict = {"corto": {}, "largo": {}}
    for p in LOGS.glob("*.log"):
        k = kind_of(p)
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.search(r"✓ (\w+) \(([\d.]+) s\)", line)
            if m and float(m[2]) > 0.5:
                data[k].setdefault(m[1], []).append(float(m[2]))
    out = {}
    for k in ("corto", "largo"):
        out[k] = {s: round(statistics.median(data[k][s])) if data[k].get(s) else DEFAULT_AVG[k][s] for s in ORDER}
        out[k]["_n"] = {s: len(data[k].get(s, [])) for s in ORDER}
    return out


# ───────────────────────── estado de la ejecución ─────────────────────────
def _queued(p: Path) -> bool:
    t = p.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    return bool(t) and "En cola:" in t[-1]


def latest_log() -> Path | None:
    logs = sorted((p for p in LOGS.glob("*.log") if p.stat().st_size > 0), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in logs:
        if not _queued(p):
            return p
    return logs[0] if logs else None


def queued_count() -> int:
    """Videos esperando turno = procesos vivos de Trendverso menos el que está trabajando."""
    try:
        out = subprocess.run(["ps", "-Ao", "command"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return 0
    runs = [l for l in out.splitlines()
            if " -m trendverso" in l and l.split()[0].lower().endswith(("python", "python3")) and "caffeinate" not in l]
    return max(0, len(runs) - 1)


def running() -> bool | None:
    """¿Hay algún proceso de Trendverso vivo? None si no se puede saber."""
    try:
        out = subprocess.run(["ps", "-Ao", "command"], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return None
    return any(" -m trendverso" in l and l.split()[0].lower().endswith(("python", "python3")) for l in out.splitlines())


def run_dir_for(events: list[dict]) -> Path | None:
    for e in events:
        m = re.search(r"(?:→|Resultado en:|pendiente \()\s*(\S.*?)(?:\)|$)", e["msg"])
        if m:
            name = Path(m[1].split(":")[0].strip()).name
            for cand in sorted(OUT.glob("20*"), reverse=True):
                if cand.name == name or (name.endswith("-live") and cand.name.startswith(name[:15])):
                    return cand
    runs = sorted((p for p in OUT.glob("20[0-9]*") if p.is_dir()), reverse=True)
    return runs[0] if runs else None


def jload(p: Path):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    return d if isinstance(d, dict) or p.name == "refs.json" else None


def lemo_progress(run: Path, since: datetime) -> tuple[str, int]:
    lemo = run / "lemo"
    if not lemo.exists():
        return "Preparando el estudio de animación", 3
    newer = lambda p: p.exists() and datetime.fromtimestamp(p.stat().st_mtime) >= since - timedelta(seconds=30)
    if newer(lemo / "film.mp4") or (run / "video.mp4").exists() and newer(run / "video.mp4"):
        return "Render terminado · normalizando volumen", 97
    if (lemo / "out").exists() and any(newer(p) for p in (lemo / "out").glob("*.wav")):
        return "Mezclando voz, música y efectos · renderizando cuadros", 85
    if (lemo / "stills").exists() and any(newer(p) for p in (lemo / "stills").glob("*")):
        return "Revisando su hoja de contacto (cuadro por cuadro)", 70
    if any(newer(p) for p in lemo.glob("*.js")):
        return "Programando las escenas y el movimiento", 45
    if newer(lemo / "TREATMENT.md"):
        return "Tratamiento escrito · eligiendo estructura y tomas", 20
    return "Leyendo el estilo y el guion", 8


def voice_progress(run: Path, since: datetime) -> tuple[str, int]:
    story = jload(run / "story.json") or {}
    total = 2 * sum(len(s.get("lines", [])) for s in story.get("scenes", [])) or 1
    done = sum(1 for p in (run / "audio").glob("*_t*.wav")
               if datetime.fromtimestamp(p.stat().st_mtime) >= since - timedelta(seconds=30)) if (run / "audio").exists() else 0
    return f"Grabando con tu voz · {done // 2} de {total // 2} frases (2 tomas c/u)", min(99, int(100 * done / total))


def estado() -> dict:
    avg = averages()
    log = latest_log()
    if not log:
        return {"ok": False, "msg": "Todavía no hay ejecuciones."}
    ev = parse_log(log)
    # varios videos pueden escribir en el mismo log: quedarse con el último que empezó
    starts = [e for e in ev if re.search(r"Tema pedido por ti|Tema libre", e["msg"])]
    if starts:
        t0 = starts[-1]["t"]
        later = [e for e in ev if e["t"] >= t0 and e["who"]]
        if not any("✓ review" in e["msg"] for e in later):
            ev = later
    kind = kind_of(log)
    A = avg[kind]
    now = datetime.now()
    text = "\n".join(e["msg"] for e in ev)
    run = run_dir_for(ev)
    started = ev[0]["t"] if ev else _log_start(log)

    start_key = "trends"
    m = re.search(r"desde '([\w:,]+)'", text)
    mode = "normal"
    if m:
        start_key = m[1]
        if start_key.startswith("frases:"):
            mode = "frases"
    if "--resume" in text or re.search(r"retomando|^Lemo", ev[0]["msg"] if ev else ""):
        start_key = "video"
    if ev and ev[0]["who"] == "trendverso.lemo":
        start_key = "video"

    done = {}
    for e in ev:
        mm = re.search(r"✓ (\w+) \(([\d.]+) s\)", e["msg"])
        if mm:
            done[mm[1]] = {"secs": float(mm[2]), "end": e["t"]}
    finished = "Resultado en:" in text or "Frases regrabadas" in text
    error = "Traceback (most recent call last)" in text
    alive = (now - datetime.fromtimestamp(log.stat().st_mtime)) < timedelta(hours=8)
    if running() is False:
        alive = False
    limit = None
    for e in ev:
        if "Límite del plan" in e["msg"]:
            mm = re.search(r"espero (\d+) min", e["msg"])
            limit = e["t"] + timedelta(minutes=int(mm[1])) if mm else None
    last_msg = ev[-1]["msg"] if ev else ""
    waiting = bool(limit and "Límite del plan" in last_msg and not finished)

    first = ORDER.index(start_key) if start_key in ORDER else 0
    steps, current, prev_end = [], None, started
    for i, key in enumerate(ORDER):
        s = {"key": key, "avg": A[key], "n": A["_n"][key]}
        if key == "publish":
            s["state"] = "manual"
        elif i < first:
            s["state"] = "previo"
        elif key in done:
            s.update(state="listo", secs=round(done[key]["secs"]))
            prev_end = done[key]["end"]
        elif current is None and not finished:
            current = key
            s["state"] = "error" if error else ("pausa" if waiting else "en_curso")
            s["secs"] = round((now - prev_end).total_seconds())
        else:
            s["state"] = "pendiente" if not finished else "omitido"
        steps.append(s)

    detail, pct = "", 0
    if current and run:
        cur = next(s for s in steps if s["key"] == current)
        if current == "video":
            detail, pct = lemo_progress(run, prev_end)
        elif current == "voices":
            detail, pct = voice_progress(run, prev_end)
        elif current == "trends":
            d = [e["msg"] for e in ev if e["who"].endswith("trend_hunter") or e["who"].endswith("researchers")]
            detail = d[-1] if d else "Buscando tendencias"
            pct = min(95, int(100 * cur.get("secs", 0) / max(1, cur["avg"])))
        else:
            pct = min(95, int(100 * cur.get("secs", 0) / max(1, cur["avg"])))
        if waiting:
            detail = f"Esperando que se renueve el plan de Claude (≈ {limit:%I:%M %p})" if limit else "Esperando el plan"
        cur["detail"], cur["pct"] = detail, pct

    # tiempo restante
    remaining = 0
    for s in steps:
        if s["state"] == "pendiente" and s["key"] != "publish":
            remaining += s["avg"]
        elif s["state"] == "en_curso":
            remaining += max(30, s["avg"] - s.get("secs", 0))
    if waiting and limit:
        remaining += max(0, (limit - now).total_seconds())
    eta = (now + timedelta(seconds=remaining)) if current else None

    # información del video
    info = {}
    if run:
        pick, story, debate, review = (jload(run / n) for n in ("pick.json", "story.json", "debate.json", "review.json"))
        info = {"run": run.name, "folder": str(run)}
        if story:
            info.update(title=story.get("title"), hook=story.get("hook"), format=story.get("format"),
                        scenes=len(story.get("scenes", [])), promise=story.get("promise"))
        elif pick:
            info["title"] = pick.get("trend", {}).get("title")
        if debate:
            j = debate.get("juez", {})
            info["debate"] = {"A": debate.get("A", {}).get("title"), "B": debate.get("B", {}).get("title"),
                              "winner": j.get("winner"), "angle": j.get("angle"), "music": j.get("music")}
        if review:
            info["review"] = review
        vids = [p for p in [run / "video.mp4", *sorted(run.glob("*final*.mp4"))] if p.exists()]
        info["video"] = f"/video/{run.name}/{vids[-1].name}" if vids else None

    activity = [{"t": e["t"].strftime("%I:%M:%S %p").lstrip("0"), "who": e["who"].split(".")[-1], "msg": e["msg"][:300]}
                for e in ev[-40:]]
    return {
        "ok": True, "now": now.isoformat(), "log": log.name, "kind": kind, "mode": mode,
        "started": started.isoformat(), "finished": finished, "error": error, "waiting": waiting,
        "alive": alive, "current": current, "steps": steps, "eta": eta.isoformat() if eta else None,
        "remaining": round(remaining), "info": info, "activity": activity,
        "recs": recomendaciones(steps, info, text, waiting, limit, finished, error),
        "history": historial(), "power": energia(),
    }


def energia() -> str:
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3).stdout
        return "bateria" if "Battery Power" in out else "cargador"
    except Exception:
        return "desconocido"


def recomendaciones(steps, info, text, waiting, limit, finished, error) -> list[dict]:
    r = []
    q = queued_count()
    if q:
        r.append({"lvl": "ok", "txt": f"En cola: {q} video{'s' if q > 1 else ''} más; empieza{'n' if q > 1 else ''} solo{'s' if q > 1 else ''} al terminar este."})
    if energia() == "bateria" and not finished:
        r.append({"lvl": "alta", "txt": "La Mac está con batería: conéctala al cargador para que no se duerma a mitad del video."})
    if waiting:
        r.append({"lvl": "media", "txt": f"Se acabó el límite del plan de Claude; sigue solo a las {limit:%I:%M %p}." if limit
                  else "Se acabó el límite del plan de Claude; seguirá cuando se renueve."})
    if not finished and running() is False:
        r.append({"lvl": "media", "txt": "No hay ningún video trabajando ahora mismo (pausado o detenido)."})
    if error:
        r.append({"lvl": "alta", "txt": "La ejecución falló. Revisa la actividad o pídele a Claude que lo mire."})
    for s in steps:
        if s["state"] == "en_curso" and s.get("secs", 0) > 2 * s["avg"] and s["avg"] > 60 and not waiting:
            r.append({"lvl": "media", "txt": f"{NAMES[s['key']]} lleva el doble de lo normal ({fmt(s['secs'])} vs {fmt(s['avg'])})."})
    if re.search(r"youtube(:\w+)?: 0 tendencias", text) and not re.search(r"youtube(:\w+)?: [1-9]", text):
        r.append({"lvl": "baja", "txt": "YouTube no aporta tendencias: revisa YOUTUBE_API_KEY en .env."})
    if re.search(r"reddit falló", text):
        r.append({"lvl": "baja", "txt": "Reddit rechazó la consulta. Solución: crea una app gratis en reddit.com/prefs/apps "
                  "(tipo «script») y pon REDDIT_CLIENT_ID y REDDIT_CLIENT_SECRET en .env. Mientras tanto no afecta el resultado."})
    rev = info.get("review") or {}
    for it in (rev.get("issues") or [])[:6]:
        sev = it.get("severity", "media") if isinstance(it, dict) else "media"
        msg = (it.get("problem") or it.get("message") or json.dumps(it, ensure_ascii=False)) if isinstance(it, dict) else str(it)
        if isinstance(it, dict) and it.get("fix"):
            msg += f" → {it['fix']}"
        area = it.get("area", "") if isinstance(it, dict) else ""
        r.append({"lvl": sev, "txt": f"Revisor · {area}: {msg}" if area else f"Revisor: {msg}"})
    if finished and info.get("video"):
        r.append({"lvl": "ok", "txt": "Video listo para que lo revises. No se publica solo: tú decides cuándo subirlo."})
    if re.search(r"\d{3,}\s*(millones|M)\b", json.dumps(info.get("hook", ""))):
        r.append({"lvl": "baja", "txt": "El gancho usa una cifra grande: confírmala antes de publicar."})
    return r


SKIP_VID = ("video_v1", "video_suelto", "video_v2_pausas", "film")


def _best_video(run: Path) -> Path | None:
    vids = [p for p in run.glob("*.mp4") if not p.name.startswith(SKIP_VID)]
    if not vids:
        vids = list(run.glob("*.mp4"))
    if not vids:
        return None
    finals = [p for p in vids if "final" in p.name or p.name != "video.mp4"]
    return max(finals or vids, key=lambda p: p.stat().st_mtime)


def historial(n: int = 8) -> list[dict]:
    """Los videos terminados más recientes (también los de carpetas renombradas), con su puntuación."""
    items = []
    for run in (p for p in OUT.iterdir() if p.is_dir() and not p.name.endswith("-live")):
        vid = _best_video(run)
        if not vid:
            continue
        story, review = jload(run / "story.json") or {}, jload(run / "review.json") or {}
        when = datetime.fromtimestamp(vid.stat().st_mtime)
        items.append((when, {
            "run": run.name, "title": story.get("title") or run.name.replace("-", " ").title(),
            "format": story.get("format"), "score": review.get("quality_score"), "approved": review.get("approved"),
            "date": when.strftime("%d/%m %I:%M %p"), "file": vid.name,
            "video": f"/video/{urllib.parse.quote(run.name)}/{urllib.parse.quote(vid.name)}"}))
    items.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in items[:max(3, n)]]


NAMES = {"trends": "Scout y debate", "story": "Guionista", "verify": "Verificador", "pronounce": "Pronunciación",
         "art": "Arte y mascota", "refs": "Imágenes y personajes", "images": "Imágenes", "voices": "Tu voz + oído", "timing": "Tiempos", "director": "Director",
         "sound": "Sonido", "video": "Animación (Lemo)", "captions": "Descripciones", "review": "Revisor", "publish": "Publicación"}


def fmt(s: float) -> str:
    s = int(s)
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


# ───────────────────────── servidor ─────────────────────────
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path in ("/", "/index.html"):
                return self._send(200, (Path(__file__).parent / "panel.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/api/estado":
                return self._send(200, json.dumps(estado(), ensure_ascii=False, default=str).encode(), "application/json")
            if path.startswith("/video/"):
                _, _, run, name = path.split("/", 3)
                f = (OUT / run / name).resolve()
                if OUT.resolve() not in f.parents or not f.exists() or f.suffix != ".mp4":
                    return self._send(404, b"no", "text/plain")
                return self._video(f)
            self._send(404, b"no", "text/plain")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # el panel nunca se cae por un archivo raro
            self._send(500, json.dumps({"ok": False, "msg": str(e)}).encode(), "application/json")

    def _video(self, f: Path):
        size = f.stat().st_size
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            a = int(m[1]) if m[1] else 0
            b = int(m[2]) if m[2] else size - 1
            b = min(b, size - 1)
            with open(f, "rb") as fh:
                fh.seek(a)
                data = fh.read(b - a + 1)
            return self._send(206, data, "video/mp4", {"Content-Range": f"bytes {a}-{b}/{size}", "Accept-Ranges": "bytes"})
        self._send(200, f.read_bytes(), "video/mp4", {"Accept-Ranges": "bytes"})


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Panel de Trendverso en http://localhost:{PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    if "--json" in sys.argv:
        print(json.dumps(estado(), ensure_ascii=False, default=str, indent=1))
    else:
        main()
