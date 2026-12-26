#!/usr/bin/env python3
"""Reemplaza el archivo de un video PROGRAMADO de YouTube (10 dic 2026): sube el nuevo con el mismo título,
descripción, etiquetas, categoría, miniatura y hora de publicación, y borra el viejo (privado, 0 vistas).
Uso: python3 scripts/yt_reemplazar.py <video_id_viejo> <carpeta output>"""
import sys, json
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
ROOT = Path(__file__).resolve().parent.parent
c = Credentials.from_authorized_user_file(str(ROOT / "credentials" / "youtube_token_live.json"))
if not c.valid:
    c.refresh(Request())
yt = build("youtube", "v3", credentials=c)
old, run = sys.argv[1], ROOT / sys.argv[2]
v = yt.videos().list(part="snippet,status", id=old).execute()["items"][0]
sn, st = v["snippet"], v["status"]
assert st["privacyStatus"] == "private" and st.get("publishAt"), "solo se reemplazan videos programados"
body = {"snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn},
        "status": {"privacyStatus": "private", "publishAt": st["publishAt"], "selfDeclaredMadeForKids": False}}
r = yt.videos().insert(part="snippet,status", body=body,
                       media_body=MediaFileUpload(str(run / "video.mp4"), mimetype="video/mp4", chunksize=-1, resumable=True)).execute()
new = r["id"]; print("nuevo:", new, "publica:", st["publishAt"])
for m in (run / "miniaturas" / "miniatura_youtube.png", run / "miniatura.png"):
    if m.exists():
        try:
            yt.thumbnails().set(videoId=new, media_body=MediaFileUpload(str(m))).execute(); print("miniatura:", m.name)
        except Exception as e:
            print("miniatura falló:", e)
        break
yt.videos().delete(id=old).execute(); print("borrado el viejo:", old)
log = ROOT / "logs" / "yt_reemplazos.json"
d = json.loads(log.read_text()) if log.exists() else []
d.append({"viejo": old, "nuevo": new, "carpeta": sys.argv[2], "publishAt": st["publishAt"]}); log.write_text(json.dumps(d, indent=1))
