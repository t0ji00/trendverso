"""TikTok por Buffer (23 dic 2026). La API propia de TikTok deja en privado lo que sube una app sin auditar; Buffer ya está auditado.
Necesita BUFFER_API_KEY en .env (la pega el autor) y la cuenta de TikTok conectada en Buffer. El plan gratis alcanza: 10 programados por canal.
"""
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

API, SUBIR = "https://api.buffer.com", "https://uploads.buffer.com/uploads"
TOPE = 95_000_000   # Buffer acepta hasta 100 MB en un solo envío


def _pedir(req: urllib.request.Request, seg: int = 60) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(req, timeout=seg) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Buffer respondió {e.code}: {e.read()[:250].decode(errors='ignore')}") from None


def _gql(clave: str, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    r = _pedir(urllib.request.Request(API, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                      headers={"Content-Type": "application/json", "Authorization": f"Bearer {clave}", "User-Agent": "Trendverso/1.0"}))
    if r.get("errors"):
        raise RuntimeError("Buffer: " + "; ".join(str(e.get("message")) for e in r["errors"])[:250])
    return r["data"]


def canal(clave: str, usuario: str = "") -> tuple[str, str, str]:
    """(organización, id del canal, nombre) del TikTok conectado en Buffer. Con varios, el que se llame como `usuario`."""
    hay = []
    orgs = _gql(clave, "query { account { organizations { id } } }")["account"]["organizations"]
    for o in orgs:
        for c in _gql(clave, "query C($i: ChannelsInput!) { channels(input: $i) { id name service } }", {"i": {"organizationId": o["id"]}})["channels"]:
            if str(c.get("service")).lower() == "tiktok":
                hay.append((o["id"], c["id"], str(c.get("name") or "")))
    igual = [h for h in hay if usuario and h[2].lower().lstrip("@") == usuario.lower()]
    if igual or len(hay) == 1:
        return (igual or hay)[0]
    if hay:
        raise RuntimeError(f"En Buffer hay {len(hay)} cuentas de TikTok y ninguna se llama «{usuario}».")
    raise RuntimeError("En Buffer no hay ninguna cuenta de TikTok conectada.")


def _subir(clave: str, org: str, video: Path) -> str:
    def b(s: str) -> str:
        return base64.b64encode(s.encode()).decode()
    datos = video.read_bytes()
    r = _pedir(urllib.request.Request(SUBIR, data=datos, method="POST", headers={
        "Authorization": f"Bearer {clave}", "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "User-Agent": "Trendverso/1.0",
        "Upload-Length": str(len(datos)), "Upload-Metadata": f"filename {b('video.mp4')},organizationId {b(org)}"}), seg=900)
    if not r.get("id") or r.get("status") == "failed":
        raise RuntimeError("Buffer no aceptó el video.")
    return r["id"]


def publicar(job: dict[str, Any], env: dict[str, str], cuando: datetime, dry_run: bool = False) -> dict[str, Any]:
    if dry_run:
        return {"status": "dry_run", "remote_id": "dry_tiktok_id", "remote_url": "https://publish.buffer.com/", "detail": "[Simulación] Subiría a TikTok por Buffer"}
    clave = env.get("BUFFER_API_KEY", "").strip()
    video = Path(str(job.get("video_path") or ""))
    if not clave:
        raise RuntimeError("Falta BUFFER_API_KEY en .env.")
    if not video.is_file():
        raise RuntimeError(f"Video no encontrado: {video}")
    from studio import cuentas
    org, cid, _ = canal(clave, cuentas.cuentas().get(cuentas.marca_de(job), {}).get("tiktok", ""))
    with tempfile.TemporaryDirectory() as tmp:
        if video.stat().st_size > TOPE:
            chico = Path(tmp) / "video.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M",
                            "-c:a", "copy", "-movflags", "+faststart", str(chico)], check=True)
            video = chico
        asset = _subir(clave, org, video)
    en: dict[str, Any] = {"channelId": cid, "text": str(job.get("caption") or "")[:2200], "schedulingType": "automatic", "assets": [{"video": {"id": asset}}]}
    futuro = cuando - datetime.now(timezone.utc) > timedelta(minutes=5)
    en.update({"mode": "customScheduled", "dueAt": cuando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")} if futuro else {"mode": "shareNow"})
    r = _gql(clave, "mutation P($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }", {"i": en})["createPost"]
    if not r.get("post"):
        raise RuntimeError(f"Buffer no programó el video: {r.get('message')}")
    return {"status": "scheduled_native" if futuro else "published", "remote_id": r["post"]["id"], "remote_url": "https://publish.buffer.com/",
            "detail": "Programado en TikTok por Buffer" if futuro else "Publicado en TikTok por Buffer"}


if __name__ == "__main__":   # comprueba la conexión sin mostrar la clave
    from studio.social_scheduler import _read_env_dict
    print("TikTok por Buffer CONECTADO:", canal(_read_env_dict().get("BUFFER_API_KEY", ""))[2])
