"""Fondos y detalle de los lugares (el autor, 24 dic 2026: que no se vea infinito y con más cosas alrededor).
lejos(info)      cierra el horizonte: suelo, arboledas, barrio lejano y tres capas de colinas con el color del aire
calle_viva(...)  farolas, postes con cables, autos, hidrante, botes, buzones, banco, señales, jardineras, tapas, hojas
remate(...)      convierte dos paredes en una habitación: zócalo, librero, lámpara, alfombra, cortinas, reloj, enchufe…"""
from motor import *
import motor as M_
def _v(c): return tuple(float(x) for x in c)
def mezc(a, b, t): return np.array(a) * (1 - t) + np.array(b) * t
BL = lambda: mat("blanco", (.80, .78, .73), .6)
NG = lambda: mat("negro", (.02, .02, .023), .45)
MT_ = lambda: mat("metal", (.45, .46, .48), .35, .85)
def onda(a, semilla, escs=((3, 1), (7, .5), (15, .28), (31, .14))):
    r = np.random.default_rng(semilla); return sum(k * np.sin(a * n + r.uniform(0, 6.28)) for n, k in escs)
def _esf_tpl(sub):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); v = np.array([p.co[:] for p in bm.verts]); f = np.array([[q.index for q in p.verts] for p in bm.faces]); bm.free(); return v, f
def arboleda(n, P, R_, col, aire, k, sub=2, zf=(1.1, 1.7)):
    """árboles lejanos: bolas irregulares, una sola malla. P (n,3) base; R_ radio; aire = color del horizonte; k = cuánto se pierde"""
    v, f = _esf_tpl(sub); r = np.random.default_rng(len(P)); V_, F_, C_ = [], [], []; off = 0
    for (x, y, z), e in zip(P, R_):
        for j in range(5 if sub > 1 else 2):
            s = e * r.uniform(.5, .8) * (1.15 if j == 0 else .8); c = np.array([x + r.uniform(-.7, .7) * e * (j > 0), y + r.uniform(-.7, .7) * e * (j > 0), z + e * r.uniform(*zf)]); w = v * (1 + r.uniform(-.26, .26, (len(v), 1))) * (s, s, s * r.uniform(.9, 1.25)) + c
            b = np.array(col) * (1 + r.uniform(-.3, .35)); cc = b[None] * (.55 + .65 * (v[:, 2:3] * .5 + .5)); V_.append(w); F_.append(f + off); C_.append(mezc(cc, aire, k)); off += len(v)
        if sub > 1:      # tronco
            q = np.array([(x + e * .09 * math.cos(t), y + e * .09 * math.sin(t), zz) for zz in (z, z + e * 1.3) for t in np.linspace(0, 6.283, 5, False)]); V_.append(q); F_.append(np.array([w_ for i in range(5) for w_ in ((i, (i + 1) % 5, 5 + i), ((i + 1) % 5, 5 + (i + 1) % 5, 5 + i))]) + off); C_.append(np.repeat(mezc((.10, .07, .045), aire, k)[None], 10, 0)); off += 10
    o = masa(n, np.concatenate(V_), np.concatenate(F_), np.concatenate(C_), mat("lejos", (.2, .3, .2), 1, vcol=True)); return o
def casitas(n, L, aire, k):
    """barrio de fondo: cuerpo, techo a dos aguas y ventanas, todo en una malla"""
    r = np.random.default_rng(5); V_, F_, C_ = [], [], []
    def q(p, c): i = len(V_); V_.extend(p); F_.append((i, i + 1, i + 2, i + 3)); C_.extend([mezc(c, aire, k)] * 4)
    for x, y, g in L:
        w, d, h = r.uniform(8, 11), 7, r.uniform(2.8, 3.4) + 2.7 * (r.random() < .35); mu = [(.62, .52, .40), (.50, .56, .56), (.68, .62, .52), (.52, .38, .32), (.55, .60, .48)][r.integers(5)]; te = [(.42, .16, .09), (.24, .25, .29), (.34, .20, .13)][r.integers(3)]; ca, sa = math.cos(g), math.sin(g); T = lambda a, b, c: (x + a * ca - b * sa, y + a * sa + b * ca, c); a, b = w / 2, d / 2; t = 2.2
        for p in (((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b))): q([T(*p[0], 0), T(*p[1], 0), T(*p[1], h), T(*p[0], h)], mu)
        for s in (-1, 1): q([T(-a - .4, s * (b + .4), h - .15), T(a + .4, s * (b + .4), h - .15), T(a + .4, 0, h + t), T(-a - .4, 0, h + t)], te); q([T(s * a, -b, h), T(s * a, b, h), T(s * a, 0, h + t - .1), T(s * a, 0, h + t - .1)], mu)
        for s in (-1, 1):
            for z in [1.6] + ([4.3] if h > 5 else []):
                for wx in (-.32, .02, .33): q([T(wx * w - .6, s * (b + .04), z - .6), T(wx * w + .6, s * (b + .04), z - .6), T(wx * w + .6, s * (b + .04), z + .6), T(wx * w - .6, s * (b + .04), z + .6)], (.10, .15, .19))
    return masa(n, np.array(V_), np.array(F_), np.array(C_), mat("lejos_casa", (.4, .4, .4), .9, vcol=True))
def lejos(info=None, centro=(0, 0), calle=(-62, 40), verde=(.12, .22, .05), aire=None, alto=1., calor=0.):
    """calle=(x0, x1): dónde termina la calle a cada lado; se cierra con una fila de casas y árboles"""
    aire = np.array(aire if aire is not None else (info or {}).get("horizonte", (.62, .70, .78)))[:3]; aire = np.clip(aire, .02, 2); aire = aire / aire.max(); aire = mezc(aire, (aire.mean(),) * 3, .35) * .50; cx, cy = centro; r = np.random.default_rng(21); O = []
    n = 120; an = np.linspace(0, 2 * math.pi, n, False); rs = [30, 60, 90, 130, 190, 300, 620]; V_ = [(cx, cy, -.32)]; C_ = [np.array(verde)]      # suelo
    for q in rs:
        for a in an: V_.append((cx + q * math.cos(a), cy + q * math.sin(a), -.32 - .0 * q)); C_.append(mezc(np.array(verde) * (1 + .18 * math.sin(a * 9 + q)), aire, su((q - 40) / 420) * .85))
    F_ = [(1 + i + n * j, 1 + (i + 1) % n + n * j, 1 + (i + 1) % n + n * (j + 1), 1 + i + n * (j + 1)) for j in range(len(rs) - 1) for i in range(n)]; O.append(masa("suelo_lejos", np.array(V_), np.array(F_), np.array(C_), mat("lejos", (.2, .3, .2), 1, vcol=True)))
    for j, (q, h, k) in enumerate(((210, 13, .30), (300, 27, .48), (430, 52, .68))):      # colinas
        n = 260; an = np.linspace(0, 2 * math.pi, n, False); hh = alto * h * (.55 + .28 * onda(an, 3 + j) + .10 * onda(an * 5, 9 + j)); hh = np.maximum(hh, h * .16); V_, C_ = [], []
        for s, (dr, dz) in enumerate(((0, 0), (.10, .45), (.20, .82), (.30, 1.), (.45, .9))):
            for a, z in zip(an, hh): V_.append((cx + q * (1 + dr) * math.cos(a), cy + q * (1 + dr) * math.sin(a), z * dz - .4)); C_.append(mezc(np.array(verde) * np.array((.62, .62, .75)) * (.75 + .5 * dz + .2 * r.uniform(-1, 1)), aire, k))
        F_ = [(i + n * s, (i + 1) % n + n * s, (i + 1) % n + n * (s + 1), i + n * (s + 1)) for s in range(4) for i in range(n)]; o = masa("colina%d" % j, np.array(V_), np.array(F_), np.array(C_), mat("lejos", (.2, .3, .2), 1, vcol=True)); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); O.append(o)
        m = 2600; a = r.uniform(0, 6.283, m); d = r.uniform(.02, .30, m); zz = np.interp(a, np.r_[an, 6.283], np.r_[hh, hh[0]]) * np.interp(d, (0, .1, .2, .3), (0, .45, .82, 1)); O.append(arboleda("monte%d" % j, np.c_[cx + q * (1 + d) * np.cos(a), cy + q * (1 + d) * np.sin(a), zz - .8], r.uniform(2.2, 4.6, m) * (1 + j * .35), np.array(verde) * .60, aire, k * .85, 1, (.2, .6)))
    x0, x1 = calle; P, R_ = [], []; H = []
    for x in range(int(x0) - 24, int(x1) + 25, 13):       # barrio detrás de la primera fila
        for y, g in ((33, 0), (52, 0), (-37, math.pi), (-56, math.pi)):
            if r.random() < .82: H.append((x + r.uniform(-2, 2), y + r.uniform(-2, 2), g))
    for sx, xx in ((-1, x0 - 14), (1, x1 + 14)):          # la calle termina en T
        for y in range(-46, 47, 12): H.append((xx + sx * r.uniform(9, 11), y + r.uniform(-1, 1), math.pi / 2)); H.append((xx + sx * r.uniform(29, 32), y + 6, math.pi / 2))
    H = [q for q in H if math.hypot(q[0] - cx, q[1] - cy) > 16]; O.append(casitas("barrio_lejos", H, aire, .10))
    for _ in range(420):
        y = r.choice((-1, 1)) * r.uniform(22, 95); x = r.uniform(x0 - 70, x1 + 70)
        if all(math.hypot(x - hx, y - hy) > 6.4 for hx, hy, _g in H): P.append((x, y, -.4)); R_.append(r.uniform(1.6, 3.4))
    for sx, xx in ((-1, x0 - 14), (1, x1 + 14)):
        for _ in range(60):
            x, y = xx + sx * r.uniform(1.5, 60), r.uniform(-60, 60)
            if all(math.hypot(x - hx, y - hy) > 6.2 for hx, hy, _g in H): P.append((x, y, -.4)); R_.append(r.uniform(1.4, 3))
    for sx, xx in ((-1, x0 - 14), (1, x1 + 14)):
        for y in range(-40, 52, 12): P.append((xx + sx * 5.5, y + r.uniform(-1.5, 1.5), -.4)); R_.append(r.uniform(1.7, 2.6))
    P = np.array(P); R_ = np.array(R_); D = np.hypot(P[:, 0] - cx, P[:, 1] - cy)
    for lo, hi, k in ((0, 55, .02), (55, 95, .07), (95, 400, .16)):
        s = (D >= lo) & (D < hi)
        if s.any(): O.append(arboleda("arboleda", P[s], R_[s], np.array(verde) * .8, aire, k))
    T = [caja((x1 + 11, 0, -.15), (7, 130, .3), mtex("asfalto", "asfalto", (.85, .85, .9)), bisel=0), caja((x0 - 11, 0, -.15), (7, 130, .3), mtex("asfalto", "asfalto", (.85, .85, .9)), bisel=0)]; O += T; return O
# ───────── cosas de la calle
def farola(x, y, haciay=-1):
    N = NG(); o = tronco_("farola", [((x, y, 0), .07), ((x, y, .5), .055), ((x, y, 4.5), .04), ((x, y + haciay * .35, 4.95), .034), ((x, y + haciay * 1.0, 5.05), .03)], N); L = [cil((x, y, .12), .13, .24, N), caja((x, y + haciay * 1.15, 5.02), (.22, .5, .10), N, bisel=.03), caja((x, y + haciay * 1.15, 4.965), (.16, .4, .02), mat("farola_luz", (1, .9, .7), .3, emi=1.2), bisel=0)]; return [o, junta(L, "farola_p")]
def tronco_(n, pts, m, vox=.022):
    bm = bmesh.new()
    for (p, r), (q, s) in zip(pts, pts[1:]): tubo(bm, p, q, r, s)
    return fundir(n, bm, m, vox, 2)
def postes(xs, y, z=7.2):
    ma = mat("poste", (.16, .10, .065), .95, bump=.8, esc=18); N = NG(); L = []
    for x in xs: L += [cil((x, y, z / 2), .13, z, ma, r2=.09), caja((x, y, z - .5), (.10, 2.0, .12), ma), caja((x, y, z - 1.2), (.10, 1.3, .10), ma), cil((x, y + .30, z - 1.9), .19, .62, MT_())] + [cil((x, y + d, z - .38), .035, .14, BL()) for d in (-.9, -.35, .35, .9)]
    junta(L, "postes")
    for a, b in zip(xs, xs[1:]):
        for d, zz in ((-.9, z - .3), (-.35, z - .3), (.35, z - .3), (.9, z - .3), (0, z - 1.1)):
            c = bpy.data.curves.new("cable", "CURVE"); c.dimensions = "3D"; c.bevel_depth = .012; s = c.splines.new("POLY"); s.points.add(12); fl = .55
            for i in range(13): u = i / 12; s.points[i].co = (a + (b - a) * u, y + d, zz - fl * 4 * u * (1 - u), 1)
            c.materials.append(N); COL.objects.link(bpy.data.objects.new("cable", c))
def hidrante(x, y):
    r = mat("hidrante", (.62, .09, .05), .4); return junta([cil((x, y, .05), .17, .10, r), cil((x, y, .33), .115, .5, r), cil((x, y, .60), .15, .06, r), cil((x, y, .69), .11, .14, r, r2=.04), cil((x, y, .78), .03, .06, r), cil((x, y, .44), .055, .40, r, "X"), cil((x, y - .14, .42), .075, .10, r, "Y"), cil((x, y - .20, .42), .06, .03, MT_(), "Y")], "hidrante")
def bote(x, y, c=(.05, .16, .10), g=0.):
    m = mat("bote%d" % int(c[1] * 100), c, .55, bump=.1, esc=30); o = junta([caja((0, 0, .52), (.54, .56, .90), m, bisel=.05), caja((0, -.02, 1.0), (.60, .66, .07), m, bisel=.03), caja((0, .33, .95), (.44, .05, .05), m), cil((.24, .24, .10), .10, .06, NG(), "X"), cil((-.24, .24, .10), .10, .06, NG(), "X"), caja((0, -.285, .62), (.30, .01, .22), mat("bote_marca", (.75, .73, .66), .7), bisel=0)], "bote"); o.location = (x, y, 0); o.rotation_euler.z = g; return o
def buzon(x, y, c=(.55, .52, .46)): return junta([caja((x, y, .50), (.09, .09, 1.0), BL()), caja((x, y, 1.08), (.20, .46, .20), mat("buzon%d" % int(c[0] * 99), c, .35, .3), bisel=.05, seg=4), caja((x + .11, y + .06, 1.16), (.012, .03, .16), mat("rojo", (.55, .06, .04), .4), bisel=0)], "buzon")
def banco(x, y, g=0.):
    ma = mtex("madera", "madera", (.8, .6, .45)); L = [caja((0, dy, .45), (1.7, .10, .045), ma) for dy in (-.18, -.05, .08, .20)] + [caja((0, .30, .62 + i * .13), (1.7, .04, .10), ma) for i in range(3)]
    for s in (-.72, .72): L += [caja((s, 0, .22), (.06, .44, .44), NG()), caja((s, .30, .68), (.06, .05, .52), NG()), caja((s, -.02, .66), (.06, .46, .05), NG())]
    o = junta(L, "banco"); o.location = (x, y, 0); o.rotation_euler.z = g; return o
def senal(x, y, t="ALTO", g=0.):
    P = [caja((0, 0, 1.25), (.05, .05, 2.5), MT_())]; bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=8, radius=.36, matrix=Matrix.Translation((0, -.04, 2.35)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.pi / 8, 4, "Z")); me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); me.materials.append(mat("senal", (.60, .03, .03), .4)); o = bpy.data.objects.new("s", me); COL.objects.link(o); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .02; P.append(o); P.append(texto(t, .2, (0, -.075, 2.35), BL(), 0, .48)); bpy.context.view_layer.update(); o = junta(P, "senal"); o.location = (x, y, 0); o.rotation_euler.z = g; return o
def auto(x, y, c, g=0., camioneta=False):
    m = mat("auto%d_%d" % (int(c[0] * 99), int(c[2] * 99)), c, .25, .25); v = mat("vidrio", (.05, .09, .12), .06, .2); N = NG(); M = MT_(); L = []; a = L.append; h = .30 if camioneta else 0
    a(caja((0, 0, .60 + h / 3), (4.4, 1.76, .50 + h / 2), m, bisel=.16, seg=5)); a(caja((-.28 if not camioneta else -.45, 0, 1.12 + h), (2.45 if not camioneta else 3.1, 1.52, .62 + h / 2), m, bisel=.24, seg=6)); a(caja((0, 0, .37), (4.2, 1.7, .16), N))
    for s in (-1, 1):
        for xx, w in ((-1.0, .82), (.12, .98)): a(caja((xx, s * .755, 1.16 + h), (w, .03, .38), v, bisel=.06))
        a(caja((.62, s * .875, .74 + h / 3), (.16, .03, .035), M)); a(caja((-.45, s * .875, .74 + h / 3), (.16, .03, .035), M)); a(caja((.82, s * .92, .98 + h / 2), (.12, .20, .12), m, bisel=.04)); a(caja((.08, s * .882, .66), (.012, .008, .56), N, bisel=0))
        a(cil((2.17, s * .62, .68), .10, .05, mat("faro_a", (.9, .9, .85), .1), "X")); a(caja((-2.18, s * .64, .72), (.04, .30, .13), mat("faro_rojo", (.8, .03, .02), .3, emi=1.2)))
    for xx in (.99, -1.52 if not camioneta else -2.0): a(caja((xx, 0, 1.13 + h), (.03, 1.28, .40), v, bisel=.05))
    a(caja((2.2, 0, .50), (.07, .52, .12), BL())); a(caja((-2.2, 0, .50), (.07, .52, .12), BL())); a(caja((2.19, 0, .66), (.05, .8, .12), N))
    for xx in (1.36, -1.36):
        for s in (-1, 1): a(cil((xx, s * .80, .34), .34, .22, mat("goma", (.025, .025, .027), .85), "Y", 32)); a(cil((xx, s * .915, .34), .20, .03, M, "Y", 24)); a(cil((xx, s * .93, .34), .06, .03, N, "Y", 12))
    o = junta(L, "auto"); o.location = (x, y, -.14); o.rotation_euler.z = g; return o
FLO = [(-.5, 0, .12), (0, -.5, .12), (.5, 0, .12), (0, .5, .12)]
def flores(x0, x1, y, n=70):
    P = np.c_[rng.uniform(x0, x1, n), y + rng.uniform(-.22, .22, n), rng.uniform(.12, .30, n)]; pal = np.array([(.75, .18, .16), (.80, .55, .08), (.72, .66, .60), (.42, .16, .45), (.78, .30, .38)]); nube("flores", P, np.c_[rng.normal(0, .35, (n, 2)), np.ones(n)], rng.uniform(.06, .11, n), pal[rng.integers(0, 5, n)], mat("flor", (.7, .3, .3), .6, vcol=True), FLO)
    m = int((x1 - x0) * 260); nube("flores_h", np.c_[rng.uniform(x0, x1, m), y + rng.uniform(-.24, .24, m), rng.uniform(0, .2, m)], rng.normal(0, .6, (m, 3)) + (0, 0, .8), rng.uniform(.07, .13, m), verdes(m, (.10, .22, .05)), mat("hoja", (.1, .2, .05), .55, vcol=True), HOJA)
    q = mat("borde_j", (.36, .33, .30), .9, bump=.5, esc=20); return junta([caja((x, y + s * .30, .03), (.24, .10, .12), q, rot=rng.uniform(-.1, .1), bisel=.025) for x in np.arange(x0, x1, .26) for s in (-1, 1)], "borde_j")
def hojas_piso(x0, x1, y0, y1, n, z=.012): return nube("hojas_piso", np.c_[rng.uniform(x0, x1, n), rng.uniform(y0, y1, n), np.full(n, z)], np.c_[rng.normal(0, .18, (n, 2)), np.ones(n)], rng.uniform(.05, .10, n), np.array([(.40, .26, .07), (.30, .32, .08), (.45, .17, .06)])[rng.integers(0, 3, n)] * rng.uniform(.6, 1.2, (n, 1)), mat("hoja", (.1, .2, .05), .55, vcol=True), HOJA)
def calle_viva(xmin=-62, xmax=40, libre=((-99, -99),), autos=True, cables=True, densidad=1.):
    """libre: tramos de x que deben quedar vacíos en la acera norte (donde actúa el personaje) y en la calle"""
    ok = lambda x, w=.6: xmin <= x <= xmax and not any(a - w < x < b + w for a, b in libre); alc = mat("tapa", (.10, .10, .105), .6, .6, bump=.6, esc=30); L = []
    for x in range(-56, 41, 16):
        if ok(x): farola(x, 1.12, -1)
        if xmin <= x + 8 <= xmax: farola(x + 8, -9.75, 1)
    if cables: postes([x for x in range(-66, 61, 21) if xmin - 21 <= x <= xmax + 21], -10.9)
    for i, x in enumerate(range(-58, 40, 12)):
        if ok(x + 7.2): buzon(x + 7.2, 1.62, ((.55, .52, .46), (.10, .17, .25), (.38, .10, .07))[i % 3])
        if xmin <= x + 2 <= xmax: buzon(x + 2, -10.2, ((.10, .17, .25), (.55, .52, .46))[i % 2]); bote(x + 9.4, -10.35, ((.05, .16, .10), (.06, .10, .17))[i % 2], math.pi)
        if ok(x + 4.6, 1): bote(x + 4.6, 1.75, ((.06, .10, .17), (.05, .16, .10))[i % 2], .12); bote(x + 5.25, 1.72, (.05, .16, .10), -.06)
        if xmin <= x <= xmax: flores(x - 3.4, x - .9, 9.45); flores(x + 3.0, x + 5.4, -13.0)
    for x in (-37, 1.9, 23):
        if ok(x): hidrante(x, 1.0)
    for x in (-26, 14.5):
        if ok(x, 1): banco(x, 1.15, math.pi)
    for x, y in ((-30, -3.1), (-11, -5.9), (5, -3.0), (21, -6)): L.append(cil((x, y, -.137), .33, .012, alc, n=30))
    for x in range(-48, 41, 24): L.append(caja((x, -1.52, -.128), (.7, .30, .02), alc))
    for x in np.arange(max(xmin, -60), xmax, 9.): y = rng.uniform(-6.4, -2.4); L.append(caja((x, y, -.1385), (rng.uniform(1.2, 3), rng.uniform(.6, 1.4), .003), mat("parche", (.045, .045, .048), .95, bump=.5, esc=50), rot=rng.uniform(-.08, .08), bisel=0))
    junta(L, "detalle_calle"); hojas_piso(max(xmin, -40), xmax, -1.2, 1.3, int(420 * densidad)); hojas_piso(max(xmin, -40), xmax, -2.2, -1.4, int(380 * densidad), -.125)
    if autos:
        for x, y, c, g, k in ((-48, -6.75, (.10, .20, .32), 0, 0), (-33, -6.75, (.60, .58, .54), 0, 1), (-19, -6.75, (.34, .06, .05), 0, 0), (12, -6.75, (.10, .12, .14), 0, 1), (26, -6.75, (.62, .60, .56), 0, 0), (-40, -2.25, (.30, .34, .30), math.pi, 0), (30, -2.25, (.10, .20, .32), math.pi, 0)):
            if xmin <= x <= xmax and (y < -5 or ok(x, 3)): auto(x, y, c, g, bool(k))
def casa_detalle(x, y, w, d, h, k, s):
    """encima de casa(): contraventanas, bajantes, cortinas, luz del porche, maceteros y garaje en algunas"""
    yf = y + s * d / 2; L = []; a = L.append; con = mat("contra%d" % (k % 3), ((.07, .13, .18), (.16, .09, .06), (.09, .16, .11))[k % 3], .6); px = x + (w * .08 if k % 2 else -w * .10); cor = mat("cortina", (.74, .70, .60), .9)
    for cx, an in ((x - w * .33, 1.5), (x + w * .34, 1.7)):
        for q in (-1, 1): a(caja((cx + q * (an / 2 + .30), yf + s * .04, 1.65), (.34, .05, 1.34), con)); [a(caja((cx + q * (an / 2 + .30), yf + s * .07, 1.12 + i * .12), (.26, .02, .05), con, bisel=0)) for i in range(10)]; a(caja((cx + q * an * .36, yf + s * .078, 1.65), (an * .24, .006, 1.18), cor, bisel=0))
        a(caja((cx, yf + s * .24, .86), (an, .24, .20), mat("jardinera", (.30, .16, .09), .8), bisel=.02)); n = 60; nube("jard", np.c_[rng.uniform(cx - an / 2, cx + an / 2, n), yf + s * .24 + rng.uniform(-.1, .1, n), rng.uniform(.95, 1.14, n)], rng.normal(0, .5, (n, 3)) + (0, 0, .7), rng.uniform(.08, .14, n), verdes(n, (.11, .24, .05)), mat("hoja", (.1, .2, .05), .55, vcol=True), HOJA)
    for q in (-1, 1): a(caja((x + q * (w / 2 + .02), yf + s * .06, h / 2), (.09, .09, h - .1), BL()))
    a(caja((px + .72, yf + s * .10, 1.95), (.10, .12, .22), NG())); a(caja((px + .72, yf + s * .13, 1.93), (.07, .10, .14), mat("porche_luz", (1, .82, .5), .4, emi=1.6), bisel=0)); a(cil((px + .38, yf + s * .13, 1.12), .035, .06, mat("laton", (.60, .42, .14), .3, .9), "Y"))
    for zz in (.70, 1.55): a(caja((px, yf + s * .105, zz), (.66, .012, .56), mat("puerta%d" % (k % 3), (.2, .1, .1), .5), bisel=.005))
    a(caja((px, yf + s * .62, .285), (.95, .5, .02), mat("tapete", (.20, .12, .07), .95, bump=.6, esc=90), bisel=0)); a(texto(str(12 + k * 2), .16, (px, yf + s * .115, 2.18), NG(), 0 if s < 0 else 180, None))
    for q in (-1, 1): a(cil((px + q * 1.15, yf + s * .55, .22), .17, .34, mat("maceta", (.42, .17, .09), .8), r2=.22)); copa("maceta_p", [((px + q * 1.15, yf + s * .55, .58), .24)], 420, .10, (.10, .23, .06))
    if k % 3 == 1 and w > 0:
        gx = x + w / 2 + 1.9; te = [mtex("tejado%d" % i, "techo_tejas", (.7, .6, .5)) for i in (k % 3,)][0]; a(caja((gx, y - s * .4, 1.35), (3.7, d - .8, 2.7), bpy.data.materials["pared%d" % (k % 6)])); a(caja((gx, y - s * .4, 2.80), (4.1, d - .3, .20), te)); g_ = yf - s * .8; a(caja((gx, g_ + s * .03, 1.12), (2.9, .08, 2.2), BL())); [a(caja((gx, g_ + s * .08, .24 + i * .44), (2.74, .02, .39), mat("garaje", (.70, .67, .60), .6), bisel=.01)) for i in range(5)]
    return junta(L, "casa_det")
# ───────── interiores
LIB = ((.36, .08, .07), (.08, .16, .24), (.55, .42, .18), (.12, .22, .15), (.60, .56, .48), (.28, .16, .30), (.62, .28, .12))
def librero(x, y, w=1.3, h=2.0, g=0., pisos=5):
    ma = mtex("madera", "madera", (.62, .45, .32)); L = [caja((s * w / 2, 0, h / 2), (.04, .30, h), ma) for s in (-1, 1)] + [caja((0, .13, h / 2), (w, .02, h), ma, bisel=0)]; r = np.random.default_rng(3)
    for i in range(pisos + 1): L.append(caja((0, 0, .03 + i * (h - .05) / pisos), (w, .30, .035), ma))
    for i in range(pisos):
        z = .05 + i * (h - .05) / pisos; q = -w / 2 + .06; hp = (h - .05) / pisos
        while q < w / 2 - .10:
            if r.random() < .12: q += r.uniform(.08, .20); continue
            an, al = r.uniform(.025, .055), hp * r.uniform(.60, .86); L.append(caja((q + an / 2, -.02, z + al / 2), (an - .003, .20, al), mat("libro%d" % r.integers(7), LIB[r.integers(7)], .7) if 0 else mat("libro%d" % (k_ := int(r.integers(7))), LIB[k_], .7), bisel=.003)); q += an
    o = junta(L, "librero"); o.location = (x, y, 0); o.rotation_euler.z = g; return o
def lampara_pie(x, y, e=26):
    junta([cil((x, y, .02), .16, .04, NG()), cil((x, y, .8), .014, 1.6, NG())], "lampara_p"); cil((x, y, 1.68), .21, .30, mat("pantalla_l", (.85, .68, .42), .8, emi=1.5), r2=.14); luz_punto((x, y, 1.62), e, .12, (1, .74, .44))
def cortinas(x, y, an, z0, z1, c=(.42, .46, .44), g=0.):
    m = mat("cortina%d" % int(c[0] * 99), c, .95, bump=.3, esc=120); G = grupo("cortinas", (x, y, 0)); G.rotation_euler.z = g
    for s in (-1, 1):
        n = 60; xs = np.linspace(0, an * .30, n); V_ = [(s * (an / 2 + .10 - q), -.09 - .045 * math.sin(q / (an * .30) * 34), z) for z in (z0, z1) for q in xs]; o = obj("cortina", V_, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], m, True); o.parent = G
    cil((0, -.09, z1 + .03), .016, an + .5, NG(), "X").parent = G; return G
def alfombra(x, y, w, d, c=(.30, .12, .09), c2=(.66, .56, .42)):
    m, n = mat("alf%d" % int(c[0] * 99), c, 1, bump=.8, esc=200), mat("alfb%d" % int(c2[0] * 99), c2, 1, bump=.8, esc=200); return junta([caja((x, y, .008), (w, d, .016), m, bisel=.005), caja((x, y, .0165), (w - .22, d - .22, .004), n, bisel=0), caja((x, y, .0185), (w - .32, d - .32, .003), m, bisel=0)] + [caja((x + i * w / 7, y, .0205), (.10, .10, .002), n, rot=.785, bisel=0) for i in range(-2, 3)], "alfombra")
def reloj(x, y, z, g=0.):
    G = grupo("reloj", (x, y, z)); G.rotation_euler.z = g; q = [cil((0, 0, 0), .17, .04, NG(), "Y"), cil((0, -.022, 0), .15, .01, BL(), "Y"), caja((.0, -.03, .045), (.012, .006, .09), NG(), bisel=0), caja((.035, -.03, .0), (.07, .006, .012), NG(), bisel=0)] + [caja((.125 * math.sin(a), -.03, .125 * math.cos(a)), (.008, .004, .008), NG(), bisel=0) for a in np.linspace(0, 5.76, 12)]
    for o in q: o.parent = G
    return G
def remate(x0, x1, y1, z=2.7, muro=None, cosas="librero lampara alfombra reloj", zoc=True):
    """remate de una pared en y1 (mirando a -Y): zócalo, cornisa, enchufe y muebles junto a la pared"""
    b = BL(); cx = (x0 + x1) / 2; L = []
    if zoc: L += [caja((cx, y1 - .015, .06), (x1 - x0, .03, .12), b), caja((cx, y1 - .03, z - .05), (x1 - x0, .06, .10), b)]
    L += [caja((x0 + .7, y1 - .008, .32), (.08, .014, .12), b), caja((x1 - .9, y1 - .008, 1.15), (.08, .014, .12), b)]; junta(L, "cuarto_d")
    if "librero" in cosas: librero(x1 - .85, y1 - .18)
    if "lampara" in cosas: lampara_pie(x0 + .55, y1 - .45)
    if "alfombra" in cosas: alfombra(cx, y1 - 1.7, 2.4, 1.6)
    if "reloj" in cosas: reloj(cx + .3, y1 - .02, 2.05)
