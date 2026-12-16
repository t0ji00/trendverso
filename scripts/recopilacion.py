"""Arma un video largo 16:9 para YouTube con varios Shorts (fondo desenfocado, tarjeta de capítulo,
sin el cierre de cada Short y una sola invitación a seguir al final). Corre con python3 + ffmpeg + Pillow.
Uso: python3 scripts/recopilacion.py output/_recopilacion_1/lista.json"""
import json, re, subprocess, sys, glob, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
ROOT = Path(__file__).resolve().parent.parent; os.chdir(ROOT)
cfg = json.load(open(sys.argv[1], encoding="utf-8")); OUT = Path(cfg["salida"]); T = OUT / "tmp"; T.mkdir(parents=True, exist_ok=True)
F = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
MUS = cfg.get("musica", "musica/media/eleven-media-lofi.mp3")
CTA = re.compile(r"(s[ií]gue|dale (like|me gusta)|suscr|redes sociales)", re.I)
def sh(c):
    o = c[-1]
    if o.endswith(".mp4") and "/tmp/" in o:
        tmp = o[:-4] + ".part.mp4"; subprocess.run(c[:-1] + [tmp], check=True); os.replace(tmp, o)
    else: subprocess.run(c, check=True)
def dur(p): return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(p)]))
def srt_cut(d, total):
    s = open(d/"subtitles.srt", encoding="utf-8").read().strip()
    bl = [b.splitlines() for b in re.split(r"\n\s*\n", s)]
    lines = [(b[1], " ".join(b[2:])) for b in bl if len(b) >= 3 and "-->" in b[1]]
    while lines and CTA.search(lines[-1][1]): lines.pop()
    h, m, x = lines[-1][0].split("-->")[1].strip().split(":"); end = int(h)*3600+int(m)*60+float(x.replace(",", "."))
    return min(total, end + 0.7)
def wrap(dr, txt, font, w):
    out, cur = [], ""
    for wd in txt.split():
        t = (cur + " " + wd).strip()
        if dr.textlength(t, font=font) > w and cur: out.append(cur); cur = wd
        else: cur = t
    return out + [cur]
def tarjeta(png, fondo_video, t_frame, grande, titulo, pie=""):
    fr = T/"frame.jpg"; sh(["ffmpeg","-v","error","-y","-ss",str(t_frame),"-i",str(fondo_video),"-frames:v","1",str(fr)])
    im = Image.open(fr).convert("RGB"); r = max(1920/im.width, 1080/im.height)
    im = im.resize((int(im.width*r)+1, int(im.height*r)+1)); l=(im.width-1920)//2; t=(im.height-1080)//2
    im = im.crop((l,t,l+1920,t+1080)).filter(ImageFilter.GaussianBlur(28)); im = ImageEnhance.Brightness(im).enhance(0.38)
    dr = ImageDraw.Draw(im); f1 = ImageFont.truetype(F, 200); f2 = ImageFont.truetype(F, 92); f3 = ImageFont.truetype(F, 44)
    y = 250
    if grande:
        w = dr.textlength(grande, font=f1); dr.text(((1920-w)/2, y), grande, font=f1, fill=(255,214,10), stroke_width=6, stroke_fill=(0,0,0)); y += 250
    for ln in wrap(dr, titulo, f2, 1600):
        w = dr.textlength(ln, font=f2); dr.text(((1920-w)/2, y), ln, font=f2, fill="white", stroke_width=5, stroke_fill=(0,0,0)); y += 112
    if pie:
        w = dr.textlength(pie, font=f3); dr.text(((1920-w)/2, 960), pie, font=f3, fill=(220,220,220))
    im.save(png)
VF = "fps=30,format=yuv420p,setsar=1"; AF = "aformat=sample_rates=48000:channel_layouts=stereo"
ENC = ["-c:v","libx264","-preset","veryfast","-crf","20","-r","30","-c:a","aac","-b:a","192k","-ar","48000","-ac","2"]
def clip_tarjeta(png, n, d, mus_off):
    out = T/f"{n}.mp4"
    if out.exists(): return out
    sh(["ffmpeg","-v","error","-y","-loop","1","-t",str(d),"-i",str(png),"-ss",str(mus_off),"-i",MUS,"-filter_complex",
        f"[0:v]scale=1920:1080,{VF},fade=t=in:st=0:d=0.3,fade=t=out:st={d-0.3}:d=0.3[v];[1:a]{AF},atrim=0:{d},volume=0.35,afade=t=in:d=0.3,afade=t=out:st={d-0.5}:d=0.5[a]",
        "-map","[v]","-map","[a]","-t",str(d)]+ENC+[str(out)]); return out
def clip_short(v, cut, n):
    out = T/f"{n}.mp4"
    if out.exists(): return out
    fo = cut-0.35
    sh(["ffmpeg","-v","error","-y","-i",str(v),"-filter_complex",
        f"[0:v]trim=0:{cut},setpts=PTS-STARTPTS,split[a][b];[a]scale=480:270:force_original_aspect_ratio=increase,crop=480:270,boxblur=12:2,scale=1920:1080,eq=brightness=-0.13[bg];"
        f"[b]scale=-2:1080[fg];[bg][fg]overlay=(W-w)/2:0,{VF},fade=t=in:st=0:d=0.2,fade=t=out:st={fo}:d=0.35[v];"
        f"[0:a]atrim=0:{cut},asetpts=PTS-STARTPTS,{AF},loudnorm=I=-14:TP=-1.5:LRA=11,{AF},afade=t=out:st={fo}:d=0.35[a]",
        "-map","[v]","-map","[a]"]+ENC+[str(out)]); return out
partes, caps, t, mo = [], [], 0.0, 0.0
items = cfg["videos"]
v0 = glob.glob(f"output/{items[0]['id']}*/video.mp4")[0]
tarjeta(T/"intro.png", v0, 12, "", cfg["titulo_intro"], "@trendversotv")
p = clip_tarjeta(T/"intro.png", "intro", 3.5, mo); mo += 3.5; partes.append(p); t += dur(p)
for i, it in enumerate(items, 1):
    d = Path(glob.glob(f"output/{it['id']}*/")[0]); v = d/"video.mp4"; cut = srt_cut(d, dur(v))
    caps.append((t, f"{i}. {it['titulo']}"))
    tarjeta(T/f"c{i:02}.png", v, 8, str(i), it["titulo"], f"{i} de {len(items)}")
    p = clip_tarjeta(T/f"c{i:02}.png", f"c{i:02}", 2.5, mo); mo += 2.5; partes.append(p); t += dur(p)
    p = clip_short(v, cut, f"v{i:02}"); partes.append(p); t += dur(p); print(i, it["titulo"], round(cut,1), flush=True)
cierre = T/"cierre.mp4"
if not cierre.exists():
    ca = cfg["cierre_audio"]; d = round(dur(ca)+1.3, 2)
    sh(["ffmpeg","-v","error","-y","-loop","1","-t",str(d),"-i","marca/cierre_redes_card.png","-i",ca,"-filter_complex",
        f"[0:v]scale=-2:1080,pad=1920:1080:(ow-iw)/2:0:color=0x0b0b14,{VF},fade=t=in:st=0:d=0.3[v];[1:a]{AF},adelay=300|300,apad,atrim=0:{d},loudnorm=I=-14:TP=-1.5,{AF}[a]",
        "-map","[v]","-map","[a]","-t",str(d)]+ENC+[str(cierre)])
caps.append((t, "Síguenos")); partes.append(cierre); t += dur(cierre)
(T/"lista.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in partes))
sh(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(T/"lista.txt"),"-c","copy","-movflags","+faststart",str(OUT/"video.mp4")])
fmt = lambda s: f"{int(s//60)}:{int(s%60):02}"
(OUT/"capitulos.txt").write_text("\n".join(f"{fmt(a)} {b}" for a, b in [(0,"Intro")]+caps), encoding="utf-8")
print("LISTO", round(t,1), "s")
