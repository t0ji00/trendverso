#!/usr/bin/env python3
"""Publica un video corto como Reel en Facebook (Página) e Instagram, con su
descripción (descripciones.md) y su miniatura como portada.

Uso:
  python scripts/publicar_meta.py <carpeta del video>              # simulación: no publica nada
  python scripts/publicar_meta.py <carpeta> --publicar             # publica en facebook e instagram
  python scripts/publicar_meta.py <carpeta> --publicar --solo facebook

La carpeta debe tener un .mp4, descripciones.md y miniatura.png (o portada.png).
Lee META_PAGE_ID, META_PAGE_ACCESS_TOKEN e INSTAGRAM_USER_ID de .env (nunca los muestra).
Anota lo publicado en logs/publicados.json y no repite un video ya publicado en una red.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
V = "v27.0"
G = f"https://graph.facebook.com/{V}"
REGISTRO = RAIZ / "logs" / "publicados.json"


# ---------- utilidades ----------
def leer_env() -> dict:
    env = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _pedir(req: urllib.request.Request, timeout=300) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode(errors="replace")
        try:
            msg = json.loads(cuerpo).get("error", {}).get("message", cuerpo)
        except Exception:
            msg = cuerpo
        raise RuntimeError(f"HTTP {e.code}: {msg[:400]}") from None


def get(path: str, token: str, **params) -> dict:
    params["access_token"] = token
    return _pedir(urllib.request.Request(f"{G}/{path}?{urllib.parse.urlencode(params)}"))


def post(path: str, token: str, **params) -> dict:
    params["access_token"] = token
    data = urllib.parse.urlencode(params).encode()
    return _pedir(urllib.request.Request(f"{G}/{path}", data=data, method="POST"))


def post_multipart(path: str, token: str, campo: str, archivo: Path, **params) -> dict:
    limite = "----trendverso" + str(int(time.time() * 1000))
    partes = []
    for k, v in {**params, "access_token": token}.items():
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    partes.append((f'--{limite}\r\nContent-Disposition: form-data; name="{campo}"; '
                   f'filename="{archivo.name}"\r\nContent-Type: image/png\r\n\r\n').encode())
    partes.append(archivo.read_bytes())
    partes.append(f"\r\n--{limite}--\r\n".encode())
    req = urllib.request.Request(f"{G}/{path}", data=b"".join(partes), method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
    return _pedir(req)


def subir_binario(url: str, token: str, video: Path) -> dict:
    """Sube el archivo con curl: el servidor de subidas de Meta exige las cabeceras en minúscula
    (urllib las cambia a «File_size» y la subida a Instagram falla). El token va por stdin, no en la línea de comandos."""
    import subprocess
    tam = video.stat().st_size
    cfg = f'header = "Authorization: OAuth {token}"\nheader = "offset: 0"\nheader = "file_size: {tam}"\n'
    r = subprocess.run(["curl", "-s", "-K", "-", "-X", "POST", url, "--data-binary", f"@{video}"],
                       input=cfg, capture_output=True, text=True, timeout=1200)
    try:
        res = json.loads(r.stdout or "{}")
    except Exception:
        res = {}
    if not res.get("success") and not res.get("id"):
        raise RuntimeError(f"subida rechazada: {(r.stdout or r.stderr)[:300]}")
    return res


def duracion(video: Path) -> float | None:
    import subprocess
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout
        return float(out.strip())
    except Exception:
        return None


# ---------- textos ----------
def secciones(md: str) -> dict:
    out, actual = {}, None
    for linea in md.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", linea)
        if m:
            actual = m.group(1).strip().lower()
            out[actual] = []
        elif actual:
            out[actual].append(linea)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def textos(carpeta: Path) -> dict:
    sec = secciones((carpeta / "descripciones.md").read_text(encoding="utf-8"))
    creditos = next((v for k, v in sec.items() if k.startswith("créditos") or k.startswith("creditos")), "")
    extra = f"\n\nCréditos de imágenes:\n{creditos}" if creditos else ""
    fb = sec.get("facebook", "")
    ig = sec.get("instagram", "")
    if not fb or not ig:
        raise SystemExit("descripciones.md no tiene las secciones «## Facebook» e «## Instagram».")
    return {"facebook": fb + extra, "instagram": (ig + extra)[:2200]}


def buscar_portada(carpeta: Path) -> Path | None:
    for n in ("miniatura_vertical.png", "miniatura.png", "portada.png"):
        if (carpeta / n).exists():
            return carpeta / n
    return None


# ---------- filtro de calidad ----------
def chequeos(carpeta: Path, video: Path) -> list[str]:
    fallos = []
    rev = carpeta / "review.json"
    if rev.exists():
        r = json.loads(rev.read_text(encoding="utf-8"))
        if not r.get("approved"):
            fallos.append(f"el revisor lo rechazó (nota {r.get('quality_score')})")
    fc = carpeta / "factcheck.json"
    if fc.exists():
        f = json.loads(fc.read_text(encoding="utf-8"))
        corregidas = {e.get("scene") for e in f.get("edits", [])}
        malos = [c for c in f.get("checks", []) if c.get("status") in ("falso",)]
        if malos and not corregidas:
            fallos.append(f"{len(malos)} dato(s) falsos sin corregir")
    ear = carpeta / "audio" / "ear.json"
    if ear.exists():
        e = json.loads(ear.read_text(encoding="utf-8"))
        filas = e if isinstance(e, list) else e.get("lineas", e.get("lines", []))
        malas = [x for x in filas if isinstance(x, dict) and not x.get("ok", True)]
        if malas:
            fallos.append(f"{len(malas)} frase(s) de voz que el oído marcó mal")
    d = duracion(video)
    if d is None:
        fallos.append("no pude medir la duración")
    elif not 15 <= d <= 180:
        fallos.append(f"dura {d:.1f} s (un corto debe durar entre 15 s y 3 min)")
    if not buscar_portada(carpeta):
        fallos.append("falta la miniatura (miniatura.png / miniatura_vertical.png / portada.png)")
    return fallos


# ---------- registro ----------
def registro() -> dict:
    try:
        return json.loads(REGISTRO.read_text(encoding="utf-8"))
    except Exception:
        return {}


def anotar(clave: str, red: str, datos: dict) -> None:
    reg = registro()
    reg.setdefault(clave, {})[red] = {**datos, "fecha": datetime.now().isoformat(timespec="seconds")}
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------- Facebook ----------
def facebook_largo(env: dict, video: Path, portada: Path, texto: str) -> dict:
    """Facebook solo acepta Reels de hasta 90 s por la API: los más largos van como video
    (vertical, Facebook igual lo muestra en Reels)."""
    page, tok = env["META_PAGE_ID"], env["META_PAGE_ACCESS_TOKEN"]
    limite = "----trendverso" + str(int(time.time() * 1000))
    partes = []
    for k, v in {"description": texto, "published": "true", "access_token": tok}.items():
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for campo, arch, tipo in (("source", video, "video/mp4"), ("thumb", portada, "image/png")):
        partes.append((f'--{limite}\r\nContent-Disposition: form-data; name="{campo}"; '
                       f'filename="{arch.name}"\r\nContent-Type: {tipo}\r\n\r\n').encode())
        partes.append(arch.read_bytes())
        partes.append(b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    print(f"  Facebook: subiendo el video ({video.stat().st_size // 1_000_000} MB, va como video por durar más de 90 s)…")
    req = urllib.request.Request(f"https://graph-video.facebook.com/{V}/{page}/videos", data=b"".join(partes),
                                 method="POST", headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
    vid = _pedir(req, timeout=1200)["id"]
    link = ""
    for _ in range(30):
        time.sleep(10)
        link = get(vid, tok, fields="permalink_url").get("permalink_url", "")
        if link:
            break
    if link.startswith("/"):
        link = "https://www.facebook.com" + link
    return {"id": vid, "url": link or f"https://www.facebook.com/{vid}"}


def facebook(env: dict, video: Path, portada: Path, texto: str) -> dict:
    page, tok = env["META_PAGE_ID"], env["META_PAGE_ACCESS_TOKEN"]
    d = duracion(video)
    if d and d > 90:
        return facebook_largo(env, video, portada, texto)
    ini = post(f"{page}/video_reels", tok, upload_phase="start")
    vid = ini["video_id"]
    print(f"  Facebook: subiendo el video ({video.stat().st_size // 1_000_000} MB)…")
    subir_binario(ini.get("upload_url") or f"https://rupload.facebook.com/video-upload/{V}/{vid}", tok, video)
    try:
        post_multipart(f"{vid}/thumbnails", tok, "source", portada, is_preferred="true")
        print("  Facebook: portada puesta.")
    except Exception as e:
        print(f"  Facebook: no pude poner la portada ({e}); queda la que elija Facebook.")
    post(f"{page}/video_reels", tok, upload_phase="finish", video_id=vid,
         video_state="PUBLISHED", description=texto)
    for _ in range(60):
        time.sleep(10)
        st = get(vid, tok, fields="status,permalink_url")
        fase = (st.get("status") or {}).get("video_status")
        if fase in ("ready", "published"):
            break
        if fase == "error":
            raise RuntimeError(f"Facebook rechazó el video: {st.get('status')}")
    link = st.get("permalink_url") or f"https://www.facebook.com/reel/{vid}"
    if link.startswith("/"):
        link = "https://www.facebook.com" + link
    return {"id": vid, "url": link}


# ---------- Instagram ----------
def url_portada(env: dict, portada: Path) -> str:
    """Instagram pide la portada como URL pública: la subo como foto NO publicada de la Página
    y uso su dirección (no aparece en la Página)."""
    page, tok = env["META_PAGE_ID"], env["META_PAGE_ACCESS_TOKEN"]
    foto = post_multipart(f"{page}/photos", tok, "source", portada, published="false", temporary="true")
    imgs = get(foto["id"], tok, fields="images").get("images", [])
    if not imgs:
        raise RuntimeError("no obtuve la URL de la portada")
    return max(imgs, key=lambda i: i.get("width", 0))["source"]


def instagram(env: dict, video: Path, portada: Path, texto: str, fb_video: str | None = None) -> dict:
    ig, tok = env["INSTAGRAM_USER_ID"], env["META_PAGE_ACCESS_TOKEN"]
    base = dict(media_type="REELS", caption=texto, share_to_feed="true")
    try:
        base["cover_url"] = url_portada(env, portada)
    except Exception as e:
        print(f"  Instagram: sin portada propia ({e}); usará un fotograma.")
    cid = None
    try:
        ultimo = None
        for intento in range(1, 4):
            try:
                cont = post(f"{ig}/media", tok, upload_type="resumable", **base)
                cid = cont["id"]
                print(f"  Instagram: subiendo el video ({video.stat().st_size // 1_000_000} MB), intento {intento}…")
                subir_binario(cont.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{V}/{cid}", tok, video)
                ultimo = None
                break
            except Exception as e:
                ultimo = e
                time.sleep(45)
        if ultimo:
            raise ultimo
    except Exception as e:
        if not fb_video:
            raise
        print(f"  Instagram: la subida directa falló ({e}); uso la copia que ya está en Facebook.")
        fuente = ""
        for _ in range(30):
            fuente = get(fb_video, tok, fields="source").get("source", "")
            if fuente:
                break
            time.sleep(10)
        if not fuente:
            raise RuntimeError("Facebook no dio la dirección del video para Instagram")
        cid = post(f"{ig}/media", tok, video_url=fuente, **base)["id"]
    for _ in range(60):
        time.sleep(10)
        st = get(cid, tok, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram no procesó el video: {st.get('status')}")
    else:
        raise RuntimeError("Instagram tardó más de 10 minutos procesando el video")
    pub = post(f"{ig}/media_publish", tok, creation_id=cid)
    link = get(pub["id"], tok, fields="permalink").get("permalink", "")
    return {"id": pub["id"], "url": link}


# ---------- principal ----------
def main() -> int:
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__)
        return 1
    carpeta = Path(args[0]).expanduser().resolve()
    publicar = "--publicar" in args
    forzar = "--forzar" in args
    redes = ["facebook", "instagram"]
    if "--solo" in args:
        redes = [args[args.index("--solo") + 1]]

    videos = sorted(carpeta.glob("*.mp4"))
    if not videos:
        print(f"No hay .mp4 en {carpeta}")
        return 1
    video = videos[0]
    portada = buscar_portada(carpeta)
    print(f"Video: {video.name}")

    fallos = chequeos(carpeta, video)
    if fallos and not forzar:
        print("NO SE PUBLICA. No pasó los chequeos:")
        for f in fallos:
            print("  -", f)
        return 2
    t = textos(carpeta)
    clave = str(carpeta.relative_to(RAIZ)) if carpeta.is_relative_to(RAIZ) else str(carpeta)
    hechos = registro().get(clave, {})

    if not publicar:
        print("Simulación (no se publica nada). Pasó los chequeos.")
        for r in redes:
            print(f"\n--- {r} {'(ya publicado: ' + hechos[r]['url'] + ')' if r in hechos else ''}\n{t[r]}")
        return 0

    env = leer_env()
    faltan = [k for k in ("META_PAGE_ID", "META_PAGE_ACCESS_TOKEN", "INSTAGRAM_USER_ID") if not env.get(k)]
    if faltan:
        print("Falta conectar Meta (corre «Conectar Meta.command»). Vacías:", ", ".join(faltan))
        return 1

    error = False
    for r in redes:
        if r in hechos:
            print(f"{r}: ya estaba publicado → {hechos[r]['url']}")
            continue
        try:
            if r == "facebook":
                res = facebook(env, video, portada, t[r])
            else:
                fbv = (registro().get(clave, {}).get("facebook") or {}).get("id")
                res = instagram(env, video, portada, t[r], fbv)
            anotar(clave, r, res)
            print(f"{r}: PUBLICADO → {res['url']}")
        except Exception as e:
            error = True
            print(f"{r}: FALLÓ → {e}")
    return 1 if error else 0


if __name__ == "__main__":
    sys.exit(main())
