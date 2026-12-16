"""Quita en un video ya montado los golpes cortos (clics de ElevenLabs) al final de cada frase, sin mover nada.
Uso: python3 scripts/quitar_golpes.py output/<carpeta>   → rehace la mezcla con la misma pista y cambia el audio del video."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
D = Path(sys.argv[1]); A = D / "audio"
for f in ("voz.wav", "mix.wav"):
    b = A / f.replace(".", "_antes_golpes.", 1)
    if not b.exists(): shutil.copy(A / f, b)
if not (D / "video_antes_golpes.mp4").exists(): shutil.copy(D / "video.mp4", D / "video_antes_golpes.mp4")
x, sr = sf.read(A / "voz_antes_golpes.wav", always_2d=True); w = int(sr * .02)
tim = json.loads((A / "timing.json").read_text(encoding="utf-8")); n = 0
for L in tim["lines"]:
    a, b = int((L["end"] - 1.2) * sr), min(len(x), int((L["end"] + 0.15) * sr))
    m = np.abs(x[a:b]).max(axis=1); env = np.array([m[i:i + w].max() for i in range(0, len(m) - w, w)]); v = env > 1e-2
    i = len(v) - 1
    while i > 0 and not v[i]: i -= 1
    j = i
    while j > 0 and v[j]: j -= 1
    k = j
    while k > 0 and not v[k]: k -= 1
    if 0 < (i - j) * .02 <= .12 and (j - k) * .02 >= .25 and k > 0:
        s0, s1 = a + (j - 1) * w, a + (i + 3) * w
        x[s0:s1] = 0; n += 1
        print(f"golpe quitado escena {L['scene']} línea {L['line']} en {s0/sr:.2f}s")
sf.write(A / "voz.wav", x, sr)
if n:
    rep = json.loads((A / "sound_report.json").read_text(encoding="utf-8"))
    env_ = dict(os.environ, TV_PISTA=rep["track"].split("/")[-1])
    job = {"run_dir": str(D), "music": {"energy": rep.get("energy"), "bpm": int(float(rep.get("bpm", 100))), "genre": rep.get("genre", "")}}
    subprocess.run([sys.executable, "scripts/sonido.py", json.dumps(job, ensure_ascii=False)], check=True, env=env_)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(D / "video_antes_golpes.mp4"), "-i", str(A / "mix.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-shortest", "-movflags", "+faststart", str(D / "video_tmp.mp4")], check=True)
    os.replace(D / "video_tmp.mp4", D / "video.mp4")
print("LISTO", n, "golpes")
