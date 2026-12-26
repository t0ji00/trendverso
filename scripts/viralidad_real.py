"""Viralidad REAL en YouTube (10 dic 2026): vistas por hora de cada video publicado comparadas con la mediana del canal.
Usa el token de YouTube que ya autorizó el autor (solo lectura). Facebook/Instagram: sin API conectada (ver Meta Business Suite).
Uso: python scripts/viralidad_real.py  → imprime el ranking y guarda logs/viralidad_real.json"""
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent.parent
TOKEN = ROOT / "credentials" / "youtube_token_live.json"
c = Credentials.from_authorized_user_file(str(TOKEN))
if c.expired and c.refresh_token:
    c.refresh(Request())
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
canal = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
subidas = canal["contentDetails"]["relatedPlaylists"]["uploads"]
ids, tok = [], None
while len(ids) < 200:
    r = yt.playlistItems().list(part="contentDetails", playlistId=subidas, maxResults=50, pageToken=tok).execute()
    ids += [i["contentDetails"]["videoId"] for i in r["items"]]
    tok = r.get("nextPageToken")
    if not tok:
        break
filas, ahora = [], datetime.now(timezone.utc)
for k in range(0, len(ids), 50):
    for v in yt.videos().list(part="snippet,statistics,status", id=",".join(ids[k:k + 50])).execute()["items"]:
        if v["status"].get("privacyStatus") != "public":
            continue
        pub = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        horas = max(1.0, (ahora - pub).total_seconds() / 3600)
        st = v["statistics"]
        vistas = int(st.get("viewCount", 0))
        filas.append({"id": v["id"], "titulo": v["snippet"]["title"], "horas": round(horas), "vistas": vistas,
                      "likes": int(st.get("likeCount", 0)), "comentarios": int(st.get("commentCount", 0)),
                      "vistas_hora_48h": round(vistas / min(horas, 48), 1) if horas <= 48 else None,
                      "vistas_dia": round(vistas / (horas / 24), 1)})
med = statistics.median([f["vistas_dia"] for f in filas]) if filas else 0
for f in filas:
    f["x_mediana"] = round(f["vistas_dia"] / med, 1) if med else 0
    f["estado"] = "VIRAL" if f["x_mediana"] >= 3 else ("arriba" if f["x_mediana"] >= 1.5 else ("normal" if f["x_mediana"] >= 0.6 else "bajo"))
filas.sort(key=lambda f: -f["x_mediana"])
(ROOT / "logs" / "viralidad_real.json").write_text(json.dumps({"fecha": ahora.isoformat(), "mediana_vistas_dia": med, "videos": filas},
                                                               ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Mediana del canal: {med:.0f} vistas/día")
for f in filas[:25]:
    print(f"{f['estado']:7} {f['x_mediana']:>5}x  {f['vistas']:>7} vistas  {f['titulo'][:60]}")

# 10 dic 2026 (idea de Higgsfield «Recreate»): los formatos que fueron VIRALES se guardan para repetirlos con temas nuevos.
import re as _re


def _norm(t: str) -> str:   # sin #hashtags, emojis ni signos: los títulos de YouTube llevan #shorts y emojis
    t = _re.sub(r"#\w+", "", t.lower())
    return _re.sub(r"[^a-z0-9áéíóúñü ]", "", t).split("|")[0].strip()[:45]


ganadores = []
for f in filas:
    if f["estado"] not in ("VIRAL", "arriba"):
        continue
    for st in (ROOT / "output").glob("2*/story.json"):
        try:
            if _norm(json.loads(st.read_text(encoding="utf-8")).get("title", "")) == _norm(f["titulo"]):
                try:
                    inv = json.loads((st.parent / "investigacion.json").read_text(encoding="utf-8"))
                except Exception:
                    inv = {}
                sj = json.loads(st.read_text(encoding="utf-8"))
                ganadores.append(f"- {f['estado']} ({f['x_mediana']}x, {f['vistas']} vistas): «{f['titulo']}» formato: "
                                 f"{inv.get('formato_viral') or sj.get('format', '')} — gancho: {sj.get('hook', '')[:120]} — idea: {sj.get('synopsis', '')[:200]}")
                break
        except Exception:
            pass
if ganadores:
    (ROOT / "marca" / "formatos_ganadores.md").write_text(
        "# Formatos que funcionaron en NUESTRO canal (actualizado por scripts/viralidad_real.py)\n" + "\n".join(ganadores[:15]) + "\n",
        encoding="utf-8")
    print(f"\nFormatos ganadores guardados: {len(ganadores)} (marca/formatos_ganadores.md)")
