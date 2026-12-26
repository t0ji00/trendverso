"""17 dic 2026 (el autor, ejemplos de @tvtoonsmx): estilo TUIT — cabecera con nuestro perfil (foto, Trendverso, @trendversotv, ···), texto negro normal y la imagen con esquinas redondeadas y algo de grano; la comparación va en dos columnas separadas por «//».
15 dic 2026 (el autor): los posts de Facebook van TIPO MEME. Hace post_facebook.jpg (1080x1350) con cuadros del propio video.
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
_FU = Path(__file__).resolve().parent.parent / "marca" / "fuentes"; F = str(_FU / "Poppins-Bold.ttf"); FR = str(_FU / "Inter-Regular.otf"); FB = str(_FU / "Inter-Bold.otf")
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
    k = im.width / 1080; return im.crop((0, int(330 * k), im.width, int(1260 * k)))
def acerca(im, z, fy):
    """zoom (1 = sin zoom) centrado en x y en la altura relativa fy (0 arriba, 1 abajo): cara en primer plano, sin textos del video."""
    if not z or z <= 1: return im
    cw, ch = im.width / z, im.height / z; x0 = (im.width - cw) / 2; y0 = (im.height - ch) * fy
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch)))
def llena(im, w, h):
    r = max(w / im.width, h / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    l = (im.width - w) // 2; t = max(0, (im.height - h) // 3); return im.crop((l, t, l + w, t + h))
def ajusta(dr, txt, w, maxs, mins=34, maxl=4, fuente=None):
    for s in range(maxs, mins - 1, -2):
        f = ImageFont.truetype(fuente or F, s); out, cur = [], ""
        for wd in txt.split():
            tt = (cur + " " + wd).strip()
            if dr.textlength(tt, font=f) > w and cur: out.append(cur); cur = wd
            else: cur = tt
        out.append(cur)
        if len(out) <= maxl and all(dr.textlength(x, font=f) <= w for x in out): return f, out, s
    return f, out, mins
import random
from PIL import ImageFilter, ImageChops
M = 56
def grano(im, a=14):
    """grano suave, como los memes que circulan (el original se ve muy limpio y parece anuncio)."""
    n = Image.effect_noise(im.size, a).convert("RGB"); return ImageChops.add(im, ImageChops.subtract(n, Image.new("RGB", im.size, (128,) * 3)), 1, 0)
def redondea(im, r=34):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255); return m
img = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(img)
# cabecera tipo tuit
_LG = Path(__file__).resolve().parent.parent / "marca" / "logos-y-banners"
av = Image.open(_LG / ("perfil.jpg" if (_LG / "perfil.jpg").exists() else "logo.png")).convert("RGB")
A = 118; av = llena(av, A, A); mk = Image.new("L", (A, A), 0); ImageDraw.Draw(mk).ellipse((0, 0, A - 1, A - 1), fill=255)
img.paste(av, (M, 48), mk)
dr.text((M + A + 28, 62), "Trendverso", font=ImageFont.truetype(FB, 42), fill=(15, 15, 15))
dr.text((M + A + 28, 116), "@trendversotv", font=ImageFont.truetype(FR, 36), fill=(83, 100, 113))
for k in range(3): dr.ellipse((W - M - 92 + k * 32, 100, W - M - 72 + k * 32, 120), fill=(207, 217, 222))
y = 48 + A + 44
esc = spec.get("escenas") or [1]
if spec.get("formato") == "comparacion":
    if spec.get("texto"):
        f, ls, s = ajusta(dr, spec["texto"], W - 2 * M, 54, 34, 2, FR); lh = int(s * 1.25)
        for i, ln in enumerate(ls): dr.text((M, y + i * lh), ln, font=f, fill=(15, 15, 15))
        y += lh * len(ls) + 24
    labs = [spec.get("izq", ""), spec.get("der", "")]; sg = spec.get("segundos") or [None, None]
    ims = [cuadro(esc[0], sg[0]), cuadro(esc[1] if len(esc) > 1 else esc[0], sg[1] if len(sg) > 1 else None)]
    cw = (W - 2 * 30) // 2; col = cw - 70; fs = []
    for t in labs: fs.append(ajusta(dr, t, col, 56, 34, 4, FR))
    s = min(x[2] for x in fs); fs = [ajusta(dr, t, col, s, s, 6, FR) for t in labs]
    lh = int(s * 1.22); hmax = max(len(x[1]) for x in fs) * lh
    for i, (f, ls, _) in enumerate(fs):
        cx = 30 + i * cw + cw / 2; ty = y + (hmax - lh * len(ls)) / 2
        for j, ln in enumerate(ls): dr.text((cx - dr.textlength(ln, font=f) / 2, ty + j * lh), ln, font=f, fill=(15, 15, 15))
    fd = ImageFont.truetype(FR, int(s * 1.1)); dr.text((W / 2 - dr.textlength("//", font=fd) / 2, y + hmax / 2 - s * 0.6), "//", font=fd, fill=(15, 15, 15))
    y += hmax + 46; hh = H - y - 50
    for i in range(2): img.paste(grano(llena(ims[i], cw, hh)), (30 + i * cw, y))
else:
    if spec.get("texto"):
        f, ls, s = ajusta(dr, spec["texto"], W - 2 * M, 62, 38, 4, FR); lh = int(s * 1.25)
        for i, ln in enumerate(ls): dr.text((M, y + i * lh), ln, font=f, fill=(15, 15, 15))
        y += lh * len(ls) + 40
    iw, ih = W - 2 * M, H - y - 56
    im = grano(llena(acerca(cuadro(esc[0], (spec.get("segundos") or [None])[0]), spec.get("zoom", 1), spec.get("foco_y", 0.35)), iw, ih))
    img.paste(im, (M, y), redondea(im))
out = d / spec.get("salida", "post_facebook.jpg"); img.save(out, quality=92); print(out)
