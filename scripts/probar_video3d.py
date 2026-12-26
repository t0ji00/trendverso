"""Prueba del estilo 3D completo sin agentes: dibuja muestras de las tomas y monta unos cuadros con Remotion. No publica ni toca la cola."""
import json, subprocess, sys, time, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from trendverso import video3d as V
D, F = V.ROOT / "output/_pruebas/p3d", V.ROOT / "output/_pruebas/full3d-completo"; pub = V.KIT / "public/runs/_prueba3d"
T = json.loads((F / "tiempos.json").read_text())
lin = [{"t0": l["t0"], "t1": l["t1"], "texto": l["texto"]} for l in T["lineas"]]; pal = [{"w": w, "t0": a, "t1": b} for a, b, w in T["palabras"]]
plan = {"duracion": 88.6, "audio": "runs/_prueba3d/mix.mp3", "lineas": lin, "palabras": pal, "sonido": [], "pausa": {"t0": 36.93, "t1": 41.70, "like": 40.34, "sigue": 41.04}, "base": "runs/_prueba3d/base3d.mp4"}
print("pausa detectada", V.buscar_pausa(lin, pal, 88.6)); plan["montaje"] = {"sin_subtitulos": [[13.6, 16.42]], "cierre": V._cierre(plan)}; print("cierre", plan["montaje"]["cierre"])
t = time.time(); tomas, err = V._tomas(D); print("tomas", len(tomas), err, "huecos", V._huecos(tomas, plan["pausa"], 88.6), round(time.time() - t), "s", flush=True)
t = time.time(); h, e = V._pruebas(D, {k: v for k, v in tomas.items() if k in ("T01", "T06", "T09", "T11", "T17", "T18", "T21", "T25")}, "pruebas"); print("hojas", h, e, round(time.time() - t), "s", flush=True)
f = subprocess.run([V.BLENDER, "-b", "-P", "tomas.py", "--", "--toma", "T18", "--salida", "final", "--cuadros", "60%"], cwd=D, capture_output=True, text=True, env={**__import__("os").environ, "TV_POLYHAVEN": str(V.POLY)}); print("final", "CUADRO" in f.stdout, f.stdout[-200:] if "CUADRO" not in f.stdout else "", flush=True)
if not (pub / "base3d.mp4").exists():
    q = D / "cuadros"; q.exists() or q.symlink_to(F / "cuadros"); t = time.time(); V._base(D, tomas, 88.6, pub / "base3d.mp4"); print("base", round(time.time() - t), "s", flush=True)
(pub / "plan.json").write_text(json.dumps(plan, ensure_ascii=False)); npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
r = subprocess.run([npx, "tsc", "--noEmit", "-p", "."], cwd=V.KIT, capture_output=True, text=True); print("tsc", r.returncode, r.stdout[-500:], flush=True)
for fr in (40, 1112, 1140, 1222, 1238, 1246, 2465, 2600):
    r = subprocess.run([npx, "remotion", "still", "src/video3d/index.tsx", "Video3D", str(D / f"montaje_{fr:05d}.jpg"), f"--frame={fr}", "--scale=0.4", "--props=" + json.dumps({"planFile": "runs/_prueba3d/plan.json"}), "--log=error"], cwd=V.KIT, capture_output=True, text=True); print(fr, r.returncode, (r.stderr or r.stdout)[-300:] if r.returncode else "", flush=True)
from trendverso.satisfactorio import biblioteca as B      # canicas: que el motor con mundos compile y dibuje en esta Mac
B.unir(D / "nuevas.h"); r = subprocess.run(["clang", "-O3", "-mcpu=native", "-ffast-math", "-w", '-DNUEVAS="%s"' % (D / "nuevas.h"), str(B.AQUI / "sat.c"), "-o", str(D / "sat"), "-lm"], capture_output=True, text=True); print("clang", r.returncode, r.stderr[-400:])
pt = V.ROOT / "logs/satisfactorio/marble-cascade-3308721-1080/partitura.txt"
for q in (900, 2100, 3300):
    t = time.time(); im = subprocess.run([str(D / "sat"), str(pt), "1080", "1920", str(q), str(q + 1), "60", "7"], capture_output=True).stdout; print("canicas", q, len(im), round(time.time() - t, 2), "s")
print("FIN PRUEBA")
