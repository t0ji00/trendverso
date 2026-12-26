"""Montaje del video 3D: cuadros + pausa + subtítulos + cierre. montar3d.py [--fotos 10,300 carpeta] | [--parte i/n]"""
import json, math, os, subprocess, sys
import cv2, cairo, numpy as np
cv2.setNumThreads(2)
AQ = os.path.dirname(os.path.abspath(__file__)); RA = os.path.abspath(AQ + "/../../.."); W, H, FPS, NF = 1080, 1920, 30, 2658
T = json.load(open(AQ + "/tiempos.json")); P0, P1 = 1108, 1252           # último cuadro antes de la pausa y primero después
lim = lambda x: max(0., min(1., x)); su = lambda u: (lambda u: u * u * (3 - 2 * u))(lim(u)); sale = lambda u: 1 - (1 - lim(u)) ** 3
def rebote(u): u = lim(u); return 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2
mix = lambda a, b, u: a + (b - a) * u
BL, AM, OSC, ROJ, AZ = (1, 1, 1), (1, .82, .25), (.027, .055, .075), (.96, .16, .26), (.12, .52, .98)
def fuente(c, s): c.select_font_face("Poppins", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(s)
def caja(c, x, y, w, h, r): c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def corazon(c, x, y, s): c.move_to(x, y + .46 * s); c.curve_to(x - .95 * s, y - .12 * s, x - .46 * s, y - .72 * s, x, y - .26 * s); c.curve_to(x + .46 * s, y - .72 * s, x + .95 * s, y - .12 * s, x, y + .46 * s); c.close_path()
def grupos():
    G = []; g = []
    for a, b, w in T["palabras"]:
        if g and (len(" ".join(x[2] for x in g) + " " + w) > 19 or len(g) >= 4 or a - g[-1][1] > .45): G.append(g); g = []
        g.append((a, b, w))
        if w[-1] in ".,:?!": G.append(g); g = []
    if g: G.append(g)
    corta = {"y", "un", "en", "de", "que", "tu", "el", "la", "a", "si", "sin", "los", "lo", "se", "tú", "no", "al", "del", "muy", "hay", "the", "me", "te"}
    for i in range(len(G) - 1):          # una palabra corta no se queda colgando al final
        while len(G[i]) > 1 and G[i][-1][2].lower().strip("¿¡") in corta and len(" ".join(x[2] for x in G[i + 1])) < 21 and G[i + 1][0][0] - G[i][-1][1] < .3: G[i + 1].insert(0, G[i].pop())
    return [(x, x[0][0] - .04, min(x[-1][1] + .35, G[i + 1][0][0] - .04) if i + 1 < len(G) else x[-1][1] + .3) for i, x in enumerate(G)]
GR = grupos()
def subtitulo(c, t, y):
    if 13.6 < t < 16.42: return          # las tarjetas ya dicen los nombres
    for g, a, b in GR:
        if a <= t < b:
            s = 74; ws = [w.strip(",.:") for *_, w in g]; fuente(c, s); an = [c.text_extents(w).x_advance for w in ws]; es = 36; tot = sum(an) + es * (len(ws) - 1)
            if tot > 940: k = 940 / tot; s *= k; an = [z * k for z in an]; es *= k; tot = 940
            u = .90 + .10 * rebote((t - a) / .16); c.save(); c.translate(W / 2, y); c.scale(u, u); x = -tot / 2; fuente(c, s); c.set_line_join(cairo.LINE_JOIN_ROUND)
            for (a0, b0, _), w, z in zip(g, ws, an):
                on = a0 - .03 <= t and (t < b0 + .02 or w == ws[-1]) and not any(a1 - .03 <= t for a1, *_ in g[[q[0] for q in g].index(a0) + 1:])
                c.save(); c.translate(x + z / 2, 0); k = 1 + (.07 * su((t - a0 + .03) / .08) if on else 0); c.scale(k, k); c.translate(-z / 2, 0)
                c.move_to(0, 5); c.text_path(w); c.set_source_rgba(0, 0, 0, .35); c.set_line_width(20); c.stroke(); c.move_to(0, 0); c.text_path(w); c.set_source_rgb(*OSC); c.set_line_width(15); c.stroke_preserve(); c.set_source_rgb(*(AM if on else BL)); c.fill(); c.restore(); x += z + es
            c.restore(); return
def marca():
    m = cairo.ImageSurface.create_from_png(RA + "/marca/logos-y-banners/marca_agua.png"); return m
MA = marca()
def agua(c): k = 236 / MA.get_width(); c.save(); c.translate(48, 118); c.scale(k, k); c.set_source_surface(MA, 0, 0); c.paint_with_alpha(.62); c.restore()
def icono_pausa(c, x, y, s, al, play=0.):
    c.save(); c.translate(x, y); c.scale(s, s); c.arc(0, 0, 150, 0, 7); c.set_source_rgba(0, 0, 0, .42 * al); c.fill(); c.set_source_rgba(1, 1, 1, al)
    if play < .5: k = 1 - play * 2; [(caja(c, q - 24 * k, -72, 48 * k + .01, 144, min(12, 23 * k)), c.fill()) for q in (-40, 40)]
    else: k = rebote(play * 2 - 1); c.move_to(-48 * k, -76 * k); c.line_to(82 * k, 0); c.line_to(-48 * k, 76 * k); c.close_path(); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(16); c.stroke_preserve(); c.fill()
    c.restore()
def pausa(c, t):
    s = t - 36.93; u = su((s - .75) / .5); pl = lim((t - 41.40) / .22); al = lim(s / .06) * (1 - su((t - 41.68) / .1)); g = mix(1.75, .62, u) * (.7 + .3 * rebote(s / .22)); icono_pausa(c, W / 2, mix(700, 300, u), g, al, pl)
    ir = 1 - su((t - 41.45) / .15)
    a = t - 40.30
    if a > 0:
        k = rebote(a / .28) * (1 + .06 * math.sin(a * 14) * math.exp(-a * 3)); x = 375; y = 700
        for i in range(9):
            q = lim(a / .95 - .03 * i); an = -math.pi / 2 + (i - 4) * .36; r = 95 + 240 * sale(q); 
            if 0 < q < 1: corazon(c, x + math.cos(an) * r, y + math.sin(an) * r - 60 * q, 24 + 14 * (i % 3)); c.set_source_rgba(*ROJ, (1 - q) * ir); c.fill()
        corazon(c, x, y + 10, 172 * k); c.set_source_rgba(0, 0, 0, .3 * ir); c.fill(); corazon(c, x, y, 165 * k); c.set_source_rgba(*ROJ, ir); c.fill_preserve(); c.set_source_rgba(1, 1, 1, ir); c.set_line_width(11 * k); c.stroke()
    a = t - 41.0
    if a > 0:
        k = max(.01, rebote(a / .25)); c.save(); c.translate(715, 700); c.scale(k, k); c.arc(0, 0, 118, 0, 7); c.set_source_rgba(*AZ, ir); c.fill_preserve(); c.set_source_rgba(1, 1, 1, ir); c.set_line_width(10); c.stroke()
        c.arc(-18, -30, 32, 0, 7); c.fill(); c.new_path(); c.arc(-18, 62, 56, math.pi, 0); c.close_path(); c.fill(); c.set_line_width(14); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(62, -34); c.line_to(62, 14); c.move_to(38, -10); c.line_to(86, -10); c.stroke(); c.restore()
def red(c, r, x, y, s, al):
    c.save(); c.translate(x, y); c.scale(s / 100, s / 100); c.push_group()
    if r == "yt": caja(c, -50, -35, 100, 70, 20); c.set_source_rgb(1, 0, 0); c.fill(); c.move_to(-13, -18); c.line_to(20, 0); c.line_to(-13, 18); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
    elif r == "ig":
        g = cairo.RadialGradient(-25, 52, 0, -25, 52, 130); [g.add_color_stop_rgb(o, *q) for o, q in ((0, (.99, .86, .46)), (.25, (.98, .49, .12)), (.55, (.84, .16, .46)), (.85, (.59, .18, .75)), (1, (.31, .36, .84)))]; caja(c, -50, -50, 100, 100, 25); c.set_source(g); c.fill()
        c.set_source_rgb(1, 1, 1); c.set_line_width(7); caja(c, -30, -30, 60, 60, 18); c.stroke(); c.arc(0, 0, 14, 0, 7); c.stroke(); c.arc(17, -17, 4.5, 0, 7); c.fill()
    elif r == "fb":
        c.arc(0, 0, 50, 0, 7); c.set_source_rgb(.094, .467, .949); c.fill(); c.arc(0, 0, 50, 0, 7); c.clip(); c.set_source_rgb(1, 1, 1); c.move_to(7, 52); c.line_to(7, 6); c.line_to(22, 6); c.line_to(25, -11); c.line_to(7, -11); c.line_to(7, -20); c.curve_to(7, -27, 10, -29, 17, -29); c.line_to(26, -29); c.line_to(26, -44); c.curve_to(20, -45, 15, -45, 10, -45); c.curve_to(-4, -45, -11, -36, -11, -22); c.line_to(-11, -11); c.line_to(-25, -11); c.line_to(-25, 6); c.line_to(-11, 6); c.line_to(-11, 52); c.close_path(); c.fill()
    else:
        caja(c, -50, -50, 100, 100, 22); c.set_source_rgb(0, 0, 0); c.fill()
        for q, d in (((.145, .957, .933), -3), ((.996, .173, .333), 3), ((1, 1, 1), 0)):
            c.set_source_rgb(*q); c.set_line_width(11); c.set_line_cap(cairo.LINE_CAP_BUTT); c.new_path(); c.arc(-7 + d, 14 + d, 14, 0, 7); c.stroke(); c.move_to(7 + d, 15 + d); c.line_to(7 + d, -32 + d); c.stroke(); c.move_to(7 + d, -32 + d); c.curve_to(9 + d, -18 + d, 18 + d, -12 + d, 29 + d, -12 + d); c.stroke()
    c.pop_group_to_source(); c.paint_with_alpha(al); c.restore()
def cierre(c, t):
    a = t - 85.25
    if a < 0: return
    k = sale(a / .4); Y = 1392 + 90 * (1 - k); on = su((t - 86.15) / .2); ba = su((t - 86.05) / .1) * (1 - su((t - 86.17) / .2))
    caja(c, 76, Y - 176 + 12, 928, 306, 44); c.set_source_rgba(0, 0, 0, .35 * k); c.fill(); caja(c, 76, Y - 176, 928, 306, 44); c.set_source_rgba(*OSC, .95 * k); c.fill_preserve(); c.set_source_rgba(.56, .70, .75, .4 * k); c.set_line_width(3); c.stroke()
    for i, r in enumerate(("yt", "ig", "fb", "tt")):
        q = rebote((a - .22 - i * .08) / .3); q > .02 and a > .22 + i * .08 and red(c, r, 246 + i * 196, Y - 90, 96 * q, 1)
    fuente(c, 50); c.move_to(120, Y + 62); c.set_source_rgba(.95, .93, .88, lim((a - .2) / .25)); c.show_text("@trendversotv")
    s = 1 - .09 * ba; c.save(); c.translate(822, Y + 44); c.scale(s, s); w = 288; caja(c, -w / 2, -43, w, 86, 43); q = [mix(z, z * .22 + .03, on) for z in AM]; c.set_source_rgba(*q, k); c.fill_preserve(); c.set_source_rgba(*AM, k); c.set_line_width(4); c.stroke()
    p = lim((t - 86.15) / .5)
    if 0 < p < 1: caja(c, -w / 2 - 34 * p, -43 - 34 * p, w + 68 * p, 86 + 68 * p, 43 + 34 * p); c.set_source_rgba(*AM, 1 - p); c.stroke()
    fuente(c, 42); e = c.text_extents("SEGUIR"); c.move_to(-e.x_advance / 2, 15); c.set_source_rgba(.08, .055, .015, k * (1 - on)); c.show_text("SEGUIR"); fuente(c, 36); e = c.text_extents("SIGUIENDO"); c.move_to(-e.x_advance / 2, 13); c.set_source_rgba(1, .90, .62, on); c.show_text("SIGUIENDO"); c.restore()
def comentario(c, t):
    a = t - 81.55; al = 1 - su((t - 83.02) / .15)
    if a <= 0 or al <= 0: return
    k = max(.01, rebote(a / .3)); c.save(); c.translate(880, 1010 + 6 * math.sin(a * 5)); c.scale(k, k)
    for d, q, o in ((9, (0, 0, 0), .3), (0, (1, 1, 1), 1)): caja(c, -92, -66 + d, 184, 122, 50); c.move_to(-50, 50 + d); c.line_to(-62, 92 + d); c.line_to(-8, 54 + d); c.close_path(); c.set_source_rgba(*q, o * al); c.fill()
    for i in range(3): y = -6 - 13 * max(0, math.sin(a * 9 - i * .9)); c.arc(-44 + i * 44, y, 14, 0, 7); c.set_source_rgba(*AZ, al); c.fill()
    c.restore()
def leer(f): 
    p = AQ + "/cuadros/f%05d.jpg" % f
    for g in range(f, 0, -1):
        p = AQ + "/cuadros/f%05d.jpg" % g
        if os.path.exists(p): return cv2.imread(p)
_p = {}
def base(f, t):
    if not P0 < f < P1: return leer(f)
    if "o" not in _p:
        _p["o"] = o = leer(P0); g = cv2.cvtColor(cv2.cvtColor(o, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR); g = cv2.addWeighted(o, .22, g, .78, 0); g = cv2.convertScaleAbs(g, alpha=.60, beta=4); _p["g"] = g
    k = su((t - 36.93) / .18) * (1 - su((t - 41.42) / .24)); im = cv2.addWeighted(_p["o"], 1 - k, _p["g"], k, 0); z = 1 + .045 * su((t - 36.93) / 4.3) * (1 - su((t - 41.42) / .25))
    return cv2.warpAffine(im, cv2.getRotationMatrix2D((W / 2, H * .45), 0, z), (W, H), flags=cv2.INTER_LINEAR)
def cuadro(f):
    t = (f - 1) / FPS; im = cv2.cvtColor(base(f, t), cv2.COLOR_BGR2BGRA); S = cairo.ImageSurface.create_for_data(im, cairo.FORMAT_RGB24, W, H, W * 4); c = cairo.Context(S)
    agua(c); P0 < f < P1 and pausa(c, t); comentario(c, t); cierre(c, t); subtitulo(c, t, 1165 if t >= 85.2 else 1590 if 13.7 < t < 16.42 else 1400); S.flush(); return im
if __name__ == "__main__":
    if "--fotos" in sys.argv:
        i = sys.argv.index("--fotos"); d = AQ + "/" + sys.argv[i + 2]; os.makedirs(d, exist_ok=True)
        for x in sys.argv[i + 1].split(","): f = int(round(float(x) * FPS)) + 1; cv2.imwrite(d + "/m%05d.jpg" % f, cuadro(f)[:, :, :3], [1, 88])
    else:
        i, n = map(int, sys.argv[sys.argv.index("--parte") + 1].split("/")); a = NF * (i - 1) // n + 1; b = NF * i // n; os.makedirs(AQ + "/partes", exist_ok=True); s = AQ + "/partes/p%02d.mp4" % i
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "1080x1920", "-r", "30", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-g", "30", "-bf", "2", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", s + ".tmp.mp4"], stdin=subprocess.PIPE)
        for f in range(a, b + 1): p.stdin.write(cuadro(f).tobytes())
        p.stdin.close(); p.wait() == 0 and os.replace(s + ".tmp.mp4", s); print("PARTE", i, a, b)
