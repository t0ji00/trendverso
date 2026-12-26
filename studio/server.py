"""Trendverso Studio Server (FastAPI).

Panel de control centralizado en http://localhost:8766 para orquestar agentes
(Claude Code + Antigravity `agy`), cola de producción, revisión de videos,
parches rápidos, calendario y reglas de marca.

Regla estricta: NUNCA modifica ni detiene procesos de `/ruta/a/trendverso`.
La carpeta `output` antigua se expone únicamente como archivo de solo lectura (`source="archive"`).
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.parse
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio import idea_generator  # noqa: E402
from studio import progreso_canicas, progreso_3d  # noqa: E402
from studio.random_topics import load_niche_template_text, pick_random_topic  # noqa: E402
from trendverso.config import load_settings  # noqa: E402
from trendverso.providers_router import (  # noqa: E402
    TELEMETRY_PATH,
    ask_json_routed,
    find_agy,
    find_claude,
    load_agents_config,
    save_agents_config,
)

LOGS = ROOT / "logs"
LOCAL_OUT = ROOT / "output"
TEMAS_DIR = LOGS / "temas"
REHACER_DIR = LOGS / "rehacer"
RERENDER_DIR = LOGS / "rerender"
PAUSA_FILE = LOGS / "PAUSA"
PIDS_FILE = LOGS / "studio_pids.json"
CALENDAR_FILE = LOGS / "calendario.json"
WEB_DIST = ROOT / "studio" / "web" / "dist"
STUDIO_PORT = int(os.getenv("STUDIO_PORT", "8766"))

ORDER = ["investigador", "productor", "guionista", "revisor_guion", "editor", "miniatura", "evaluador", "publish"]
ALIAS = {"trends": "investigador", "story": "guionista", "video": "editor", "review": "evaluador", "plan": "productor"}
NAMES = {
    "investigador": "Investigador",
    "productor": "Productor",
    "guionista": "Guionista",
    "revisor_guion": "Corrector de guion",
    "editor": "Editor",
    "miniatura": "Miniatura",
    "evaluador": "Evaluador",
    "publish": "Publicación",
}
DEFAULT_AVG = {
    "corto": {"investigador": 600, "productor": 90, "guionista": 400, "revisor_guion": 120, "editor": 3600, "miniatura": 600, "evaluador": 60, "publish": 5},
    "largo": {"investigador": 900, "productor": 150, "guionista": 900, "revisor_guion": 180, "editor": 9000, "miniatura": 600, "evaluador": 60, "publish": 5},
}
LINE_RE = re.compile(r"^(\d\d):(\d\d):(\d\d) (\S+)\s+(.*)$")

BRAND_FILES: dict[str, dict[str, Any]] = {
    "pipeline": {"path": ROOT / "marca" / "pipeline.md", "label": "Pipeline (reglas de agentes)", "desc": "Órdenes maestras y nichos por plataforma."},
    "lecciones": {"path": ROOT / "marca" / "lecciones.md", "label": "Lecciones aprendidas", "desc": "Reglas vivas de mejora continua."},
    "pronunciacion": {"path": ROOT / "marca" / "pronunciacion.txt", "label": "Pronunciación", "desc": "Diccionario fonético para la voz."},
    "estado": {"path": ROOT / "marca" / "ESTADO_ACTUAL.md", "label": "Estado actual", "desc": "Mapa resumido del sistema."},
    "temas": {"path": ROOT / "marca" / "temas.txt", "label": "Temas rápidos (temas.txt)", "desc": "Lista de respaldo (tema || cierre)."},
    "ganadores": {"path": ROOT / "marca" / "formatos_ganadores.md", "label": "Formatos ganadores", "desc": "Estructuras probadas para repetir."},
}

AGY_MODELS = [
    {"id": "gemini-4-neon-high", "label": "Gemini 4 Neon (High)"},
    {"id": "gemini-4-neon-xhigh", "label": "Gemini 4 Neon (XHigh)"},
    {"id": "gemini-4-neon-medium", "label": "Gemini 4 Neon (Medium)"},
    {"id": "gemini-4-neon-low", "label": "Gemini 4 Neon (Low)"},
    {"id": "gemini-4-carbon-high", "label": "Gemini 4 Carbon (High)"},
    {"id": "gemini-4-carbon-medium", "label": "Gemini 4 Carbon (Medium)"},
    {"id": "gemini-4-carbon-low", "label": "Gemini 4 Carbon (Low)"},
    {"id": "gemini-4-hydrogen-high", "label": "Gemini 4 Hydrogen (High)"},
    {"id": "gemini-4-hydrogen-medium", "label": "Gemini 4 Hydrogen (Medium)"},
    {"id": "gemini-4-hydrogen-low", "label": "Gemini 4 Hydrogen (Low)"},
    {"id": "gemini-helium-high", "label": "Gemini Helium (High)"},
    {"id": "gemini-pro-orchestrator-neon", "label": "Orchestrator (Neon)"},
    {"id": "gemini-pro-orchestrator", "label": "Orchestrator (Carbon)"},
    {"id": "claude-opus-5-5-high", "label": "Claude Opus 5.5 (High · vía agy)"},
    {"id": "claude-sonnet-5-5-high", "label": "Claude Sonnet 5.5 (High · vía agy)"},
]

CLAUDE_MODELS = [
    {"id": "claude-fable-5-2", "label": "Claude Fable 5.2 (suscripción)"},
    {"id": "claude-opus-5-6", "label": "Claude Opus 5.6 (suscripción)"},
    {"id": "opus", "label": "Claude Opus (suscripción)"},
    {"id": "claude-sonnet-5-6", "label": "Claude Sonnet 5.6 (suscripción)"},
    {"id": "sonnet", "label": "Claude Sonnet (suscripción)"},
    {"id": "haiku", "label": "Claude Haiku (suscripción)"},
]

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    stop_ev = asyncio.Event()

    async def _scheduler_loop():
        from studio.social_scheduler import process_due_jobs

        while not stop_ev.is_set():
            try:
                await asyncio.to_thread(process_due_jobs)
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_ev.wait(), timeout=60.0)
            except asyncio.TimeoutError:
                pass

    async def _vistas_loop():      # el autor, 24 dic 2026: las vistas solas cada 2 horas; las recomendaciones, solo con su botón
        from studio import comunidad

        while not stop_ev.is_set():
            try:
                await asyncio.to_thread(comunidad.vistas_al_dia)
            except Exception:
                pass
            try:
                await asyncio.wait_for(stop_ev.wait(), timeout=300.0)
            except asyncio.TimeoutError:
                pass

    task = asyncio.create_task(_scheduler_loop())
    vistas = asyncio.create_task(_vistas_loop())
    try:
        yield
    finally:
        stop_ev.set()
        task.cancel()
        vistas.cancel()


app = FastAPI(title="Trendverso Studio", version="1.0.0", lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",   # solo páginas de esta Mac: aquí se guardan claves
    allow_methods=["*"],
    allow_headers=["*"],
)


def _legacy_output_dir() -> Path | None:
    cfg = load_agents_config()
    raw = str(cfg.get("legacy_output_dir") or "").strip()
    if not raw:
        return None
    p = Path(raw)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    return p if p.is_dir() else None


def _jload(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _load_dotenv_keys() -> dict[str, bool]:
    """Devuelve solo booleanos de existencia de claves (NUNCA sus valores)."""
    env_file = ROOT / ".env"
    found: dict[str, str] = {}
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            found[k.strip()] = v.strip().strip('"').strip("'")
    for k in (
        "ELEVENLABS_API_KEY",
        "YOUTUBE_API_KEY",
        "META_PAGE_ACCESS_TOKEN",
        "TIKTOK_ACCESS_TOKEN",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "POLLINATIONS_TOKEN",
    ):
        if os.environ.get(k):
            found[k] = os.environ[k]
    return {
        "elevenlabs": bool(found.get("ELEVENLABS_API_KEY")),
        "youtube": bool(found.get("YOUTUBE_API_KEY")),
        "meta": bool(found.get("META_PAGE_ACCESS_TOKEN")),
        "tiktok": bool(found.get("TIKTOK_ACCESS_TOKEN")),
        "anthropic_api": bool(found.get("ANTHROPIC_API_KEY")),
        "openai": bool(found.get("OPENAI_API_KEY")),
        "pollinations": bool(found.get("POLLINATIONS_TOKEN")),
    }


def _read_pids() -> list[dict[str, Any]]:
    data = _jload(PIDS_FILE)
    return data if isinstance(data, list) else []


def _write_pids(items: list[dict[str, Any]]) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    PIDS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _pid_cwd(pid: int) -> str:
    """Devuelve el directorio de trabajo actual de `pid` usando `lsof` (o cadena vacía)."""
    try:
        out = subprocess.run(
            ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
            capture_output=True,
            text=True,
            timeout=2,
        ).stdout
        for line in out.splitlines():
            if line.startswith("n"):
                return line[1:].strip()
    except Exception:
        pass
    return ""


def _trendverso_processes() -> list[dict[str, Any]]:
    """Lista únicamente procesos pertenecientes a THIS workspace (`/ruta/a/trendverso`)."""
    tracked = {int(x["pid"]): x for x in _read_pids() if isinstance(x, dict) and x.get("pid")}
    active: list[dict[str, Any]] = []
    root_resolved = ROOT.resolve()
    root_str = str(root_resolved)
    try:
        out = subprocess.run(["ps", "-Ao", "pid=,ppid=,command="], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        out = ""
    for raw in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+(.*)$", raw)
        if not m:
            continue
        pid, ppid, cmd = int(m[1]), int(m[2]), m[3]
        if "Redes Sociales" in cmd or "studio/server.py" in cmd:
            continue
        is_pipeline = " -m trendverso" in cmd or "rerender_libre.py" in cmd
        if not is_pipeline:
            continue
        is_this_root = (root_str in cmd) or (pid in tracked)
        if not is_this_root:
            cwd = _pid_cwd(pid)
            if not cwd or "Redes Sociales" in cwd:
                continue
            try:
                is_this_root = Path(cwd).resolve() == root_resolved
            except Exception:
                is_this_root = cwd == root_str
        if is_this_root:
            active.append({
                "pid": pid,
                "ppid": ppid,
                "cmd": cmd[:180],
                "meta": tracked.get(pid, {}),
            })
    # Limpiar tracked muertos
    alive_tracked = [x for x in tracked.values() if _pid_alive(int(x["pid"]))]
    if len(alive_tracked) != len(tracked):
        _write_pids(alive_tracked)
    return active


def _energia() -> str:
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=3).stdout
        return "bateria" if "Battery Power" in out else "cargador"
    except Exception:
        return "desconocido"


def _check_agy_auth() -> dict[str, Any]:
    exe = find_agy()
    if not exe:
        return {"installed": False, "path": None, "authenticated": False, "detail": "agy no instalado"}
    auth_dir = Path.home() / ".gemini" / "antigravity"
    has_state = auth_dir.exists()
    return {
        "installed": True,
        "path": exe,
        "authenticated": has_state,
        "detail": "Binario instalado; usa 'Probar conexión' para verificar cuota activa." if has_state else "Ejecuta `agy` en Terminal para iniciar sesión.",
    }


def _check_claude_auth() -> dict[str, Any]:
    exe = find_claude()
    if not exe:
        return {"installed": False, "path": None, "authenticated": False, "detail": "claude no instalado"}
    cfg = Path.home() / ".claude"
    return {
        "installed": True,
        "path": exe,
        "authenticated": cfg.exists(),
        "detail": "Claude Code listo" if cfg.exists() else "Ejecuta `claude` y `/login`.",
    }


def _read_telemetry(limit: int = 100) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    if TELEMETRY_PATH.exists():
        for raw in TELEMETRY_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[-500:]:
            try:
                events.append(json.loads(raw))
            except Exception:
                pass
    by_provider: dict[str, dict[str, Any]] = {}
    failovers = 0
    for ev in events:
        prov = ev.get("provider") or "unknown"
        st = by_provider.setdefault(prov, {"calls": 0, "ok": 0, "errors": 0, "quota_errors": 0, "total_s": 0.0, "tokens": 0})
        st["calls"] += 1
        st["total_s"] += float(ev.get("duration_s") or 0)
        if ev.get("status") == "ok":
            st["ok"] += 1
        elif ev.get("status") == "quota_error":
            st["quota_errors"] += 1
        else:
            st["errors"] += 1
        usage = ev.get("usage") or {}
        st["tokens"] += int(usage.get("total_tokens") or 0)
        if ev.get("fallback_from"):
            failovers += 1
    for st in by_provider.values():
        st["avg_s"] = round(st["total_s"] / max(1, st["calls"]), 2)
        st["total_s"] = round(st["total_s"], 1)
    return {
        "total_calls": len(events),
        "failovers": failovers,
        "by_provider": by_provider,
        "recent": list(reversed(events[-limit:])),
    }


# ───────────────────────── Parseo de logs / estado ─────────────────────────
def _log_start(path: Path) -> datetime:
    m = re.search(r"(\d{4})-(\d\d)-(\d\d)-(\d\d)(\d\d)", path.name)
    if m:
        y, mo, d, h, mi = map(int, m.groups())
        return datetime(y, mo, d, h, mi)
    return datetime.fromtimestamp(path.stat().st_mtime)


def _parse_log(path: Path) -> list[dict[str, Any]]:
    base = _log_start(path)
    day = base.replace(hour=0, minute=0, second=0, microsecond=0)
    events, last = [], None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE_RE.match(raw)
        if m:
            h, mi, s = int(m[1]), int(m[2]), int(m[3])
            t = day + timedelta(hours=h, minutes=mi, seconds=s)
            while t < base - timedelta(hours=1):
                t += timedelta(days=1)
            last = t
            events.append({"t": t, "who": m[4], "msg": m[5]})
        elif raw.strip():
            events.append({"t": last or base, "who": "", "msg": raw.strip()})
    return events


def _latest_log() -> Path | None:
    if not LOGS.exists():
        return None
    ignored = {"studio.log"}
    all_logs = sorted(
        (
            p
            for p in LOGS.glob("*.log")
            if p.stat().st_size > 0 and p.name not in ignored and not p.name.startswith("studio-queue-")
        ),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    preferred_prefixes = ("corto-", "largo-", "rehacer-", "rerender-")
    preferred = [p for p in all_logs if p.name.startswith(preferred_prefixes)]
    return (preferred or all_logs)[0] if (preferred or all_logs) else None


def _averages() -> dict[str, Any]:
    data: dict[str, dict[str, list[float]]] = {"corto": {}, "largo": {}}
    if LOGS.exists():
        for p in LOGS.glob("*.log"):
            k = "largo" if "largo" in p.name else "corto"
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.search(r"✓ (\w+) \(([\d.]+) s\)", line)
                if m and float(m[2]) > 0.5:
                    data[k].setdefault(m[1], []).append(float(m[2]))
    import statistics
    out: dict[str, Any] = {}
    for k in ("corto", "largo"):
        out[k] = {s: round(statistics.median(data[k][s][-5:])) if data[k].get(s) else DEFAULT_AVG[k][s] for s in ORDER}
        out[k]["_n"] = {s: len(data[k].get(s, [])) for s in ORDER}
    return out


def _run_dir_for(events: list[dict[str, Any]]) -> Path | None:
    for e in events:
        m = re.search(r"(?:→|Resultado en:|pendiente \()\s*(\S.*?)(?:\)|$)", e["msg"])
        if m:
            name = Path(m[1].split(":")[0].strip()).name
            for cand in sorted(LOCAL_OUT.glob("20*"), reverse=True):
                if cand.name == name or (name.endswith("-live") and cand.name.startswith(name[:15])):
                    return cand
    runs = sorted((p for p in LOCAL_OUT.glob("20[0-9]*") if p.is_dir()), reverse=True) if LOCAL_OUT.exists() else []
    def tocado(r: Path) -> float:      # al rehacer, el log no dice la carpeta: es la que se está moviendo, no la más nueva
        return max((p.stat().st_mtime for p in (r, r / "video3d", r / "video3d" / "cuadros") if p.exists()), default=0.0)
    if any("Video 3D" in e["msg"] or e["msg"].startswith("Editor → VoiceGenerator") for e in events):
        runs = sorted(runs[:60], key=tocado, reverse=True)
    return runs[0] if runs else None


def _best_video(run: Path) -> Path | None:
    skip = ("video_v1", "video_suelto", "video_v2_pausas", "video_antes", "film")
    vids = [p for p in run.glob("*.mp4") if not p.name.startswith(skip)]
    if not vids:
        vids = list(run.glob("*.mp4"))
    if not vids:
        return None
    finals = [p for p in vids if "final" in p.name or p.name != "video.mp4"]
    return max(finals or vids, key=lambda p: p.stat().st_mtime)


def _active_worker(procs: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Identifica el subproceso activo (agy, claude, blender, ffmpeg, remotion...) del pipeline actual."""
    if not procs:
        return None
    roots = {int(p["pid"]) for p in procs if p.get("pid")}
    if not roots:
        return None
    try:
        out = subprocess.run(["ps", "-Ao", "pid=,ppid=,%cpu=,etime=,command="], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        return None

    children: dict[int, list[dict[str, Any]]] = {}
    for raw in out.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+([\d.]+)\s+(\S+)\s+(.*)$", raw)
        if not m:
            continue
        pid, ppid, cpu, elapsed, cmd = int(m[1]), int(m[2]), float(m[3]), m[4], m[5]
        if "Redes Sociales" in cmd:
            continue
        children.setdefault(ppid, []).append({"pid": pid, "ppid": ppid, "cpu": cpu, "elapsed": elapsed, "cmd": cmd})

    descendants: list[dict[str, Any]] = []
    queue_pids = list(roots)
    seen = set(roots)
    while queue_pids:
        cur = queue_pids.pop(0)
        for ch in children.get(cur, []):
            cpid = ch["pid"]
            if cpid not in seen:
                seen.add(cpid)
                descendants.append(ch)
                queue_pids.append(cpid)

    markers = (
        ("/agy ", "agy"),
        ("agy -p", "agy"),
        ("/claude ", "claude"),
        ("claude -p", "claude"),
        ("blender", "blender"),
        ("remotion", "remotion"),
        ("ffmpeg", "ffmpeg"),
        ("yt_dlp", "yt-dlp"),
        ("node ", "node"),
    )
    for item in reversed(descendants):
        cmd = item["cmd"]
        if "caffeinate" in cmd or cmd.startswith("bash "):
            continue
        for token, name in markers:
            if token in cmd:
                mm = re.search(r"--model\s+([^\s]+)", cmd)
                return {
                    "name": name,
                    "model": mm.group(1) if mm else "",
                    "pid": item["pid"],
                    "cpu": item["cpu"],
                    "elapsed": item["elapsed"],
                }
    return None


def _topic_title_from_procs(procs: list[dict[str, Any]]) -> str:
    """Extrae el título del tema desde TV_NICHO_FILE en los procesos activos si aún no existe pick.json."""
    root_resolved = ROOT.resolve()
    for p in procs:
        cmd = str(p.get("cmd") or "")
        m = re.search(r"TV_NICHO_FILE=([^\s]+)", cmd)
        if not m:
            continue
        raw_path = m.group(1).strip().strip('"').strip("'")
        cand = Path(raw_path)
        if not cand.is_absolute():
            cand = (root_resolved / cand).resolve()
        else:
            cand = cand.resolve()
        if root_resolved not in cand.parents or not cand.exists():
            continue
        txt = cand.read_text(encoding="utf-8", errors="ignore")
        tm = re.search(r"TEMA FIJO:\s*(.+)", txt, re.I)
        if tm:
            return tm.group(1).strip().rstrip(".")
        for line in txt.splitlines():
            clean = re.sub(r"^\[(YOUTUBE|FACEBOOK|INSTAGRAM|TIKTOK)\]\s*", "", line.strip(), flags=re.I)
            if clean:
                return clean[:120]
    return ""


def _platform_from_procs(procs: list[dict[str, Any]]) -> str:
    for p in procs:
        m = re.search(r"TV_PLATAFORMA=([a-zA-Z0-9_-]+)", str(p.get("cmd") or ""))
        if m:
            return m.group(1).lower()
    return ""


def _resumed_start_step(ev: list[dict[str, Any]]) -> str | None:
    """Detecta desde qué paso se reanudó una ejecución para marcar los previos como listos."""
    for e in ev[:12]:
        msg = str(e.get("msg") or "")
        if msg.startswith("Retomo solo la animación"):   # --from montaje: todo lo anterior ya está hecho
            return "editor"
        m = re.search(r"(?:lo termino desde|Retomando .* desde)\s+'?(\w+)'?", msg, re.I)
        if m:
            raw = m.group(1).lower()
            mapped = ALIAS.get(raw, "editor" if raw in ("voices", "voz") else raw)
            if mapped in ORDER:
                return mapped
    head_who = " ".join(str(e.get("who") or "") for e in ev[:10]).lower()
    if any(k in head_who for k in ("investigador", "trend_hunter", "productor", "guionista")):
        return None
    for marker, step in (
        ("trendverso.editor", "editor"),
        ("trendverso.voice_generator", "editor"),
        ("trendverso.miniatura", "miniatura"),
        ("trendverso.evaluador", "evaluador"),
    ):
        if marker in head_who:
            return step
    return None


def _sin_investigador(ev: list[dict[str, Any]]) -> bool:
    """La parte 2 de una película usa la investigación de la parte 1: empieza en el Productor (25 dic 2026: Studio la mostraba trabada en «Investigador»)."""
    quien = [str(e.get("who") or "") for e in ev]
    prod = next((i for i, w in enumerate(quien) if w == "trendverso.productor"), None)
    return prod is not None and not any(w == "trendverso.investigador" for w in quien[:prod])


def _descanso() -> str:
    """Hora (ISO) en que termina el descanso entre videos, o «» si no se está descansando. Lo escribe scripts/_descanso.sh."""
    try:
        pid, fin = (int(x) for x in (LOGS / "DESCANSO").read_text().split())
        return datetime.fromtimestamp(fin).isoformat() if _pid_alive(pid) else ""
    except (OSError, ValueError):
        return ""


def _compute_status() -> dict[str, Any]:
    res = _estado_video()
    fin = _descanso()
    if fin:
        hora = datetime.fromisoformat(fin).strftime("%I:%M %p").lstrip("0")
        res.update(descanso=fin, eta=None)
        res["recs"] = [{"lvl": "ok", "txt": f"La Mac descansa hasta las {hora} para enfriarse. Después sigue la cola sola; con «Iniciar Cola» arranca ya."}, *res.get("recs", [])]
    return res


def _estado_video() -> dict[str, Any]:
    procs = _trendverso_processes()
    paused = PAUSA_FILE.exists()
    avg = _averages()
    log = _latest_log()
    queue_data = _list_queue()
    telemetry = _read_telemetry(limit=15)
    agents_cfg = load_agents_config()

    if not log:
        return {
            "ok": True,
            "idle": True,
            "paused": paused,
            "running": bool(procs),
            "processes": procs,
            "queue_counts": {
                "temas": len(queue_data["temas"]),
                "rehacer": len(queue_data["rehacer"]),
                "rerender": len(queue_data["rerender"]),
            },
            "progress_pct": 0,
            "active_worker": _active_worker(procs),
            "steps": [
                {"key": k, "label": NAMES[k], "state": "manual" if k == "publish" else "pendiente", "avg": avg["corto"][k]}
                for k in ORDER
            ],
            "activity": [],
            "recs": [{"lvl": "ok", "txt": "Trendverso Studio listo. Agrega un tema o lanza una prueba desde Estudio en Vivo."}],
            "power": _energia(),
            "telemetry": telemetry,
            "agents_summary": {k: {"provider": v.get("provider"), "model": v.get("model")} for k, v in (agents_cfg.get("roles") or {}).items()},
        }

    ev = _parse_log(log)
    kind = "largo" if "largo" in log.name else "corto"
    A = avg[kind]
    now = datetime.now()
    text = "\n".join(e["msg"] for e in ev)
    run = _run_dir_for(ev)
    started = ev[0]["t"] if ev else _log_start(log)

    done: dict[str, dict[str, Any]] = {}
    for e in ev:
        mm = re.search(r"✓ (\w+) \(([\d.]+) s\)", e["msg"])
        if mm:
            done[mm[1]] = {"secs": float(mm[2]), "end": e["t"]}
    if "editor" not in done and "Retomo solo la animación" in text:   # ese modo no escribe «✓ editor»
        listo = next((e for e in ev if e["msg"].startswith("Video listo (animador libre")), None)
        if listo:
            done["editor"] = {"secs": max(0.0, (listo["t"] - started).total_seconds()), "end": listo["t"]}
    finished = "Resultado en:" in text or "Frases regrabadas" in text
    error = "Traceback (most recent call last)" in text
    alive = bool(procs) or ((now - datetime.fromtimestamp(log.stat().st_mtime)) < timedelta(minutes=15) and not finished and not error)

    resumed_step = _resumed_start_step(ev)
    resumed_idx = ORDER.index(resumed_step) if resumed_step in ORDER else -1
    if _sin_investigador(ev):
        resumed_idx = max(resumed_idx, ORDER.index("productor"))

    steps, current, prev_end = [], None, started
    overdue_step: dict[str, Any] | None = None
    for idx, key in enumerate(ORDER):
        s: dict[str, Any] = {"key": key, "label": NAMES[key], "avg": A[key], "n": A["_n"][key]}
        if key == "publish":
            s["state"] = "manual"
        elif key in done:
            s.update(state="listo", secs=round(done[key]["secs"]))
            prev_end = done[key]["end"]
        elif resumed_idx > idx:
            s.update(state="listo", resumed=True)
        elif current is None and not finished:
            current = key
            elapsed_s = round(max(0, (now - prev_end).total_seconds()))
            expected_s = max(int(s["avg"] or 0), int(DEFAULT_AVG[kind].get(key, 300)))
            overtime_s = max(0, elapsed_s - expected_s)
            overdue = bool(alive and elapsed_s > expected_s)
            s["state"] = "error" if error else ("en_curso" if alive else "pausa")
            s["secs"] = elapsed_s
            s["expected_s"] = expected_s
            s["overtime_s"] = overtime_s
            s["overdue"] = overdue
            if overdue:
                overdue_step = {
                    "key": key,
                    "label": s["label"],
                    "secs": elapsed_s,
                    "expected_s": expected_s,
                    "overtime_s": overtime_s,
                }
        else:
            s["state"] = "pendiente" if not finished else "omitido"
        steps.append(s)

    remaining = 0
    for s in steps:
        if s["state"] == "pendiente" and s["key"] != "publish":
            remaining += s["avg"]
        elif s["state"] == "en_curso":
            remaining += max(30, s["avg"] - s.get("secs", 0))
    eta = (now + timedelta(seconds=remaining)) if (current and alive) else None

    total_steps = max(1, sum(1 for s in steps if s["key"] != "publish"))
    if finished:
        progress_pct = 100
    else:
        units = 0.0
        has_active = False
        for s in steps:
            if s["key"] == "publish":
                continue
            if s["state"] == "listo":
                units += 1.0
            elif s["state"] == "en_curso":
                has_active = True
                frac = float(s.get("secs") or 0) / max(30.0, float(s.get("avg") or 60))
                units += min(0.92, max(0.08, frac))
        progress_pct = round((units / total_steps) * 100)
        if has_active:
            progress_pct = min(99, max(1, progress_pct))

    info: dict[str, Any] = {}
    if run:
        pick, story, plan, review = (_jload(run / n) for n in ("pick.json", "story.json", "plan.json", "review.json"))
        info = {"run": run.name, "source": "local"}
        if isinstance(story, dict):
            info.update(title=story.get("title"), hook=story.get("hook"), format=story.get("format"), scenes=len(story.get("scenes", [])))
        elif isinstance(pick, dict):
            info["title"] = (pick.get("trend") or {}).get("title")
        if isinstance(plan, dict):
            info["plan"] = plan
        ev_ = _jload(run / "evaluacion.json")
        if isinstance(ev_, dict):
            info["evaluacion"] = ev_
        if isinstance(review, dict):
            info["review"] = review
        vid = _best_video(run)
        if vid:
            info["video"] = f"/media/local/{urllib.parse.quote(run.name)}/{urllib.parse.quote(vid.name)}"
        if (run / "plataforma.txt").exists():
            info["platform"] = (run / "plataforma.txt").read_text(encoding="utf-8", errors="ignore").strip()

    if not info.get("title"):
        proc_title = _topic_title_from_procs(procs)
        if proc_title:
            info["title"] = proc_title
    if not info.get("platform"):
        proc_plat = _platform_from_procs(procs)
        if proc_plat:
            info["platform"] = proc_plat

    recs = []
    if overdue_step:
        em, es = divmod(overdue_step["secs"], 60)
        exp_m = max(1, round(overdue_step["expected_s"] / 60))
        if overdue_step["secs"] >= overdue_step["expected_s"] * 1.5:
            recs.append({
                "lvl": "alta",
                "txt": f"⚠️ {overdue_step['label']} lleva {em}m {es:02d}s (esperado ~{exp_m}m). Revisa la consola en vivo por si se bloqueó.",
            })
        else:
            recs.append({
                "lvl": "media",
                "txt": f"⏱️ {overdue_step['label']} lleva más tiempo del esperado ({em}m {es:02d}s vs ~{exp_m}m).",
            })
    if paused:
        recs.append({"lvl": "media", "txt": "Cola en PAUSA (logs/PAUSA activo)."})
    if _energia() == "bateria" and alive:
        recs.append({"lvl": "alta", "txt": "La Mac está con batería: conéctala al cargador para evitar suspensión."})
    if error:
        recs.append({"lvl": "alta", "txt": f"La última ejecución ({log.name}) tuvo un error. Revisa la consola en vivo."})
    if finished and info.get("video"):
        recs.append({"lvl": "ok", "txt": "Último video terminado y listo para revisión."})

    activity = [{"t": e["t"].strftime("%I:%M:%S %p").lstrip("0"), "who": e["who"].split(".")[-1], "msg": e["msg"][:300]} for e in ev[-60:]]
    res = {
        "ok": True,
        "idle": False,
        "paused": paused,
        "running": bool(procs),
        "processes": procs,
        "log": log.name,
        "kind": kind,
        "started": started.isoformat(),
        "finished": finished,
        "error": error,
        "alive": alive,
        "current": current,
        "overdue_step": overdue_step,
        "progress_pct": progress_pct,
        "active_worker": _active_worker(procs),
        "steps": steps,
        "eta": eta.isoformat() if eta else None,
        "remaining": round(remaining),
        "info": info,
        "activity": activity,
        "recs": recs,
        "power": _energia(),
        "queue_counts": {
            "temas": len(queue_data["temas"]),
            "rehacer": len(queue_data["rehacer"]),
            "rerender": len(queue_data["rerender"]),
        },
        "telemetry": telemetry,
        "agents_summary": {k: {"provider": v.get("provider"), "model": v.get("model")} for k, v in (agents_cfg.get("roles") or {}).items()},
    }
    if progreso_canicas.es_canicas(ev):
        return progreso_canicas.ajustar(res, ev, started, now)
    return progreso_3d.ajustar(res, ev, started, now, run) if progreso_3d.es_3d(ev, procs) else res


def _list_queue() -> dict[str, Any]:
    def read_folder(folder: Path) -> list[dict[str, Any]]:
        if not folder.exists():
            return []
        items = []
        for p in sorted(folder.glob("*.txt")):
            txt = p.read_text(encoding="utf-8", errors="ignore").strip()
            m_pl = re.match(r"^\[(YOUTUBE|FACEBOOK|INSTAGRAM|TIKTOK)\]\s*(.*)$", txt, re.I | re.S)
            platform = m_pl.group(1).lower() if m_pl else "auto"
            body = m_pl.group(2).strip() if m_pl else txt
            items.append({"name": p.name, "platform": platform, "content": txt, "summary": body[:160]})
        return items

    return {
        "paused": PAUSA_FILE.exists(),
        "temas": read_folder(TEMAS_DIR),
        "rehacer": read_folder(REHACER_DIR),
        "rerender": read_folder(RERENDER_DIR),
    }


def _summarize_run(run: Path, source: str) -> dict[str, Any] | None:
    if not run.is_dir() or run.name.startswith("_") or run.name.endswith("-live"):
        return None
    story = _jload(run / "story.json") or {}
    review = _jload(run / "review.json") or {}
    eval_ = _jload(run / "evaluacion.json") or {}
    vid = _best_video(run)
    platform = (run / "plataforma.txt").read_text(encoding="utf-8", errors="ignore").strip() if (run / "plataforma.txt").exists() else ""
    mtime = vid.stat().st_mtime if vid else run.stat().st_mtime
    when = datetime.fromtimestamp(mtime)
    minis = [
        f"/media/{source}/{urllib.parse.quote(run.name)}/miniaturas/miniatura_{k}.png"
        for k in ("youtube", "tiktok", "facebook", "instagram")
        if (run / "miniaturas" / f"miniatura_{k}.png").exists()
    ]
    return {
        "run": run.name,
        "source": source,
        "readonly": source == "archive",
        "title": (story.get("title") if isinstance(story, dict) else None) or run.name.replace("-", " ").title(),
        "format": story.get("format") if isinstance(story, dict) else None,
        "platform": platform or "multi",
        "has_video": vid is not None,
        "video": f"/media/{source}/{urllib.parse.quote(run.name)}/{urllib.parse.quote(vid.name)}" if vid else None,
        "minis": minis,
        "score": (eval_.get("nota") if isinstance(eval_, dict) else None) or (review.get("quality_score") if isinstance(review, dict) else None),
        "approved": review.get("approved") if isinstance(review, dict) else None,
        "date": when.strftime("%Y-%m-%d %H:%M"),
        "mtime": mtime,
    }


def _resolve_run_dir(source: str, name: str) -> Path:
    if source == "local":
        base = LOCAL_OUT.resolve()
    elif source == "archive":
        leg = _legacy_output_dir()
        if not leg:
            raise HTTPException(404, "Archivo de Redes Sociales no disponible")
        base = leg.resolve()
    else:
        raise HTTPException(400, "Fuente inválida (usa local o archive)")
    target = (base / name).resolve()
    if base not in target.parents or not target.is_dir():
        raise HTTPException(404, "Carpeta de video no encontrada")
    return target


# ───────────────────────── Modelos Pydantic ─────────────────────────
class PipelineStartReq(BaseModel):
    mode: str = Field(default="mock", pattern="^(mock|single|queue)$")
    platform: str = ""
    until: str = "evaluador"
    topic_title: str = ""
    topic_prompt: str = ""
    topic_cierre: str = ""
    random_topic: bool = False


class ResumeReq(BaseModel):
    run: str
    start: str = "editor"
    until: str = "evaluador"


class PauseReq(BaseModel):
    paused: bool


class TopicCreateReq(BaseModel):
    platform: str = "facebook"
    title: str
    prompt: str = ""
    animation: str = ""
    cierre: str = ""
    voice_mode: str = "default"


class ReorderReq(BaseModel):
    names: list[str]


class QueueRunRefReq(BaseModel):
    run: str


class RedoFullReq(BaseModel):
    start_now: bool = True


class AgentTestReq(BaseModel):
    provider: str
    model: str = ""


class PatchLineReq(BaseModel):
    scene_index: int
    line_index: int
    text: str
    say: str = ""
    action: str = Field(default="save_only", pattern="^(save_only|enqueue_rehacer|rerecord_scene)$")


class ApproveReq(BaseModel):
    platform: str = ""
    date: str = ""
    time: str = "08:00"
    notes: str = ""


class BrandFileReq(BaseModel):
    content: str


class SocialSettingsReq(BaseModel):
    auto_scheduler_enabled: bool | None = None
    global_dry_run: bool | None = None
    slots: dict[str, list[str]] | None = None


class MetaConnectReq(BaseModel):
    user_token: str
    app_secret: str
    app_id: str = ""
    page_name: str = ""


class SocialScheduleItemReq(BaseModel):
    platform: str
    scheduled_at: str = ""
    title: str = ""
    caption: str = ""
    tags: list[str] | None = None
    thumb_rel: str = ""
    mode: str = "auto"


class ShortenCaptionReq(BaseModel):
    caption: str
    max_chars: int = 390


class SocialScheduleReq(BaseModel):
    source: str = "local"
    run: str
    dry_run: bool | None = None
    items: list[SocialScheduleItemReq]


# ───────────────────────── Endpoints: Salud y Herramientas ─────────────────────────
@app.get("/api/health")
def api_health():
    settings = load_settings()
    remotion_ready = (ROOT / "animador-remotion" / "node_modules" / "remotion").exists()
    return {
        "ok": True,
        "workspace": str(ROOT),
        "port": STUDIO_PORT,
        "legacy_archive_available": _legacy_output_dir() is not None,
        "legacy_archive_path": str(_legacy_output_dir()) if _legacy_output_dir() else None,
        "power": _energia(),
        "providers": {
            "claude_code": _check_claude_auth(),
            "agy": _check_agy_auth(),
        },
        "tools": {
            "python_venv": (ROOT / ".venv" / "bin" / "python").exists(),
            "ffmpeg": shutil.which("ffmpeg") is not None,
            "blender": shutil.which("blender") is not None,
            "node": shutil.which("node") is not None,
            "remotion": remotion_ready,
            "mcp_config": (ROOT / ".agents" / "mcp_config.json").exists(),
        },
        "keys": _load_dotenv_keys(),
        "google_media": __import__("trendverso.google_media", fromlist=["resumen_gasto"]).resumen_gasto(),
        "settings_mode": settings.mode,
        "llm_backend": settings.llm_backend,
    }


@app.get("/api/tools")
def api_tools():
    return api_health()


@app.get("/api/status")
def api_status():
    return _compute_status()


@app.get("/api/logs/stream")
async def api_logs_stream(request: Request):
    async def gen():
        last_key = ""
        last_pos = 0
        while True:
            if await request.is_disconnected():
                break
            log = _latest_log()
            if log and log.exists():
                key = str(log)
                if key != last_key:
                    last_key = key
                    txt = log.read_text(encoding="utf-8", errors="replace")
                    lines = txt.splitlines()[-80:]
                    last_pos = log.stat().st_size
                    payload = json.dumps({"log": log.name, "lines": lines, "reset": True}, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
                else:
                    size = log.stat().st_size
                    if size > last_pos:
                        with open(log, "r", encoding="utf-8", errors="replace") as fh:
                            fh.seek(last_pos)
                            chunk = fh.read()
                            last_pos = fh.tell()
                        new_lines = [ln for ln in chunk.splitlines() if ln.strip()]
                        if new_lines:
                            payload = json.dumps({"log": log.name, "lines": new_lines}, ensure_ascii=False)
                            yield f"data: {payload}\n\n"
                    elif size < last_pos:
                        last_pos = 0
            await asyncio.sleep(1.5)

    return StreamingResponse(gen(), media_type="text/event-stream")


# ───────────────────────── Endpoints: Control del Pipeline ─────────────────────────
@app.get("/api/topics/random")
def api_topics_random(platform: str = "facebook", exclude: str = ""):
    return _tema_random(platform, exclude)


def _tema_random(platform: str, exclude: str = "") -> dict[str, Any]:
    """Primero las ideas originales sin usar; si no hay, la lista fija."""
    idea = idea_generator.tema_random(ROOT, (platform or "").strip().lower(), exclude=exclude)
    return idea or pick_random_topic(platform=platform, root=ROOT, exclude=exclude, legacy_output=_legacy_output_dir())


class IdeasReq(BaseModel):
    platform: str = "facebook"
    n: int = 8
    inspiracion: str = ""


@app.get("/api/topics/ideas")
def api_ideas_list(platform: str = "facebook"):
    red = platform.strip().lower()
    return {"ok": True, "ideas": idea_generator.ideas_nuevas(ROOT, red) if red in idea_generator.REDES else []}


@app.post("/api/topics/ideas")
def api_ideas_generate(req: IdeasReq):
    try:
        return idea_generator.generar_ideas(ROOT, req.platform.strip().lower(), req.n, req.inspiracion, _legacy_output_dir())
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    except Exception as e:
        raise HTTPException(503, f"No se pudieron generar las ideas: {str(e)[:250]}") from None


@app.delete("/api/topics/ideas/{platform}/{idea_id}")
def api_ideas_discard(platform: str, idea_id: str):
    red = platform.strip().lower()
    if red not in idea_generator.REDES or not idea_generator.cambiar_estado(ROOT, red, idea_id, "descartada"):
        raise HTTPException(404, "Idea no encontrada")
    return {"ok": True, "ideas": idea_generator.ideas_nuevas(ROOT, red)}


@app.post("/api/pipeline/start")
def api_pipeline_start(req: PipelineStartReq):
    LOGS.mkdir(parents=True, exist_ok=True)
    py = str(ROOT / ".venv" / "bin" / "python")
    chosen_topic: dict[str, Any] | None = None
    unpaused = False
    if req.mode == "queue":
        if PAUSA_FILE.exists():
            PAUSA_FILE.unlink()
            unpaused = True
        if _descanso():
            (LOGS / "DESCANSO").unlink(missing_ok=True)
            return {"ok": True, "unpaused": unpaused, "detail": "Descanso terminado: el siguiente video arranca en unos segundos."}
        procs = _trendverso_processes()
        if procs:
            latest = _latest_log()
            pid = int(procs[0]["pid"])
            return {
                "ok": True,
                "already_running": True,
                "unpaused": unpaused,
                "pid": pid,
                "log": latest.name if latest else "",
                "detail": f"Ya hay un video produciéndose ahora (PID {pid}). La cola continuará automáticamente al terminar.",
            }
        q = _list_queue()
        if not (q["temas"] or q["rehacer"] or q["rerender"]):
            raise HTTPException(400, "La cola está vacía. Agrega al menos un tema o usa 'Encolar random'.")
        cmd = ["bash", str(ROOT / "scripts" / "_Video con tema.command")]
        log_file = LOGS / f"studio-queue-{datetime.now():%Y-%m-%d-%H%M%S}.log"
        env = {**os.environ, "TV_SIN_DESCANSO": "1"}
    else:
        log_file = LOGS / f"corto-{datetime.now():%Y-%m-%d-%H%M%S}.log"
        cmd = [py, "-m", "trendverso", "--until", req.until]
        env = dict(os.environ)
        if req.mode == "single":
            cmd.insert(3, "--live")
        else:
            env["TRENDVERSO_MODE"] = "mock"
        plat = (req.platform or "").strip().lower()
        if req.random_topic or req.topic_title.strip():
            plat = plat or "facebook"
            if req.topic_title.strip():
                chosen_topic = {
                    "platform": plat,
                    "title": req.topic_title.strip(),
                    "prompt": req.topic_prompt.strip(),
                    "cierre": req.topic_cierre.strip(),
                }
            else:
                chosen_topic = _tema_random(plat)

            nichos_dir = LOGS / "nichos"
            nichos_dir.mkdir(parents=True, exist_ok=True)
            nicho_file = nichos_dir / f"live-{datetime.now():%Y%m%d-%H%M%S}-{plat}.txt"
            parts = [f"[{plat.upper()}] TEMA FIJO: {chosen_topic['title']}."]
            if chosen_topic.get("prompt"):
                parts.append(str(chosen_topic["prompt"]))
            if chosen_topic.get("cierre"):
                parts.append(f"CIERRE: {chosen_topic['cierre']}")
            tpl_text = load_niche_template_text(ROOT, plat)
            if tpl_text:
                parts.append(tpl_text)
            nicho_file.write_text("\n".join(parts) + "\n", encoding="utf-8")
            env["TV_NICHO_FILE"] = str(nicho_file)
            idea_generator.marcar_usada(ROOT, plat, chosen_topic["title"])

        if plat == "satisfactorio":   # sin agentes: lo dibuja y lo toca trendverso/satisfactorio
            cmd = [py, "-m", "trendverso.satisfactorio"]
        if plat:
            env["TV_PLATAFORMA"] = plat
            if plat == "youtube":
                env.setdefault("TARGET_SECONDS", "65")   # 24 dic 2026 (el autor): películas en dos partes cortas
                env.setdefault("TV_RANGO", "60-70")
                env.setdefault("TV_PAUSA_GANCHO", "5.0")
                env.setdefault("TV_INTRO_TRAILER", "1")
            elif plat == "instagram":   # 23 dic 2026 (el autor): análisis de cómics con narración continua
                env.setdefault("TARGET_SECONDS", "66")
                env.setdefault("TV_RANGO", "60-70")
                env.setdefault("TV_PAUSA_GANCHO", "5.0")
                env.setdefault("TV_INTRO_TRAILER", "1")
            elif plat == "facebook":   # 23 dic 2026 (el autor): guía de finanzas, narración continua
                env.setdefault("TARGET_SECONDS", "66")
                env.setdefault("TV_RANGO", "60-70")
                env.setdefault("TV_PAUSA_GANCHO", "5.0")
                env.setdefault("TV_INTRO_TRAILER", "1")
            elif plat == "tiktok":
                env.setdefault("TARGET_SECONDS", "65")
                env.setdefault("TV_PAUSA_GANCHO", "5.0")
                env.setdefault("TV_INTRO_TRAILER", "1")
                if not (LOGS / "VOZ_NORMAL").exists():
                    env.setdefault("TV_POCA_VOZ", "1")
                    env.setdefault("SCENE_PAUSE", "3.0")

    if req.mode != "queue" and plat in ("facebook", "instagram", "youtube"):   # 24 dic 2026 (el autor): todo en 3D con palitos, sin silencio tras el gancho
        env.pop("TV_PAUSA_GANCHO", None)
        env.pop("TV_INTRO_TRAILER", None)
        env.update(TV_3D_COMPLETO="1", TV_PALITOS="1")

    with open(log_file, "ab") as fh:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    pids = [x for x in _read_pids() if _pid_alive(int(x.get("pid", 0)))]
    pids.append({"pid": proc.pid, "mode": req.mode, "started": datetime.now().isoformat(), "log": log_file.name})
    _write_pids(pids)
    resp: dict[str, Any] = {"ok": True, "pid": proc.pid, "log": log_file.name, "unpaused": unpaused}
    if req.mode == "queue":
        resp["detail"] = "Cola iniciada en Trendverso" + (" (pausa desactivada)" if unpaused else "")
    if chosen_topic is not None:
        resp["topic"] = chosen_topic
    return resp


@app.post("/api/pipeline/resume")
def api_pipeline_resume(req: ResumeReq):
    run_dir = _resolve_run_dir("local", req.run)
    py = str(ROOT / ".venv" / "bin" / "python")
    log_file = LOGS / f"rehacer-{datetime.now():%Y-%m-%d-%H%M%S}.log"
    cmd = [py, "-m", "trendverso", "--live", "--resume", str(run_dir), "--from", req.start, "--until", req.until]
    with open(log_file, "ab") as fh:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    pids = [x for x in _read_pids() if _pid_alive(int(x.get("pid", 0)))]
    pids.append({"pid": proc.pid, "mode": "resume", "started": datetime.now().isoformat(), "log": log_file.name})
    _write_pids(pids)
    return {"ok": True, "pid": proc.pid, "log": log_file.name}


@app.post("/api/pipeline/stop")
def api_pipeline_stop():
    procs = _trendverso_processes()
    stopped = []
    for p in procs:
        pid = int(p["pid"])
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
            stopped.append(pid)
        except Exception:
            try:
                os.kill(pid, signal.SIGTERM)
                stopped.append(pid)
            except Exception:
                pass
    _write_pids([])
    return {"ok": True, "stopped_pids": stopped}


@app.post("/api/pipeline/pause")
def api_pipeline_pause(req: PauseReq):
    LOGS.mkdir(parents=True, exist_ok=True)
    if req.paused:
        PAUSA_FILE.write_text(f"Pausado desde Trendverso Studio el {datetime.now().isoformat()}\n", encoding="utf-8")
    elif PAUSA_FILE.exists():
        PAUSA_FILE.unlink()
    return {"ok": True, "paused": PAUSA_FILE.exists()}


# ───────────────────────── Endpoints: Cola de Producción ─────────────────────────
@app.get("/api/queue")
def api_queue():
    return _list_queue()


@app.post("/api/queue/topics")
def api_queue_add(req: TopicCreateReq):
    TEMAS_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(TEMAS_DIR.glob("*.txt"))
    next_num = 1
    for p in existing:
        m = re.match(r"^(\d+)", p.name)
        if m:
            next_num = max(next_num, int(m[1]) + 1)
    slug = re.sub(r"[^a-z0-9]+", "-", req.title.lower()).strip("-")[:36] or "tema"
    plat = req.platform.strip().upper()
    filename = f"{next_num:03d}-{plat.lower()}-{slug}.txt"
    parts = [f"[{plat}] TEMA FIJO: {req.title.strip()}."]
    if req.prompt.strip():
        parts.append(req.prompt.strip())
    if req.animation.strip():
        parts.append(f"ANIMACIÓN: {req.animation.strip()}")
    if req.cierre.strip():
        parts.append(f"CIERRE: {req.cierre.strip()}")
    if req.voice_mode == "normal":
        parts.append("VOZ: normal")
    (TEMAS_DIR / filename).write_text("\n".join(parts) + "\n", encoding="utf-8")
    idea_generator.marcar_usada(ROOT, plat.lower(), req.title)
    return {"ok": True, "name": filename, "queue": _list_queue()}


@app.delete("/api/queue/topics/{name}")
def api_queue_delete(name: str, folder: str = "temas"):
    base = {"temas": TEMAS_DIR, "rehacer": REHACER_DIR, "rerender": RERENDER_DIR}.get(folder)
    if not base:
        raise HTTPException(400, "Carpeta de cola inválida")
    target = (base / name).resolve()
    if base.resolve() not in target.parents or not target.exists():
        raise HTTPException(404, "Elemento no encontrado")
    target.unlink()
    return {"ok": True, "queue": _list_queue()}


@app.post("/api/queue/reorder")
def api_queue_reorder(req: ReorderReq):
    TEMAS_DIR.mkdir(parents=True, exist_ok=True)
    # Renombrado en dos pasos para evitar colisiones de nombres
    temps: list[tuple[Path, str]] = []
    for idx, name in enumerate(req.names, 1):
        src = (TEMAS_DIR / name).resolve()
        if TEMAS_DIR.resolve() not in src.parents or not src.exists():
            continue
        clean = re.sub(r"^\d+[-_]*", "", name)
        tmp = TEMAS_DIR / f"__tmp_{idx:03d}_{clean}"
        src.rename(tmp)
        temps.append((tmp, f"{idx:03d}-{clean}"))
    for tmp, final_name in temps:
        tmp.rename(TEMAS_DIR / final_name)
    return {"ok": True, "queue": _list_queue()}


@app.post("/api/queue/rehacer")
def api_queue_rehacer(req: QueueRunRefReq):
    run_dir = _resolve_run_dir("local", req.run)
    REHACER_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{datetime.now():%Y%m%d-%H%M%S}-{run_dir.name[:30]}.txt"
    (REHACER_DIR / fname).write_text(f"output/{run_dir.name}\n", encoding="utf-8")
    return {"ok": True, "name": fname, "queue": _list_queue()}


@app.post("/api/queue/rerender")
def api_queue_rerender(req: QueueRunRefReq):
    run_dir = _resolve_run_dir("local", req.run)
    RERENDER_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{datetime.now():%Y%m%d-%H%M%S}-{run_dir.name[:30]}.txt"
    (RERENDER_DIR / fname).write_text(f"output/{run_dir.name}\n", encoding="utf-8")
    return {"ok": True, "name": fname, "queue": _list_queue()}


# ───────────────────────── Endpoints: Agentes, Modelos y Telemetría ─────────────────────────
@app.get("/api/agents")
def api_agents_get():
    cfg = load_agents_config()
    return {
        "config": cfg,
        "catalogs": {
            "claude_code": CLAUDE_MODELS,
            "agy": AGY_MODELS,
        },
        "providers_health": {
            "claude_code": _check_claude_auth(),
            "agy": _check_agy_auth(),
        },
    }


@app.put("/api/agents")
async def api_agents_put(request: Request):
    body = await request.json()
    if not isinstance(body, dict) or "roles" not in body:
        raise HTTPException(400, "Se esperaba un objeto con `roles`")
    current = load_agents_config()
    current["auto_failover"] = bool(body.get("auto_failover", current.get("auto_failover", True)))
    if "default_primary" in body:
        current["default_primary"] = body["default_primary"]
    if "default_fallback" in body:
        current["default_fallback"] = body["default_fallback"]
    current["roles"] = body["roles"]
    saved = save_agents_config(current)
    return {"ok": True, "config": saved}


@app.post("/api/agents/test")
def api_agents_test(req: AgentTestReq):
    settings = load_settings()
    settings.llm_backend = req.provider
    model = req.model or ("gemini-4-hydrogen-low" if req.provider == "agy" else "haiku")
    # Desactivar failover temporalmente usando ruta directa para probar el proveedor exacto elegido
    t0 = time.monotonic()
    try:
        from trendverso.providers_router import _run_json_provider

        data, usage = _run_json_provider(
            req.provider,
            model,
            "low",
            settings,
            system="Devuelve estrictamente JSON.",
            prompt='Responde con {"ok": true, "provider": "' + req.provider + '", "pong": "listo"}',
            schema={
                "type": "object",
                "required": ["ok", "pong"],
                "properties": {"ok": {"type": "boolean"}, "provider": {"type": "string"}, "pong": {"type": "string"}},
            },
            max_tokens=500,
            tools="",
        )
        return {
            "ok": True,
            "provider": req.provider,
            "model": model,
            "duration_s": round(time.monotonic() - t0, 2),
            "data": data,
            "usage": usage,
        }
    except Exception as e:
        return {
            "ok": False,
            "provider": req.provider,
            "model": model,
            "duration_s": round(time.monotonic() - t0, 2),
            "error": str(e)[:400],
        }


@app.get("/api/telemetry")
def api_telemetry():
    return _read_telemetry(limit=100)


# ───────────────────────── Endpoints: Runs, Media y Parches ─────────────────────────
@app.get("/api/runs")
def api_runs(source: str = "all", limit: int = 80):
    items: list[dict[str, Any]] = []
    if source in ("all", "local") and LOCAL_OUT.exists():
        for p in LOCAL_OUT.iterdir():
            s = _summarize_run(p, "local")
            if s:
                items.append(s)
    if source in ("all", "archive"):
        leg = _legacy_output_dir()
        if leg:
            for p in leg.iterdir():
                s = _summarize_run(p, "archive")
                if s:
                    items.append(s)
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return {"items": items[:limit], "archive_available": _legacy_output_dir() is not None}


@app.get("/api/runs/{source}/{name}")
def api_run_detail(source: str, name: str):
    run = _resolve_run_dir(source, name)
    summary = _summarize_run(run, source)
    story = _jload(run / "story.json")
    plan = _jload(run / "plan.json")
    review = _jload(run / "review.json")
    evaluacion = _jload(run / "evaluacion.json")
    descripciones = _jload(run / "descripciones.json")
    descripciones_md = (run / "descripciones.md").read_text(encoding="utf-8", errors="ignore") if (run / "descripciones.md").exists() else ""
    meme_cand = next((n for n in ("post_meme.jpg", "post_facebook.jpg") if (run / n).exists()), None)
    post_meme = f"/media/{source}/{urllib.parse.quote(run.name)}/{meme_cand}" if meme_cand else None
    post_tarjeta = f"/media/{source}/{urllib.parse.quote(run.name)}/post_tarjeta.jpg" if (run / "post_tarjeta.jpg").exists() else (
        f"/media/{source}/{urllib.parse.quote(run.name)}/post_facebook.jpg" if (run / "post_facebook.jpg").exists() else None
    )
    hoja_contacto = f"/media/{source}/{urllib.parse.quote(run.name)}/hoja_contacto.jpg" if (run / "hoja_contacto.jpg").exists() else None
    return {
        "summary": summary,
        "story": story,
        "plan": plan,
        "review": review,
        "evaluacion": evaluacion,
        "descripciones": descripciones,
        "descripciones_md": descripciones_md,
        "post_meme": post_meme,
        "post_tarjeta": post_tarjeta,
        "hoja_contacto": hoja_contacto,
    }


@app.get("/media/{source}/{name}/{rel:path}")
def api_media(source: str, name: str, rel: str, request: Request):
    run = _resolve_run_dir(source, name)
    target = (run / rel).resolve()
    if run.resolve() not in target.parents or not target.is_file():
        raise HTTPException(404, "Archivo no encontrado")
    ext = target.suffix.lower()
    ctypes = {
        ".mp4": "video/mp4",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
    }
    ctype = ctypes.get(ext)
    if not ctype:
        raise HTTPException(403, "Tipo de archivo no permitido")
    if ext != ".mp4":
        return FileResponse(target, media_type=ctype)
    size = target.stat().st_size
    rng = request.headers.get("range")
    if rng:
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if m:
            a = int(m[1]) if m[1] else 0
            b = int(m[2]) if m[2] else size - 1
            b = min(b, size - 1)
            with open(target, "rb") as fh:
                fh.seek(a)
                data = fh.read(b - a + 1)
            return Response(
                content=data,
                status_code=206,
                media_type=ctype,
                headers={"Content-Range": f"bytes {a}-{b}/{size}", "Accept-Ranges": "bytes", "Content-Length": str(len(data))},
            )
    return FileResponse(target, media_type=ctype, headers={"Accept-Ranges": "bytes"})


@app.post("/api/runs/{name}/patch-line")
def api_patch_line(name: str, req: PatchLineReq):
    run = _resolve_run_dir("local", name)
    story_path = run / "story.json"
    if not story_path.exists():
        raise HTTPException(404, "No existe story.json en esta ejecución")
    raw = story_path.read_text(encoding="utf-8")
    story = json.loads(raw)
    scenes = story.get("scenes") or []
    target_scene = next((sc for sc in scenes if sc.get("index") == req.scene_index), None)
    if not target_scene:
        raise HTTPException(404, f"Escena {req.scene_index} no encontrada")
    lines = target_scene.get("lines") or []
    if not (0 <= req.line_index < len(lines)):
        raise HTTPException(404, f"Línea {req.line_index} no encontrada")
    (run / "story.json.bak").write_text(raw, encoding="utf-8")
    lines[req.line_index]["text"] = req.text.strip()
    lines[req.line_index]["say"] = (req.say or req.text).strip()
    story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")

    detail = "story.json actualizado"
    if req.action == "enqueue_rehacer":
        REHACER_DIR.mkdir(parents=True, exist_ok=True)
        fname = f"{datetime.now():%Y%m%d-%H%M%S}-{run.name[:30]}.txt"
        (REHACER_DIR / fname).write_text(f"output/{run.name}\n", encoding="utf-8")
        detail = f"story.json actualizado y encolado en rehacer ({fname})"
    elif req.action == "rerecord_scene":
        py = str(ROOT / ".venv" / "bin" / "python")
        subprocess.Popen(
            [py, "-m", "trendverso", "--live", "--resume", str(run), "--from", f"frases:{req.scene_index}"],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        detail = f"story.json actualizado; regrabando escena {req.scene_index} en segundo plano"
    return {"ok": True, "detail": detail, "story": story}


@app.post("/api/runs/{name}/veo-clip")
async def api_veo_clip(
    name: str,
    file: UploadFile = File(...),
    toma: int = Form(1),
    prueba: bool = Form(True),
):
    run = _resolve_run_dir("local", name)
    veo_dir = run / "veo"
    veo_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", file.filename or "clip.mp4")
    clip_path = veo_dir / safe_name
    content = await file.read()
    clip_path.write_bytes(content)
    py = str(ROOT / ".venv" / "bin" / "python")
    cmd = [py, str(ROOT / "scripts" / "veo_montar.py"), f"output/{run.name}", str(clip_path), "--toma", str(toma)]
    if prueba:
        cmd.append("--prueba")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        raise HTTPException(400, (proc.stderr or proc.stdout or "Error montando clip Veo")[-400:])
    return {"ok": True, "output": proc.stdout[-500:]}


@app.post("/api/runs/{source}/{name}/redo-full")
def api_redo_full_run(source: str, name: str, req: RedoFullReq):
    run_dir = _resolve_run_dir(source, name)
    story = _jload(run_dir / "story.json") if (run_dir / "story.json").exists() else {}
    pick = _jload(run_dir / "pick.json") if (run_dir / "pick.json").exists() else {}
    inv = _jload(run_dir / "investigacion.json") if (run_dir / "investigacion.json").exists() else {}

    title = ""
    if isinstance(story, dict) and story.get("title"):
        title = str(story["title"]).strip()
    elif isinstance(pick, dict) and isinstance(pick.get("trend"), dict) and pick["trend"].get("title"):
        title = str(pick["trend"]["title"]).strip()
    elif isinstance(inv, dict) and inv.get("title"):
        title = str(inv["title"]).strip()
    if not title:
        clean = re.sub(r"^\d{8}-\d{6}-", "", run_dir.name)
        title = clean.replace("-", " ").strip().capitalize() or run_dir.name

    plat = "facebook"
    plat_file = run_dir / "plataforma.txt"
    if plat_file.exists():
        raw_plat = plat_file.read_text(encoding="utf-8", errors="ignore").strip().lower()
        if raw_plat in ("facebook", "youtube", "instagram", "tiktok", "satisfactorio"):
            plat = raw_plat

    hook_or_angle = ""
    if isinstance(story, dict) and story.get("hook"):
        hook_or_angle = str(story["hook"]).strip()
    elif isinstance(pick, dict) and pick.get("angle"):
        hook_or_angle = str(pick["angle"]).strip()

    TEMAS_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32] or "tema"
    filename = f"000-{plat}-{slug}-rehacer.txt"
    if (TEMAS_DIR / filename).exists():
        for suffix in "abcdefghijklmnopqrstuvwxyz":
            cand = f"000{suffix}-{plat}-{slug}-rehacer.txt"
            if not (TEMAS_DIR / cand).exists():
                filename = cand
                break

    parts = [f"[{plat.upper()}] TEMA FIJO: {title}."]
    if hook_or_angle:
        parts.append(f"Ángulo de referencia del video anterior: {hook_or_angle}")
    parts.append(
        "REHACER COMPLETO DESDE CERO: genera una versión completamente nueva y mejorada del tema "
        "(investigación fresca con fuentes, guion nuevo, nueva voz, nueva animación HyperFrames hf:* y nuevas miniaturas Blender)."
    )
    tpl_text = load_niche_template_text(ROOT, plat)
    if tpl_text:
        parts.append(tpl_text)
    (TEMAS_DIR / filename).write_text("\n".join(parts) + "\n", encoding="utf-8")

    can_start = req.start_now and not _trendverso_processes() and not PAUSA_FILE.exists()
    if can_start:
        LOGS.mkdir(parents=True, exist_ok=True)
        log_file = LOGS / f"studio-queue-{datetime.now():%Y-%m-%d-%H%M%S}.log"
        cmd = ["bash", str(ROOT / "scripts" / "_Video con tema.command")]
        with open(log_file, "ab") as fh:
            proc = subprocess.Popen(
                cmd,
                cwd=ROOT,
                env={**os.environ, "TV_SIN_DESCANSO": "1"},
                stdout=fh,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        pids = [x for x in _read_pids() if _pid_alive(int(x.get("pid", 0)))]
        pids.append({"pid": proc.pid, "mode": "queue", "started": datetime.now().isoformat(), "log": log_file.name})
        _write_pids(pids)
        return {
            "ok": True,
            "started": True,
            "pid": proc.pid,
            "topic_file": filename,
            "title": title,
            "platform": plat,
            "detail": f"Rehaciendo video completo desde cero ({plat}): {title}",
        }

    reason = " (cola en pausa)" if PAUSA_FILE.exists() else " (iniciará al terminar el video actual)"
    return {
        "ok": True,
        "started": False,
        "topic_file": filename,
        "title": title,
        "platform": plat,
        "detail": f"Encolado para rehacer completo ({plat}): {title}{reason}",
    }


@app.post("/api/runs/{name}/approve")
def api_approve_run(name: str, req: ApproveReq):
    run = _resolve_run_dir("local", name)
    summary = _summarize_run(run, "local") or {}
    cal = _jload(CALENDAR_FILE)
    if not isinstance(cal, dict):
        cal = {"items": []}
    items = cal.get("items") if isinstance(cal.get("items"), list) else []
    entry = {
        "run": run.name,
        "title": summary.get("title") or run.name,
        "platform": req.platform or summary.get("platform") or "youtube",
        "date": req.date or datetime.now().strftime("%Y-%m-%d"),
        "time": req.time or "08:00",
        "status": "aprobado",
        "notes": req.notes,
        "approved_at": datetime.now().isoformat(),
    }
    items.append(entry)
    cal["items"] = items
    LOGS.mkdir(parents=True, exist_ok=True)
    CALENDAR_FILE.write_text(json.dumps(cal, ensure_ascii=False, indent=2), encoding="utf-8")
    (run / "aprobado.json").write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "entry": entry}


# ───────────────────────── Endpoints: Calendario ─────────────────────────
@app.get("/api/cuentas")
def api_cuentas():
    """Los canales (marca x red) con su usuario y si están conectados. Sin claves."""
    from studio import cuentas, social_scheduler
    env = social_scheduler._read_env_dict()
    usuario = {"youtube": "youtube_usuario", "facebook": "facebook", "instagram": "instagram", "tiktok": "tiktok"}
    return {"marcas": [
        {"id": m, "nombre": c["nombre"], "canales": [
            {"red": red, "usuario": c.get(k, ""), "conectada": cuentas.conectada(m, red, env)} for red, k in usuario.items() if c.get(k)]}
        for m, c in cuentas.cuentas().items()], "horas": social_scheduler.load_scheduler_config()["slots"]}


@app.get("/api/calendar")
def api_calendar_get():
    data = _jload(CALENDAR_FILE)
    if data is None:
        return {"items": []}
    if isinstance(data, list):
        return {"items": data}
    return data


@app.put("/api/calendar")
async def api_calendar_put(request: Request):
    body = await request.json()
    LOGS.mkdir(parents=True, exist_ok=True)
    CALENDAR_FILE.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "calendar": body}


@app.post("/api/calendar/item")
async def api_calendar_add(request: Request):
    entry = await request.json()
    data = api_calendar_get()
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data["items"].append(entry)
    elif isinstance(data, dict):
        data["items"] = [entry]
    LOGS.mkdir(parents=True, exist_ok=True)
    CALENDAR_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "calendar": data}


@app.delete("/api/calendar/item/{idx}")
def api_calendar_delete(idx: int):
    data = api_calendar_get()
    items = data.get("items") if isinstance(data, dict) else []
    if not isinstance(items, list) or not (0 <= idx < len(items)):
        raise HTTPException(404, "Evento no encontrado")
    items.pop(idx)
    CALENDAR_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "calendar": data}


# ───────────────────────── Endpoints: Marca y Reglas ─────────────────────────
@app.get("/api/brand/files")
def api_brand_files():
    return {
        "files": [
            {
                "key": k,
                "label": v["label"],
                "desc": v["desc"],
                "exists": v["path"].exists(),
                "size": v["path"].stat().st_size if v["path"].exists() else 0,
            }
            for k, v in BRAND_FILES.items()
        ]
    }


@app.get("/api/brand/file/{key}")
def api_brand_file_get(key: str):
    meta = BRAND_FILES.get(key)
    if not meta:
        raise HTTPException(404, "Archivo de marca desconocido")
    p: Path = meta["path"]
    content = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
    return {"key": key, "label": meta["label"], "content": content}


@app.put("/api/brand/file/{key}")
def api_brand_file_put(key: str, req: BrandFileReq):
    meta = BRAND_FILES.get(key)
    if not meta:
        raise HTTPException(404, "Archivo de marca desconocido")
    p: Path = meta["path"]
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(p.suffix + ".bak").write_text(p.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
    p.write_text(req.content, encoding="utf-8")
    return {"ok": True, "key": key, "size": p.stat().st_size}


# ───────────────────────── Endpoints: Programación Social (YouTube + Meta) ─────────────────────────
@app.get("/api/social/status")
def api_social_status(verify: bool = False):
    from studio.social_scheduler import check_connections

    return check_connections(verify_live=verify)


@app.put("/api/social/settings")
def api_social_settings(req: SocialSettingsReq):
    from studio.social_scheduler import save_scheduler_config

    payload: dict[str, Any] = {}
    if req.auto_scheduler_enabled is not None:
        payload["auto_scheduler_enabled"] = req.auto_scheduler_enabled
    if req.global_dry_run is not None:
        payload["global_dry_run"] = req.global_dry_run
    if req.slots is not None:
        payload["slots"] = req.slots
    return {"ok": True, "config": save_scheduler_config(payload)}


@app.post("/api/social/meta/connect")
def api_social_meta_connect(req: MetaConnectReq):
    from studio.social_scheduler import connect_meta_token

    try:
        return connect_meta_token(req.user_token, req.app_secret, app_id=req.app_id, page_name=req.page_name)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/social/youtube/oauth")
def api_social_youtube_oauth():
    from studio.social_scheduler import start_youtube_oauth

    try:
        return {"ok": True, "youtube": start_youtube_oauth()}
    except Exception as e:
        raise HTTPException(400, str(e))


# ───────────────────────── Endpoints: Conexiones ─────────────────────────
class ConexionReq(BaseModel):
    marca: str = ""
    red: str = ""
    clave: str = ""
    secreto: str = ""
    datos: dict[str, str] = Field(default_factory=dict)


@app.middleware("http")
async def _solo_esta_mac(request: Request, call_next):
    """Otra página web abierta en el navegador no puede leer ni cambiar las conexiones."""
    if request.url.path.startswith(("/api/conexiones", "/api/comunidad", "/api/social/meta", "/api/social/youtube")):
        locales = ("localhost", "127.0.0.1", "testserver")
        origen = request.headers.get("origin")
        if request.url.hostname not in locales or (origen and re.sub(r"^https?://|:\d+$", "", origen) not in locales):
            return JSONResponse({"detail": "Solo se puede desde Trendverso Studio en esta Mac."}, status_code=403)
    return await call_next(request)


def _conexion(hacer):
    try:
        return hacer()
    except Exception as e:
        from studio.conexiones import explicar
        raise HTTPException(400, explicar(str(e))) from None


@app.get("/api/conexiones")
def api_conexiones():
    from studio import conexiones
    return conexiones.estado()


@app.post("/api/conexiones/revisar")
def api_conexiones_revisar(req: ConexionReq):
    from studio import conexiones
    return {"ok": conexiones.revisar_todas(req.marca, req.red)}


@app.post("/api/conexiones/youtube")
def api_conexiones_youtube(req: ConexionReq):
    from studio import conexiones
    return {"url": _conexion(lambda: conexiones.abrir_youtube(req.marca))}


@app.get("/api/conexiones/youtube/{marca}")
def api_conexiones_youtube_estado(marca: str):
    from studio import conexiones
    return conexiones.seguir_youtube(marca)


@app.post("/api/conexiones/meta")
def api_conexiones_meta(req: ConexionReq):
    from studio import conexiones
    return _conexion(lambda: conexiones.conectar_meta(req.clave, req.secreto))


@app.post("/api/conexiones/tiktok")
def api_conexiones_tiktok(req: ConexionReq):
    from studio import conexiones
    return _conexion(lambda: conexiones.conectar_tiktok(req.clave))


@app.post("/api/conexiones/marca")
def api_conexiones_marca(req: ConexionReq):
    from studio import conexiones
    return {"ok": True, "marca": _conexion(lambda: conexiones.guardar_marca(req.datos, req.marca))}


# ───────────────────────── Endpoints: Comunidad ─────────────────────────
class ComunidadReq(BaseModel):
    id: str = ""
    texto: str = ""
    estado: str = ""
    ids: list[str] = Field(default_factory=list)


@app.get("/api/comunidad")
def api_comunidad():
    from studio import comunidad
    return comunidad.estado()


@app.post("/api/comunidad/leer")
def api_comunidad_leer():
    from studio import comunidad
    return {"ok": comunidad.en_segundo_plano("leer")}


@app.post("/api/comunidad/sugerir")
def api_comunidad_sugerir(req: ComunidadReq):
    from studio import comunidad
    return {"ok": comunidad.en_segundo_plano("sugerir", req.ids or None)}


@app.post("/api/comunidad/recomendar")
def api_comunidad_recomendar():
    from studio import comunidad
    return {"ok": comunidad.en_segundo_plano("recomendar")}


@app.post("/api/comunidad/recomendacion")
def api_comunidad_recomendacion(req: ComunidadReq):
    from studio import comunidad
    return _conexion(lambda: comunidad.marcar_recomendacion(req.id, req.estado))


@app.post("/api/comunidad/responder")
def api_comunidad_responder(req: ComunidadReq):
    from studio import comunidad
    return _conexion(lambda: comunidad.responder(req.id, req.texto))


@app.post("/api/comunidad/marcar")
def api_comunidad_marcar(req: ComunidadReq):
    from studio import comunidad
    return _conexion(lambda: comunidad.marcar(req.id, req.estado))


@app.post("/api/comunidad/guionista")
def api_comunidad_guionista(req: ComunidadReq):
    from studio import comunidad
    return _conexion(lambda: comunidad.al_guionista(req.id, req.texto))


@app.post("/api/conexiones/reintentar")
def api_conexiones_reintentar():
    from studio import conexiones
    return {"ok": conexiones.reintentar()}


@app.get("/api/social/next-slot")
def api_social_next_slot(platform: str = "youtube", source: str = "", run: str = ""):
    from studio import cuentas
    from studio.social_scheduler import next_available_slot

    marca = cuentas.marca_de_run(_resolve_run_dir(source, run)) if source and run else ""

    try:
        return next_available_slot(platform, marca=marca)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/social/preview/{source}/{name}")
def api_social_preview(source: str, name: str, platform: str = "youtube"):
    from studio.social_scheduler import extract_run_metadata

    run = _resolve_run_dir(source, name)
    try:
        return extract_run_metadata(run, platform=platform, source=source)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/social/shorten-caption")
def api_social_shorten_caption(req: ShortenCaptionReq):
    from studio.social_scheduler import auto_shorten_caption

    short = auto_shorten_caption(req.caption, max_chars=max(100, min(req.max_chars, 2000)))
    return {"ok": True, "caption": short, "length": len(short)}


@app.get("/api/social/jobs")
def api_social_jobs():
    from studio.social_scheduler import load_jobs, load_scheduler_config

    return {"jobs": list(reversed(load_jobs())), "config": load_scheduler_config()}


@app.post("/api/social/schedule")
def api_social_schedule(req: SocialScheduleReq):
    from studio.social_scheduler import schedule_job

    run = _resolve_run_dir(req.source, req.run)
    created = []
    for it in req.items:
        try:
            job = schedule_job(
                run_dir=run,
                run_name=run.name,
                source=req.source,
                platform=it.platform,
                scheduled_at=it.scheduled_at or None,
                title=it.title,
                caption=it.caption,
                tags=it.tags,
                thumb_rel=it.thumb_rel,
                mode=it.mode,
                dry_run=req.dry_run,
            )
            created.append(job)
        except Exception as e:
            raise HTTPException(400, f"Error programando {it.platform}: {e}")
    return {"ok": True, "jobs": created}


@app.post("/api/social/jobs/{job_id}/run-now")
def api_social_run_now(job_id: str, dry_run: bool | None = None):
    from studio.social_scheduler import execute_job

    try:
        return {"ok": True, "job": execute_job(job_id, dry_run_override=dry_run)}
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.delete("/api/social/jobs/{job_id}")
def api_social_delete_job(job_id: str):
    from studio.social_scheduler import delete_job

    if not delete_job(job_id):
        raise HTTPException(404, "Trabajo no encontrado")
    return {"ok": True}


# ───────────────────────── Compatibilidad y Frontend SPA ─────────────────────────
@app.get("/api/calendario")
def api_calendario_compat():
    return api_calendar_get()


@app.get("/api/vivo")
def api_vivo_compat():
    st = _compute_status()
    return {
        "ok": True,
        "paso": st.get("current") or ("listo" if st.get("finished") else "espera"),
        "titulo": (st.get("info") or {}).get("title") or "Trendverso Studio",
        "eta": st.get("eta"),
        "cola": [t["summary"] for t in _list_queue()["temas"][:5]],
    }


@app.get("/api/chat")
def api_chat_compat():
    return {"ok": True, "votacion": {"opciones": [], "votos": []}, "saludos": [], "preguntas": [], "top": [], "sugerencias": 0, "metas": {}, "conectado": False}


@app.get("/vivo", response_class=HTMLResponse)
def vivo_compat():
    vivo_html = ROOT / "scripts" / "vivo.html"
    if vivo_html.exists():
        return HTMLResponse(vivo_html.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Vivo no encontrado</h1>", status_code=404)


if (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith(("api/", "media/")):
        raise HTTPException(404, "Endpoint no encontrado")
    index = WEB_DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    return HTMLResponse(
        "<html><body style='background:#07070b;color:#eee;font-family:sans-serif;padding:40px'>"
        "<h2>Trendverso Studio</h2><p>Frontend compilándose o no encontrado en <code>studio/web/dist/</code>.</p>"
        "</body></html>"
    )


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=STUDIO_PORT, log_level="info")


if __name__ == "__main__":
    main()
