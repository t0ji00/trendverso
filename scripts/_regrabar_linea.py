"""Regraba UNA frase con ElevenLabs (misma voz y ajustes del pipeline) usando la frase anterior y la siguiente como contexto.
Uso: .venv/bin/python scripts/_regrabar_linea.py trabajo.json   (trabajo: {"voz","texto","antes","despues","salida"})"""
import json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
sys.path.insert(0, str(ROOT))
from trendverso.providers.voices import ElevenLabsVoices
job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
p = ElevenLabsVoices(os.environ["ELEVENLABS_API_KEY"], os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2"), {})
p.contexto = (job.get("antes", ""), job.get("despues", ""))
out = Path(job["salida"]); out.parent.mkdir(parents=True, exist_ok=True)
if out.exists(): out.rename(out.with_suffix(".viejo.mp3"))
p.speak(job["texto"], job["voz"], out)
print("OK", out.stat().st_size)
