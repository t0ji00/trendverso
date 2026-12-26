"""Mete un clip de Veo (Gemini/Flow) en lugar de una toma 3D de un video y deja el re-render en cola.
18 dic 2026 (el autor): las tomas de Veo se generan a mano en la app de Gemini con la referencia de veo/.

Uso:
  python3 scripts/veo_montar.py output/<carpeta> <clip.mp4> [--toma 1] [--prueba]

--prueba  trabaja sobre una COPIA en output/_pruebas/ (el video original y lo programado no se tocan).
Sin --prueba reemplaza la toma del propio video (guarda la de Blender como toma3d_N.blender.mp4).

El clip se adapta a la toma que reemplaza: mismo largo, fps y tamaño (1080x1920), sin audio
(el sonido sigue siendo el nuestro) y con un ajuste suave de contraste/saturación porque Veo sale algo lavado.
Después se encola en logs/rerender/ y la cadena lo re-renderiza antes del siguiente tema.
"""
import json, re, shutil, subprocess, sys, time, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "animador-remotion" / "public" / "runs"


def probe(f, entries):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entries,
                          "-of", "json", str(f)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(1)
    D = (ROOT / a[0]).resolve() if not Path(a[0]).is_absolute() else Path(a[0])
    clip = Path(a[1]).resolve()
    n = int(a[a.index("--toma") + 1]) if "--toma" in a else 1
    prueba = "--prueba" in a
    slug = D.name[:40]
    pub = RUNS / slug
    orig = pub / f"toma3d_{n}.mp4"
    assert orig.exists(), f"no existe {orig}"

    if prueba:
        corto = unicodedata.normalize("NFKD", D.name[16:]).encode("ascii", "ignore").decode()[:24].strip("-")
        nombre = time.strftime("%Y%m%d-%H%M%S") + "-veo-" + corto
        D2 = ROOT / "output" / "_pruebas" / nombre
        D2.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(D, D2, ignore=shutil.ignore_patterns("video_antes_*.mp4"))
        slug2 = D2.name[:40]
        pub2 = RUNS / slug2
        shutil.copytree(pub, pub2, dirs_exist_ok=True)
        for f in (D2 / "libre_src").glob("*.ts*"):
            s = f.read_text(encoding="utf-8")
            if slug in s:
                f.write_text(s.replace(slug, slug2), encoding="utf-8")
        D, pub = D2, pub2
        destino = pub / f"toma3d_{n}.mp4"
    else:
        destino = orig
        resp = pub / f"toma3d_{n}.blender.mp4"
        if not resp.exists():
            shutil.copy(orig, resp)
        orig = resp

    info = probe(orig, "stream=width,height,r_frame_rate:format=duration")
    st = info["streams"][0]
    w, h = st["width"], st["height"]
    fps = st["r_frame_rate"]
    dur = float(info["format"]["duration"])
    dclip = float(probe(clip, "format=duration")["format"]["duration"])
    vf = (f"fps={fps},scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=increase,crop={w}:{h},"
          f"unsharp=5:5:0.5,eq=contrast=1.06:saturation=1.06")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if dclip < dur:  # si el clip es más corto que la toma, se congela el último cuadro
        vf += f",tpad=stop_mode=clone:stop_duration={dur - dclip + 0.1:.2f}"
    cmd += ["-i", str(clip), "-t", f"{dur:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "slow",
            "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destino)]
    subprocess.run(cmd, check=True)

    (D / "veo").mkdir(exist_ok=True)
    shutil.copy(clip, D / "veo" / f"veo_toma{n}{clip.suffix}")
    rel = D.relative_to(ROOT)
    (D / "veo" / "montaje.json").write_text(json.dumps(
        {"toma": n, "clip": clip.name, "duracion_toma": dur, "duracion_clip": dclip, "fps": fps,
         "tam": f"{w}x{h}", "prueba": prueba, "fecha": time.strftime("%Y-%m-%d %H:%M")},
        ensure_ascii=False, indent=1), encoding="utf-8")
    cola = ROOT / "logs" / "rerender"
    cola.mkdir(parents=True, exist_ok=True)
    (cola / f"veo-{D.name[:30]}.txt").write_text(str(rel) + "\n", encoding="utf-8")
    print("Toma lista:", destino)
    print("En cola para re-render:", rel)


if __name__ == "__main__":
    main()
