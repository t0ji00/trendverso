"""Tarjeta informativa 4:5 (1080x1350) para el post de Facebook: título + puntos clave del video + pregunta.
Fondo: miniatura de Blender del video, desenfocada y oscurecida. Uso:
python3 scripts/post_facebook.py output/<carpeta> post.json [historia]   (historia → historia.jpg 9:16)   (post.json: {"titulo": "...", "puntos": ["...", ...], "pregunta": "...", "nota": "..."})"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont
d = Path(sys.argv[1]); spec = json.load(open(sys.argv[2], encoding="utf-8"))
_FU = Path(__file__).resolve().parent.parent / "marca" / "fuentes"   # en la Mac no existe /usr/share/fonts (9 dic 2026)
F = str(_FU / "Poppins-Bold.ttf"); FM = str(_FU / "Poppins-Medium.ttf")
src = next(p for p in (d / "miniaturas/miniatura_facebook.png", d / "miniatura.png") if p.exists())
HIST = len(sys.argv) > 3 and sys.argv[3] == "historia"
if len(sys.argv) > 3 and sys.argv[3] == "ficha":   # post de Instagram: estilo distinto al de los reels
    import subprocess; subprocess.run([sys.executable, str(Path(__file__).with_name("post_ficha.py")), *sys.argv[1:3]], check=True); sys.exit()
W, H = (1080, 1920) if HIST else (1080, 1350)
bg = Image.open(src).convert("RGB"); r = max(W / bg.width, H / bg.height)
bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1)); l = (bg.width - W) // 2; t = (bg.height - H) // 2
bg = bg.crop((l, t, l + W, t + H)).filter(ImageFilter.GaussianBlur(22)); bg = ImageEnhance.Brightness(bg).enhance(0.35)
dr = ImageDraw.Draw(bg)
def wrap(txt, font, w):
    out, cur = [], ""
    for wd in txt.split():
        tt = (cur + " " + wd).strip()
        if dr.textlength(tt, font=font) > w and cur: out.append(cur); cur = wd
        else: cur = tt
    return out + [cur]
y = 300 if HIST else 70
f0 = ImageFont.truetype(F, 34); dr.text((70, y), "TRENDVERSO", font=f0, fill=(255, 214, 10)); y += 70
f1 = ImageFont.truetype(F, 74)
for ln in wrap(spec["titulo"], f1, W - 140):
    dr.text((70, y), ln, font=f1, fill="white", stroke_width=3, stroke_fill=(0, 0, 0)); y += 90
y += 30
f2 = ImageFont.truetype(FM, 40)
caja_y = y; filas = [wrap(p, f2, W - 230) for p in spec["puntos"]]
alto = sum(len(f) * 54 + 34 for f in filas) + 40
ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
od.rounded_rectangle((50, caja_y, W - 50, caja_y + alto), 36, fill=(255, 255, 255, 235))
bg = Image.alpha_composite(bg.convert("RGBA"), ov).convert("RGB"); dr = ImageDraw.Draw(bg)
y = caja_y + 34
for i, f in enumerate(filas):
    dr.ellipse((90, y + 8, 130, y + 48), fill=(230, 57, 70)); n = str(i + 1)
    fn = ImageFont.truetype(F, 28); dr.text((110 - dr.textlength(n, font=fn) / 2, y + 10), n, font=fn, fill="white")
    for ln in f:
        dr.text((155, y), ln, font=f2, fill=(25, 25, 35)); y += 54
    y += 34
y = max(y + 40, caja_y + alto + 40)
f3 = ImageFont.truetype(F, 46)
for ln in wrap(spec["pregunta"], f3, W - 140):
    dr.text((70, y), ln, font=f3, fill=(255, 214, 10), stroke_width=2, stroke_fill=(0, 0, 0)); y += 60
f4 = ImageFont.truetype(FM, 28)
if spec.get("nota"):
    assert dr.textlength(spec["nota"], font=f4) < W - 140, "nota muy larga"
    dr.text((70, H - (340 if HIST else 110)), spec["nota"], font=f4, fill=(220, 220, 220))
assert y < H - (360 if HIST else 120), f"el texto no cabe (y={y}); acorta el título o los puntos"
dr.text((70, H - (300 if HIST else 70)), "@trendversotv", font=ImageFont.truetype(F, 34), fill="white")
out = d / ("historia.jpg" if HIST else "post_facebook.jpg"); bg.save(out, quality=92); print(out, y)
