"""Motor de programación automática para YouTube y Meta (Facebook Reels, Memes e Instagram Reels).

- YouTube Data API v3: programación nativa con `status.privacyStatus="private"` + `status.publishAt` (UTC RFC3339).
- Facebook Reels / Videos / Memes: programación nativa en Meta Graph API v27.0 (`video_state="SCHEDULED"` /
  `published="false"` + `scheduled_publish_time`), válida entre 15 minutos y 29 días hacia adelante.
- Instagram Reels: la API de Meta no permite programación nativa en Reels; se guardan como `scheduled_local`
  y el bucle automático de Trendverso Studio (o `scripts/ejecutar_programador.py`) los publica a su hora.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

RD_TZ = ZoneInfo("America/Santo_Domingo")  # República Dominicana (UTC-4, sin horario de verano)

log = logging.getLogger("trendverso.social")

from studio import cuentas  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
CONFIG_FILE = LOGS / "scheduler_config.json"
JOBS_FILE = LOGS / "schedule_jobs.json"
PUBLISHED_FILE = LOGS / "publicados.json"
CALENDAR_FILE = LOGS / "calendario.json"
META_VERSION = "v27.0"
META_GRAPH = f"https://graph.facebook.com/{META_VERSION}"
META_VIDEO = f"https://graph-video.facebook.com/{META_VERSION}"

_IO_LOCK = threading.Lock()
_RUN_LOCK = threading.Lock()

VALID_PLATFORMS = ("youtube", "facebook", "instagram", "tiktok")   # sin memes de Facebook desde el 23 dic 2026 (el autor)
SKIP_VID = ("video_v1", "video_suelto", "video_v2_pausas", "video_antes", "film")



# Regla del autor (22 dic 2026, 23:51): tres marcas (finanzas, marvel, cine), cada una con Facebook, YouTube e Instagram.
# `plataforma.txt` dice el nicho para el que se hizo el video (facebook = finanzas, instagram = marvel, youtube = cine);
# ese nicho decide la marca y el video sale en las tres redes DE ESA MARCA, nunca en las de otra. Ver studio/cuentas.py.
REDES_PERMITIDAS = {
    "facebook": ("facebook", "youtube", "instagram"),
    "youtube": ("youtube", "facebook", "instagram"),
    "instagram": ("instagram", "facebook", "youtube"),
    "satisfactorio": ("youtube", "facebook", "tiktok"),   # My Marble World, en inglés (23 dic 2026)
}
AUTO_AGENDA_POR_ORIGEN = {
    "facebook": ["facebook", "youtube", "instagram"],
    "youtube": ["youtube", "facebook", "instagram"],
    "instagram": ["instagram", "facebook", "youtube"],
    "satisfactorio": ["youtube", "facebook", "tiktok"],
}


def red_de_origen(run_dir: Path) -> str:
    """Red para la que se hizo el video (plataforma.txt) o '' si no se sabe."""
    f = Path(run_dir) / "plataforma.txt"
    try:
        v = f.read_text(encoding="utf-8", errors="ignore").strip().lower() if f.is_file() else ""
    except Exception:
        v = ""
    return v if v in REDES_PERMITIDAS or v in cuentas.cuentas() else ""


def redes_de(origen: str) -> tuple[str, ...]:
    """Redes donde sale un video. Una marca creada en «Conexiones» sale en las redes que tenga puestas."""
    if origen in REDES_PERMITIDAS:
        return REDES_PERMITIDAS[origen]
    c = cuentas.cuentas().get(origen, {})
    return tuple(r for r, k in (("youtube", "youtube_usuario"), ("facebook", "facebook"), ("instagram", "instagram"), ("tiktok", "tiktok")) if c.get(k))


def red_permitida(run_dir: Path, platform: str) -> bool:
    origen = red_de_origen(run_dir)
    f = Path(run_dir) / "solo_red.txt"   # clips cortos: salen en una sola red (el autor, 23 dic 2026)
    if f.is_file() and platform not in f.read_text(encoding="utf-8", errors="ignore").split():
        return False
    return bool(origen) and platform in redes_de(origen)


def default_scheduler_config() -> dict[str, Any]:
    return {
        "auto_scheduler_enabled": True,
        "auto_schedule_on_complete": True,
        "global_dry_run": True,
        "slots": {
            "youtube": ["08:00"],
            "facebook": ["08:00"],
            "instagram": ["08:00"],
            "tiktok": ["08:00"],
        },
        "one_per_day": True,
        "respect_legacy_calendar": True,
    }


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _jload(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _read_env_dict() -> dict[str, str]:
    """Lee variables de `.env` y entorno sin exponerlas fuera del módulo."""
    env: dict[str, str] = {}
    env_path = ROOT / ".env"
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if v:
            env.setdefault(k, v)
    return env


def load_scheduler_config() -> dict[str, Any]:
    base = default_scheduler_config()
    raw = _jload(CONFIG_FILE)
    if isinstance(raw, dict):
        base["auto_scheduler_enabled"] = bool(raw.get("auto_scheduler_enabled", True))
        base["auto_schedule_on_complete"] = bool(raw.get("auto_schedule_on_complete", True))
        base["global_dry_run"] = bool(raw.get("global_dry_run", True))
        base["one_per_day"] = bool(raw.get("one_per_day", False))
        base["respect_legacy_calendar"] = bool(raw.get("respect_legacy_calendar", True))
        if isinstance(raw.get("slots"), dict):
            slots = dict(base["slots"])
            for k, v in raw["slots"].items():
                if k in VALID_PLATFORMS and isinstance(v, list) and v:
                    slots[k] = [str(x).strip() for x in v if re.match(r"^\d{2}:\d{2}$", str(x).strip())]
            base["slots"] = slots
    return base


def save_scheduler_config(cfg: dict[str, Any]) -> dict[str, Any]:
    current = load_scheduler_config()
    if "auto_scheduler_enabled" in cfg:
        current["auto_scheduler_enabled"] = bool(cfg["auto_scheduler_enabled"])
    if "auto_schedule_on_complete" in cfg:
        current["auto_schedule_on_complete"] = bool(cfg["auto_schedule_on_complete"])
    if "global_dry_run" in cfg:
        current["global_dry_run"] = bool(cfg["global_dry_run"])
    if isinstance(cfg.get("slots"), dict):
        for k, v in cfg["slots"].items():
            if k in VALID_PLATFORMS and isinstance(v, list):
                cleaned = [str(x).strip() for x in v if re.match(r"^\d{2}:\d{2}$", str(x).strip())]
                if cleaned:
                    current["slots"][k] = cleaned
    _atomic_write_json(CONFIG_FILE, current)
    return current


def load_jobs() -> list[dict[str, Any]]:
    with _IO_LOCK:
        data = _jload(JOBS_FILE, [])
        return data if isinstance(data, list) else []


def save_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    with _IO_LOCK:
        _atomic_write_json(JOBS_FILE, jobs)
        _sync_calendar(jobs)
    return jobs


def _sync_calendar(jobs: list[dict[str, Any]]) -> None:
    """Sincroniza trabajos programados/publicados hacia `logs/calendario.json` conservando entradas manuales."""
    cal = _jload(CALENDAR_FILE, {"items": []})
    if isinstance(cal, list):
        cal = {"items": cal}
    if not isinstance(cal, dict):
        cal = {"items": []}
    manual = [it for it in (cal.get("items") or []) if isinstance(it, dict) and not it.get("job_id")]
    synced = []
    for j in jobs:
        if j.get("status") in ("cancelled",):
            continue
        dt_str = str(j.get("scheduled_at") or "")
        date_part, time_part = (dt_str[:10], dt_str[11:16]) if len(dt_str) >= 16 else (datetime.now(RD_TZ).strftime("%Y-%m-%d"), "08:00")
        synced.append({
            "job_id": j["id"],
            "run": j.get("run_name"),
            "title": j.get("title"),
            "platform": j.get("platform"),
            "marca": cuentas.marca_de(j),
            "date": date_part,
            "time": time_part,
            "status": j.get("status"),
            "remote_url": j.get("remote_url"),
            "dry_run": bool(j.get("dry_run")),
        })
    cal["items"] = manual + synced
    _atomic_write_json(CALENDAR_FILE, cal)


def _load_published() -> dict[str, Any]:
    data = _jload(PUBLISHED_FILE, {})
    return data if isinstance(data, dict) else {}


def _record_published(run_key: str, platform: str, payload: dict[str, Any]) -> None:
    with _IO_LOCK:
        reg = _load_published()
        reg.setdefault(run_key, {})[platform] = {
            **payload,
            "fecha": datetime.now().isoformat(timespec="seconds"),
        }
        _atomic_write_json(PUBLISHED_FILE, reg)


# ───────────────────────── Conexiones YouTube & Meta ─────────────────────────
def _youtube_token_job(job: dict[str, Any], env: dict[str, str]) -> Path | None:
    """Permiso del canal de la marca del trabajo. Nunca cae en el canal de otra marca."""
    marca = cuentas.marca_de(job)
    if marca == "marvel":
        return _youtube_credential_paths(env)[1]
    tok = cuentas.token_youtube(marca)
    if not tok:
        raise RuntimeError(f"El canal de YouTube de {marca} no está conectado todavía.")
    return tok


def _youtube_credential_paths(env: dict[str, str]) -> tuple[Path | None, Path | None]:
    secret_rel = env.get("YOUTUBE_CLIENT_SECRETS") or "credentials/youtube_client_secret.json"
    secret_path = Path(secret_rel) if Path(secret_rel).is_absolute() else (ROOT / secret_rel)
    if not secret_path.exists():
        cand = ROOT / "credentials" / "youtube_client_secret.json"
        secret_path = cand if cand.exists() else secret_path

    tok_candidates: list[Path] = []
    if env.get("YOUTUBE_TOKEN_FILE"):
        p = Path(env["YOUTUBE_TOKEN_FILE"])
        tok_candidates.append(p if p.is_absolute() else (ROOT / p))
    tok_candidates.append(ROOT / "credentials" / "youtube_token_live.json")
    tok_candidates.append(ROOT / "credentials" / "youtube_token.json")
    token_path = next((p for p in tok_candidates if p.exists()), tok_candidates[0])
    return (secret_path if secret_path.exists() else None), (token_path if token_path.exists() else None)


def _meta_get(path: str, token: str, **params) -> dict[str, Any]:
    params["access_token"] = token
    req = urllib.request.Request(f"{META_GRAPH}/{path}?{urllib.parse.urlencode(params)}")
    return _meta_request(req)


def _meta_post(path: str, token: str, **params) -> dict[str, Any]:
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"{META_GRAPH}/{path}", data=data, method="POST")
    return _meta_request(req)


def _meta_upload_video_resumable(page: str, tok: str, video: Path, **finish_params) -> str:
    """Subida reanudable por bloques (3 fases) oficial de Meta Graph API para videos grandes (>90s / >50 MB)."""
    size = video.stat().st_size
    start = _meta_request(urllib.request.Request(
        f"{META_VIDEO}/{page}/videos",
        data=urllib.parse.urlencode({
            "access_token": tok,
            "upload_phase": "start",
            "file_size": str(size),
        }).encode(),
        method="POST",
    ))
    session_id = str(start["upload_session_id"])
    vid = str(start["video_id"])
    start_off = int(start["start_offset"])
    end_off = int(start["end_offset"])

    with video.open("rb") as fh, tempfile.TemporaryDirectory() as tmpd:
        chunk_file = Path(tmpd) / "chunk.mp4"
        while start_off < end_off:
            fh.seek(start_off)
            blob = fh.read(end_off - start_off)
            chunk_file.write_bytes(blob)
            cmd = [
                "curl", "-sS", "--max-time", "300", "-X", "POST",
                f"{META_VIDEO}/{page}/videos",
                "-F", f"access_token={tok}",
                "-F", "upload_phase=transfer",
                "-F", f"upload_session_id={session_id}",
                "-F", f"start_offset={start_off}",
                "-F", f"video_file_chunk=@{chunk_file};type=video/mp4",
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=330)
            if proc.returncode != 0:
                raise RuntimeError(f"Meta transfer chunk falló ({proc.returncode}): {(proc.stderr or proc.stdout)[:250]}")
            res = json.loads(proc.stdout or "{}")
            if "error" in res:
                raise RuntimeError(f"Meta transfer error: {res['error'].get('message', res['error'])}")
            next_start = int(res["start_offset"])
            next_end = int(res["end_offset"])
            if next_start == start_off and next_end == end_off:
                break
            start_off, end_off = next_start, next_end

    fin_data = {
        "access_token": tok,
        "upload_phase": "finish",
        "upload_session_id": session_id,
        **finish_params,
    }
    fin = _meta_request(urllib.request.Request(
        f"{META_VIDEO}/{page}/videos",
        data=urllib.parse.urlencode(fin_data).encode(),
        method="POST",
    ))
    if not fin.get("success", True):
        raise RuntimeError(f"Meta finish falló: {fin}")
    return vid


def _meta_post_multipart(url: str, token: str, files: dict[str, tuple[Path, str]], **params) -> dict[str, Any]:
    # Videos grandes (>10 MB) por curl streaming para evitar Errno 32 Broken pipe con urllib
    total_size = sum(fp.stat().st_size for fp, _ in files.values() if fp.is_file())
    if total_size > 10_000_000 and any(mime.startswith("video/") for _, mime in files.values()):
        cmd = ["curl", "-sS", "--max-time", "1200", "-X", "POST", url, "-F", f"access_token={token}"]
        for k, v in params.items():
            cmd += ["-F", f"{k}={v}"]
        for field, (fpath, mime) in files.items():
            cmd += ["-F", f"{field}=@{fpath};type={mime}"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1260)
        if proc.returncode != 0:
            raise RuntimeError(f"Meta curl upload falló ({proc.returncode}): {(proc.stderr or proc.stdout)[:300]}")
        data = json.loads(proc.stdout or "{}")
        if "error" in data:
            raise RuntimeError(f"Meta error: {data['error'].get('message', data['error'])}")
        return data
    boundary = "----trendverso" + str(int(time.time() * 1000))
    parts: list[bytes] = []
    for k, v in {**params, "access_token": token}.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for field, (fpath, mime) in files.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; '
            f'filename="{fpath.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
        )
        parts.append(fpath.read_bytes())
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        url,
        data=b"".join(parts),
        method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    return _meta_request(req, timeout=1200)


def _meta_request(req: urllib.request.Request, timeout: int = 120) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            msg = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            msg = body
        raise RuntimeError(f"Meta HTTP {e.code}: {msg[:400]}") from None


def _meta_upload_binary(url: str, token: str, video: Path) -> dict[str, Any]:
    size = video.stat().st_size
    cfg = f'header = "Authorization: OAuth {token}"\nheader = "offset: 0"\nheader = "file_size: {size}"\n'
    proc = subprocess.run(
        ["curl", "-s", "-K", "-", "-X", "POST", url, "--data-binary", f"@{video}"],
        input=cfg,
        capture_output=True,
        text=True,
        timeout=1200,
    )
    try:
        res = json.loads(proc.stdout or "{}")
    except Exception:
        res = {}
    if not res.get("success") and not res.get("id"):
        raise RuntimeError(f"Meta subida rechazada: {(proc.stdout or proc.stderr)[:300]}")
    return res


def check_connections(verify_live: bool = False) -> dict[str, Any]:
    """Verifica el estado de credenciales de YouTube y Meta (sin exponer secretos)."""
    env = _read_env_dict()
    secret_path, token_path = _youtube_credential_paths(env)
    yt: dict[str, Any] = {
        "configured": bool(secret_path and token_path),
        "has_client_secret": secret_path is not None,
        "has_token": token_path is not None,
        "token_file": token_path.name if token_path else None,
        "connected": False,
        "channel_title": None,
        "channel_id": None,
        "scopes": [],
        "error": None,
    }
    if token_path and token_path.exists():
        tok_data = _jload(token_path, {}) or {}
        yt["scopes"] = tok_data.get("scopes") or []
        yt["connected"] = bool(tok_data.get("refresh_token") or tok_data.get("token"))

    if verify_live and token_path and token_path.exists():
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            creds = Credentials.from_authorized_user_file(str(token_path))
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                token_path.write_text(creds.to_json(), encoding="utf-8")
            yt["connected"] = bool(creds.valid)
            yt["scopes"] = list(creds.scopes or yt["scopes"])
            service = build("youtube", "v3", credentials=creds)
            try:
                ch = service.channels().list(part="snippet", mine=True).execute()
                items = ch.get("items") or []
                if items:
                    yt["channel_id"] = items[0].get("id")
                    yt["channel_title"] = (items[0].get("snippet") or {}).get("title")
                else:
                    yt["channel_title"] = "Canal autorizado"
            except Exception as ce:
                err_s = str(ce)
                if "insufficientPermissions" in err_s or "403" in err_s:
                    yt["channel_title"] = "Token válido (solo scope youtube.upload)"
                else:
                    raise
        except Exception as e:
            yt["connected"] = False
            yt["error"] = str(e)[:300]

    page_id = env.get("META_PAGE_ID", "").strip()
    page_tok = env.get("META_PAGE_ACCESS_TOKEN", "").strip()
    ig_id = env.get("INSTAGRAM_USER_ID", "").strip()
    meta: dict[str, Any] = {
        "configured": bool(page_id and page_tok),
        "has_page_id": bool(page_id),
        "has_page_token": bool(page_tok),
        "has_instagram_id": bool(ig_id),
        "page_id": page_id or None,
        "page_name": None,
        "instagram_id": ig_id or None,
        "instagram_username": None,
        "connected": bool(page_id and page_tok),
        "error": None,
    }
    if verify_live and page_id and page_tok:
        try:
            info = _meta_get(page_id, page_tok, fields="id,name,instagram_business_account{id,username}")
            meta["connected"] = True
            meta["page_name"] = info.get("name")
            ig_obj = info.get("instagram_business_account") or {}
            if ig_obj.get("id"):
                meta["instagram_id"] = ig_obj.get("id")
                meta["instagram_username"] = ig_obj.get("username")
            elif ig_id:
                try:
                    ig_info = _meta_get(ig_id, page_tok, fields="id,username")
                    meta["instagram_username"] = ig_info.get("username")
                except Exception:
                    pass
        except Exception as e:
            meta["connected"] = False
            meta["error"] = str(e)[:300]

    return {
        "youtube": yt,
        "meta": meta,
        "config": load_scheduler_config(),
    }


def connect_meta_token(user_token: str, app_secret: str, app_id: str = "", page_name: str = "") -> dict[str, Any]:
    """Intercambia un token de usuario de Meta por un Page Token de larga duración y actualiza `.env`."""
    env = _read_env_dict()
    app_id = (app_id or env.get("META_APP_ID") or "").strip()
    if not app_id:
        raise RuntimeError("Falta META_APP_ID (en .env o parámetro app_id).")
    page_name = (page_name or "Trendversotv").strip()
    long_res = _meta_request(
        urllib.request.Request(
            f"{META_GRAPH}/oauth/access_token?"
            + urllib.parse.urlencode({
                "grant_type": "fb_exchange_token",
                "client_id": app_id,
                "client_secret": app_secret.strip(),
                "fb_exchange_token": user_token.strip(),
            })
        )
    )
    long_tok = long_res["access_token"]
    accounts = _meta_get("me/accounts", long_tok, fields="id,name,access_token,instagram_business_account{id,username}")
    pages = accounts.get("data") or []
    pag = next((c for c in pages if c.get("name", "").lower() == page_name.lower()), None)
    if not pag and len(pages) == 1:
        pag = pages[0]
    if not pag:
        raise RuntimeError(f"No encontré la página '{page_name}'. Visibles: {[c.get('name') for c in pages]}")
    ig = (pag.get("instagram_business_account") or {}).get("id", "")
    ig_user = (pag.get("instagram_business_account") or {}).get("username", "")
    if not ig:
        extra = _meta_get(pag["id"], pag["access_token"], fields="instagram_business_account{id,username}")
        ig_obj = extra.get("instagram_business_account") or {}
        ig = ig_obj.get("id", "")
        ig_user = ig_obj.get("username", "")

    updates = {
        "META_APP_ID": app_id,
        "META_PAGE_ID": pag["id"],
        "META_PAGE_ACCESS_TOKEN": pag["access_token"],
        "INSTAGRAM_USER_ID": ig,
        "META_USER_TOKEN": long_tok,
    }
    env_path = ROOT / ".env"
    txt = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    for k, v in updates.items():
        if re.search(rf"^{k}=.*$", txt, flags=re.M):
            txt = re.sub(rf"^{k}=.*$", f"{k}={v}", txt, flags=re.M)
        else:
            txt += f"\n{k}={v}"
    env_path.write_text(txt.rstrip() + "\n", encoding="utf-8")
    os.chmod(env_path, 0o600)
    return {
        "ok": True,
        "page_id": pag["id"],
        "page_name": pag.get("name"),
        "instagram_id": ig or None,
        "instagram_username": ig_user or None,
    }


def start_youtube_oauth(marca: str = "marvel") -> dict[str, Any]:
    """Lanza flujo OAuth local para YouTube y guarda el token en `credentials/youtube_token_live.json`."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    env = _read_env_dict()
    secret_path, _ = _youtube_credential_paths(env)
    if not secret_path:
        raise RuntimeError("Falta credentials/youtube_client_secret.json")
    scopes = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/youtube.force-ssl",   # leer y responder comentarios (página Comunidad, 24 dic 2026)
    ]
    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), scopes)
    # TV_OAUTH_URL=1: en vez de abrir el navegador, escribe la dirección para abrirla a mano en el perfil correcto.
    solo_url = os.getenv("TV_OAUTH_URL") == "1"
    creds = flow.run_local_server(
        port=0, open_browser=not solo_url, timeout_seconds=1500 if solo_url else None,
        authorization_prompt_message="ABRIR: {url}" if solo_url else "", prompt="select_account consent", access_type="offline",
    )
    if marca in cuentas.cuentas():
        from googleapiclient.discovery import build

        esperado = cuentas.cuentas()[marca].get("youtube")
        ch = (build("youtube", "v3", credentials=creds).channels().list(part="snippet", mine=True).execute().get("items") or [{}])[0]
        if not ch.get("id"):
            raise RuntimeError("Esa cuenta de Google no tiene canal de YouTube. No guardé nada.")
        if not esperado:   # marca nueva: se queda con el canal que se autorizó
            otra = next((c["nombre"] for c in cuentas.cuentas().values() if c.get("youtube") == ch["id"]), None)
            if otra:
                raise RuntimeError(f"Ese canal ya es de {otra}. No guardé nada.")
            todas = cuentas.cuentas()
            todas[marca]["youtube"] = esperado = ch["id"]
            _atomic_write_json(cuentas.ROOT / "studio" / "cuentas.json", todas)
        if ch.get("id") != esperado:   # evita subir cine o finanzas al canal equivocado
            raise RuntimeError(f"Se autorizó el canal «{(ch.get('snippet') or {}).get('title')}», no el de {marca}. No guardé nada.")
        cuentas.guardar_privado(ROOT / "credentials" / ("youtube_token_live.json" if marca == "marvel" else f"youtube_token_{marca}.json"), creds.to_json())
        return {"connected": True, "channel_id": ch["id"], "channel_title": ch["snippet"]["title"]}
    target = ROOT / "credentials" / "youtube_token_live.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(creds.to_json(), encoding="utf-8")
    return check_connections(verify_live=True)["youtube"]


# ───────────────────────── Metadatos & Huecos ─────────────────────────
def _parse_md_sections(md: str) -> dict[str, str]:
    out: dict[str, list[str]] = {}
    actual: str | None = None
    for line in md.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            actual = m.group(1).strip().lower()
            out[actual] = []
        elif actual is not None:
            out[actual].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _best_video(run_dir: Path) -> Path | None:
    vids = [p for p in run_dir.glob("*.mp4") if not p.name.startswith(SKIP_VID)]
    if not vids:
        vids = list(run_dir.glob("*.mp4"))
    if not vids:
        return None
    finals = [p for p in vids if "final" in p.name or p.name != "video.mp4"]
    return max(finals or vids, key=lambda p: p.stat().st_mtime)


def _best_thumbnail(run_dir: Path, platform: str) -> Path | None:
    plat_key = "facebook" if platform == "facebook_meme" else platform
    candidates = [
        run_dir / "miniaturas" / f"miniatura_{plat_key}.png",
        run_dir / "miniaturas" / f"miniatura_{plat_key}.jpg",
        run_dir / "miniatura_vertical.png",
        run_dir / "miniatura.png",
        run_dir / "miniatura_horizontal.png",
        run_dir / "portada.png",
    ]
    return next((c for c in candidates if c.exists()), None)


def list_run_thumbnails(run_dir: Path) -> list[dict[str, str]]:
    """Lista todas las miniaturas generadas para el video (sin incluir pruebas temporales)."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    minis_dir = run_dir / "miniaturas"
    if minis_dir.is_dir():
        for p in sorted(minis_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg") and not p.name.startswith("_"):
                rel = f"miniaturas/{p.name}"
                seen.add(rel)
                found.append({"rel": rel, "label": p.stem.replace("_", " "), "path": str(p)})
    for fname in ("miniatura_vertical.png", "miniatura.png", "miniatura_horizontal.png", "portada.png"):
        p = run_dir / fname
        if p.is_file() and fname not in seen:
            seen.add(fname)
            found.append({"rel": fname, "label": p.stem.replace("_", " "), "path": str(p)})
    return found


def _best_meme(run_dir: Path) -> Path | None:
    for fname in ("post_meme.jpg", "post_facebook.jpg", "post_tarjeta.jpg"):
        p = run_dir / fname
        if p.is_file():
            return p
    return None


def auto_shorten_caption(caption: str, max_chars: int = 390) -> str:
    """Acorta una descripción por debajo de `max_chars` sin cortar palabras ni perder el cierre/hashtags."""
    txt = re.sub(r"\n{3,}", "\n\n", (caption or "").strip())
    if len(txt) <= max_chars:
        return txt
    # Separar créditos largos si existen
    txt = re.split(r"\n\nCréditos de imágenes:|\n\nMúsica:", txt, maxsplit=1)[0].strip()
    if len(txt) <= max_chars:
        return txt
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    tail = lines[-1] if len(lines) > 1 and ("#" in lines[-1] or "?" in lines[-1]) else ""
    budget = max_chars - (len(tail) + 2 if tail else 0) - 1
    if budget < 80:
        tail = ""
        budget = max_chars - 1
    head_src = " ".join(lines[:-1] if tail else lines)
    cut = head_src[:budget].rsplit(" ", 1)[0].rstrip(" ,;:-")
    if not cut:
        cut = head_src[:budget].rstrip()
    res = f"{cut}…\n\n{tail}" if tail else f"{cut}…"
    return res[:max_chars].strip()


def _prepare_thumbnail_for_upload(thumb: Path, max_bytes: int = 1_900_000) -> tuple[Path, str]:
    """Si la miniatura supera `max_bytes` (p. ej. límite 2 MB de YouTube), genera un JPEG optimizado."""
    if not thumb.is_file():
        return thumb, "image/png"
    ext = thumb.suffix.lower()
    if thumb.stat().st_size <= max_bytes:
        return thumb, ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")
    try:
        from PIL import Image

        with Image.open(thumb) as im:
            rgb = im.convert("RGB")
            tmp_fd, tmp_name = tempfile.mkstemp(prefix="tv_thumb_", suffix=".jpg")
            os.close(tmp_fd)
            out = Path(tmp_name)
            for q in (90, 82, 74):
                rgb.save(out, format="JPEG", quality=q, optimize=True)
                if out.stat().st_size <= max_bytes:
                    break
            return out, "image/jpeg"
    except Exception as e:
        log.warning("No pude comprimir miniatura %s (%s); uso original.", thumb.name, str(e)[:120])
        return thumb, ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")


def evaluate_recommendations(
    platform: str,
    caption: str,
    duration_s: float | None,
    thumb_path: Path | None,
    srt_path: Path | None,
    meme_path: Path | None,
) -> list[dict[str, str]]:
    """Evalúa las recomendaciones de Meta Insights y requisitos de publicación."""
    items: list[dict[str, str]] = []
    cap = (caption or "").strip()
    clen = len(cap)

    # 1. Descripción y límite < 400 caracteres en Meta
    if platform in ("facebook", "instagram", "facebook_meme"):
        if clen == 0:
            items.append({"id": "caption_length", "label": "Descripción < 400 chars", "status": "fail", "detail": "Falta descripción: toda publicación debe incluir texto."})
        elif clen <= 400:
            items.append({"id": "caption_length", "label": "Descripción < 400 chars", "status": "ok", "detail": f"{clen}/400 caracteres (óptimo según Meta Insights)."})
        else:
            items.append({"id": "caption_length", "label": "Descripción < 400 chars", "status": "warn", "detail": f"{clen}/400 chars: acórtala debajo de 400 para mejorar Content quality y alcance."})
    else:
        if clen == 0:
            items.append({"id": "caption_length", "label": "Descripción presente", "status": "fail", "detail": "Falta descripción para YouTube."})
        else:
            items.append({"id": "caption_length", "label": "Descripción presente", "status": "ok", "detail": f"{clen} caracteres listos."})

    # 2. Like rate / pregunta o CTA
    has_cta = bool(re.search(r"\?|etiqueta|comenta|guarda|comparte|like|opinas|tú qué|sigue", cap, re.I))
    items.append({
        "id": "engagement_cta",
        "label": "Gancho + CTA (Like rate)",
        "status": "ok" if has_cta else "warn",
        "detail": "Incluye pregunta o llamado a interactuar." if has_cta else "Agrega una pregunta corta o CTA para impulsar likes y comentarios.",
    })

    if platform == "facebook_meme":
        items.append({
            "id": "meme_image",
            "label": "Imagen de meme lista",
            "status": "ok" if (meme_path and meme_path.is_file()) else "fail",
            "detail": f"Archivo: {meme_path.name}" if (meme_path and meme_path.is_file()) else "Falta post_meme.jpg / post_facebook.jpg.",
        })
        return items

    # 3. Sweet spot > 60s para Reels
    if platform in ("facebook", "instagram"):
        if duration_s is None:
            items.append({"id": "duration_sweet_spot", "label": "Duración > 60s (+32% vistas)", "status": "warn", "detail": "No se pudo medir la duración del MP4."})
        elif duration_s > 60:
            items.append({"id": "duration_sweet_spot", "label": "Duración > 60s (+32% vistas)", "status": "ok", "detail": f"{duration_s:.1f}s — dentro del sweet spot (>60s)."})
        else:
            items.append({"id": "duration_sweet_spot", "label": "Duración > 60s (+32% vistas)", "status": "warn", "detail": f"{duration_s:.1f}s — Meta Insights muestra +32% vistas en Reels >60s."})
    else:
        items.append({
            "id": "duration_sweet_spot",
            "label": "Duración Shorts / Video",
            "status": "ok" if (duration_s and duration_s >= 15) else "warn",
            "detail": f"{duration_s:.1f}s" if duration_s else "Sin video",
        })

    # 4. Closed captions (.srt)
    items.append({
        "id": "closed_captions",
        "label": "Subtítulos cerrados (.srt)",
        "status": "ok" if (srt_path and srt_path.is_file()) else "warn",
        "detail": "subtitles.srt detectado (se adjunta automáticamente en Meta)." if (srt_path and srt_path.is_file()) else "No existe subtitles.srt; los Reels con closed captions rinden mejor.",
    })

    # 5. Miniatura generada del video
    items.append({
        "id": "thumbnail",
        "label": "Miniatura del video",
        "status": "ok" if (thumb_path and thumb_path.is_file()) else "fail",
        "detail": f"Portada lista: {thumb_path.name}" if (thumb_path and thumb_path.is_file()) else "Falta miniatura generada en miniaturas/ o miniatura.png.",
    })
    return items


def _probe_duration(video: Path | None) -> float | None:
    if not video or not video.exists():
        return None
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout.strip()
        return round(float(out), 2) if out else None
    except Exception:
        return None


def extract_run_metadata(run_dir: Path, platform: str = "youtube", source: str = "local") -> dict[str, Any]:
    """Extrae título, descripción, etiquetas, video, miniaturas, meme, SRT y recomendaciones."""
    import urllib.parse as _up

    run_dir = Path(run_dir)
    story = _jload(run_dir / "story.json", {}) or {}
    desc_json = _jload(run_dir / "descripciones.json", {}) or {}
    review = _jload(run_dir / "review.json", {}) or {}
    md_text = (run_dir / "descripciones.md").read_text(encoding="utf-8", errors="ignore") if (run_dir / "descripciones.md").exists() else ""
    sec = _parse_md_sections(md_text) if md_text else {}
    creditos = next((v for k, v in sec.items() if k.startswith("créditos") or k.startswith("creditos")), "")
    music_credit = (run_dir / "creditos_musica.txt").read_text(encoding="utf-8", errors="ignore").strip() if (run_dir / "creditos_musica.txt").exists() else ""
    extra_credits = ""
    if creditos:
        extra_credits += f"\n\nCréditos de imágenes:\n{creditos}"
    if music_credit:
        extra_credits += f"\n\nMúsica:\n{music_credit}"

    video = _best_video(run_dir)
    thumb = _best_thumbnail(run_dir, platform)
    meme = _best_meme(run_dir)
    srt = run_dir / "subtitles.srt"
    dur = _probe_duration(video)

    base_title = str(story.get("title") or run_dir.name[16:].replace("-", " ").title() or run_dir.name).strip()
    tags = [str(t).lstrip("#") for t in (story.get("hashtags") or []) if str(t).strip()]

    if platform == "youtube":
        yt_sec = sec.get("youtube shorts", "")
        title = str(desc_json.get("youtube_titulo") or "").strip()
        caption = str(desc_json.get("youtube_descripcion") or "").strip()
        if not title and yt_sec:
            m_t = re.search(r"\*\*Título:\*\*\s*(.+)", yt_sec)
            if m_t:
                title = m_t.group(1).strip()
                caption = re.sub(r"\*\*Título:\*\*\s*.+\n*", "", yt_sec, count=1).strip()
        if not title:
            title = f"{base_title} #Shorts"[:100]
        title = re.sub(r"^(Resumen de (?:pel[ií]cula|serie):\s*){2,}", r"\1", title, flags=re.I)
        if not caption:
            caption = (story.get("caption") or base_title) + (" " + " ".join(f"#{t}" for t in tags) if tags else "")
        caption = (caption + extra_credits).strip()
    elif platform == "facebook":
        title = base_title
        raw_fb = (desc_json.get("facebook") or sec.get("facebook") or story.get("caption") or base_title).strip()
        caption = f"{raw_fb}{extra_credits}".strip() if len(f"{raw_fb}{extra_credits}".strip()) <= 400 else raw_fb
    elif platform == "facebook_meme":
        title = base_title
        caption = (desc_json.get("facebook_post") or sec.get("facebook — post aparte") or desc_json.get("facebook") or sec.get("facebook") or base_title).strip()
    elif platform == "instagram":
        title = base_title
        raw_ig = (desc_json.get("instagram") or sec.get("instagram") or story.get("caption") or base_title).strip()
        caption = f"{raw_ig}{extra_credits}".strip() if len(f"{raw_ig}{extra_credits}".strip()) <= 400 else raw_ig[:2200]
    elif platform == "tiktok":
        title = base_title
        caption = str(desc_json.get("tiktok") or story.get("caption") or base_title).strip()[:2200]
    else:
        raise ValueError(f"Plataforma inválida: {platform}")

    enc_run = _up.quote(run_dir.name)
    avail_thumbs = [
        {**t, "url": f"/media/{source}/{enc_run}/{_up.quote(t['rel'])}"}
        for t in list_run_thumbnails(run_dir)
    ]
    thumb_rel = ""
    if thumb:
        try:
            thumb_rel = str(thumb.relative_to(run_dir)).replace("\\", "/")
        except ValueError:
            thumb_rel = thumb.name
    thumb_url = f"/media/{source}/{enc_run}/{_up.quote(thumb_rel)}" if thumb_rel else None
    meme_url = f"/media/{source}/{enc_run}/{_up.quote(meme.name)}" if meme else None

    recs = evaluate_recommendations(platform, caption, dur, thumb, srt if srt.is_file() else None, meme)
    warnings = [r["detail"] for r in recs if r["status"] in ("warn", "fail")]
    if review and review.get("approved") is False:
        warnings.insert(0, f"El revisor rechazó el video (nota {review.get('quality_score', '?')}/10).")
    if (run_dir / "retener.txt").exists():
        warnings.insert(0, "Marcado con retener.txt: " + (run_dir / "retener.txt").read_text(encoding="utf-8", errors="ignore")[:140])

    return {
        "platform": platform,
        "title": title[:100],
        "caption": caption,
        "caption_length": len(caption),
        "max_recommended_caption": 400 if platform in ("facebook", "instagram", "facebook_meme") else 5000,
        "shortened_caption": auto_shorten_caption(caption, 390),
        "tags": tags,
        "video_path": str(video) if video else None,
        "thumb_path": str(thumb) if thumb else None,
        "thumb_rel": thumb_rel,
        "thumb_url": thumb_url,
        "available_thumbs": avail_thumbs,
        "meme_path": str(meme) if meme else None,
        "meme_url": meme_url,
        "srt_path": str(srt) if srt.is_file() else None,
        "has_srt": srt.is_file(),
        "duration_s": dur,
        "recommendations": recs,
        "warnings": warnings,
    }


def next_available_slot(
    platform: str,
    after_dt: datetime | None = None,
    exclude_job_ids: set[str] | None = None,
    extra_taken_days: set[str] | None = None,
    marca: str = "",
) -> dict[str, Any]:
    """Devuelve el próximo hueco libre. Regla (el autor, 24 dic 2026, 15:35): UN video por día en cada cuenta (red + marca), a las 08:00 (hora RD). Los que ya estaban agendados no se mueven."""
    if platform not in VALID_PLATFORMS:
        raise ValueError(f"Plataforma inválida: {platform}")
    marca = marca or cuentas.MARCA_LEGADO.get(platform, "")
    cfg = load_scheduler_config()
    hours = sorted(cfg["slots"].get(platform) or ["08:00"])
    now_local = datetime.now(RD_TZ)
    min_dt = (after_dt.astimezone(RD_TZ) if after_dt else now_local) + timedelta(minutes=20)
    exclude = exclude_job_ids or set()
    jobs = load_jobs()
    taken: set[str] = set()
    taken_days: set[str] = set(extra_taken_days or set())
    for j in jobs:
        if j.get("id") in exclude:
            continue
        if j.get("platform") == platform and cuentas.marca_de(j) == marca and j.get("status") not in ("cancelled", "failed"):
            sa = str(j.get("scheduled_at"))
            taken.add(sa[:16])
            taken_days.add(sa[:10])
    # Respetar también las entradas ya agendadas en logs/calendario.json (incluye formato español)
    if cfg.get("respect_legacy_calendar", True):
        cal = _jload(CALENDAR_FILE, {"items": []})
        for it in (cal.get("items") if isinstance(cal, dict) else (cal if isinstance(cal, list) else [])) or []:
            if not isinstance(it, dict) or it.get("job_id"):
                continue
            it_plat = str(it.get("platform") or it.get("red") or "").lower()
            it_type = str(it.get("tipo") or it.get("type") or "").lower()
            if it_plat == "facebook" and it_type == "post":
                it_plat = "facebook_meme"
            if it_plat != platform or cuentas.marca_de(it, it_plat) != marca:
                continue
            if it_plat == "instagram" and it_type == "historia":
                continue
            d_str = str(it.get("date") or it.get("fecha") or "")[:10]
            t_str = str(it.get("time") or it.get("hora") or "")[:5]
            if len(d_str) == 10:
                taken_days.add(d_str)
                if len(t_str) == 5:
                    taken.add(f"{d_str}T{t_str}")
    one_per_day = cfg.get("one_per_day", False)
    base_day = min_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    chosen: datetime | None = None
    for d_off in range(120):
        day = base_day + timedelta(days=d_off)
        if one_per_day and day.strftime("%Y-%m-%d") in taken_days:
            continue
        for hhmm in hours:
            hh, mm = map(int, hhmm.split(":"))
            cand = day.replace(hour=hh, minute=mm)
            key = cand.strftime("%Y-%m-%dT%H:%M")
            if cand >= min_dt and key not in taken:
                chosen = cand
                break
        if chosen:
            break
    if not chosen:
        chosen = min_dt + timedelta(days=1)
    utc_dt = chosen.astimezone(timezone.utc)
    return {
        "platform": platform,
        "scheduled_at": chosen.strftime("%Y-%m-%dT%H:%M"),
        "utc_rfc3339": utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "unix_ts": int(chosen.timestamp()),
    }


def _parse_scheduled_dt(scheduled_at: str) -> datetime:
    s = scheduled_at.strip().replace(" ", "T")
    if len(s) == 16:
        s += ":00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=RD_TZ)
    else:
        dt = dt.astimezone(RD_TZ)
    return dt


# ───────────────────────── Publicadores ─────────────────────────
def publish_youtube(job: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    env = _read_env_dict()
    video = Path(str(job.get("video_path") or ""))
    if not video.is_file():
        raise RuntimeError(f"Video no encontrado para YouTube: {video}")
    sched_dt = _parse_scheduled_dt(str(job["scheduled_at"]))
    now_local = datetime.now(RD_TZ)
    is_future = (sched_dt - now_local).total_seconds() >= 300
    utc_iso = sched_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    status_body: dict[str, Any] = {
        "privacyStatus": "private" if is_future else (env.get("YOUTUBE_PRIVACY") or "private"),
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
    }
    if is_future:
        status_body["publishAt"] = utc_iso

    body = {
        "snippet": {
            "title": str(job.get("title") or "Trendverso #Shorts")[:100],
            "description": str(job.get("caption") or ""),
            "tags": job.get("tags") or [],
            "categoryId": "24",
        },
        "status": status_body,
    }
    if dry_run:
        return {
            "status": "dry_run",
            "remote_id": "dry_youtube_id",
            "remote_url": "https://studio.youtube.com/",
            "detail": f"[Simulación] Subiría a YouTube programado para {utc_iso}",
        }

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    token_path = _youtube_token_job(job, env)
    if not token_path or not token_path.exists():
        raise RuntimeError("Falta token OAuth de YouTube. Usa 'Autorizar YouTube OAuth' en la interfaz.")
    creds = Credentials.from_authorized_user_file(str(token_path))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    if not creds.valid:
        raise RuntimeError("Token de YouTube expirado o inválido.")

    youtube = build("youtube", "v3", credentials=creds)
    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=-1, resumable=True)
    resp = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    vid = resp["id"]
    thumb_applied = False
    thumb_raw = job.get("thumb_path")
    if thumb_raw and Path(thumb_raw).is_file():
        prep_thumb, prep_mime = _prepare_thumbnail_for_upload(Path(thumb_raw))
        try:
            youtube.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(prep_thumb), mimetype=prep_mime)).execute()
            thumb_applied = True
        except Exception as te:
            log.warning("YouTube subió %s, pero la miniatura personalizada falló: %s", vid, str(te)[:150])
        finally:
            if prep_thumb != Path(thumb_raw) and prep_thumb.exists():
                prep_thumb.unlink(missing_ok=True)
    captions_applied = False
    srt_raw = job.get("srt_path")
    scopes_set = set(creds.scopes or [])
    if srt_raw and Path(srt_raw).is_file() and "https://www.googleapis.com/auth/youtube.force-ssl" in scopes_set:
        try:
            youtube.captions().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "language": "es", "name": "Español", "isDraft": False}},
                media_body=MediaFileUpload(str(srt_raw), mimetype="application/octet-stream"),
            ).execute()
            captions_applied = True
        except Exception as ce:
            log.warning("YouTube subtítulos fallaron (%s); video subido igual.", str(ce)[:120])
    return {
        "status": "scheduled_native" if is_future else "published",
        "remote_id": vid,
        "remote_url": f"https://youtube.com/shorts/{vid}",
        "thumb_applied": thumb_applied,
        "captions_applied": captions_applied,
        "detail": (f"Programado en YouTube para {utc_iso}" if is_future else "Publicado en YouTube") + (" · miniatura OK" if thumb_applied else ""),
    }


def _upload_facebook_captions(vid: str, tok: str, srt_path: Path | None) -> bool:
    if not srt_path or not srt_path.is_file():
        return False
    try:
        tmp_fd, tmp_name = tempfile.mkstemp(prefix="subtitles.", suffix=".es_LA.srt")
        os.close(tmp_fd)
        tmp_srt = Path(tmp_name)
        tmp_srt.write_bytes(srt_path.read_bytes())
        try:
            _meta_post_multipart(
                f"{META_GRAPH}/{vid}/captions",
                tok,
                {"captions_file": (tmp_srt, "application/octet-stream")},
                default_locale="es_LA",
            )
            return True
        finally:
            tmp_srt.unlink(missing_ok=True)
    except Exception as ce:
        log.warning("Facebook subtítulos .srt fallaron (%s); sigue sin subtítulos adjuntos.", str(ce)[:120])
        return False


def _meta_creds_job(job: dict[str, Any], env: dict[str, str]) -> tuple[str, str, str]:
    """Página, token e Instagram de la marca de este trabajo."""
    return cuentas.creds_meta(cuentas.marca_de(job), str(job.get("platform") or ""), env)


def _meta_creds(env: dict[str, str]) -> tuple[str, str, str]:
    page = env.get("META_PAGE_ID", "").strip()
    tok = env.get("META_PAGE_ACCESS_TOKEN", "").strip()
    ig = env.get("INSTAGRAM_USER_ID", "").strip()
    if not page or not tok:
        raise RuntimeError("Faltan META_PAGE_ID o META_PAGE_ACCESS_TOKEN en .env")
    return page, tok, ig


def publish_facebook_reel(job: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    env = _read_env_dict()
    video = Path(str(job.get("video_path") or ""))
    if not video.is_file():
        raise RuntimeError(f"Video no encontrado para Facebook: {video}")
    thumb_raw = job.get("thumb_path")
    thumb = Path(thumb_raw) if thumb_raw and Path(thumb_raw).is_file() else None
    caption = str(job.get("caption") or "")
    sched_dt = _parse_scheduled_dt(str(job["scheduled_at"]))
    delta = (sched_dt - datetime.now(RD_TZ)).total_seconds()
    is_future = delta >= 15 * 60
    if delta > 29 * 86400:
        raise RuntimeError("Meta solo permite programar hasta 29 días hacia adelante.")
    unix_ts = int(sched_dt.timestamp())

    if dry_run:
        return {
            "status": "dry_run",
            "remote_id": "dry_fb_reel",
            "remote_url": "https://www.facebook.com/",
            "detail": f"[Simulación] Programaría Facebook Reel para {sched_dt.isoformat()}",
        }

    page, tok, _ = _meta_creds_job(job, env)
    srt_raw = job.get("srt_path")
    srt_path = Path(srt_raw) if srt_raw and Path(srt_raw).is_file() else None
    dur = _probe_duration(video) or 60.0
    if dur > 90:
        params: dict[str, str] = {"description": caption, "title": str(job.get("title") or "")[:100]}
        if is_future:
            params["published"] = "false"
            params["scheduled_publish_time"] = str(unix_ts)
        else:
            params["published"] = "true"
        vid = _meta_upload_video_resumable(page, tok, video, **params)
        thumb_applied = False
        if thumb:
            try:
                mime_t = "image/jpeg" if thumb.suffix.lower() in (".jpg", ".jpeg") else "image/png"
                _meta_post_multipart(f"{META_GRAPH}/{vid}/thumbnails", tok, {"source": (thumb, mime_t)}, is_preferred="true")
                thumb_applied = True
            except Exception as te:
                log.warning("Facebook miniatura en video (>90s) falló (%s); sigue sin portada.", str(te)[:120])
        captions_applied = _upload_facebook_captions(vid, tok, srt_path)
        return {
            "status": "scheduled_native" if is_future else "published",
            "remote_id": vid,
            "remote_url": f"https://www.facebook.com/{vid}",
            "thumb_applied": thumb_applied,
            "captions_applied": captions_applied,
            "detail": ("Video (>90s) programado en Facebook" if is_future else "Video publicado en Facebook") + (" · miniatura OK" if thumb_applied else ""),
        }

    ini = _meta_post(f"{page}/video_reels", tok, upload_phase="start")
    vid = ini["video_id"]
    upload_url = ini.get("upload_url") or f"https://rupload.facebook.com/video-upload/{META_VERSION}/{vid}"
    _meta_upload_binary(upload_url, tok, video)
    thumb_applied = False
    if thumb:
        try:
            mime_t = "image/jpeg" if thumb.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            _meta_post_multipart(f"{META_GRAPH}/{vid}/thumbnails", tok, {"source": (thumb, mime_t)}, is_preferred="true")
            thumb_applied = True
        except Exception as te:
            log.warning("Facebook portada falló (%s); sigue sin portada custom.", str(te)[:120])

    finish_params: dict[str, str] = {
        "upload_phase": "finish",
        "video_id": vid,
        "description": caption,
    }
    if is_future:
        finish_params["video_state"] = "SCHEDULED"
        finish_params["scheduled_publish_time"] = str(unix_ts)
    else:
        finish_params["video_state"] = "PUBLISHED"

    _meta_post(f"{page}/video_reels", tok, **finish_params)
    captions_applied = _upload_facebook_captions(vid, tok, srt_path)
    return {
        "status": "scheduled_native" if is_future else "published",
        "remote_id": vid,
        "remote_url": f"https://www.facebook.com/reel/{vid}",
        "thumb_applied": thumb_applied,
        "captions_applied": captions_applied,
        "detail": (f"Reel programado nativamente en Facebook ({sched_dt.strftime('%Y-%m-%d %H:%M')})" if is_future else "Reel publicado en Facebook") + (" · miniatura OK" if thumb_applied else ""),
    }


def publish_facebook_meme(job: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    env = _read_env_dict()
    meme = Path(str(job.get("meme_path") or ""))
    if not meme.is_file():
        raise RuntimeError(f"Imagen post_meme.jpg no encontrada: {meme}")
    caption = str(job.get("caption") or "")
    sched_dt = _parse_scheduled_dt(str(job["scheduled_at"]))
    delta = (sched_dt - datetime.now(RD_TZ)).total_seconds()
    is_future = delta >= 15 * 60
    unix_ts = int(sched_dt.timestamp())

    if dry_run:
        return {
            "status": "dry_run",
            "remote_id": "dry_fb_meme",
            "remote_url": "https://www.facebook.com/",
            "detail": f"[Simulación] Programaría meme de Facebook para {sched_dt.isoformat()}",
        }

    page, tok, _ = _meta_creds_job(job, env)
    params: dict[str, str] = {"caption": caption}
    if is_future:
        params["published"] = "false"
        params["scheduled_publish_time"] = str(unix_ts)
    else:
        params["published"] = "true"
    mime = "image/jpeg" if meme.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    res = _meta_post_multipart(f"{META_GRAPH}/{page}/photos", tok, {"source": (meme, mime)}, **params)
    pid = res.get("post_id") or res.get("id")
    return {
        "status": "scheduled_native" if is_future else "published",
        "remote_id": pid,
        "remote_url": f"https://www.facebook.com/{pid}",
        "detail": f"Meme programado en Facebook ({sched_dt.strftime('%Y-%m-%d %H:%M')})" if is_future else "Meme publicado en Facebook",
    }


def _meta_cover_url(page: str, tok: str, thumb: Path) -> str:
    foto = _meta_post_multipart(f"{META_GRAPH}/{page}/photos", tok, {"source": (thumb, "image/png" if thumb.suffix.lower() == ".png" else "image/jpeg")}, published="false", temporary="true")
    imgs = _meta_get(foto["id"], tok, fields="images").get("images") or []
    if not imgs:
        raise RuntimeError("No obtuve URL pública temporal de la portada.")
    return max(imgs, key=lambda i: i.get("width", 0))["source"]


def _ig_estado(cid: str, tok: str, segundos: int, pausa: int = 20) -> str:
    """Consulta un contenedor de Instagram hasta que termine o se agote el tiempo. Devuelve el último status_code."""
    code = "IN_PROGRESS"
    fin = time.time() + segundos
    while True:
        try:
            code = str(_meta_get(cid, tok, fields="status_code,status").get("status_code") or code)
        except RuntimeError as e:
            log.warning("Instagram: no pude leer el estado (%s).", str(e)[:120])
        if code in ("FINISHED", "PUBLISHED", "ERROR", "EXPIRED") or time.time() >= fin:
            return code
        time.sleep(pausa)


def _copia_ligera(video: Path, destino: Path, ancho: int = 1080) -> Path:
    """Copia de menos peso para que Meta la procese a tiempo. No toca el original.
    1080 de ancho a ~5 Mbps; 720 a ~1,8 Mbps, que es lo único que Instagram aceptó en videos de más de 100 s (prueba del 23 dic 2026)."""
    crf, tasa, bufer = ("27", "1800k", "3600k") if ancho <= 720 else ("22", "5M", "10M")
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(video), "-c:v", "libx264", "-preset", "medium", "-crf", crf,
        "-maxrate", tasa, "-bufsize", bufer, "-vf", f"scale={ancho}:-2", "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-b:a", "128k",
        "-ar", "48000", "-movflags", "+faststart", str(destino),
    ]
    env = {**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "/usr/bin:/bin")}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200, env=env)
    if r.returncode != 0 or not destino.is_file():
        raise RuntimeError(f"No pude crear la copia ligera: {r.stderr[:200]}")
    return destino


def _ig_subir(ig: str, tok: str, params: dict[str, str], video: Path) -> str:
    """Sube un video a Instagram y devuelve el contenedor listo para publicar (NO publica).

    Meta procesa el archivo dentro de la misma subida y corta cerca de los 35 s con `ProcessingFailedError`, aunque a
    veces sigue procesando por detrás. Por eso: si da ese error se consulta el mismo contenedor, se reenvía una vez y,
    si no termina, se empieza de nuevo con una copia más ligera.
    """
    ultimo = ""
    with tempfile.TemporaryDirectory(prefix="tv_ig_") as tmp:
        for intento in range(1, 4):
            archivo = video
            if intento > 1:
                archivo = Path(tmp) / f"ligero{intento}.mp4"
                _copia_ligera(video, archivo, 1080 if intento == 2 else 720)
            cont = _meta_post(f"{ig}/media", tok, **params)
            cid = cont["id"]
            url = cont.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{META_VERSION}/{cid}"
            try:
                _meta_upload_binary(url, tok, archivo)
                code = _ig_estado(cid, tok, 600)
            except RuntimeError as e:
                ultimo = str(e)[:300]
                if "ProcessingFailedError" not in ultimo:
                    raise
                code = _ig_estado(cid, tok, 60)
                if code != "FINISHED":
                    try:
                        _meta_upload_binary(url, tok, archivo)
                    except RuntimeError as e2:
                        ultimo = str(e2)[:300]
                    code = _ig_estado(cid, tok, 60)
            log.info("Instagram: intento %d (%.0f MB) → %s", intento, archivo.stat().st_size / 1e6, code)
            if code == "FINISHED":
                return cid
            ultimo = ultimo or f"estado {code}"
    raise RuntimeError(f"Instagram no aceptó el video tras 3 intentos: {ultimo}")


def _ig_contenedor_historia(page: str, ig: str, tok: str, run_dir: Path) -> str:
    """Prepara la historia (NO publica). Regla del autor: imagen `historia.jpg` 9:16; sin ella, el propio video."""
    img = run_dir / "historia.jpg"
    if not img.is_file():
        return _ig_subir(ig, tok, {"media_type": "STORIES", "upload_type": "resumable"}, run_dir / "video.mp4")
    url = _meta_cover_url(page, tok, img)
    cid = str(_meta_post(f"{ig}/media", tok, media_type="STORIES", image_url=url)["id"])
    code = _ig_estado(cid, tok, 120, pausa=5)
    if code != "FINISHED":
        raise RuntimeError(f"Instagram no procesó la historia: {code}")
    return cid


# ── Preparación por adelantado (el autor, 23 dic 2026) ──
# Meta corta la subida a los ~35 s y sigue procesando por detrás: los reels de más de un minuto no llegan a tiempo si se
# suben a su hora. Por eso se suben horas antes (el contenedor dura 24 h) y a su hora solo se publican.
IG_HORAS_ANTES = 10
IG_INTENTOS = 3
IG_LARGO = 100      # segundos: desde aquí Instagram solo acepta la versión de 720 de ancho
IG_ESPERA = 150     # segundos entre consultas/reenvíos de un mismo reel
IG_ENVIOS = 6       # envíos del mismo archivo antes de bajar de versión


def _ig_preparados() -> dict[str, Any]:
    d = _jload(LOGS / "ig_preparados.json", {})
    return d if isinstance(d, dict) else {}


def _guardar_preparado(clave: str, valor: Any) -> None:
    d = _ig_preparados()
    d[clave] = valor
    corte = time.time() - 3 * 86400
    d = {k: v for k, v in d.items() if not isinstance(v, dict) or v.get("creado", 0) > corte}
    _atomic_write_json(LOGS / "ig_preparados.json", d)


def _ig_firma(job: dict[str, Any], ig: str) -> str:
    """Cambia si cambia el texto, el video, la portada o la cuenta: entonces lo preparado ya no sirve."""
    v = Path(str(job.get("video_path") or ""))
    marca_t = int(v.stat().st_mtime) if v.is_file() else 0
    return hashlib.sha1(f"{ig}|{job.get('caption')}|{v}|{marca_t}|{job.get('thumb_path')}".encode()).hexdigest()


def _ig_listo(job: dict[str, Any], ig: str, tok: str) -> dict[str, Any] | None:
    """Contenedor ya procesado para este trabajo, o None si hay que subirlo ahora."""
    p = _ig_preparados().get(str(job.get("id")))
    if not isinstance(p, dict) or not p.get("cid") or p.get("firma") != _ig_firma(job, ig) or time.time() - p.get("creado", 0) > 23 * 3600:
        return None
    return p if _ig_estado(p["cid"], tok, 100) == "FINISHED" else None


def _ig_archivo(job: dict[str, Any], ancho: int) -> Path:
    """Archivo que se envía: el original o una copia ligera que se guarda para poder reenviarla."""
    video = Path(str(job["video_path"]))
    if not ancho:
        return video
    d = LOGS / "ig_ligeras"
    d.mkdir(parents=True, exist_ok=True)
    for viejo in d.glob("*.mp4"):
        if time.time() - viejo.stat().st_mtime > 2 * 86400:
            viejo.unlink(missing_ok=True)
    out = d / f"{job['id']}-{ancho}.mp4"
    if not out.is_file():
        tmp = d / f"{job['id']}-{ancho}.tmp.mp4"
        _copia_ligera(video, tmp, ancho)
        tmp.replace(out)
    return out


def _ig_enviar(cid: str, tok: str, archivo: Path) -> bool:
    """Envía el archivo al contenedor. False si Meta cortó el envío (hay que reenviar el mismo archivo más tarde)."""
    try:
        _meta_upload_binary(f"https://rupload.facebook.com/ig-api-upload/{META_VERSION}/{cid}", tok, archivo)
        return True
    except RuntimeError as e:
        if "ProcessingFailedError" not in str(e):
            raise
        return False


def _ig_preparar_uno(job: dict[str, Any], intento: int, env: dict[str, str]) -> dict[str, Any]:
    """Crea el contenedor del reel y hace el primer envío (NO publica). Cada intento usa una versión más ligera."""
    page, tok, ig = _meta_creds_job(job, env)
    video, thumb = Path(str(job["video_path"])), Path(str(job.get("thumb_path") or "/x"))
    p = {"media_type": "REELS", "caption": str(job.get("caption") or "")[:2200], "share_to_feed": "true", "upload_type": "resumable"}
    if thumb.is_file():
        try:
            p["cover_url"] = _meta_cover_url(page, tok, thumb)
        except Exception as e:
            log.warning("Instagram portada temporal falló (%s); usará fotograma.", str(e).replace(tok, "***")[:120])
    largo = float(job.get("duration_s") or 0) > IG_LARGO
    ancho = 720 if (intento > 1 or largo) else (0 if video.stat().st_size < 40e6 else 1080)
    archivo = _ig_archivo(job, ancho)
    cid = str(_meta_post(f"{ig}/media", tok, **p)["id"])
    _ig_enviar(cid, tok, archivo)
    return {"cid": cid, "firma": _ig_firma(job, ig), "creado": time.time(), "revisado": time.time(), "estado": "procesando",
            "intento": intento, "envios": 1, "ancho": ancho or 1080, "portada": "cover_url" in p, "archivo": str(archivo)}


def preparar_instagram() -> str:
    """Un paso de preparación: revisa lo que Meta está procesando y hace como mucho un envío. NO publica nada.

    Meta suele cortar el envío mientras procesa; el contenedor solo termina cuando se le reenvía el mismo archivo. Por eso
    cada reel se reenvía cada IG_ESPERA segundos (hasta IG_ENVIOS veces) y, si no termina, se prueba una versión más ligera.
    """
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(LOGS / "ig_preparar.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return "ocupado"
        if time.time() < float(_ig_preparados().get("pausa_hasta") or 0):
            return "en pausa por el límite de consultas de Meta"
        ahora, env = datetime.now(RD_TZ), _read_env_dict()
        cola = []
        for j in load_jobs():
            if j.get("platform") == "instagram" and j.get("status") == "scheduled_local" and not j.get("dry_run"):
                falta = (_parse_scheduled_dt(str(j["scheduled_at"])) - ahora).total_seconds()
                if 600 < falta < IG_HORAS_ANTES * 3600:
                    cola.append((falta, j))
        for _, j in sorted(cola, key=lambda x: x[0]):
            p = _ig_preparados().get(j["id"])
            p = p if isinstance(p, dict) else {}
            try:
                _, tok, ig = _meta_creds_job(j, env)
                igual = p.get("firma") == _ig_firma(j, ig)
                if igual and p.get("estado") == "listo":
                    continue
                if igual and p.get("estado") == "procesando":
                    archivo = Path(str(p.get("archivo") or "/x"))
                    if not archivo.is_file():
                        p.update(estado="falló", intento=0)   # preparado con una versión anterior: se empieza de nuevo
                    else:
                        if time.time() - p.get("revisado", 0) < IG_ESPERA:
                            continue
                        code = str(_meta_get(p["cid"], tok, fields="status_code,status").get("status_code") or "")
                        p["revisado"] = time.time()
                        if code == "FINISHED":
                            p["estado"] = "listo"
                        elif code in ("ERROR", "EXPIRED") or int(p.get("envios") or 1) >= IG_ENVIOS:
                            p["estado"] = "falló"
                        else:
                            ok = _ig_enviar(p["cid"], tok, archivo)
                            p["envios"], p["revisado"] = int(p.get("envios") or 1) + 1, time.time()
                            _guardar_preparado(j["id"], p)
                            log.info("Instagram preparado: reenvié «%s» (envío %d, %s)", str(j.get("title"))[:40], p["envios"], "aceptado" if ok else "cortado")
                            return f"reenviado {j['id']}"
                        log.info("Instagram preparado: «%s» → %s (intento %s, %s)", str(j.get("title"))[:40], p["estado"], p["intento"], code)
                    _guardar_preparado(j["id"], p)
                    if p["estado"] != "falló":
                        continue
                intento = int(p.get("intento") or 0) + 1 if igual else 1
                if intento > IG_INTENTOS:
                    continue
                n = _ig_preparar_uno(j, intento, env)
                _guardar_preparado(j["id"], n)
                log.info("Instagram preparado: subí «%s» (intento %d, ancho %s)", str(j.get("title"))[:40], intento, n["ancho"])
                return f"subido {j['id']}"
            except Exception as e:
                txt = str(e)[:200]
                log.warning("Instagram preparado: %s falló (%s)", j.get("id"), txt)
                if "request limit" in txt.lower() or "(#4)" in txt:
                    _guardar_preparado("pausa_hasta", time.time() + 1500)
                    return "en pausa por el límite de consultas de Meta"
                if not p.get("cid") or p.get("estado") == "falló":
                    _guardar_preparado(j["id"], {**p, "estado": "falló", "intento": int(p.get("intento") or 0) + 1, "creado": time.time(),
                                                 "firma": _ig_firma(j, _meta_creds_job(j, env)[2]), "error": txt})
                return "falló"
        return "al día"


def publish_instagram_story(job: dict[str, Any]) -> str:
    """Publica la historia del video y devuelve su id."""
    page, tok, ig = _meta_creds_job(job, _read_env_dict())
    cid = _ig_contenedor_historia(page, ig, tok, Path(str(job["video_path"])).parent)
    return str(_meta_post(f"{ig}/media_publish", tok, creation_id=cid)["id"])


def publish_instagram_reel(job: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
    env = _read_env_dict()
    video = Path(str(job.get("video_path") or ""))
    if not video.is_file():
        raise RuntimeError(f"Video no encontrado para Instagram: {video}")
    thumb_raw = job.get("thumb_path")
    thumb = Path(thumb_raw) if thumb_raw and Path(thumb_raw).is_file() else None
    caption = str(job.get("caption") or "")[:2200]

    if dry_run:
        return {
            "status": "dry_run",
            "remote_id": "dry_ig_reel",
            "remote_url": "https://www.instagram.com/",
            "detail": f"[Simulación] Publicaría Instagram Reel ({job['scheduled_at']})",
        }

    page, tok, ig = _meta_creds_job(job, env)
    if not ig:
        raise RuntimeError("Falta INSTAGRAM_USER_ID en .env")

    listo = _ig_listo(job, ig, tok)
    base_params: dict[str, str] = {"media_type": "REELS", "caption": caption, "share_to_feed": "true", "upload_type": "resumable"}
    thumb_applied = bool(listo and listo.get("portada"))
    if thumb and not listo:
        try:
            base_params["cover_url"] = _meta_cover_url(page, tok, thumb)
            thumb_applied = True
        except Exception as te:
            log.warning("Instagram portada temporal falló (%s); usará fotograma.", str(te)[:120])

    cid = listo["cid"] if listo else _ig_subir(ig, tok, base_params, video)
    try:
        pub = _meta_post(f"{ig}/media_publish", tok, creation_id=cid)
    except Exception:
        # Si la respuesta se perdió pero Meta sí publicó, no hay que repetirlo.
        if _ig_estado(cid, tok, 30) != "PUBLISHED":
            raise
        return {
            "status": "published", "remote_id": cid, "remote_url": "https://www.instagram.com/",
            "thumb_applied": thumb_applied, "detail": "Publicado en Instagram Reels (confirmado por estado)",
        }
    try:
        link = _meta_get(pub["id"], tok, fields="permalink").get("permalink", "")
    except Exception:
        link = ""  # ya está publicado: no puede contar como fallo
    return {
        "status": "published",
        "remote_id": pub["id"],
        "remote_url": link or "https://www.instagram.com/",
        "thumb_applied": thumb_applied,
        "detail": "Publicado en Instagram Reels" + (" · portada OK" if thumb_applied else ""),
    }


# ───────────────────────── Gestión de trabajos y bucle ─────────────────────────
def _run_publisher(job: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    plat = job["platform"]
    if plat == "youtube":
        return publish_youtube(job, dry_run=dry_run)
    if plat == "facebook":
        return publish_facebook_reel(job, dry_run=dry_run)
    if plat == "facebook_meme":
        return publish_facebook_meme(job, dry_run=dry_run)
    if plat == "instagram":
        return publish_instagram_reel(job, dry_run=dry_run)
    if plat == "tiktok":
        from studio import tiktok_buffer
        return tiktok_buffer.publicar(job, _read_env_dict(), _parse_scheduled_dt(str(job["scheduled_at"])), dry_run=dry_run)
    raise ValueError(f"Plataforma no soportada: {plat}")


def schedule_job(
    *,
    run_dir: Path,
    run_name: str,
    source: str,
    platform: str,
    scheduled_at: str | None = None,
    title: str = "",
    caption: str = "",
    tags: list[str] | None = None,
    thumb_rel: str = "",
    mode: str = "auto",
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """Crea y programa un trabajo (nativo para YouTube/Facebook, o cola local para Instagram)."""
    run_dir = Path(run_dir).resolve()   # rutas completas: el programador de macOS corre desde otra carpeta
    if platform not in VALID_PLATFORMS:
        raise ValueError(f"Plataforma inválida: {platform}")
    if not red_permitida(Path(run_dir), platform):
        origen = red_de_origen(Path(run_dir)) or "desconocida (falta plataforma.txt)"
        raise ValueError(
            f"Este video es de {origen} y no se puede agendar en {platform}. "
            "Regla: cada video sale solo en las cuentas de su marca."
        )
    marca = cuentas.marca_de_run(Path(run_dir))
    cfg = load_scheduler_config()
    eff_dry = cfg["global_dry_run"] if dry_run is None else bool(dry_run)
    meta = extract_run_metadata(run_dir, platform=platform, source=source)
    eff_caption = (caption if caption is not None else meta["caption"]) or meta["caption"]
    if not eff_caption.strip():
        raise ValueError("Toda publicación debe llevar una descripción.")

    chosen_thumb = meta["thumb_path"]
    chosen_thumb_rel = meta["thumb_rel"]
    if thumb_rel.strip():
        cand = (Path(run_dir) / thumb_rel.strip()).resolve()
        if Path(run_dir).resolve() not in cand.parents or not cand.is_file():
            raise ValueError(f"Miniatura inválida: {thumb_rel}")
        chosen_thumb = str(cand)
        chosen_thumb_rel = thumb_rel.strip()

    recs = evaluate_recommendations(
        platform,
        eff_caption,
        meta["duration_s"],
        Path(chosen_thumb) if chosen_thumb else None,
        Path(meta["srt_path"]) if meta["srt_path"] else None,
        Path(meta["meme_path"]) if meta["meme_path"] else None,
    )
    if not eff_dry and not cuentas.conectada(marca, platform, _read_env_dict()):
        raise ValueError(f"La cuenta de {platform} de {marca} no está conectada todavía.")
    slot = scheduled_at.strip() if scheduled_at else next_available_slot(platform, marca=marca)["scheduled_at"]

    if platform == "instagram":
        eff_mode = "local"
    elif mode in ("native", "local"):
        eff_mode = mode
    else:
        eff_mode = "native"

    job_id = f"{platform}-{datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
    job: dict[str, Any] = {
        "id": job_id,
        "run_name": run_name,
        "run_dir": str(run_dir),
        "source": source,
        "platform": platform,
        "marca": marca,
        "mode": eff_mode,
        "scheduled_at": slot,
        "title": (title or meta["title"])[:100],
        "caption": eff_caption.strip(),
        "caption_length": len(eff_caption.strip()),
        "tags": tags if tags is not None else meta["tags"],
        "video_path": meta["video_path"],
        "thumb_path": chosen_thumb,
        "thumb_rel": chosen_thumb_rel,
        "meme_path": meta["meme_path"],
        "srt_path": meta["srt_path"],
        "duration_s": meta["duration_s"],
        "recommendations": recs,
        "thumb_applied": False,
        "captions_applied": False,
        "dry_run": eff_dry,
        "status": "scheduled_local",
        "attempts": 0,
        "remote_id": None,
        "remote_url": None,
        "error": None,
        "detail": f"En cola local para {slot}",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }

    jobs = load_jobs()
    jobs.append(job)
    save_jobs(jobs)

    # Si es nativo (YouTube/Facebook/Meme), se sube y programa de inmediato en la plataforma
    if eff_mode == "native":
        return execute_job(job_id, dry_run_override=eff_dry)
    if eff_dry and eff_mode == "local":
        job["detail"] = f"[Simulación] Quedaría en cola automática local para {slot}"
        save_jobs(jobs)
    return job


def auto_schedule_run(run_dir: Path, platform: str = "") -> list[dict[str, Any]]:
    """Agenda automáticamente cada video terminado según su red de origen (`plataforma.txt`),
    en el próximo hueco libre de cada red (hora RD, UTC-4). Regla del autor (21 dic 2026):
    cada video se queda solo en su red (Facebook, YouTube o Instagram), sin cruzarse.

    Respeta:
    - `auto_schedule_on_complete` en `logs/scheduler_config.json` y `TV_AUTO_AGENDAR=0`
    - `retener.txt` (nunca agenda videos retenidos o con fallo técnico)
    - `global_dry_run` (modo seguro hasta que el autor apruebe publicación real)
    - Idempotencia (no duplica si ya existe un trabajo para esa carpeta y red)
    """
    if os.getenv("TV_AUTO_AGENDAR", "1").strip().lower() in ("0", "false", "no", "off"):
        log.info("Auto-agenda desactivada por TV_AUTO_AGENDAR.")
        return []
    cfg = load_scheduler_config()
    if not cfg.get("auto_schedule_on_complete", True):
        log.info("Auto-agenda desactivada en scheduler_config.json.")
        return []
    rd = Path(run_dir)
    if (rd / "retener.txt").exists():
        log.info("Auto-agenda omitida para %s: existe retener.txt.", rd.name)
        return []
    if not (rd / "video.mp4").is_file():
        log.info("Auto-agenda omitida para %s: falta video.mp4.", rd.name)
        return []

    origen = red_de_origen(rd)
    if not origen:
        log.warning("Auto-agenda omitida para %s: falta plataforma.txt, no se sabe a qué red va.", rd.name)
        return []
    target_platforms = [p for p in AUTO_AGENDA_POR_ORIGEN.get(origen) or redes_de(origen) if red_permitida(rd, p)]
    if platform and platform.strip().lower() in ("youtube", "facebook", "instagram"):
        target_platforms = [p for p in target_platforms if p == platform.strip().lower()]
    results: list[dict[str, Any]] = []
    current_jobs = load_jobs()
    marca, env = cuentas.marca_de_run(rd), _read_env_dict()
    for plat in target_platforms:
        if not cuentas.conectada(marca, plat, env):
            log.info("Auto-agenda: %s de %s sin conectar; %s no se agenda ahí.", plat, marca, rd.name)
            continue
        existing = [
            j for j in current_jobs
            if j.get("run_name") == rd.name
            and j.get("platform") == plat
            and cuentas.marca_de(j) == marca
            and j.get("status") not in ("cancelled", "failed")
        ]
        if existing:
            log.info("Auto-agenda omitida: %s ya está agendado en %s (%s).", rd.name, plat, existing[0].get("scheduled_at"))
            results.append(existing[0])
            continue
        try:
            from trendverso.partes import fecha_minima   # la parte 2 de una película sale después de la 1
            antes = fecha_minima(rd, plat, load_jobs())
            job = schedule_job(
                run_dir=rd,
                run_name=rd.name,
                source="local",
                platform=plat,
                scheduled_at=next_available_slot(plat, after_dt=max(antes.replace(tzinfo=RD_TZ), datetime.now(RD_TZ)), marca=marca)["scheduled_at"] if antes else None,
                dry_run=cfg.get("global_dry_run", True),
            )
            log.info(
                "Auto-agenda lista: %s → %s para %s (%s).",
                rd.name,
                plat,
                job.get("scheduled_at"),
                "simulación" if job.get("dry_run") else job.get("status"),
            )
            results.append(job)
        except Exception as e:
            log.warning("Auto-agenda falló en %s para %s (%s).", rd.name, plat, str(e)[:200])
    return results


def reschedule_job(job_id: str, new_scheduled_at: str) -> dict[str, Any]:
    """Mueve un trabajo ya programado a otra fecha/hora (hora RD), cambiando tambi\u00e9n la programaci\u00f3n nativa en
    YouTube (`status.publishAt`) y Facebook (`scheduled_publish_time`). Instagram (cola local) solo cambia el registro."""
    with _RUN_LOCK:
        jobs = load_jobs()
        job = next((j for j in jobs if j.get("id") == job_id), None)
        if not job:
            raise KeyError(f"Trabajo no encontrado: {job_id}")
        sched_dt = _parse_scheduled_dt(new_scheduled_at)
        plat = job["platform"]
        remote_id = job.get("remote_id")
        dry = bool(job.get("dry_run"))
        if not dry and plat == "youtube" and remote_id and job.get("status") == "scheduled_native":
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            env = _read_env_dict()
            token_path = _youtube_token_job(job, env)
            if not token_path or not token_path.exists():
                raise RuntimeError("Falta token OAuth de YouTube.")
            creds = Credentials.from_authorized_user_file(str(token_path))
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                token_path.write_text(creds.to_json(), encoding="utf-8")
            youtube = build("youtube", "v3", credentials=creds)
            youtube.videos().update(
                part="status",
                body={
                    "id": remote_id,
                    "status": {
                        "privacyStatus": "private",
                        "publishAt": sched_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "selfDeclaredMadeForKids": False,
                        "containsSyntheticMedia": True,
                    },
                },
            ).execute()
        elif not dry and plat in ("facebook", "facebook_meme") and remote_id and job.get("status") == "scheduled_native":
            env = _read_env_dict()
            _, tok, _ = _meta_creds_job(job, env)
            _meta_post(str(remote_id), tok, published="false", scheduled_publish_time=str(int(sched_dt.timestamp())))
        job["scheduled_at"] = sched_dt.strftime("%Y-%m-%dT%H:%M")
        if plat == "instagram":
            job["status"] = "scheduled_local"
            job["attempts"] = 0
            job["error"] = None
            job["detail"] = f"En cola local para {job['scheduled_at']}"
        else:
            job["detail"] = f"Reprogramado a {job['scheduled_at']}"
        job["updated_at"] = datetime.now().isoformat(timespec="seconds")
        save_jobs(jobs)
        return job


@contextmanager
def _candado_entre_procesos():
    """Studio y el programador de macOS pueden correr a la vez: solo uno publica en cada momento."""
    JOBS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(JOBS_FILE.parent / "scheduler.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _guardar_job(job: dict[str, Any]) -> None:
    """Guarda solo este trabajo; publicar tarda minutos y mientras tanto pueden haberse agendado otros."""
    save_jobs([job if j.get("id") == job.get("id") else j for j in load_jobs()])


def execute_job(job_id: str, dry_run_override: bool | None = None) -> dict[str, Any]:
    """Ejecuta un trabajo específico (con idempotencia en logs/publicados.json)."""
    with _RUN_LOCK, _candado_entre_procesos():
        jobs = load_jobs()
        job = next((j for j in jobs if j.get("id") == job_id), None)
        if not job:
            raise KeyError(f"Trabajo no encontrado: {job_id}")
        dry = bool(job.get("dry_run")) if dry_run_override is None else bool(dry_run_override)
        run_key = f"{job.get('source')}:{job.get('run_name')}"
        plat = job["platform"]

        prev = (_load_published().get(run_key) or {}).get(plat)
        if not dry and prev and cuentas.marca_de(prev, plat) == cuentas.marca_de(job):
            job["status"] = "published"
            job["remote_id"] = prev.get("remote_id")
            job["remote_url"] = prev.get("remote_url")
            job["detail"] = "Ya publicado anteriormente (idempotencia)"
            job["updated_at"] = datetime.now().isoformat(timespec="seconds")
            _guardar_job(job)
            return job

        job["attempts"] = int(job.get("attempts") or 0) + 1
        job["error"] = None
        try:
            res = _run_publisher(job, dry_run=dry)
            job["status"] = res["status"]
            job["remote_id"] = res.get("remote_id")
            job["remote_url"] = res.get("remote_url")
            job["thumb_applied"] = bool(res.get("thumb_applied", False))
            job["captions_applied"] = bool(res.get("captions_applied", False))
            job["detail"] = res.get("detail")
            job["dry_run"] = dry
            if not dry and res["status"] in ("published", "scheduled_native"):
                _record_published(run_key, plat, {**res, "marca": cuentas.marca_de(job)})
        except Exception as e:
            job["status"] = "failed"
            job["error"] = str(e)[:400]
            job["detail"] = f"Error: {str(e)[:200]}"
            log.error("Fallo ejecutando job %s (%s): %s", job_id, plat, e)
            if plat == "instagram" and not dry and job["attempts"] < 3:
                job["status"] = "scheduled_local"  # la cola local lo reintenta en la siguiente vuelta (máx. 3)
        job["updated_at"] = datetime.now().isoformat(timespec="seconds")
        _guardar_job(job)
        if plat == "instagram" and not dry and job["status"] == "published":
            # La historia va después de guardar el reel: si falla, el reel no se repite.
            try:
                job["story_id"] = publish_instagram_story(job)
                job["detail"] = f"{job['detail']} · historia OK"
            except Exception as e:
                job["detail"] = f"{job['detail']} · historia falló: {str(e)[:120]}"
                log.warning("Historia de Instagram falló para %s: %s", job_id, str(e)[:200])
            _guardar_job(job)
        return job


def process_due_jobs() -> list[dict[str, Any]]:
    """Ejecuta todos los trabajos `scheduled_local` cuya hora ya llegó."""
    cfg = load_scheduler_config()
    if not cfg.get("auto_scheduler_enabled", True):
        return []
    now_local = datetime.now(RD_TZ)
    jobs = load_jobs()
    due_ids: list[str] = []
    for j in jobs:
        if j.get("status") != "scheduled_local":
            continue
        if int(j.get("attempts") or 0) >= 3:
            continue
        try:
            dt = _parse_scheduled_dt(str(j["scheduled_at"]))
        except Exception:
            continue
        if dt <= now_local:
            due_ids.append(j["id"])

    results = []
    for jid in due_ids:
        res = execute_job(jid)
        results.append(res)
        try:
            title = str(res.get("title") or res.get("run_name") or "")[:50].replace('"', "'")
            msg = f"{res['platform']}: {res.get('status')}".replace('"', "'")
            subprocess.run(
                ["osascript", "-e", f'display notification "{msg}" with title "Trendverso: {title}"'],
                capture_output=True,
                timeout=5,
            )
        except Exception:
            pass
    if not results:
        try:
            preparar_instagram()
        except Exception as e:
            log.warning("Instagram: no pude preparar por adelantado (%s)", str(e)[:200])
    return results


def delete_job(job_id: str) -> bool:
    jobs = load_jobs()
    new_jobs = [j for j in jobs if j.get("id") != job_id]
    if len(new_jobs) == len(jobs):
        return False
    save_jobs(new_jobs)
    return True
