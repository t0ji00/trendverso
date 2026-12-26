"""Post de Instagram con estilo «ficha» (9 dic 2026, el autor: diferenciar los posts de los reels en el perfil).
Los reels llevan portada 3D a sangre y oscura; la ficha es clara: fondo crema, banda oscura arriba con «FICHA»,
la imagen del video pequeña y nítida, y los datos numerados. 1080x1350.
Uso: python3 scripts/post_ficha.py output/<carpeta> post.json → output/<carpeta>/post_instagram.jpg"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
d = Path(sys.argv[1]); spec = json.load(open(sys.argv[2], encoding="utf-8"))
FU = Path(__file__).resolve().parent.parent / "marca" / "fuentes"; F = str(FU / "Poppins-Bold.ttf"); FM = str(FU / "Poppins-Medium.ttf")
W, H = 1080, 1350; CREMA, TINTA, AMAR, ROJO, MOR = (250, 246, 236), (24, 24, 38), (255, 196, 0), (230, 57, 70), (92, 64, 200)
im = Image.new("RGB", (W, H), CREMA); dr = ImageDraw.Draw(im)
def wrap(txt, font, w):
    out, cur = [], ""
    for wd in txt.split():
        tt = (cur + " " + wd).strip()
        if dr.textlength(tt, font=font) > w and cur: out.append(cur); cur = wd
        else: cur = tt
    return out + [cur]
# banda superior
dr.rectangle((0, 0, W, 120), fill=TINTA)
dr.text((60, 38), "TRENDVERSO", font=ImageFont.truetype(F, 36), fill=AMAR)
fb = ImageFont.truetype(F, 30); et = "FICHA"; tw = dr.textlength(et, font=fb)
dr.rounded_rectangle((W - 60 - tw - 44, 34, W - 60, 88), 27, fill=AMAR); dr.text((W - 60 - tw - 22, 40), et, font=fb, fill=TINTA)
# imagen del video, pequeña y nítida
src = next(p for p in (d / "miniatura.png", d / "miniaturas/miniatura_instagram.png") if p.exists())
th = Image.open(src).convert("RGB"); tw_, th_ = W - 120, 340; r = max(tw_ / th.width, th_ / th.height)
th = th.resize((int(th.width * r) + 1, int(th.height * r) + 1)); l = (th.width - tw_) // 2; t = min(th.height - th_, max(0, int(th.height * 0.6) - th_ // 2))  # zona de abajo: sin el titular de la miniatura
th = th.crop((l, t, l + tw_, t + th_)); m = Image.new("L", th.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *th.size), 30, fill=255)
im.paste(th, (60, 160), m); dr = ImageDraw.Draw(im); y = 160 + th_ + 36
f1 = ImageFont.truetype(F, 52)
for ln in wrap(spec["titulo"], f1, W - 120):
    dr.text((60, y), ln, font=f1, fill=TINTA); y += 64
y += 18; f2 = ImageFont.truetype(FM, 33); fn = ImageFont.truetype(F, 26)
for i, p in enumerate(spec["puntos"]):
    dr.ellipse((60, y + 4, 100, y + 44), fill=ROJO); n = str(i + 1); dr.text((80 - dr.textlength(n, font=fn) / 2, y + 7), n, font=fn, fill="white")
    for ln in wrap(p, f2, W - 200):
        dr.text((122, y), ln, font=f2, fill=(45, 45, 60)); y += 45
    y += 18
y += 10; f3 = ImageFont.truetype(F, 38)
for ln in wrap(spec["pregunta"], f3, W - 120):
    dr.text((60, y), ln, font=f3, fill=MOR); y += 50
assert y < H - 90, f"el texto no cabe (y={y}); acorta el título o los puntos"
dr.line((60, H - 80, W - 60, H - 80), fill=(220, 214, 200), width=2)
f4 = ImageFont.truetype(FM, 24)
if spec.get("nota"):
    assert dr.textlength(spec["nota"], font=f4) < W - 400, "nota muy larga"
    dr.text((60, H - 62), spec["nota"], font=f4, fill=(130, 125, 115))
fh = ImageFont.truetype(F, 28); dr.text((W - 60 - dr.textlength("@trendversotv", font=fh), H - 64), "@trendversotv", font=fh, fill=TINTA)
out = d / "post_instagram.jpg"; im.save(out, quality=93); print(out, y)
