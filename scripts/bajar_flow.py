"""Baja las canciones propias de Flow Music listadas en logs/flow_canciones.json ({título: id}) a musica/_flow_nuevas/. No repite las que ya están."""
import json, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent.parent; D = R / "musica" / "_flow_nuevas"; D.mkdir(exist_ok=True)
for t, i in json.loads((R / "logs" / "flow_canciones.json").read_text(encoding="utf-8")).items():
    f = D / f"{t}.m4a"
    if f.exists() or (R / "musica" / "satisfactorio" / f.name).exists(): continue
    try:
        q = urllib.request.Request(f"https://media.flowmusic.app/clips/{i}.m4a", headers={"User-Agent": "Mozilla/5.0"})
        b = urllib.request.urlopen(q, timeout=60).read(); f.write_bytes(b); print("OK", t, len(b), flush=True)
    except Exception as e: print("FALLO", t, str(e)[:120], flush=True)
print("FIN", flush=True)
