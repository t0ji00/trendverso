"""Página «Conexiones» de Studio (23 dic 2026, el autor): todas las cuentas en un lugar, con su estado y el botón para conectarlas.

Nunca devuelve claves: solo dice si están, si funcionan y qué falló. Las claves viven en .env y credentials/.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from studio import cuentas as C
from studio import social_scheduler as S

ROOT = C.ROOT
REDES = {"youtube": "youtube_usuario", "facebook": "facebook", "instagram": "instagram", "tiktok": "tiktok"}
_LOCK = threading.Lock()
_VER = threading.Lock()


def _archivo() -> Path:
    return C.ROOT / "logs" / "conexiones.json"


def _guardadas() -> dict[str, Any]:
    d = C._json(_archivo(), {})
    return d if isinstance(d, dict) else {}


def explicar(error: str) -> str:
    """El error técnico en palabras claras."""
    e = str(error or "")
    for patron, texto in (
        (r"uploadLimitExceeded|exceeded the number of videos", "YouTube llegó a su límite diario de subidas. Se puede reintentar al pasar 24 horas."),
        (r"quotaExceeded|exceeded your .{0,10}quota", "Se agotó la cuota diaria de YouTube. Vuelve al día siguiente."),
        (r"invalid_grant|expired or revoked|expirado o inválido", "El permiso venció o fue retirado. Hay que reconectar la cuenta."),
        (r"access token|session has been invalidated|HTTP 190|OAuthException", "Meta ya no acepta la clave. Hay que renovarla en «Clave de Meta»."),
        (r"Access token is not valid|respondió 401", "Buffer no acepta la clave. Pega una nueva."),
        (r"no está conectad", "La cuenta no está conectada."),
        (r"urlopen|timed out|getaddrinfo|Connection|Name or service|nodename", "No hubo conexión a internet o el servicio no respondió."),
    ):
        if re.search(patron, e, re.I):
            return texto
    return re.sub(r"(access_token|key|token)=[^&\s]+", r"\1=…", re.sub(r"\s+", " ", e))[:220]


def _enlace(red: str, c: dict[str, str]) -> str:
    u = c.get(REDES[red], "")
    if red == "youtube":
        return f"https://www.youtube.com/channel/{c['youtube']}" if c.get("youtube") else ""
    if red == "facebook":
        pid = ((C._meta().get("facebook") or {}).get(c.get("_id", "")) or {}).get("page_id")
        return f"https://www.facebook.com/{pid or urllib.parse.quote(u)}"
    return f"https://www.instagram.com/{u}/" if red == "instagram" else f"https://www.tiktok.com/@{u}"


def estado() -> dict[str, Any]:
    env, vistas, jobs = S._read_env_dict(), _guardadas(), S.load_jobs()
    ahora = datetime.now(S.RD_TZ).strftime("%Y-%m-%dT%H:%M")
    marcas = []
    for m, c in C.cuentas().items():
        filas = []
        for red, k in REDES.items():
            if not c.get(k):
                continue
            mios = [j for j in jobs if j.get("platform") == red and C.marca_de(j) == m and j.get("status") not in ("cancelled", "dry_run")]
            def salio(j: dict[str, Any]) -> bool:
                return j["status"] == "published" or (j["status"] == "scheduled_native" and str(j.get("scheduled_at")) <= ahora)
            hechos = sorted((j for j in mios if salio(j)), key=lambda j: str(j.get("scheduled_at")))
            prox = sorted((j for j in mios if j["status"] in ("scheduled_native", "scheduled_local") and str(j.get("scheduled_at")) > ahora), key=lambda j: str(j["scheduled_at"]))
            fallas = sorted((j for j in mios if j["status"] == "failed"), key=lambda j: str(j.get("updated_at")))
            def ficha(j: dict[str, Any] | None) -> dict[str, Any] | None:
                return {"titulo": j.get("title"), "fecha": str(j.get("scheduled_at"))[:16], "enlace": j.get("remote_url")} if j else None
            hay = C.conectada(m, red, env)
            v = vistas.get(f"{m}/{red}") or {}
            filas.append({
                "red": red, "usuario": c[k], "enlace": _enlace(red, {**c, "_id": m}),
                "estado": "sin_conectar" if not hay else "error" if v.get("ok") is False else "conectada" if v.get("ok") else "sin_revisar",
                "detalle": v.get("detalle", "") if hay else "", "revisada": v.get("fecha", "") if hay else "", "vence": v.get("vence", "") if hay else "",
                "ultimo": ficha(hechos[-1] if hechos else None), "proximo": ficha(prox[0] if prox else None), "programados": len(prox),
                "fallidos": len(fallas), "error": explicar(fallas[-1].get("error") or "") if fallas else "",
            })
        marcas.append({"id": m, "nombre": c["nombre"], "cuentas": filas, "datos": {k: c.get(k, "") for k in ("nombre", "youtube_usuario", "youtube", "facebook", "instagram", "tiktok")}})
    return {"marcas": marcas, "claves": {"meta": bool(env.get("META_USER_TOKEN")), "buffer": bool(env.get("BUFFER_API_KEY")), "google": S._youtube_credential_paths(env)[0] is not None},
            "revisando": _VER.locked(), "reintentando": _reintento is not None and _reintento.poll() is None}


# ───────── Revisión en vivo ─────────
def _anotar(m: str, red: str, dato: dict[str, Any]) -> None:
    with _LOCK:
        d = _guardadas()
        d[f"{m}/{red}"] = {**dato, "fecha": datetime.now().isoformat(timespec="minutes")}
        S._atomic_write_json(_archivo(), d)


def revisar(m: str, red: str) -> dict[str, Any]:
    """Pregunta a la red si la clave sirve y si es la cuenta correcta. No publica nada."""
    env, c = S._read_env_dict(), C.cuentas()[m]
    try:
        if red == "youtube":
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            f = S._youtube_token_job({"platform": "youtube", "marca": m}, env)
            if not f or not f.exists():
                raise RuntimeError("no está conectado")
            cr = Credentials.from_authorized_user_file(str(f))
            if not cr.valid:
                cr.refresh(Request())
                C.guardar_privado(f, cr.to_json())
            try:
                it = build("youtube", "v3", credentials=cr, cache_discovery=False).channels().list(part="snippet", mine=True).execute().get("items") or [{}]
            except Exception as e:
                if "insufficient" not in str(e).lower():
                    raise
                r = {"ok": True, "detalle": "La clave sirve para subir videos"}   # permiso antiguo: no deja leer el nombre del canal
                _anotar(m, red, r)
                return r
            if c.get("youtube") and it[0].get("id") != c["youtube"]:
                raise RuntimeError(f"La clave es de otro canal: {(it[0].get('snippet') or {}).get('title')}")
            r = {"ok": True, "detalle": it[0]["snippet"]["title"]}
        elif red == "tiktok":
            from studio import tiktok_buffer
            r = {"ok": True, "detalle": "Por Buffer: " + tiktok_buffer.canal(env.get("BUFFER_API_KEY", ""), c.get("tiktok", ""))[2]}
        else:
            page, tok, ig = C.creds_meta(m, red, env)
            d = S._meta_get(ig if red == "instagram" else page, tok, fields="id,username" if red == "instagram" else "id,name")
            r = {"ok": True, "detalle": d.get("name") or "@" + str(d.get("username") or "")}
            try:
                t = S._meta_get("debug_token", env.get("META_USER_TOKEN", "") or tok, input_token=tok).get("data") or {}
                fin = min((int(x) for x in (t.get("expires_at"), t.get("data_access_expires_at")) if x), default=0)
                if fin:
                    r["vence"] = datetime.fromtimestamp(fin).strftime("%Y-%m-%d")
            except Exception:
                pass
    except Exception as e:
        r = {"ok": False, "detalle": explicar(str(e))}
    _anotar(m, red, r)
    return r


def revisar_todas(m: str = "", red: str = "") -> bool:
    """Revisa en segundo plano. False si ya había una revisión en marcha."""
    if not _VER.acquire(blocking=False):
        return False

    def correr() -> None:
        try:
            env = S._read_env_dict()
            for mm, c in C.cuentas().items():
                for rr, k in REDES.items():
                    if c.get(k) and m in ("", mm) and red in ("", rr) and C.conectada(mm, rr, env):
                        revisar(mm, rr)
        finally:
            _VER.release()
    threading.Thread(target=correr, daemon=True).start()
    return True


# ───────── Conectar ─────────
def _guardar_env(clave: str, valor: str) -> None:
    """Pone una clave en .env sin tocar las demás."""
    with _LOCK:
        p = C.ROOT / ".env"
        L = [x for x in (p.read_text(encoding="utf-8").splitlines() if p.exists() else []) if not x.startswith(clave + "=")]
        C.guardar_privado(p, "\n".join(L + [f"{clave}={valor}"]) + "\n")


def _limpia(v: str) -> str:
    v = re.sub(r"\s", "", v or "")
    if not v or len(v) > 2000 or not re.fullmatch(r"[\x21-\x7e]+", v):
        raise ValueError("Eso no parece una clave. Cópiala completa y pégala otra vez.")
    return v


def conectar_tiktok(clave: str) -> dict[str, Any]:
    from studio import tiktok_buffer
    clave = _limpia(clave)
    con_tiktok = [c for c in C.cuentas().values() if c.get("tiktok")]
    nombre = tiktok_buffer.canal(clave, con_tiktok[0]["tiktok"] if len(con_tiktok) == 1 else "")[2]   # se prueba antes de guardarla
    _guardar_env("BUFFER_API_KEY", clave)
    revisar_todas(red="tiktok")
    return {"ok": True, "detalle": f"Buffer conectado: {nombre}"}


PERMISOS_META = ("pages_show_list", "pages_read_engagement", "pages_manage_posts", "instagram_basic", "instagram_content_publish")
PERMISOS_COMENTARIOS = ("pages_read_user_content", "pages_manage_engagement", "instagram_manage_comments")


def conectar_meta(token: str = "", secreto: str = "") -> dict[str, Any]:
    """Con clave nueva: la cambia por una de larga duración. Sin clave: vuelve a leer las páginas con la que ya hay."""
    env, sin = S._read_env_dict(), []
    if token:
        token = _limpia(token)
        if secreto:
            q = {"grant_type": "fb_exchange_token", "client_id": env.get("META_APP_ID", ""), "client_secret": _limpia(secreto), "fb_exchange_token": token}
            token = S._meta_request(urllib.request.Request(f"{S.META_GRAPH}/oauth/access_token?{urllib.parse.urlencode(q)}"))["access_token"]
        d = S._meta_get("debug_token", token, input_token=token).get("data") or {}      # 25 dic 2026: se guardó una clave de 2 horas y sin los permisos de comentarios
        d = d if isinstance(d, dict) else {}
        fin, hay = int(d.get("expires_at") or 0), set(d.get("scopes") or [])
        if fin and fin - time.time() < 7 * 86400:
            raise ValueError("Esa clave vence en pocas horas. No la guardé: agrega también el secreto de la app, o amplíala en el Depurador de Meta y pega la nueva.")
        falta = [p for p in PERMISOS_META if hay and p not in hay]
        if falta:
            raise ValueError("A esa clave le faltan permisos: " + ", ".join(falta) + ". No la guardé: agrégalos en el Explorador y genera otra.")
        sin = [p for p in PERMISOS_COMENTARIOS if hay and p not in hay]      # sirve para publicar: se guarda y se avisa
        env = {**env, "META_USER_TOKEN": token}
    if not env.get("META_USER_TOKEN"):
        raise ValueError("Falta la clave de Meta.")
    lineas = C.conectar_meta_cuentas(env, S._meta_get)
    if not any("CONECTAD" in x for x in lineas):
        raise ValueError("Esa clave no ve ninguna de tus páginas. Marca las páginas al autorizarla.")
    if token:
        _guardar_env("META_USER_TOKEN", token)
    revisar_todas()
    return {"ok": True, "lineas": lineas, "sin_comentarios": sin}


def _registro(m: str) -> Path:
    return C.ROOT / "logs" / f"oauth-{m}.log"


def abrir_youtube(m: str) -> str:
    """Arranca la autorización de Google y devuelve la dirección que hay que abrir en el navegador."""
    if m not in C.cuentas() or not C.cuentas()[m].get("youtube_usuario"):
        raise ValueError("Esa marca no tiene canal de YouTube.")
    f = _registro(m)
    f.parent.mkdir(exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        subprocess.Popen([sys.executable, "-u", str(ROOT / "scripts" / "conectar_cuentas.py"), "youtube", m], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, env={**os.environ, "TV_OAUTH_URL": "1"}, start_new_session=True)
    for _ in range(60):
        time.sleep(.25)
        t = f.read_text(encoding="utf-8", errors="ignore")
        hit = re.search(r"ABRIR: (https://accounts\.google\.com/\S+)", t)
        if hit:
            return hit[1]
        if "Traceback" in t:
            break
    raise RuntimeError("Google no dio la dirección para autorizar. Revisa el internet e intenta otra vez.")


def seguir_youtube(m: str) -> dict[str, str]:
    t = _registro(m).read_text(encoding="utf-8", errors="ignore") if m in C.cuentas() and _registro(m).is_file() else ""
    if "CONECTADO:" in t:
        return {"estado": "conectada", "detalle": t.split("CONECTADO:")[1].strip().splitlines()[0]}
    if "Traceback" in t:
        return {"estado": "error", "detalle": explicar(t.strip().splitlines()[-1].split(": ", 1)[-1])}
    return {"estado": "esperando", "detalle": ""}


# ───────── Marcas y reintentos ─────────
def guardar_marca(datos: dict[str, str], m: str = "") -> str:
    """Crea una marca o cambia los usuarios de una que ya existe."""
    d = {k: str(datos.get(k) or "").strip() for k in ("nombre", "youtube_usuario", "youtube", "facebook", "instagram", "tiktok")}
    for k in ("youtube_usuario", "instagram", "tiktok"):
        d[k] = d[k].lstrip("@")
        if d[k] and not re.fullmatch(r"[\w.\-]{1,60}", d[k]):
            raise ValueError(f"El usuario «{d[k][:40]}» no es válido: pon solo el nombre de usuario, sin enlace.")
    if d["youtube"] and not re.fullmatch(r"UC[\w-]{22}", d["youtube"]):
        raise ValueError("El identificador del canal de YouTube empieza por UC y tiene 24 caracteres. Se puede dejar vacío.")
    if not d["nombre"] or len(d["nombre"]) > 60:
        raise ValueError("Falta el nombre de la marca.")
    if not any(d[k] for k in REDES.values()):
        raise ValueError("Pon al menos una red social.")
    with _LOCK:
        todas = C.cuentas()
        if m:
            if m not in todas:
                raise ValueError("Esa marca no existe.")
        else:
            import unicodedata
            m = re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFD", d["nombre"].lower()))[:24]
            if not m or m in todas or m in C.MARCA_POR_ORIGEN or any(d["nombre"].lower() == x["nombre"].lower() for x in todas.values()):
                raise ValueError("Ya hay una marca con ese nombre.")
        for otra, c in todas.items():
            for k in ("youtube", "youtube_usuario", "facebook", "instagram", "tiktok"):
                if otra != m and d[k] and d[k].lower() == str(c.get(k, "")).lower():
                    raise ValueError(f"«{d[k]}» ya está en la marca {c['nombre']}.")
        vieja = todas.get(m, {})
        todas[m] = {"origen": m, **{k: v for k, v in vieja.items() if k not in d}, **{k: v for k, v in d.items() if v}}
        S._atomic_write_json(C.ROOT / "studio" / "cuentas.json", todas)
    return m


_reintento: subprocess.Popen | None = None


def reintentar() -> bool:
    """Vuelve a subir lo que dio error y completa las cuentas recién conectadas. No repite lo que ya está."""
    global _reintento
    if _reintento is not None and _reintento.poll() is None:
        return False
    with open(ROOT / "logs" / "agendar-marcas.log", "w", encoding="utf-8") as fh:
        _reintento = subprocess.Popen([sys.executable, "-u", str(ROOT / "scripts" / "agendar_marcas.py")], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    return True
