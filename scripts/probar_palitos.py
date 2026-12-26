"""Muestra corta de palitos en 3D con transiciones, título, acabado y portada. No publica ni toca la cola. Resultado: logs/prueba_palitos/muestra.mp4"""
import glob, json, os, shutil, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); os.chdir(R)
from trendverso import video3d as V
os.environ["TV_POLYHAVEN"] = str(V.POLY); d = R / "logs" / "prueba_palitos"; shutil.rmtree(d / "cuadros", ignore_errors=True)
for f in V.MOTOR.iterdir():
    if f.is_file(): shutil.copy(f, d / f.name)
shutil.copy(V.MOTOR / "ejemplos" / "ejemplo_palitos.py", d / "guion.py"); t0 = time.time()
import logging; logging.basicConfig(level=logging.INFO)
tomas, err = V._tomas(d); print(tomas, err, flush=True); V._dibuja(d, tomas); print("DIBUJO", round(time.time() - t0), flush=True)
pub = V.KIT / "public" / "runs" / "_palitos"; pub.mkdir(parents=True, exist_ok=True); V._base(d, tomas, 18, pub / "base3d.mp4"); print("BASE", round(time.time() - t0), flush=True)
mus = sorted(glob.glob("musica/cine-*piano*") + glob.glob("musica/**/cine-*piano*", recursive=True) + glob.glob("musica/**/cine-*", recursive=True))
subprocess.run(["ffmpeg", "-v", "error", "-y", *(["-ss", "6", "-i", mus[0]] if mus else ["-f", "lavfi", "-i", "anullsrc"]), "-t", "18", "-af", "afade=t=out:st=16:d=2,volume=0.7", str(pub / "mix.mp3")], check=True)
sub = [(.3, 1.9, "Mil pesos al mes"), (2.1, 3.7, "¿vale la pena?"), (8.5, 10, "Dieciocho años"), (10.1, 11.6, "se van volando"), (14.8, 16.2, "¿Y tú?"), (16.3, 17.7, "¿Cuándo empiezas?")]; W = []
for a, b, s in sub: w = s.split(); W += [{"w": x, "t0": a + (b - a) * i / len(w), "t1": a + (b - a) * (i + 1) / len(w)} for i, x in enumerate(w)]
m = {"transiciones": [{"t": 4, "tipo": "circulo", "x": 760, "y": 210}, {"t": 8, "tipo": "barrido", "x": 540, "y": 900}, {"t": 12, "tipo": "zoom", "x": 420, "y": 600}, {"t": 14.5, "tipo": "disuelve"}]}
plan = {"duracion": 18, "base": "runs/_palitos/base3d.mp4", "audio": "runs/_palitos/mix.mp3", "palabras": W, "pausa": None, "montaje": {"transiciones": V._transiciones(m, tomas, None), "titulos": [{"t0": 12.9, "t1": 14.4, "texto": "Lo que más trabaja es el tiempo", "resalta": "tiempo"}], "sin_subtitulos": [], "cierre": None}}
(pub / "plan.json").write_text(json.dumps(plan)); print(plan["montaje"], flush=True); npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
r = subprocess.run([npx, "remotion", "render", "src/video3d/index.tsx", "Video3D", str(d / "muestra.mp4"), '--props={"planFile":"runs/_palitos/plan.json"}', "--concurrency=3", "--crf=18", "--log=error"], cwd=V.KIT, capture_output=True, text=True); print((r.stderr or r.stdout)[-800:], flush=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "cuadros" / "f00100.jpg"), str(pub / "miniatura3d.png")])
r = subprocess.run([npx, "remotion", "still", "src/video3d/index.tsx", "Portada3D", str(d / "portada.png"), "--props=" + json.dumps({"foto": "runs/_palitos/miniatura3d.png", "texto": "MIL PESOS AL MES", "resalta": "MIL", "abajo": True}), "--log=error"], cwd=V.KIT, capture_output=True, text=True); print((r.stderr or r.stdout)[-500:]); print("FIN", round(time.time() - t0), flush=True)
