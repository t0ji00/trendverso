"""18 dic 2026 (Freddy: «en el segundo 4 hay un corte que provoca un silencio»): rehace SOLO la mezcla de sonido
(con el arreglo de sonido.py: sin hueco antes del golpe en la intro) y la pone en video.mp4. No toca imagen ni voz.
Uso: .venv/bin/python scripts/_remezcla_sin_corte.py output/<carpeta> [output/<carpeta> ...]"""
import json, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from trendverso.agents.crew import _music
from trendverso.models import RunContext
FF = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
for a in sys.argv[1:]:
    d = (ROOT / a).resolve() if not a.startswith("/") else Path(a)
    v, va = d / "video.mp4", d / "video_antes_remezcla.mp4"
    if not va.exists(): shutil.copy(v, va)
    for f in ("mix.wav", "sound_report.json"):
        b = d / "audio" / f.replace(".", "_antes_remezcla.", 1)
        if not b.exists(): shutil.copy(d / "audio" / f, b)
    job = {"run_dir": str(d), "music": _music(RunContext(run_dir=d))}
    # 18 dic: misma pista que el original (TV_PISTAS) para que la música no cambie
    _tr = json.loads((d / "audio" / "sound_report_antes_remezcla.json").read_text(encoding="utf-8")).get("track", "")
    _env = dict(__import__("os").environ)
    if "/" in _tr: _env["TV_PISTAS"] = ",".join(x.strip() for x in _tr.split("/", 1)[1].split("+"))
    _py = ROOT / ".venv-voz" / "bin" / "python"
    r = subprocess.run([str(_py) if _py.exists() else sys.executable, str(ROOT / "scripts" / "sonido.py"), json.dumps(job)], capture_output=True, text=True, env=_env)
    if r.returncode: print("ERROR", d.name, r.stderr[-400:]); continue
    subprocess.run([FF, "-y", "-v", "error", "-i", str(va), "-i", str(d / "audio" / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", str(v)], check=True)
    rep = json.loads((d / "audio" / "sound_report.json").read_text())
    print("OK", d.name, "pista:", rep.get("track"), "golpes con silencio:", rep.get("golpes_con_silencio"))
