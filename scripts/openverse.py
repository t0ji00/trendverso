#!/usr/bin/env python3
"""Openverse (13 dic 2026): descarga música y efectos REALES con licencia abierta que permite uso comercial
(CC0 / CC BY / PDM) desde la API pública de Openverse (Jamendo, Freesound, Wikimedia). Sin clave.
Guarda cada archivo con su licencia y autor en musica/openverse/creditos.json (CC BY obliga a dar crédito).
Uso: python3 scripts/openverse.py musica "cinematic trap" 4   |   python3 scripts/openverse.py sfx "whoosh" 3"""
import json, re, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
LIC_OK = {"cc0", "pdm", "by"}            # sin NC (no comercial) ni ND; BY-SA se evita para no obligar a compartir el video
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Trendverso/1.0 (uso propio)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()
def buscar(q, cat, n):
    p = {"q": q, "license": ",".join(sorted(LIC_OK)), "category": cat, "page_size": 20}
    if cat == "music": p["length"] = "medium,long"
    d = json.loads(get("https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode(p)))
    return [r for r in d.get("results", []) if r.get("license") in LIC_OK and r.get("url")][:n]
def main():
    tipo, q, n = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3
    cat = "music" if tipo == "musica" else "sound_effect"
    dest = ROOT / ("musica/openverse" if tipo == "musica" else "marca/openverse_sfx")
    dest.mkdir(parents=True, exist_ok=True)
    cred_f = dest / "creditos.json"
    cred = json.loads(cred_f.read_text()) if cred_f.exists() else {}
    for r in buscar(q, cat, n):
        ext = (r.get("filetype") or "mp3").lower()
        nombre = ("cine-ov-" if tipo == "musica" else "") + re.sub(r"[^a-z0-9]+", "-", (r.get("title") or r["id"]).lower())[:40].strip("-") + "." + ext
        f = dest / nombre
        if f.exists():
            continue
        try:
            f.write_bytes(get(r["url"]))
        except Exception as e:
            print("falló", r.get("title"), e); continue
        if ext != "mp3":   # el mezclador solo lee mp3
            import shutil, subprocess
            ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
            mp3 = f.with_suffix(".mp3")
            if subprocess.run([ff, "-v", "error", "-y", "-i", str(f), "-b:a", "192k", str(mp3)]).returncode == 0:
                f.unlink(); nombre = mp3.name
        cred[nombre] = {"titulo": r.get("title"), "autor": r.get("creator"), "licencia": f"CC {r.get('license').upper()} {r.get('license_version') or ''}".strip(),
                        "fuente": r.get("source"), "pagina": r.get("foreign_landing_url"), "atribucion": r.get("attribution")}
        print("ok", nombre, cred[nombre]["licencia"], "-", r.get("creator"))
    cred_f.write_text(json.dumps(cred, ensure_ascii=False, indent=1))
if __name__ == "__main__":
    main()
