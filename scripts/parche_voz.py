"""Cambia solo algunas frases de la voz de un video ya montado, sin rehacer la animación.
Uso: python3 scripts/parche_voz.py output/<carpeta>
Lee audio/fix/sceneXX_lineYY.mp3 (frases nuevas), reemplaza esos tramos en audio/voz.wav, corre los tiempos de
audio/timing.json, rehace la mezcla con scripts/sonido.py (misma pista) y alarga el video congelando la imagen
donde la frase nueva dura más (o recorta donde dura menos). Guarda copias *_antes_parche."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
D = Path(sys.argv[1]); A = D / "audio"; SR = 48000
def run(c): subprocess.run(c, check=True)
def load(p, colas=False):
    af = ["-af", "silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-58dB:stop_silence=0.3"] if colas else []
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), *af, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()
def recorta(x, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    return x[max(0, idx[0] - int(.02 * SR)): idx[-1] + int(.05 * SR)] if len(idx) else x
tim = json.loads((A / "timing.json").read_text(encoding="utf-8"))
for f in ("voz.wav", "timing.json", "mix.wav", "sound_report.json"):
    b = A / f.replace(".", "_antes_parche.", 1)
    if not b.exists(): shutil.copy(A / f, b)
if not (D / "video_antes_parche.mp4").exists(): shutil.copy(D / "video.mp4", D / "video_antes_parche.mp4")
voz = load(A / "voz_antes_parche.wav"); tim = json.loads((A / "timing_antes_parche.json").read_text(encoding="utf-8"))
fixes = []
for p in sorted((A / "fix").glob("scene*_line*.mp3")):
    sc, ln = map(int, re.findall(r"\d+", p.stem)[:2])
    L = next(l for l in tim["lines"] if l["scene"] == sc and l["line"] == ln)
    nueva = recorta(load(p, colas=True)); vieja = voz[int(L["start"] * SR):int(L["end"] * SR)]
    rms = lambda x: float(np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))) if np.any(np.abs(x) > 0.01) else 1.0
    nueva = nueva * (rms(vieja) / rms(nueva))          # mismo volumen que la voz original
    fixes.append((L["start"], L["end"], nueva, sc, ln))
fixes.sort()
partes, cur, cortes, shift = [], 0, [], 0.0
for s, e, nueva, sc, ln in fixes:
    i0, i1 = int(s * SR), int(e * SR)
    partes += [voz[cur:i0], nueva]; cur = i1
    delta = len(nueva) / SR - (e - s); cortes.append((e, delta, s, sc, ln)); print(f"escena {sc} línea {ln}: {e-s:.2f}s → {len(nueva)/SR:.2f}s (Δ {delta:+.2f})")
partes.append(voz[cur:]); voz2 = np.concatenate(partes)
sf.write(A / "voz.wav", voz2, SR)
def nuevo_t(t):
    acc = 0.0
    for e, delta, s, sc, ln in cortes:
        if t >= e - 1e-6: acc += delta
        elif t > s:  # dentro de la frase: estira proporcional
            return t + acc + delta * (t - s) / (e - s)
    return t + acc
for k in ("scenes", "lines"):
    for x in tim[k]: x["start"], x["end"] = round(nuevo_t(x["start"]), 3), round(nuevo_t(x["end"]), 3)
for w in tim["words"]: w["t0"], w["t1"] = round(nuevo_t(w["t0"]), 3), round(nuevo_t(w["t1"]), 3)
tim["duration"] = round(nuevo_t(tim["duration"]), 3)
(A / "timing.json").write_text(json.dumps(tim, ensure_ascii=False), encoding="utf-8")
rep = json.loads((A / "sound_report_antes_parche.json").read_text(encoding="utf-8"))
env = dict(os.environ, TV_PISTA=rep["track"].split("/")[-1])
job = {"run_dir": str(D), "music": {"energy": rep.get("energy"), "bpm": int(float(rep.get("bpm", 100))), "genre": rep.get("genre", "")}}
subprocess.run([sys.executable, "scripts/sonido.py", json.dumps(job, ensure_ascii=False)], check=True, env=env)
# video: congela (o recorta) en el final original de cada frase
vid = D / "video_antes_parche.mp4"; dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(vid)]))
fc, prev, n = [], 0.0, 0
for e, delta, s, sc, ln in cortes:
    seg = f"[0:v]trim={prev}:{e + min(delta, 0):.3f},setpts=PTS-STARTPTS"  # si es más corta, recorta el final de esa misma frase
    if delta > 0: seg += f",tpad=stop_mode=clone:stop_duration={delta:.3f}"
    fc.append(seg + f"[v{n}]"); n += 1
    prev = e
fc.append(f"[0:v]trim={prev}:{dur},setpts=PTS-STARTPTS[v{n}]"); n += 1
fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,fps=30,format=yuv420p[v]")
run(["ffmpeg", "-v", "error", "-y", "-i", str(vid), "-i", str(A / "mix.wav"), "-filter_complex", ";".join(fc),
     "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
     "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest", "-movflags", "+faststart", str(D / "video_tmp.mp4")])
os.replace(D / "video_tmp.mp4", D / "video.mp4")
print("LISTO", D / "video.mp4")
