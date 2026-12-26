#!/usr/bin/env python3
"""Dibuja un video 3D con Three.js. Blender solo arma cada toma y la saca a glTF; el dibujo lo hace Remotion + Three.js.
dibuja.sh /ruta/video3d [--muestras 32] [--tomas T01,T05] [--cuadros 30:33]  → video3d/cuadros/fNNNNN.jpg. Se puede retomar. Código 0 solo si están todos.
dibuja.sh /ruta/video3d --vista carpeta --momentos 6 [--tomas …] [--muestras 8] → prueba chica para revisar: por cada toma, N momentos (T01_0a.jpg) y qué cambió 0,2 s después (T01_0b.jpg).
--conserva carpeta guarda las tomas ya sacadas de Blender; se vuelven a sacar solas si cambió algún .py del video o el exportador."""
import argparse, concurrent.futures as cf, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path
AQUI = Path(__file__).resolve().parent
BLENDER = os.getenv("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
FPS = 30

def corre(cmd, cwd, t, env=None):
    """con límite de tiempo; al vencer cierra también los procesos hijos"""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True, env=env)
    try:
        out, _ = p.communicate(timeout=t); return p.returncode, out
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9); out, _ = p.communicate(); return 124, (out or "") + f"\nse pasó del límite de {t} s"
    except BaseException:
        os.killpg(p.pid, 9); raise

def main():
    a = argparse.ArgumentParser(); a.add_argument("carpeta"); a.add_argument("--muestras", type=int, default=32); a.add_argument("--tomas"); a.add_argument("--cuadros"); a.add_argument("--conserva"); a.add_argument("--vista"); a.add_argument("--momentos", type=int, default=6); a.add_argument("--sin", default=""); o = a.parse_args()
    d = Path(o.carpeta).resolve(); T = json.loads((d / "tomas.json").read_text(encoding="utf-8")); cu = d / "cuadros"; cu.mkdir(exist_ok=True); errores = []
    if o.tomas: T = {k: v for k, v in T.items() if k in o.tomas.split(",")}
    lim = [int(x) for x in o.cuadros.split(":")] if o.cuadros else [1, 10 ** 9]
    rango = {n: (max(lim[0], round(x * FPS) + 1), min(lim[1], round(y * FPS))) for n, (x, y) in T.items()}
    faltan = lambda n: [f for f in range(rango[n][0], rango[n][1] + 1) if not (cu / f"f{f:05d}.jpg").exists()]
    vista = (d / o.vista).resolve() if o.vista else None
    def momentos(n):      # seis repartidos y, de cada uno, el que viene 0,2 s después
        a0, b0 = rango[n]; paso = min(6, max(0, b0 - a0) // 2); largo = max(0, b0 - paso - a0)
        return [(f"{n}_{k}{x}", a0 + int(largo * (k + .5) / o.momentos) + y) for k in range(o.momentos) for x, y in (("a", 0), ("b", paso))]
    pend = [n for n in sorted(T, key=lambda k: T[k][0]) if (any(not (vista / f"{q}.jpg").exists() for q, _ in momentos(n)) if vista else faltan(n))]
    firma = hashlib.sha1(b"".join(q.read_bytes() for q in [*sorted(d.glob("*.py")), AQUI / "exporta.py"])).hexdigest()
    def di(*x): print(time.strftime("%H:%M:%S"), *x, flush=True)
    def mal(n, x): errores.append(f"== {n}\n{x[-4000:]}"); di("ERROR EN TOMA", n, " ".join(x.split())[-400:])
    if pend:
        tmp = Path(tempfile.mkdtemp(prefix="three-")); esc = Path(o.conserva).resolve() if o.conserva else tmp / "escena"; esc.mkdir(parents=True, exist_ok=True)
        try:
            c, s = corre([str(AQUI / "node_modules/.bin/remotion"), "bundle", "src/index.tsx", "--out-dir", str(tmp / "b"), "--log=error"], AQUI, 300)
            if c or not (tmp / "b/index.html").exists(): raise RuntimeError("no se pudo preparar Remotion: " + s[-1500:])
            env = {**os.environ, "TV_POLYHAVEN": os.getenv("TV_POLYHAVEN") or str(AQUI.parent / "blender/polyhaven")}
            def saca(n):
                li = esc / n / "listo"
                if (esc / n / f"{n}.glb").exists() and li.exists() and li.read_text() == firma: return ""
                shutil.rmtree(esc / n, ignore_errors=True)
                for _ in (1, 2):
                    c, s = corre([BLENDER, "-b", "-P", str(AQUI / "exporta.py"), "--", "--toma", n, "--salida", str(esc / n)], d, 900, env)
                    if f"EXPORTADO {n}" in s:
                        li.write_text(firma); r = next((x for x in s.splitlines() if x.startswith("RAROS")), "")
                        if r not in ("", "RAROS []"): di("AVISO", n, "materiales sin equivalente:", r[:300])
                        return ""
                return s
            with cf.ThreadPoolExecutor(2) as ex:      # Blender va armando dos tomas por delante mientras se dibuja
                fut = {n: ex.submit(saca, n) for n in pend}
                if vista:
                    vista.mkdir(parents=True, exist_ok=True); bien = []
                    for n in pend:
                        e = fut[n].result()
                        if e: mal(n, e); continue
                        pub = tmp / "b/public/escena" / n; pub.mkdir(parents=True, exist_ok=True); bien.append(n)
                        for q in (esc / n).iterdir():
                            if q.suffix in (".glb", ".json", ".bin"): (shutil.copy if o.conserva else shutil.move)(str(q), pub / q.name)
                    s = ""
                    for intento in range(3):
                        L = [m for n in bien for m in momentos(n) if not (vista / f"{m[0]}.jpg").exists()]
                        if not L: break
                        if intento: di("REINTENTO", " ".join(s.split())[-300:]); time.sleep(4)
                        sal = tmp / "s"; shutil.rmtree(sal, ignore_errors=True)
                        c, s = corre([str(AQUI / "node_modules/.bin/remotion"), "render", str(tmp / "b"), "Vista", str(sal), "--sequence", "--image-format=jpeg", "--jpeg-quality=88", "--scale=0.36", "--image-sequence-pattern=c[frame].[ext]", "--gl=angle", "--concurrency=1",
                                      "--timeout=240000", "--props=" + json.dumps({"muestras": o.muestras, "sin": [], "tomas": {n: T[n] for n in bien}, "momentos": [f for _, f in L]}), "--log=error"], AQUI, 600 + 10 * len(L))
                        for q in (sal.glob("c*.jp*g") if sal.exists() else []):
                            if q.stat().st_size > 500: shutil.copy(q, vista / f"{L[int(q.stem[1:])][0]}.jpg")
                    for n in bien:
                        if any(not (vista / f"{q}.jpg").exists() for q, _ in momentos(n)): mal(n, s or "faltan momentos")
                    if errores: raise RuntimeError("la vista previa quedó incompleta")
                    di("VISTA LISTA", len(bien)); return 0
                for i, n in enumerate(pend):
                    e = fut[n].result()
                    if e: mal(n, e); continue
                    pub = tmp / "b/public/escena" / n; pub.mkdir(parents=True, exist_ok=True)
                    for q in (esc / n).iterdir():
                        if q.suffix in (".glb", ".json", ".bin"): (shutil.copy if o.conserva else shutil.move)(str(q), pub / q.name)
                    for intento in range(3):
                        F = faltan(n)
                        if not F: break
                        if intento: di('REINTENTO', n, ' '.join(s.split())[-300:]); time.sleep(4)
                        a0, a1 = F[0], F[-1]; sal = tmp / "s"; shutil.rmtree(sal, ignore_errors=True)
                        c, s = corre([str(AQUI / "node_modules/.bin/remotion"), "render", str(tmp / "b"), "Video", str(sal), "--sequence", "--image-format=jpeg", "--jpeg-quality=96", "--image-sequence-pattern=c[frame].[ext]", f"--frames={a0 - 1}-{a1 - 1}", "--gl=angle",
                                      f"--concurrency={os.getenv('THREE_CARRILES', '2')}", "--timeout=240000", "--props=" + json.dumps({"muestras": o.muestras, "sin": [q for q in o.sin.split(",") if q], "tomas": {n: T[n]}}), "--log=error"], AQUI, 300 + 20 * (a1 - a0 + 1))
                        for q in (sal.glob("c*.jp*g") if sal.exists() else []):
                            dst = cu / f"f{int(q.stem[1:]) + 1:05d}.jpg"
                            if q.stat().st_size > 2000 and not dst.exists(): shutil.copy(q, str(dst) + ".tmp"); os.replace(str(dst) + ".tmp", dst)
                    shutil.rmtree(pub, ignore_errors=True)
                    if faltan(n): mal(n, s)
                    else: di("TOMA LISTA", n, f"({len(pend) - i - 1} por dibujar)")
        except Exception as e: errores.append(str(e))
        finally: shutil.rmtree(tmp, ignore_errors=True)
    if vista and not pend: di("VISTA LISTA", 0); return 0
    quedan = {} if vista else {n: len(faltan(n)) for n in T if faltan(n)}
    if errores or quedan:
        t = "\n".join(errores) + f"\nfaltan cuadros: {quedan}"; (d / "error_three.log").write_text(t, encoding="utf-8"); print(t[-2500:], file=sys.stderr); return 1
    di("VIDEO DIBUJADO"); return 0
sys.exit(main())
