#!/usr/bin/env python3
"""14 dic 2026 (el autor): pone la INTRO TRÁILER a un video ya hecho, sin re-animar.
gancho (original) → ~5 s de tráiler: 7 cortes rápidos del mismo video + música épica que sube rápido + whoosh en cada corte
→ silencio 0,35 s → golpe → sigue el video desde la siguiente frase. Escribe video_trailer.mp4 en la carpeta del video.
Uso: python3 scripts/intro_trailer.py output/<carpeta>"""
import json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
ROOT = Path(__file__).resolve().parent.parent
RUN = Path(sys.argv[1]) if Path(sys.argv[1]).is_absolute() else ROOT / sys.argv[1]
V = RUN / "video.mp4"; SR = 48000
def dur(p): return float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(p)],capture_output=True,text=True).stdout)
def load(p, ss=0, d=None):
    a=["ffmpeg","-v","error","-ss",str(ss),"-i",str(p)]+(["-t",str(d)] if d else [])+["-f","f32le","-ac","2","-ar",str(SR),"pipe:1"]
    return np.frombuffer(subprocess.run(a,capture_output=True,check=True).stdout,np.float32).reshape(-1,2).astype(np.float64)
T = json.loads((RUN/"audio"/"timing.json").read_text(encoding="utf-8")); ws = T.get("words", [])
hook = None; nxt = None
for k, w in enumerate(ws):
    if float(w.get("t1",0)) >= 2.0 and str(w.get("w","")).rstrip().endswith((".","?","!")):
        hook = float(w["t1"]); nxt = float(ws[k+1]["t0"]) if k+1 < len(ws) else None; break
if hook is None: hook = float(T["lines"][0]["end"]); nxt = float(T["lines"][1]["start"]) if len(T["lines"])>1 else hook+0.5
A_END = hook + 0.2
B_START = max(A_END, (nxt or A_END) - 0.3)
D = dur(V)
CL, N_CL = 0.7, 7
picks = np.linspace(B_START + 4, D - 6, N_CL)
tmp = Path(tempfile.mkdtemp())
enc = ["-c:v","libx264","-preset","veryfast","-crf","20","-r","30","-pix_fmt","yuv420p"]
subprocess.run(["ffmpeg","-y","-v","error","-ss","0","-t",f"{A_END:.3f}","-i",str(V),"-an",*enc,str(tmp/"a.mp4")],check=True)
for i,t in enumerate(picks):
    subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{t:.2f}","-t",str(CL),"-i",str(V),"-an","-vf","scale=1188:2112,crop=1080:1920",*enc,str(tmp/f"c{i}.mp4")],check=True)
subprocess.run(["ffmpeg","-y","-v","error","-f","lavfi","-i","color=black:s=1080x1920:r=30","-t","0.35",*enc,str(tmp/"n.mp4")],check=True)
subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{B_START:.3f}","-i",str(V),"-an",*enc,str(tmp/"b.mp4")],check=True)
parts=["a.mp4"]+[f"c{i}.mp4" for i in range(N_CL)]+["n.mp4","b.mp4"]
(tmp/"l.txt").write_text("".join(f"file '{tmp/p}'\n" for p in parts))
subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",str(tmp/"l.txt"),"-c","copy",str(tmp/"v.mp4")],check=True)
# audio
la, lt = A_END, CL*N_CL; ln = 0.35
orig = load(V)
A = orig[:int(la*SR)]; B = orig[int(B_START*SR):]
trl = np.zeros((int((lt+ln)*SR),2))
ep = [p for p in (ROOT/"musica"/"epica").glob("*.mp3") if "piano-pop" not in p.stem] + list(ROOT.glob("musica/*/cine-trap-epico-ascenso.mp3"))
ep = sorted(ep); m = load(ep[hash(RUN.name) % len(ep)], 6, lt+0.5); m = m[:int(lt*SR)]
m = m/(np.abs(m).max()+1e-9)
ref = np.sqrt(np.mean(np.square(A[-int(min(la,3)*SR):]))) + 1e-9
x = np.linspace(0,1,len(m)); env = 0.9*ref/ (np.sqrt(np.mean(m**2))+1e-9) * np.power(3.2, np.minimum(1, x/0.15))
fo = int(0.3*SR); env[-fo:] *= np.linspace(1,0,fo)
trl[:len(m)] += m*env[:,None]
sfx = ROOT/"marca"/"eleven"/"sfx"
names = ["whoosh_es1","swipe_1","whoosh_es2","whoosh_es3","swipe_2","whoosh_es4","whoosh_1"]
for i,nm in enumerate(names[:N_CL]):
    s = load(sfx/f"{nm}.mp3"); a = max(0,int((i*CL-0.1)*SR)); b = min(len(trl), a+len(s)); trl[a:b] += s[:b-a]*ref*2.2
imp = load(sfx/"impact_es2.mp3")
B = B.copy(); B[:len(imp)] += imp[:len(B)]*ref*4
out = np.concatenate([A, trl, B]); out = np.tanh(out*1.0)*0.98
sf.write(tmp/"a.wav", out.astype(np.float32), SR)
dst = RUN/"video_trailer.mp4"
subprocess.run(["ffmpeg","-y","-v","error","-i",str(tmp/"v.mp4"),"-i",str(tmp/"a.wav"),"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000","-shortest",str(dst)],check=True)
print(f"ok {dst.name}: gancho hasta {A_END:.2f}s, tráiler {lt:.1f}s, sigue desde {B_START:.2f}s; dura {dur(dst):.1f}s")
