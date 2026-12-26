"""Lee el chat del EN VIVO de YouTube y lo deja para la pantalla (panel /vivo). Solo lectura.
Usa la credencial de escritorio que ya existe (credentials/youtube_client_secret.json) con permiso youtube.readonly
y guarda su propio token en credentials/youtube_token_live.json (la primera vez abre Google para que el autor autorice).
Escribe: logs/vivo_chat.jsonl (mensajes) y actualiza likes/suscriptores en logs/vivo_metas.json.
Cuota: lee el chat cada 15 s (≈1.200 unidades por hora de en vivo); la cuota gratis diaria es de 10.000."""
import json, os, sys, time
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
ROOT = Path(__file__).resolve().parent.parent; LOGS = ROOT / "logs"
SECRET = ROOT / "credentials" / "youtube_client_secret.json"; TOKEN = ROOT / "credentials" / "youtube_token_live.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]
def creds():
    c = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if c and c.expired and c.refresh_token:
        c.refresh(Request())
    if not c or not c.valid:
        c = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(port=0)
    TOKEN.write_text(c.to_json()); os.chmod(TOKEN, 0o600)
    return c
yt = build("youtube", "v3", credentials=creds(), cache_discovery=False)
if len(sys.argv) > 1 and sys.argv[1] == "autorizar":
    print("AUTORIZADO"); sys.exit()
def en_vivo():
    r = yt.liveBroadcasts().list(part="snippet", broadcastStatus="active", broadcastType="all").execute()
    for b in r.get("items", []):
        return b["id"], b["snippet"].get("liveChatId")
    return None, None
def metas(vid):
    f = LOGS / "vivo_metas.json"; m = json.loads(f.read_text()) if f.exists() else {"meta_likes": 100, "meta_subs": 25}
    ch = yt.channels().list(part="statistics", mine=True).execute()["items"][0]["statistics"]
    m["subs"] = int(ch.get("subscriberCount", 0)); m.setdefault("subs_inicio", m["subs"])
    v = yt.videos().list(part="statistics", id=vid).execute().get("items", [])
    if v: m["likes"] = int(v[0]["statistics"].get("likeCount", 0))
    f.write_text(json.dumps(m, ensure_ascii=False, indent=1))
vid, chat = en_vivo()
while not chat:
    print("No hay un en vivo activo; reviso de nuevo en 60 s…", flush=True); time.sleep(60); vid, chat = en_vivo()
print("Leyendo el chat del en vivo", vid, flush=True)
tok, ult_meta = None, 0
out = open(LOGS / "vivo_chat.jsonl", "a", encoding="utf-8")
while True:
    try:
        r = yt.liveChatMessages().list(liveChatId=chat, part="snippet,authorDetails", pageToken=tok).execute()
        for it in r.get("items", []):
            txt = it["snippet"].get("displayMessage", "")
            if txt:
                out.write(json.dumps({"id": it["id"], "autor": it["authorDetails"].get("displayName", ""), "texto": txt, "t": time.time()}, ensure_ascii=False) + "\n")
        out.flush(); tok = r.get("nextPageToken")
        if time.time() - ult_meta > 60:
            metas(vid); ult_meta = time.time()
        time.sleep(max(15, r.get("pollingIntervalMillis", 0) / 1000))
    except Exception as e:
        if "liveChatEnded" in str(e) or "forbidden" in str(e).lower():
            print("El en vivo terminó.", flush=True); break
        print("Error:", str(e)[:200], flush=True); time.sleep(30)
