"""18 dic 2026: versión de VARIAS frases (uso: python3 scripts/cambiar_lineas.py output/<carpeta> 3:0 4:0 5:0).
Cambia UNA frase de un video y deja todo listo para volver a renderizar la animación (sin congelar imagen).
Uso: python3 scripts/cambiar_linea.py output/<carpeta> <escena> <linea>
Lee audio/fix/sceneXX_lineYY.mp3, lo pone en audio/voz.wav, corre todos los tiempos de timing.json (palabras nuevas
repartidas por letras con el texto de story.json) y rehace la mezcla con sonido.py y la misma pista."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
D = Path(sys.argv[1]); A = D / "audio"; PARES = [tuple(int(x) for x in a.split(":")) for a in sys.argv[2:]]; SR = 48000
for f in ("voz.wav", "timing.json", "mix.wav", "sound_report.json"):
    b = A / f.replace(".", "_antes_gancho.", 1)
    if not b.exists(): shutil.copy(A / f, b)
if not (D / "video_antes_gancho.mp4").exists(): shutil.copy(D / "video.mp4", D / "video_antes_gancho.mp4")
def load(p, af=None):
    c = ["ffmpeg", "-v", "error", "-i", str(p)] + (["-af", af] if af else []) + ["-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(c, capture_output=True, check=True).stdout, np.float32).copy()
voz = load(A / "voz_antes_gancho.wav"); tim = json.loads((A / "timing_antes_gancho.json").read_text(encoding="utf-8"))
for SC, LN in PARES:
    L = next(l for l in tim["lines"] if l["scene"] == SC and l["line"] == LN)
    nueva = load(A / "fix" / f"scene{SC:02d}_line{LN:02d}.mp3",
                 "silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.1,areverse,silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-58dB:stop_silence=0.3")
    rms = lambda x: float(np.sqrt(np.mean(x[np.abs(x) > .01] ** 2)))
    nueva *= rms(voz[int(L["start"] * SR):int(L["end"] * SR)]) / rms(nueva)
    s, e = L["start"], L["end"]; delta = len(nueva) / SR - (e - s)
    voz = np.concatenate([voz[:int(s * SR)], nueva, voz[int(e * SR):]])
    mv = lambda t: round(t + delta, 3) if t >= e - 1e-6 else t
    for k in ("scenes", "lines"):
        for x in tim[k]:
            if x is L: x["end"] = round(s + len(nueva) / SR, 3); continue
            x["start"], x["end"] = mv(x["start"]), mv(x["end"])
    for x in tim["scenes"]:
        if x["start"] <= s < x["end"] + delta and x["end"] < s + len(nueva) / SR: x["end"] = round(s + len(nueva) / SR, 3)
    story = json.loads((D / "story.json").read_text(encoding="utf-8"))
    texto = next(sc for sc in story["scenes"] if sc["index"] == SC)["lines"][LN]["text"]; L["text"] = texto
    pal = texto.split(); peso = [len(p) + 2 for p in pal]; tot = sum(peso); dur = len(nueva) / SR - 0.15; t = s + 0.03; nuevas = []
    for p, w in zip(pal, peso):
        d = dur * w / tot; nuevas.append({"w": p, "t0": round(t, 3), "t1": round(t + d * 0.92, 3), "scene": SC, "line": LN}); t += d
    ws = [w for w in tim["words"] if not (w.get("scene") == SC and w.get("line") == LN)]
    for w in ws: w["t0"], w["t1"] = mv(w["t0"]), mv(w["t1"])
    tim["words"] = sorted(ws + nuevas, key=lambda w: w["t0"]); tim["duration"] = round(tim["duration"] + delta, 3)

sf.write(A / "voz.wav", voz, SR)
(A / "timing.json").write_text(json.dumps(tim, ensure_ascii=False), encoding="utf-8")
rep = json.loads((A / "sound_report_antes_gancho.json").read_text(encoding="utf-8"))
env = dict(os.environ, TV_PISTA=rep["track"].split("/")[-1])
job = {"run_dir": str(D), "music": {"energy": rep.get("energy"), "bpm": int(float(rep.get("bpm", 100))), "genre": rep.get("genre", "")}}
subprocess.run([sys.executable, "scripts/sonido.py", json.dumps(job, ensure_ascii=False)], check=True, env=env)
print(f"LISTO: {len(PARES)} frases; duración {tim['duration']}")
