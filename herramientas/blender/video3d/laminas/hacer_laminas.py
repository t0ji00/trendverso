"""Láminas propias (hechas con código, sin material de terceros): pinturas para los marcos y la vista de jardín que se ve por las ventanas."""
import numpy as np, sys, os
from PIL import Image, ImageDraw, ImageFilter
D = os.path.dirname(os.path.abspath(__file__)); os.makedirs(D, exist_ok=True)
def ruido(h, w, esc, r, oct_=5, ax=1.):
    o = np.zeros((h, w)); a = 1.; t = 0
    for _ in range(oct_):
        n = max(2, int(esc)); g = r.random((n + 1, max(2, int(n * w / h * ax)) + 1)); o += a * np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255; t += a; a *= .5; esc *= 2
    return o / t
m = lambda a, b, k: a + (b - a) * np.clip(k, 0, 1)[..., None]; C = lambda *c: np.array(c, float); S = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def loma(w, base, amp, r, f=3): x = np.linspace(0, 1, w); return base + amp * sum(np.sin(x * 6.28 * f * k + r.uniform(0, 6)) / k ** 1.25 * r.uniform(.6, 1) for k in (.5, 1, 2, 3.7, 7, 15, 31))
def pinta(I, sem=1, capas=((34, 1.0), (17, 1.), (9, .75), (5, .30))):
    """óleo: pinceladas de gruesas a finas que siguen las formas"""
    r = np.random.default_rng(sem); H, W = I.shape[:2]; lz = Image.fromarray(np.clip(I.mean((0, 1)) * .8, 0, 255).astype(np.uint8)[None, None].repeat(H, 0).repeat(W, 1)); rel = Image.new("L", (W, H), 128)
    for R, dens in capas:
        B = np.asarray(Image.fromarray(np.clip(I, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(R * .45)), float); L = np.asarray(Image.fromarray(B.mean(2).astype(np.uint8)).filter(ImageFilter.GaussianBlur(R * .8)), float); gy, gx = np.gradient(L); act = np.asarray(lz, float); dif = np.abs(act - B).sum(2); d = ImageDraw.Draw(lz); dr = ImageDraw.Draw(rel); n = int(W * H / (R * R) * 1.7 * dens)
        for _ in range(n):
            x, y = int(r.integers(W)), int(r.integers(H))
            if R < 30 and dif[y, x] < 26 and r.random() < .75: continue
            g = np.hypot(gx[y, x], gy[y, x]); an = np.arctan2(gx[y, x], -gy[y, x]) if g > .25 else r.normal(0, .35); an += r.normal(0, .22); l = R * r.uniform(1.2, 2.8); q = [(x + np.cos(an + .25 * k) * l * k, y + np.sin(an + .25 * k) * l * k) for k in (-.5, 0, .5)]; c = B[y, x] * r.normal(1, .045) + r.normal(0, 4, 3); c = tuple(int(v) for v in np.clip(c, 0, 255)); d.line(q, fill=c, width=R, joint="curve"); [d.ellipse((p[0] - R / 2, p[1] - R / 2, p[0] + R / 2, p[1] + R / 2), fill=c) for p in (q[0], q[-1])]
            for _k in range(max(1, R // 5)): o = r.uniform(-.45, .45) * R; dx, dy = -np.sin(an) * o, np.cos(an) * o; dr.line([(p[0] + dx, p[1] + dy) for p in q], fill=int(r.integers(96, 160)), width=1)
    e = np.asarray(rel.filter(ImageFilter.GaussianBlur(.7)), float) - 128; return Image.fromarray(np.clip(np.asarray(lz, float) * (1 + e[..., None] / 330), 0, 255).astype(np.uint8))
def lago(W=1000, H=1250, sem=4):
    r = np.random.default_rng(sem); Y, X = np.mgrid[0:H, 0:W]; y, x = Y / H, X / W; hz = .52; I = m(C(70, 98, 132), C(240, 178, 104), S(y, 0, hz)); nu = ruido(H, W, 3, r, 6, .45); k = S(nu, .50, .66) * S(y, .02, .12); luz = np.exp(-((x - .64) ** 2 / .05 + (y - .40) ** 2 / .03)); I = m(I, m(C(150, 104, 108), C(255, 214, 140), luz * 1.2), k * .85); I += (C(90, 62, 20) * luz[..., None]); sol = S(np.hypot((x - .64) * W / H, y - .435), .030, .022); I = m(I, C(255, 240, 190), sol)
    for b, a, c1, c2, f in ((.44, .035, (128, 118, 140), (196, 150, 128), 1.3), (.485, .022, (84, 88, 104), (140, 112, 96), 2.1)): l = loma(W, b, a, r, f); d = y - l[None]; tt = ruido(H, W, 14, r); I = m(I, m(C(*c1), C(*c2), S(tt, .4, .65)), S(d, 0, .004))
    l = loma(W, .512, .007, r, 5); I = m(I, m(C(38, 48, 40), C(92, 80, 46), S(ruido(H, W, 30, r), .4, .7)), S(y - l[None], 0, .003))
    ag = y > hz + .012; esp = np.clip(2 * (hz + .012) - y, 0, 1); f = (esp * H).astype(int).clip(0, H - 1); on = ((ruido(H, W, 60, r, 3, .12) - .5) * 60 * (y - hz) * 3).astype(int); A = I[f, np.clip(X + on, 0, W - 1)] * .82 + C(6, 14, 20); ca = np.exp(-((x - .64) / (.03 + .16 * (y - hz))) ** 2) * S(ruido(H, W, 70, r, 3, .10), .46, .58); A = m(A, C(255, 214, 140), ca * .8); I = np.where(ag[..., None], A, I)
    l = loma(W, .86, .03, r, 1.2) + .10 * (np.linspace(0, 1, W) - .3); o = ruido(H, W, 40, r); I = m(I, m(C(44, 52, 26), C(150, 124, 48), S(o, .42, .66)), S(y - l[None], 0, .012)); im = Image.fromarray(np.clip(I, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    d.polygon([(330, 858), (470, 858), (448, 884), (352, 884)], fill=(58, 36, 26)); d.line([(396, 858), (396, 742)], fill=(60, 40, 30), width=5); d.polygon([(402, 746), (402, 846), (462, 846)], fill=(236, 208, 164)); d.polygon([(390, 760), (390, 846), (350, 846)], fill=(206, 168, 128)); d.polygon([(352, 888), (450, 888), (430, 940), (372, 940)], fill=(120, 92, 74))
    for bx, by, al in ((95, 1130, 800), (205, 1150, 560)):      # dos árboles en primer plano
        d.line([(bx, by), (bx + 12, by - al * .5), (bx - 8, by - al)], fill=(46, 32, 24), width=int(al * .035)); [d.line([(bx, by - al * q), (bx + s * al * .24 * (1.1 - q), by - al * (q + .16))], fill=(46, 32, 24), width=int(al * .012)) for q in (.42, .55, .68, .8) for s in (-1, 1)]
        for _ in range(900): q = r.uniform(.38, 1.08); w_ = al * .27 * np.sin(np.clip((q - .32) / .80, 0, 1) * 3.0) ** .7; px, py = bx + r.normal(0, .5) * w_, by - al * q; s = r.uniform(5, 15); k = float(np.clip((px - bx) / (w_ + 1) * .5 + .5 + r.normal(0, .15), 0, 1)); d.ellipse((px - s, py - s * .7, px + s, py + s * .7), fill=tuple(int(v) for v in (C(40, 50, 26) * (1 - k) + C(172, 126, 44) * k)))
    return np.asarray(im, float)
def frutas(W=1100, H=900, sem=8):
    r = np.random.default_rng(sem); Y, X = np.mgrid[0:H, 0:W].astype(float); n = ruido(H, W, 5, r); I = m(C(34, 30, 28), C(108, 78, 48), S(X / W * .7 + n * .5, .3, 1.1)); I = m(I, m(C(96, 58, 34), C(164, 108, 62), ruido(H, W, 6, r, 5, .2)), S(Y, 610, 618))
    def bola(cx, cy, R, c, e=1.):
        nonlocal I; dx, dy = (X - cx) / R, (Y - cy) / (R * e); q = dx * dx + dy * dy; so = np.exp(-(((X - cx - R * .5) / (R * 1.4)) ** 2 + ((Y - cy - R * e * .92) / (R * .22)) ** 2)); I = m(I, C(26, 16, 12), so * .75 * (Y > 560)); nz = np.sqrt(np.clip(1 - q, 0, 1)); L = np.clip(-.55 * dx - .55 * dy + .62 * nz, 0, 1); col = C(*c) * (.20 + 1.0 * L)[..., None] + 255 * (np.clip(L, 0, 1) ** 26)[..., None] * .7; I = m(I, col, S(q, 1.02, .97))
    dx, dy = (X - 520) / 270, (Y - 560) / 150; cu = S(dx * dx + dy * dy, 1.02, .98) * (Y > 545); I = m(I, C(58, 92, 116) * (.45 + .8 * np.clip(-dx * .7 + .5, 0, 1))[..., None], cu)
    for a in ((400, 500, 84, (196, 44, 30)), (640, 505, 82, (204, 138, 34)), (520, 470, 92, (190, 160, 44)), (450, 420, 66, (176, 52, 34)), (590, 410, 64, (214, 122, 30)), (850, 640, 78, (188, 40, 30)), (240, 660, 70, (206, 134, 32))): bola(*a)
    [bola(760 + 34 * i + 14 * (j % 2), 690 - 0 * j + 26 * j, 24, (86, 40, 92)) for j in range(3) for i in range(4 - j)]; bx = (X - 905) / 62; bo = S(np.abs(bx) - np.interp(Y, (120, 330, 420, 640, 660), (.34, .36, 1., 1., .9)), .02, -.02) * (Y > 120) * (Y < 655) * (Y * 0 + 1); I = m(I, C(30, 66, 44) * (.4 + 1.1 * np.exp(-((bx + .45) / .22) ** 2))[..., None], bo); bola(850, 640, 78, (188, 40, 30)); return I
def jardin(hora, W=3200, H=1000, sem=6):
    """panorama de 16 m de ancho por 5 de alto"""
    r = np.random.default_rng(sem); Y, X = np.mgrid[0:H, 0:W]; y = Y / H; no, ta = hora == "noche", hora == "atardecer"; hz = .60
    a, b, luz = ((8, 14, 38), (44, 58, 96), (120, 140, 190)) if no else ((92, 112, 160), (250, 180, 116), (255, 206, 150)) if ta else ((96, 152, 214), (206, 226, 240), (255, 255, 252)); I = m(C(*a), C(*b), S(y, 0, hz)); nu = S(ruido(H, W, 3, r, 6, .5), .50, .68); I = m(I, C(*luz) * (.42 if no else 1), nu * (.35 if no else .75) * S(y, hz, .3))
    if no: st = r.random((H, W)) > .99975; I[st] = (190, 200, 225); I = m(I, C(250, 244, 220), S(np.hypot(X - 2275, Y - 215), 40, 37)); I += C(60, 70, 100) * np.exp(-(np.hypot(X - 2275, Y - 215) / 120) ** 2)[..., None]
    k = .16 if no else .72 if ta else 1.
    def masa(b, am, f, c1, c2, g, hoj):
        nonlocal I; l = loma(W, b, am, r, f); bo = ruido(H, W, hoj, r, 5) - .5; d = y - l[None] + bo * .05; t = ruido(H, W, hoj * 1.6, r, 4); s = S(d, .0, .10); col = m(C(*c2), C(*c1), s * .7 + .5 * S(t, .55, .35)) * k; col = col + C(*b_) * g; I = m(I, col, S(d, 0, .006))
    b_ = np.array(b) * (.8 if no else 1.); masa(.50, .016, 1.3, (70, 96, 92), (110, 134, 118), .30, 22); masa(.545, .022, 2.4, (36, 66, 40), (92, 124, 62), .12, 34); ce = r.uniform(.04, .1)
    l = .605; t = ruido(H, W, 90, r, 3); ces = m(C(70, 114, 46), C(118, 150, 66), S(ruido(H, W, 40, r, 3, .15), .35, .65) * .5 + S(y, 1., l) * .5) * k + b_ * .05; I = m(I, ces, S(y, l, l + .004)); ce = np.abs(((X / W - .5) - 0 * y)) ; ca = S(np.abs(X - W / 2) - (30 + (y - l) * 900), 8, -8) * (y > l); I = m(I, C(196, 178, 146) * k * (.85 + .3 * t)[..., None] + b_ * .04, ca)
    def seto(x0, x1, y0, y1):
        nonlocal I; q = ruido(H, W, 110, r, 4); d = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y)) + (q - .5) * 26; col = m(C(26, 58, 28), C(96, 134, 54), S(q, .4, .62) * .7 + .4 * S(Y, y0 + 40, y0)) * k + b_ * .04; I = m(I, col, S(d, 0, 4))
    for i, x0 in enumerate((60, 560, 1010, 1880, 2330, 2800)): seto(x0, x0 + 330, 690, 775)
    im = Image.fromarray(np.clip(I, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im); T = lambda c: tuple(int(v) for v in np.clip(C(*c) * k + b_ * .05, 0, 255))
    for cx, al in ((250, 430), (770, 330), (1240, 400), (1960, 380), (2500, 440), (2960, 340)):      # árboles del jardín
        by = 700; d.polygon([(cx - 13, by), (cx + 13, by), (cx + 7, by - al * .55), (cx - 7, by - al * .55)], fill=T((74, 54, 40)))
        for q in range(2600): u = r.uniform(0, 6.28); g = r.random() ** .5; px, py = cx + np.cos(u) * g * al * .30 * (1 + .16 * np.sin(u * 5)), by - al * .72 + np.sin(u) * g * al * .33 * (1 + .12 * np.sin(u * 4 + 1)); s = r.uniform(4, 11); v = np.clip(.5 - np.sin(u) * g * .55 - np.cos(u) * g * .2 + r.normal(0, .14), 0, 1); d.ellipse((px - s, py - s * .7, px + s, py + s * .7), fill=T(tuple(C(30, 60, 26) * (1 - v) + C(134, 160, 66) * v)))
    F = np.zeros((H, W, 3))
    for cx in (480, 940, 1420, 1780, 2240, 2720):      # faroles del camino
        d.line([(cx, 760), (cx, 610)], fill=T((40, 42, 44)), width=7); d.rounded_rectangle((cx - 12, 578, cx + 12, 612), 5, fill=(255, 226, 164) if no or ta else (226, 226, 214))
        if no or ta: q = np.hypot(X - cx, Y - 595); F += (C(255, 176, 84) * (.85 * np.exp(-(q / 26) ** 2) + .24 * np.exp(-(q / 120) ** 2))[..., None] + C(190, 150, 70) * (.36 * np.exp(-((X - cx) / 150) ** 2 - ((Y - 775) / 34) ** 2))[..., None]) * (1 if no else .45)
    return Image.fromarray(np.clip(np.asarray(im, float) + F, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.6))
def ciudad(hora, W=1500, H=1300, sem=12):
    """edificios vistos desde un cuarto piso, con bruma entre planos y ventanas de distinta luz"""
    r = np.random.default_rng(sem); Y, X = np.mgrid[0:H, 0:W]; no = hora == "noche"; a, b = ((10, 14, 38), (72, 62, 92)) if no else ((116, 162, 212), (218, 226, 230)); I = m(C(*a), C(*b), S(Y / H, 0, .75)); I = m(I, C(118, 96, 110) if no else C(255, 255, 252), S(ruido(H, W, 3, r, 6, .5), .5, .7) * (.35 if no else .7)); im = Image.fromarray(I.astype(np.uint8)); d = ImageDraw.Draw(im)
    for j, (hh, an, k) in enumerate(((.40, 78, .72), (.34, 110, .48), (.26, 150, .22), (.14, 230, 0.))):
        x = -30; paso = (9, 13, 19, 30)[j]
        while x < W:
            w = int(an * r.uniform(.75, 1.4)); t = int(H * (1 - hh - r.uniform(-.10, .20) * (1 if j < 3 else .4))); base = np.array(((150, 128, 108), (120, 124, 130), (156, 142, 120), (134, 96, 78))[int(r.integers(4))], float) * (.17 if no else .85) * r.uniform(.8, 1.15); f = lambda c, q=1.: tuple(int(v) for v in np.clip(np.array(c, float) * q * (1 - k) + np.array(b) * (.62 if no else .92) * k, 0, 255)); d.rectangle((x, t, x + w, H), fill=f(base)); d.rectangle((x + int(w * .74), t, x + w, H), fill=f(base, .66)); d.rectangle((x - 2, t - 5, x + w + 2, t + 2), fill=f(base, 1.25))
            if r.random() < .5: q = x + int(w * r.uniform(.15, .5)); d.rectangle((q, t - int(an * .22), q + int(an * .25), t), fill=f(base, .8))
            if r.random() < .35: q = x + w // 2; d.line([(q, t), (q, t - int(an * .7))], fill=f(base, .7), width=2)
            for yy in range(t + paso, H, int(paso * 1.5)):
                d.line([(x, yy - int(paso * .34)), (x + w, yy - int(paso * .34))], fill=f(base, .84))
                for xx in range(x + paso // 2, x + w - paso // 2, paso):
                    on = no and r.random() < .30; c = ((255, 190, 104), (255, 220, 160), (186, 208, 240))[int(r.choice(3, p=(.55, .33, .12)))] if on else (np.array((26, 32, 52)) if no else np.array((78, 98, 118)) * r.uniform(.7, 1.3)); d.rectangle((xx, yy, xx + int(paso * .56), yy + int(paso * .78)), fill=f(c, r.uniform(.55, 1.) if on else 1.) if not on else tuple(int(v * r.uniform(.72, 1.) * (1 - k * .35)) for v in c))
            x += w + int(r.integers(0, 6))
        im = im.filter(ImageFilter.GaussianBlur(1.1 if j < 2 else .6)); d = ImageDraw.Draw(im)
    I = np.asarray(im, float); 
    if no: g = np.asarray(im.filter(ImageFilter.GaussianBlur(14)), float); I = I + g * .45
    return Image.fromarray(np.clip(I, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.3))
def interior(i, W=520, H=900):
    """lo que se ve desde fuera por una ventana encendida: cortinas claras, pared con cuadro, lámpara y planta"""
    r = np.random.default_rng(30 + i); Y, X = np.mgrid[0:H, 0:W].astype(float); lx = (150, 370, 260)[i]; g = np.exp(-(((X - lx) / 260) ** 2 + ((Y - 520) / 330) ** 2)); I = m(C(128, 78, 36), C(255, 206, 132), g * .95 + .10); I = m(I, C(92, 52, 26), S(Y, 805, 812)); im = Image.fromarray(np.clip(I, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im); cx = (350, 170, 390)[i]
    d.rectangle((cx - 62, 330, cx + 62, 490), fill=(88, 54, 30)); d.rectangle((cx - 50, 342, cx + 50, 478), fill=((164, 132, 92), (120, 128, 112), (176, 116, 78))[i]); d.ellipse((cx - 24, 380, cx + 26, 440), fill=(206, 164, 104)); d.polygon([(lx - 54, 560), (lx + 54, 560), (lx + 34, 478), (lx - 34, 478)], fill=(255, 242, 204)); d.rectangle((lx - 5, 560, lx + 5, 660), fill=(84, 54, 32)); d.rectangle((lx - 110, 660, lx + 110, 682), fill=(76, 44, 24)); [d.rectangle((lx + q - 7, 682, lx + q + 7, 830), fill=(66, 38, 22)) for q in (-96, 96)]
    if i != 1: [d.line([(cx, 740), (cx + int(120 * np.sin(q)), 740 - int(150 * np.cos(q)))], fill=(70, 78, 36), width=12) for q in np.linspace(-1.1, 1.1, 7)]; d.polygon([(cx - 36, 740), (cx + 36, 740), (cx + 26, 815), (cx - 26, 815)], fill=(128, 70, 40))
    I = np.asarray(im.filter(ImageFilter.GaussianBlur(5)), float); an = (150, 120, 175)[i] + 26 * np.sin(Y / 230.); u = np.minimum(X, W - 1 - X); pl = .74 + .26 * np.sin(u * .23 + .8 * np.sin(Y / 160)); I = m(I, C(250, 214, 156)[None, None] * (pl * (.62 + .45 * g))[..., None], S(u - an, 5, -5) * .86); return Image.fromarray(np.clip(I, 0, 255).astype(np.uint8))
if __name__ == "__main__":
    [ciudad(h).save(D + "/ciudad_%s.jpg" % h, quality=92) for h in ("noche", "dia")]; [interior(i).save(D + "/interior_%d.jpg" % i, quality=92) for i in range(3)]
    pinta(lago(), 1).save(D + "/pintura_lago.jpg", quality=92); pinta(frutas(), 2, ((26, 1.), (13, 1.), (7, .8), (4, .35))).save(D + "/pintura_frutas.jpg", quality=92)
    for h in ("dia", "atardecer", "noche"): jardin(h).save(D + "/jardin_%s.jpg" % h, quality=92)
