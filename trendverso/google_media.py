"""Herramientas de Google por API (18 dic 2026, el autor): video (Gemini Omni / Veo), imágenes (Nano Banana) y música (Lyria).

Todo va por la API de Gemini con GEMINI_API_KEY (en .env, la pone el autor). Nunca se imprime la clave.
Cada herramienta tiene su interruptor en .env y un tope diario para no gastar de más:

  GOOGLE_VEO=manual|auto|off       (defecto manual: deja referencia + prompt; auto: genera por API)
  GOOGLE_IMAGENES=manual|auto|off  (defecto manual)
  GOOGLE_MUSICA=manual|auto|off    (defecto manual: deja el prompt para Flow Music)
  VEO_MAX_DIA=6  IMAGENES_MAX_DIA=10  MUSICA_MAX_DIA=4      (topes por día; los intentos fallidos también cuentan)
  VEO_MODEL=gemini-omni-1.1-flash  IMAGEN_MODEL=gemini-nano-banana-2.1  MUSICA_MODEL=lyria-3.5
  VEO_COSTO_CLIP=0.80  IMAGEN_COSTO=0.05  MUSICA_COSTO=0.10   (USD estimados, solo para el registro)

Los nombres de modelos cambian seguido: si Google retira uno, se cambia en .env sin tocar código.
El gasto de cada día queda en logs/gasto_google.json y cada llamada en logs/telemetry.jsonl (lo lee el Studio).
"""
from __future__ import annotations

import base64
import json
import logging
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

from .config import ROOT

log = logging.getLogger("trendverso.google")

API = "https://generativelanguage.googleapis.com/v1beta"
GASTO = ROOT / "logs" / "gasto_google.json"

DEFECTOS = {
    "veo": {"modo": "GOOGLE_VEO", "max": ("VEO_MAX_DIA", 6), "modelo": ("VEO_MODEL", "gemini-omni-1.1-flash"),
            "costo": ("VEO_COSTO_CLIP", 0.80)},
    "imagen": {"modo": "GOOGLE_IMAGENES", "max": ("IMAGENES_MAX_DIA", 10), "modelo": ("IMAGEN_MODEL", "gemini-nano-banana-2.1"),
               "costo": ("IMAGEN_COSTO", 0.05)},
    "musica": {"modo": "GOOGLE_MUSICA", "max": ("MUSICA_MAX_DIA", 4), "modelo": ("MUSICA_MODEL", "lyria-3.5"),
               "costo": ("MUSICA_COSTO", 0.10)},
}


class GoogleMediaError(RuntimeError):
    pass


def tiene_clave() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def modo(tipo: str) -> str:
    """manual | auto | off. «auto» sin clave se trata como manual."""
    m = os.getenv(DEFECTOS[tipo]["modo"], "manual").strip().lower()
    if m not in ("manual", "auto", "off"):
        m = "manual"
    if m == "auto" and not tiene_clave():
        log.warning("%s=auto pero no hay GEMINI_API_KEY en .env: queda en manual.", DEFECTOS[tipo]["modo"])
        m = "manual"
    return m


def modelo(tipo: str) -> str:
    env, defecto = DEFECTOS[tipo]["modelo"]
    return os.getenv(env, defecto).strip() or defecto


def _tope(tipo: str) -> int:
    env, defecto = DEFECTOS[tipo]["max"]
    try:
        return int(os.getenv(env, str(defecto)))
    except ValueError:
        return int(defecto)


def _costo(tipo: str) -> float:
    env, defecto = DEFECTOS[tipo]["costo"]
    try:
        return float(os.getenv(env, str(defecto)))
    except ValueError:
        return float(defecto)


def _leer_gasto() -> dict:
    try:
        return json.loads(GASTO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def quedan_hoy(tipo: str) -> int:
    hoy = _leer_gasto().get(str(date.today()), {})
    return max(0, _tope(tipo) - int(hoy.get(tipo, {}).get("n", 0)))


def _max_usd_dia() -> float:
    try:
        return float(os.getenv("GOOGLE_MAX_USD_DIA", "3.0"))
    except ValueError:
        return 3.0


def gasto_hoy_usd() -> float:
    hoy = _leer_gasto().get(str(date.today()), {})
    return round(sum(float(v.get("usd", 0.0)) for v in hoy.values() if isinstance(v, dict)), 2)


def resumen_gasto() -> dict[str, Any]:
    """Resumen seguro del gasto diario y modos activos de Google Media (nunca expone claves)."""
    hoy = _leer_gasto().get(str(date.today()), {})
    return {
        "has_api_key": tiene_clave(),
        "date": str(date.today()),
        "usd_today": gasto_hoy_usd(),
        "max_usd_day": _max_usd_dia(),
        "modes": {t: modo(t) for t in DEFECTOS},
        "remaining_today": {t: quedan_hoy(t) for t in DEFECTOS},
        "detail": hoy,
    }


def _anotar(tipo: str, ok: bool, segundos: float, error: str = "") -> None:
    g = _leer_gasto()
    hoy = g.setdefault(str(date.today()), {})
    t = hoy.setdefault(tipo, {"n": 0, "usd": 0.0, "fallos": 0})
    t["n"] += 1
    if ok:
        t["usd"] = round(t["usd"] + _costo(tipo), 2)
    else:
        t["fallos"] += 1
    GASTO.parent.mkdir(parents=True, exist_ok=True)
    GASTO.write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        from .providers_router import record_telemetry
        cost_applied = _costo(tipo) if ok else 0.0
        record_telemetry(role=f"google_{tipo}", provider="gemini_api", model=modelo(tipo), duration_s=segundos,
                         status="ok" if ok else "error", kind="media", usage={"usd_estimado": cost_applied}, error=error)
    except Exception:
        pass


# ───────────────────────── llamadas REST (sin SDK: solo requests) ─────────────────────────
def _post(path: str, body: dict, timeout: int) -> dict:
    import requests

    r = requests.post(f"{API}/{path}", json=body, timeout=timeout,
                      headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    if r.status_code >= 400:
        raise GoogleMediaError(f"HTTP {r.status_code}: {r.text[:400]}")   # solo el mensaje de Google, nunca la clave
    return r.json()


def _descargar(uri: str, timeout: int = 600) -> bytes:
    import requests

    r = requests.get(uri, timeout=timeout, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    if r.status_code >= 400:
        raise GoogleMediaError(f"descarga HTTP {r.status_code}: {r.text[:200]}")
    return r.content


def _buscar_media(obj: Any, tipos: tuple[str, ...]) -> bytes | None:
    """Busca en la respuesta (Interactions o generateContent) el primer archivo de alguno de esos tipos."""
    if isinstance(obj, dict):
        mime = str(obj.get("mime_type") or obj.get("mimeType") or "")
        tipo = str(obj.get("type") or "")
        if (tipo in tipos or any(mime.startswith(t + "/") for t in tipos)) and (obj.get("data") or obj.get("uri")):
            if obj.get("data"):
                return base64.b64decode(obj["data"])
            return _descargar(str(obj["uri"]))
        inline = obj.get("inlineData") or obj.get("inline_data")
        if isinstance(inline, dict) and inline.get("data") and any(
                str(inline.get("mimeType") or inline.get("mime_type") or "").startswith(t + "/") for t in tipos):
            return base64.b64decode(inline["data"])
        fdata = obj.get("fileData") or obj.get("file_data")
        if isinstance(fdata, dict) and fdata.get("fileUri") and any(
                str(fdata.get("mimeType") or "").startswith(t + "/") for t in tipos):
            return _descargar(str(fdata["fileUri"]))
        for v in obj.values():
            hit = _buscar_media(v, tipos)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _buscar_media(v, tipos)
            if hit:
                return hit
    return None


def _img_part(path: Path) -> dict:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return {"type": "image", "data": base64.b64encode(path.read_bytes()).decode(), "mime_type": mime}


def _llamar(tipo: str, cuerpo_interactions: dict, cuerpo_generate: dict | None, buscar: tuple[str, ...],
            out: Path, timeout: int) -> Path:
    if modo(tipo) != "auto":
        raise GoogleMediaError(f"{DEFECTOS[tipo]['modo']} no está en auto")
    if quedan_hoy(tipo) <= 0:
        raise GoogleMediaError(f"se alcanzó el tope diario de {tipo} ({_tope(tipo)})")
    max_usd = _max_usd_dia()
    if max_usd > 0 and (gasto_hoy_usd() + _costo(tipo)) > max_usd:
        raise GoogleMediaError(f"se alcanzó el tope diario de gasto en Google (${gasto_hoy_usd():.2f} / ${max_usd:.2f} USD)")
    t0 = time.monotonic()
    try:
        try:
            resp = _post("interactions", cuerpo_interactions, timeout)
        except GoogleMediaError as e:
            if cuerpo_generate is None or not ("HTTP 404" in str(e) or "HTTP 400" in str(e)):
                raise
            resp = _post(f"models/{modelo(tipo)}:generateContent", cuerpo_generate, timeout)
        data = _buscar_media(resp, buscar)
        if not data:
            raise GoogleMediaError("la respuesta no trajo el archivo")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        _anotar(tipo, True, time.monotonic() - t0)
        return out
    except Exception as e:
        _anotar(tipo, False, time.monotonic() - t0, str(e))
        raise


# ───────────────────────── herramientas ─────────────────────────
def generar_video(imagen: Path, prompt: str, out: Path, *, resolucion: str = "") -> Path:
    """Imagen a video vertical 9:16 (sin diálogo; el audio se descarta al montar)."""
    cuerpo = {
        "model": modelo("veo"),
        "input": [_img_part(imagen), {"type": "text", "text": prompt + " No dialogue. No music. No sound effects."}],
        "response_format": {"type": "video", "aspect_ratio": "9:16",
                            "resolution": resolucion or os.getenv("VEO_RESOLUCION", "720p")},
        "generation_config": {"video_config": {"task": "image_to_video"}},
    }
    return _llamar("veo", cuerpo, None, ("video",), out, timeout=int(os.getenv("VEO_TIMEOUT", "900")))


def generar_imagen(prompt: str, out: Path, *, referencia: Path | None = None) -> Path:
    """Imagen vertical 9:16 (2K). Con `referencia`, mantiene su estilo (para cuadros de partida de Veo)."""
    entrada: list[dict] = [{"type": "text", "text": prompt}]
    partes: list[dict] = [{"text": prompt}]
    if referencia and referencia.exists():
        entrada.append(_img_part(referencia))
        mime = "image/png" if referencia.suffix.lower() == ".png" else "image/jpeg"
        partes.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(referencia.read_bytes()).decode()}})
    cuerpo = {"model": modelo("imagen"), "input": entrada,
              "response_format": {"type": "image", "aspect_ratio": "9:16", "image_size": "2K"}}
    gen = {"contents": [{"parts": partes}],
           "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    return _llamar("imagen", cuerpo, gen, ("image",), out, timeout=300)


def generar_musica(prompt: str, out: Path) -> Path:
    """Pista instrumental (MP3) con Lyria."""
    cuerpo = {"model": modelo("musica"), "input": prompt, "response_format": {"type": "audio"}}
    gen = {"contents": [{"parts": [{"text": prompt}]}]}
    return _llamar("musica", cuerpo, gen, ("audio",), out, timeout=600)
