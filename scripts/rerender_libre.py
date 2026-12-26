"""Vuelve a renderizar la animación libre ya hecha de un video (sin el agente): usa libre_src/ guardado y el plan nuevo.
Uso (en la Mac): .venv/bin/python scripts/rerender_libre.py output/<carpeta>"""
import json, shutil, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from trendverso import libre
from trendverso.models import RunContext
from trendverso.media import normalize_loudness
D = Path(sys.argv[1]).resolve(); ctx = RunContext(run_dir=D)
from trendverso.models import Story  # 18 dic 2026: sin esto ctx.story era None y _plan fallaba
ctx.story = Story.from_dict(json.loads((D / "story.json").read_text(encoding="utf-8")))
slug = D.name[:40]; pub = libre.KIT / "public" / "runs" / slug; pub.mkdir(parents=True, exist_ok=True)
libre._plan(ctx, slug, pub)
dst = libre.ACTUAL.parent; respaldo = {f.name: f.read_text(encoding="utf-8") for f in dst.glob("*.ts*")}
try:
    for f in (D / "libre_src").glob("*.ts*"):
        if ".antes_" not in f.name: shutil.copy(f, dst / f.name)
    tmp = libre.KIT / "out" / f"{slug}_rerender.mp4"; tmp.parent.mkdir(exist_ok=True)
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Libre", str(tmp), f"--props={props}", "--concurrency=3", "--log=error"],
                       cwd=libre.KIT, capture_output=True, text=True, timeout=5400)
    print((r.stderr or "")[-2000:])
    assert r.returncode == 0 and tmp.exists(), "render falló"
    shutil.move(str(tmp), str(D / "video.mp4"))
finally:
    libre.ACTUAL.write_text(libre.PLANTILLA, encoding="utf-8")
try:
    from trendverso.lemo import watermark; watermark(ctx, D / "video.mp4")
except Exception as e: print("marca de agua:", e)
normalize_loudness(D / "video.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(D / "video.mp4"), "-vf", "fps=1/4,scale=216:384,tile=8x3", "-frames:v", "1", str(D / "hoja_contacto.jpg")])
print("RERENDER LISTO", D / "video.mp4")
