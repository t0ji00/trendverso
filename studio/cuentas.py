"""Las tres marcas de Trendversotv y sus cuentas (22 dic 2026, el autor).

studio/cuentas.json dice qué página, canal e Instagram tiene cada marca (sin claves). La categoría de un video decide su
marca y sale en las tres redes de esa marca. Las claves viven en credentials/ (ignorado por git):
  credentials/meta_cuentas.json            páginas de Facebook e Instagram por marca (lo escribe conectar_meta_cuentas)
  credentials/youtube_token_<marca>.json   un permiso por canal (Marvel usa el de siempre: youtube_token_live.json)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MARCA_POR_ORIGEN = {"facebook": "finanzas", "youtube": "cine", "instagram": "marvel", "satisfactorio": "satisfactorio"}
# Trabajos y entradas de calendario anteriores al 22 dic no llevan marca: esto dice en qué cuenta quedaron.
MARCA_LEGADO = {"facebook": "finanzas", "facebook_meme": "finanzas", "instagram": "marvel", "youtube": "marvel"}


def _json(p: Path, defecto: Any) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return defecto


def cuentas() -> dict[str, dict[str, str]]:
    return _json(ROOT / "studio" / "cuentas.json", {})


def _meta() -> dict[str, Any]:
    return _json(ROOT / "credentials" / "meta_cuentas.json", {})


def marca_de_run(run_dir: Path) -> str:
    """Marca del video: marca.txt si existe; si no, según el nicho para el que se hizo (plataforma.txt)."""
    for nombre, tabla in (("marca.txt", None), ("plataforma.txt", MARCA_POR_ORIGEN)):
        f = Path(run_dir) / nombre
        if f.is_file():
            v = f.read_text(encoding="utf-8", errors="ignore").strip().lower()
            v = v if tabla is None else tabla.get(v, v if v in cuentas() else "")   # marcas creadas en «Conexiones»: plataforma.txt lleva su clave
            if v in MARCA_POR_ORIGEN.values() or v in cuentas():
                return v
    return ""


def marca_de(item: dict[str, Any], platform: str = "") -> str:
    return str(item.get("marca") or MARCA_LEGADO.get(platform or str(item.get("platform") or ""), ""))


def token_youtube(marca: str) -> Path | None:
    """Archivo de permiso del canal, o None si el canal no está conectado. Marvel usa el permiso original."""
    if marca in ("", "marvel"):
        return None
    p = ROOT / "credentials" / f"youtube_token_{marca}.json"
    return p if p.is_file() else None


def tiktok_listo(env: dict[str, str]) -> bool:
    """TikTok se publica por Buffer (clave BUFFER_API_KEY en .env); la API propia de TikTok solo deja privados."""
    return bool(env.get("BUFFER_API_KEY", "").strip())


def creds_meta(marca: str, platform: str, env: dict[str, str]) -> tuple[str, str, str]:
    """(página, token, id de Instagram) para publicar. Lanza RuntimeError si esa cuenta no está conectada."""
    red = "instagram" if platform == "instagram" else "facebook"
    c = (_meta().get(red) or {}).get(marca)
    if c and c.get("token") and c.get("page_id"):
        return c["page_id"], c["token"], c.get("ig_id", "")
    if (red, marca) in (("facebook", "finanzas"), ("instagram", "marvel")):   # conexión original de .env
        page, tok = env.get("META_PAGE_ID", "").strip(), env.get("META_PAGE_ACCESS_TOKEN", "").strip()
        ig = env.get("INSTAGRAM_USER_ID", "").strip()
        if page and tok and (red == "facebook" or ig):
            return page, tok, ig
    raise RuntimeError(f"{red.capitalize()} de {marca} no está conectado todavía.")


def conectada(marca: str, platform: str, env: dict[str, str]) -> bool:
    if platform == "tiktok":
        return bool(cuentas().get(marca, {}).get("tiktok")) and tiktok_listo(env)
    if platform == "youtube":
        return marca == "marvel" or token_youtube(marca) is not None
    try:
        creds_meta(marca, platform, env)
        return True
    except RuntimeError:
        return False


def guardar_privado(p: Path, data: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(p)


def conectar_meta_cuentas(env: dict[str, str], pedir) -> list[str]:
    """Lee con el token de usuario las páginas autorizadas y guarda la clave de cada marca. Devuelve líneas sin claves.

    `pedir(path, token, **params)` es la función GET de Graph. Cada Instagram se guarda con la página a la que esté
    vinculado, aunque sea la de otra marca."""
    datos = pedir("me/accounts", env.get("META_USER_TOKEN", ""), limit=100,
                  fields="id,name,username,access_token,instagram_business_account{id,username}").get("data") or []
    por_usuario = {str(p.get("name") or "").lower(): p for p in datos}   # My Marble World no tiene nombre de usuario
    por_usuario.update({str(p["username"]).lower(): p for p in datos if p.get("username")})
    por_ig = {str((p.get("instagram_business_account") or {}).get("username") or "").lower(): p for p in datos}
    antes = _meta()   # una clave nueva que vea menos páginas no borra las demás
    out: dict[str, Any] = {r: dict(antes.get(r) or {}) for r in ("facebook", "instagram")}
    lineas = []
    for marca, c in cuentas().items():
        p = por_usuario.get(c["facebook"].lower()) if c.get("facebook") else None
        if p:
            out["facebook"][marca] = {"page_id": p["id"], "nombre": p.get("name"), "token": p["access_token"]}
        if c.get("facebook"):
            lineas.append(f"Facebook  {marca}: " + (f"CONECTADA ({p.get('name')})" if p else f"FALTA autorizar la página {c['facebook']}"))
        if not c.get("instagram"):   # My Marble World no usa Instagram
            continue
        q = por_ig.get(c["instagram"].lower())
        if q:
            out["instagram"][marca] = {"page_id": q["id"], "token": q["access_token"], "ig_id": q["instagram_business_account"]["id"]}
        lineas.append(f"Instagram {marca}: " + (f"CONECTADO (por la página {q.get('name')})" if q else f"FALTA vincular @{c['instagram']} a su página"))
    if out["facebook"] or out["instagram"]:
        guardar_privado(ROOT / "credentials" / "meta_cuentas.json", out)
    return lineas
