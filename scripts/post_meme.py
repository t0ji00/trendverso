"""15 dic 2026 (Freddy): los posts de Facebook van TIPO MEME. Hace post_facebook.jpg (1080x1350) con cuadros del propio video.
Uso: python3 scripts/post_meme.py output/<carpeta> meme.json
meme.json:
  {"formato": "caption", "texto": "Yo el 20 de diciembre con el doble sueldo en la mano", "escenas": [3]}
  {"formato": "comparacion", "texto": "(opcional, arriba)", "izq": "Lo que planeo", "der": "Lo que pasa", "escenas": [2, 3]}
«zoom» (1-2) y «foco_y» (0-1) acercan la cara. «segundos» (opcional) fija el segundo exacto de cada cuadro. «escenas» son números de escena (1 = la primera); se toma un cuadro al 60 % de cada escena (audio/timing.json).
Solo cuadros del video (personajes propios): nada de plantillas de memes con fotos de personas reales."""
import json, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
d = Path(sys.argv[1]); spec = json.load(open(sys.argv[2], encoding="utf-8"))
_FU = Path(__file__).resolve().parent.parent / "marca" / "fuentes"; F = str(_FU / "Poppins-Bold.ttf")
W, H = 1080, 1350
vid = d / ("video_antes_intro.mp4" if (d / "video_antes_intro.mp4").exists() else "video.mp4"); T = json.loads((d / "audio" / "timing.json").read_text(encoding="utf-8"))
sc = T["scenes"]
def cuadro(n, seg=None):
    if seg is not None: t = float(seg)
    else:
        s = sc[max(0, min(len(sc) - 1, int(n) - 1))]; t = s["start"] + 0.6 * (s["end"] - s["start"])
    f = tempfile.mktemp(suffix=".png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(vid), "-frames:v", "1", f], check=True)
    im = Image.open(f).convert("RGB")
    # sin el logo de arriba ni los subtítulos de abajo (video 1080x1920)
    k = im.width / 1080; return im.crop((0, int(330 * k), im.width, int(1390 * k)))
def acerca(im, z, fy):
    """zoom (1 = sin zoom) centrado en x y en la altura relativa fy (0 arriba, 1 abajo): cara en primer plano, sin textos del video."""
    if not z or z <= 1: return im
    cw, ch = im.width / z, im.height / z; x0 = (im.width - cw) / 2; y0 = (im.height - ch) * fy
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
def llena(im, w, h):
    r = max(w / im.width, h / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    l = (im.width - w) // 2; t = max(0, (im.height - h) // 3); return im.crop((l, t, l + w, t + h))
def ajusta(dr, txt, w, maxs, mins=34, maxl=4):
    for s in range(maxs, mins - 1, -2):
        f = ImageFont.truetype(F, s); out, cur = [], ""
        for wd in txt.split():
            tt = (cur + " " + wd).strip()
            if dr.textlength(tt, font=f) > w and cur: out.append(cur); cur = wd
            else: cur = tt
        out.append(cur)
        if len(out) <= maxl and all(dr.textlength(x, font=f) <= w for x in out): return f, out, s
    return f, out, mins
img = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(img)
esc = spec.get("escenas") or [1]
y = 0
if spec.get("texto"):
    f, ls, s = ajusta(dr, spec["texto"], W - 100, 64 if spec.get("formato") == "caption" else 54)
    lh = int(s * 1.25); top = 40; y = top + lh * len(ls) + 36
    for i, ln in enumerate(ls): dr.text((50, top + i * lh), ln, font=f, fill=(15, 15, 15))
if spec.get("formato") == "comparacion":
    labs = [spec.get("izq", ""), spec.get("der", "")]; sg = spec.get("segundos") or [None, None]
    ims = [cuadro(esc[0], sg[0]), cuadro(esc[1] if len(esc) > 1 else esc[0], sg[1] if len(sg) > 1 else None)]
    lab_h = 110; cw = (W - 12) // 2
    for i in range(2):
        x = i * (cw + 12)
        dr.rectangle((x, y, x + cw, y + lab_h), fill=(20, 20, 20) if i == 0 else (230, 57, 70))
        f, ls, s = ajusta(dr, labs[i], cw - 40, 46, 28, 2); lh = int(s * 1.15); ty = y + (lab_h - lh * len(ls)) // 2
        for j, ln in enumerate(ls): dr.text((x + (cw - dr.textlength(ln, font=f)) / 2, ty + j * lh), ln, font=f, fill="white")
        img.paste(llena(ims[i], cw, H - y - lab_h), (x, y + lab_h))
else:
    img.paste(llena(acerca(cuadro(esc[0], (spec.get("segundos") or [None])[0]), spec.get("zoom", 1), spec.get("foco_y", 0.35)), W, H - y), (0, y))
dr = ImageDraw.Draw(img); fw = ImageFont.truetype(F, 30); m = "@trendversotv"; tw = dr.textlength(m, font=fw)
dr.text((W - tw - 28, H - 56), m, font=fw, fill="white", stroke_width=3, stroke_fill=(0, 0, 0))
out = d / spec.get("salida", "post_facebook.jpg"); img.save(out, quality=92); print(out)
