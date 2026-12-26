from lugares import *
FO = dict(arriba=(.050, .115, .085), abajo=(.030, .038, .062), manos=("rel", "puno", "palma", "pulgar", "indice"))
def fotografo(n="foto"): return Actor(n, FO, foto=True)
def palma(l, d, p, esp="pecho"): d, p = V(d).normalized(), V(p).normalized(); return (d, d.cross(p) if l == "L" else p.cross(d), esp)
REPO = lambda sg: V((sg * (S["sx"] + .06), -.05, S["sz"] - LARGO * .94)); OJO = lambda sg: V((sg * .098, -.262, .302))
SG = {"L": 1, "R": -1}
def cam_manos(P):
    Rc = P["_Rc"]; m = (P["_wL"] + P["_wR"]) / 2 + Rc @ V((0, -.035, .055)); return mundo(m + Rc @ V((0, 0, .08)), m + Rc @ V((0, 0, -.02)), Rc @ V((0, -1, 0)))
def apunta(e, k, desde=None):
    """sube la cámara a la cara (k de 0 a 1)"""
    if k <= 0: return e
    md, po, mn = dict(e.get("mdir", {})), dict(e.get("polo", {})), {}
    for l, g in SG.items():
        a = (desde or {}).get(l) or (e["manos"][l][1] if e["manos"][l][0] == "pecho" else REPO(g)); mn[l] = ("pecho", V(a).lerp(OJO(g), su(k)) + V((0, -.07 * math.sin(math.pi * lim(k)), 0)))
        if k > .45: md[l] = (V((-g * .55, -.45, .55)), V((g * .6, .5, .2)), "pecho"); po[l] = V((g * 1, .15, -.6))
    return dict(e, manos=mn, mdir=md, polo=po, cam=(cam_manos, su((k - .35) / .4)))
def flash(s, t): return 1. if t <= s < t + .066 else (.35 if t + .066 <= s < t + .1 else 0)
def foco_flash(loc, e=260):
    l = luz_punto(loc, 0); 
    def f(s, t, fr, clave): l.data.energy = e * flash(s, t); clave and l.data.keyframe_insert("energy", frame=fr)
    return l, f
def poner(o, fr, clave, loc=None, eul=None):
    if loc is not None: o.location = loc; clave and o.keyframe_insert("location", frame=fr)
    if eul is not None: o.rotation_euler = eul; clave and o.keyframe_insert("rotation_euler", frame=fr)
def lente(q, m, L, f=None, fs=4., gi=0): return (V(q), V(m), L, f or (V(q) - V(m)).length, fs, gi)
def latigo(s, t0, t1, dx, m, q):
    """barrido de cámara al entrar (t0) o salir (t1) de la toma: une dos tomas con el mismo giro"""
    k = 0
    if t0 is not None and s < t0 + .16: k = -(1 - sale((s - t0) / .16))
    if t1 is not None and s > t1 - .13: k = cae((s - t1 + .13) / .13)
    d = (V(m) - V(q)); r = Matrix.Rotation(-k * dx, 3, "Z") @ d; return V(q) + r
TOMAS = {}
def toma(t0, t1, piso=0., **rv):
    def w(fn): fn.piso = piso; fn.revisa = rv; TOMAS[fn.__name__] = (t0, t1, fn); return fn
    return w
# 1 ── gancho: parece un héroe en lo alto; la cámara se aleja sin cortar y está sobre un buzón
@toma(0, 4.22, piso=None)
def T01():
    barrio(xmin=-26, xmax=24, panel=False, ciudad=False, valla=False); f = fotografo(); b = buzon(); cartel(5.05, 1.45, 14); FL = .62; L, fl = foco_flash((3.5, 1.0, 2.6), 90); T = 1.30
    inc = lambda s: K(s, (0, 0), (2.7, 0), (3.0, 3), (3.35, -4), (3.7, 5), (4.0, -4), (4.22, -1))
    def actua(s):
        a = R(inc(s)); o = lambda x, y, z: V((3.6, 1.75, 0)) + Matrix.Rotation(a, 3, "Y") @ V((x, y, z)); r = K(s, (0, 0), (2.55, 0), (2.8, 1)); h = .50 + .20 * K(s, (2.6, 0), (3.1, 1)) + .006 * math.sin(s * 3); w = K(s, (2.7, 0), (3.2, 1)); ba = 11 * w * math.sin(s * 8)
        e = de_pie((0, 0, 0), 6, s); e["pos"] = o(-.4 * math.sin(a) * h, .10, T + h); e["pitch"] = 16 - 8 * w; e["roll"] = -inc(s) * .7 + ba * .4; e["spin"] = (12 - 8 * w, -ba * .6, K(s, (0, 10), (.9, 14), (1.5, -12), (2.2, 0))); e["pies"] = {"L": (o(.12, .10, T + PIE), 0, 26), "R": (o(-.11, -.10, T + PIE), 0, -14)}; e["rodilla"] = {"L": V((.75, -.7, .4)), "R": V((-.6, -.8, .4))}
        e["manos"] = {l: ("pecho", REPO(g).lerp(V((g * (S["sx"] + LARGO * .84), -.08, S["sz"] - .05 + g * .15 * math.sin(s * 8 + .6))), w)) for l, g in SG.items()}; e["polo"] = {l: V((g * .3, .8, -.8)) for l, g in SG.items()}; e["cab"] = (K(s, (0, 4), (1.0, 2), (1.6, -6), (2.0, -4), (2.35, 26), (2.75, 30), (3.1, 4)), ba * .4, K(s, (1.0, 0), (1.5, -26), (1.9, 24), (2.3, 0))); return {"foto": dict(apunta(e, K(s, (.95, 1), (1.35, .0))), flash=flash(s, FL))}
    def extra(s, fr, c): fl(s, FL, fr, c); poner(b, fr, c, None, (0, R(inc(s)), 0))
    def cam(s): u = K(s, (0, 0), (.45, .06), (2.35, .92), (4.22, 1.04)); q = V((3.34, .72, 1.90)).lerp(V((3.75, -4.35, 1.30)), u) + V((-.95 * math.sin(math.pi * lim(u)), 0, -.25 * math.sin(math.pi * lim(u)))); m = V((3.62, 1.66, 2.44)).lerp(V((4.12, 1.62, 1.42)), su(u * 1.05)); return lente(q + vivo(s, 0, .004), m, 24 + 3 * u, (q - V((3.6, 1.6, 2.1))).length, 3.2, -7 * (1 - su(u)))
    return {"foto": f}, actua, cam, extra
# 3 ── maqueta: de la ciudad al pueblo
@toma(4.22, 8.62)
def T03():
    ver = mat("maq_verde", (.16, .30, .09), .9, bump=.6, esc=90); gris = mat("maq_gris", (.36, .37, .39), .8, bump=.2, esc=60); mad = mtex("madera", "madera", (.8, .6, .45)); agua = mat("agua", (.03, .16, .24), .08); via = mat("via", (.17, .12, .08), .8)
    caja((0, 0, -.12), (2.6, 4.6, .22), mad, bisel=.05); caja((0, .82, .0), (2.4, 2.76, .05), ver, bisel=.02); caja((0, -1.38, .0), (2.4, 1.62, .05), gris, bisel=.02); caja((0, -.52, .012), (2.4, .22, .05), agua, bisel=.015); suelo(-14, 14, -14, 14, -1.3, -1.25, mat("fondo_maq", (.10, .20, .24), .7), "mesa"); F = [ventanas("mt%d" % i, m, v, .034, .050, .5, 0, .011) for i, (m, v) in enumerate((((.30, .36, .42), (.05, .09, .13)), ((.45, .38, .30), (.05, .06, .08)), ((.22, .27, .34), (.06, .10, .14))))]
    curva = lambda t: V((.42 * math.sin(t * 4.4 - .5), -2.1 + 4.2 * t, .035)); L = []
    for i in range(120): p, q = curva(i / 119), curva(min(1, i / 119 + .002)); a = math.atan2(q.y - p.y, q.x - p.x); L.append(caja(p - V((0, 0, .004)), (.014, .13, .010), via, rot=a, bisel=0)); [L.append(caja(p + V((-math.sin(a), math.cos(a), 0)) * o + V((0, 0, .004)), (.045, .008, .010), MET, rot=a, bisel=0)) for o in (-.035, .035)]
    junta(L, "via"); n = 0
    for _ in range(400):
        x, y = rng.uniform(-1.1, 1.1), rng.uniform(-2.1, -.75); p = curva((y + 2.1) / 4.2)
        if abs(x - p.x) < .20 or any((x - a) ** 2 + (y - b) ** 2 < .19 ** 2 for a, b in T3): continue
        T3.append((x, y)); h = rng.uniform(.35, .75) + .55 * math.exp(-((y + 1.5) ** 2) / .12); caja((x, y, h / 2), (rng.uniform(.11, .16), rng.uniform(.11, .16), h), F[n % 3], "torre", bisel=.004); n += 1
    C = []
    for _ in range(600):
        x, y = rng.uniform(-1.05, 1.05), rng.uniform(-.25, 2.1); p = curva((y + 2.1) / 4.2)
        if abs(x - p.x) < .18 or any((x - a) ** 2 + (y - b) ** 2 < .23 ** 2 for a, b in C): continue
        C.append((x, y))
        if rng.random() < .52: 
            w = .15; o = caja((x, y, .055), (w, .12, .09), PAR[len(C) % 6], "casita", bisel=.004); t = obj("techito", [(-.095, -.08, .09), (.095, -.08, .09), (.095, 0, .15), (-.095, 0, .15), (-.095, .08, .09), (.095, .08, .09)], [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2), (0, 4, 5, 1)], mat("tejita%d" % (len(C) % 2), ((.55, .15, .07), (.20, .22, .28))[len(C) % 2], .7)); t.location = (x, y, .01); caja((x, y - .062, .04), (.025, .01, .05), BLA, bisel=0)
        else: cil((x, y, .05), .012, .1, mat("corteza", (.115, .075, .048), .95)); copa("arbolito", [((x, y, .14), .068), ((x + .02, y, .19), .045)], 9000, .022, (.12, .25, .05))
    tren = []; ct = mat("tren", (.70, .12, .06), .3)
    for i in range(4): g = grupo("vagon"); q = [caja((0, 0, .062), (.21, .085, .085), ct if i == 0 else BLA, bisel=.018, seg=3), caja((0, 0, .072), (.19, .088, .028), VID, bisel=.004), caja((0, 0, .032), (.212, .088, .012), ct, bisel=0)]; [setattr(o, "parent", g) for o in q]; tren.append(g)
    def letrero(t, loc, w): 
        g = grupo("letrero", loc); q = [caja((0, 0, .30), (w, .025, .15), PAP, bisel=.012), caja((0, 0, .30), (w + .03, .018, .18), AZU, bisel=.015), caja((0, 0, .11), (.02, .02, .22), NEG, bisel=0), texto(t, .1, (0, -.0145, .30), TIN, 0, w * .86)]; [setattr(o, "parent", g) for o in q]; return g
    A, B = letrero("SCARSDALE", (.30, .95, .02), .62), letrero("NUEVA YORK", (-.55, -2.14, .02), .74)
    interior(b=.8); luz_area((2.6, -3.4, 4.4), (0, 0, 0), 420, 1.0, (1, .93, .82)); luz_area((-3, 2.5, 3), (0, .3, 0), 90, 2, (.7, .85, 1))
    pos = lambda s: K(s, (4.0, .12, "l"), (5.0, .32, "l"), (6.9, .83), (7.2, .84))
    def extra(s, fr, c):
        for i, g in enumerate(tren): t = pos(s) - i * .0535; p, q = curva(t), curva(t + .003); poner(g, fr, c, p, (0, 0, math.atan2(q.y - p.y, q.x - p.x)))
        for g, t in ((A, 6.45), (B, 7.92)): k = max(.001, pasa((s - t) / .28)); g.scale = (k,) * 3; c and g.keyframe_insert("scale", frame=fr)
    def cam(s):
        p = curva(pos(s)); q = K(s, (4.22, V((1.35, -2.3, 1.75))), (6.6, V((.95, -.45, .82))), (7.35, V((.85, -.75, 1.0))), (8.3, V((.35, -4.5, 2.75)))); m = K(s, (4.22, V((p.x * .5, p.y + .15, .12))), (6.6, V((.12, p.y - .15, .14))), (7.35, V((.12, .75, .16))), (8.3, V((0, -.42, .05)))); return lente(q + vivo(s, 0, .002), m, K(s, (7.3, 28), (8.3, 33)), None, 5.6)
    return {}, lambda s: {}, cam, extra
T3 = []
def portada(g, w=.30):
    """portada nuestra: título, número y casas bajas (sin copiar la original)"""
    h = w * 1.5; e = w / .30; q = [caja((0, 0, 0), (w, .006, h), mat("portada", (.78, .42, .06), .35), bisel=.002), caja((0, .001, 0), (w * .995, .004, h * .99), PAP, bisel=0)]; Y = -.0036
    q += [texto("THE AMAZING", .1, (0, Y, h * .43), TIN, 0, w * .52, extr=0), texto("SPIDER-MAN", .1, (0, Y, h * .335), mat("portada_noche", (.03, .09, .16), .5), 0, w * .92, extr=0), caja((w * .33, Y + .0008, h * .20), (w * .24, .002, w * .15), TIN, bisel=0), texto("267", .1, (w * .33, Y - .0006, h * .20), mat("portada", (.78, .42, .06), .35), 0, w * .17, extr=0)]
    q.append(caja((0, Y + .001, -h * .16), (w * .92, .0015, h * .56), mat("portada_noche", (.03, .09, .16), .5), bisel=0)); 
    for i in range(4):
        x = (-.345 + i * .23) * w; q.append(caja((x, Y, -h * .36), (w * .16, .002, h * .11), PAR[i], bisel=0)); t = obj("tt", [(x - w * .10, Y - .0006, -h * .305), (x + w * .10, Y - .0006, -h * .305), (x, Y - .0006, -h * .235)], [(0, 1, 2)], ROJ); q += [t, caja((x, Y - .001, -h * .375), (w * .03, .001, h * .05), mat("luz", (.95, .70, .25), .5), bisel=0)]
    q.append(cil((w * .22, Y, h * .03), w * .085, .002, mat("luna", (.92, .88, .70), .5), "Y", bisel=False)); q.append(caja((0, Y, -h * .425), (w * .92, .002, h * .03), mat("maq_verde", (.16, .30, .09), .9), bisel=0))
    for o in q: o.parent = g
    return g
def cuarto(ventana=True):
    mu = mat("muro", (.42, .47, .44), .9, bump=.15, esc=30); caja((0, 2.2, 1.5), (8, .1, 3.4), mu, bisel=0); caja((-3.2, 0, 1.5), (.1, 5, 3.4), mu, bisel=0); suelo(-5, 5, -5, 3, -.05, 0, mtex("piso_madera", "piso_madera", (.7, .6, .5)), "piso"); caja((0, 2.13, .08), (8, .04, .16), BLA)
    if ventana:
        caja((1.25, 2.13, 1.75), (1.5, .08, 1.5), BLA); caja((1.25, 2.10, 1.75), (1.32, .06, 1.32), mat("cielo_v", (.50, .72, .95), .4, emi=1.3), bisel=0); caja((1.25, 2.05, 1.75), (.05, .05, 1.32), BLA); caja((1.25, 2.05, 1.8), (1.32, .05, .05), BLA)
    for i, (x, zz, w, h) in enumerate(((-1.45, 1.95, .5, .66), (-.75, 1.80, .4, .5), (-1.2, 1.25, .62, .42))): caja((x, 2.13, zz), (w + .06, .04, h + .06), NEG); caja((x, 2.105, zz), (w, .02, h), PAR[i * 2], bisel=0); caja((x, 2.09, zz - h * .22), (w * .8, .012, h * .3), PAR[(i * 2 + 1) % 6], bisel=0)
def escritorio(x=0, y=0, w=1.7, d=.8, alto=.74):
    mad = mtex("madera", "madera", (2.3, 1.9, 1.5)); caja((x, y, alto - .025), (w, d, .05), mad, bisel=.012); [caja((x + a * (w / 2 - .07), y + b * (d / 2 - .07), alto / 2 - .025), (.06, .06, alto - .05), NEG) for a in (-1, 1) for b in (-1, 1)]
def silla(x, y, yaw=0, col=(.12, .13, .15)):
    g = grupo("silla", (x, y, 0)); g.rotation_euler.z = R(yaw); m = mat("silla", col, .8, bump=.3, esc=90); q = [caja((0, 0, .43), (.46, .46, .07), m, bisel=.03), caja((0, .24, .76), (.44, .06, .5), m, bisel=.03), cil((0, 0, .22), .03, .36, MET)] + [caja((.13 * math.cos(a), .13 * math.sin(a), .05), (.28, .05, .04), NEG, rot=a) for a in np.linspace(0, 5.02, 5)]; [setattr(o, "parent", g) for o in q]; return g
def lampara(x, y, z): cil((x, y, z + .015), .09, .03, NEG); cil((x, y, z + .22), .012, .42, NEG); cil((x, y, z + .46), .13, .17, mat("pantalla_l", (.80, .55, .25), .6, emi=.7), r2=.07); luz_punto((x, y, z + .34), 9, .05, (1, .72, .42))
def planta(x, y, z, e=1.): cil((x, y, z + .07 * e), .07 * e, .14 * e, mat("maceta", (.52, .22, .12), .8), r2=.09 * e); copa("planta", [((x, y, z + .26 * e), .13 * e), ((x + .04 * e, y, z + .36 * e), .10 * e)], 3500 / e, .06 * e, (.08, .24, .07), False)
def taza(x, y, z): cil((x, y, z + .045), .036, .09, ROJ); cil((x, y, z + .092), .031, .004, mat("cafe", (.05, .02, .01), .3), bisel=False)
# 4 ── el cómic
@toma(8.62, 11.42)
def T04():
    cuarto(); escritorio(0, -.05); silla(0, .62, 0); f = fotografo(); lampara(-.66, .12, .74); planta(.68, .15, .74); taza(.45, -.18, .74); g = portada(grupo("comic"), .30); interior(b=.6); luz_area((1.4, -2.2, 2.6), (0, .2, 1.1), 70, 1.6, (1, .93, .84)); luz_area((1.2, 1.7, 2.2), (0, .4, 1.1), 40, 1.0, (.75, .87, 1)); [caja((-.35 + i * .02, -.2, .745 + i * .006), (.21, .28, .006), PAP, rot=.2 * i, bisel=0) for i in range(3)]
    al = lambda s: K(s, (8.62, .12), (9.0, .06), (9.62, 1, "p"))
    def comic(s): k = al(s); c = V((0, -.03, .76)).lerp(V((0, .02, 1.13)), k); a = 80 * (1 - k) + 4 * k; return c, a
    def actua(s):
        k = al(s); e = sentado((0, .58, 0), 0, .46, s); e["spin"] = (K(s, (8.62, 14), (9.0, 17), (9.62, 3)), 0, 2 * math.sin(s * 1.6)); e["cab"] = (K(s, (8.62, 22), (9.0, 24), (9.6, 10), (10.3, 4)), K(s, (10, 0), (10.5, 7)), 0); c, a = comic(s); r = Matrix.Rotation(R(-a), 3, "X"); m = {}; md = {}
        for l, g_ in SG.items(): m[l] = ("mundo", c + r @ V((g_ * .185, .055, -.06))); md[l] = (r @ V((-g_ * .75, -.35, .35)), r @ V((g_ * .2, .25, -1)), "mundo")
        return {"foto": dict(e, manos=m, mdir=md, polo={"L": (.8, .6, -.7), "R": (-.8, .6, -.7)}, mano={"L": "rel", "R": "rel"}, camara=False, tira=False)}
    def extra(s, fr, c): p, a = comic(s); poner(g, fr, c, p, (R(-a), 0, 0))
    def cam(s): u = su((s - 8.62) / 2.8); return lente(V((.42 - .34 * u, -1.72 + .52 * u, 1.38 - .10 * u)) + vivo(s, 1, .003), V((0, .12, 1.10 + .04 * u)), 30, None, 3.2)
    return {"foto": f}, actua, cam, extra
@toma(11.42, 16.42)
def T05():
    escritorio(0, 0, 2.6, 1.9, .74); g = portada(grupo("comic", (0, .05, .748)), .42); g.rotation_euler = (R(-90), 0, R(-5)); interior(b=.75); luz_area((-1.7, .5, 1.7), (0, 0, .74), 20, .7, (1, .90, .78)); [caja((.47 + i * .015, .34 - i * .02, .745 + i * .004), (.21, .28, .004), PAP, rot=.5 + .2 * i, bisel=0) for i in range(3)]; taza(-.38, .42, .74); planta(.50, .52, .74, 1.2)
    for i in range(3): caja((-.40 + .02 * i, -.42 + .03 * i, .745 + i * .003), (.15, .18, .003), BLA, rot=-.4 + .5 * i, bisel=0); caja((-.40 + .02 * i, -.41 + .03 * i, .747 + i * .003), (.12, .12, .002), PAR[i], rot=-.4 + .5 * i, bisel=0)
    m = mat("flashq", (1, 1, 1), .4); q = [o.copy() for o in piezas_camara(m)]; cg = grupo("camq", (-.42, -.16, .80)); cg.rotation_euler = (R(-90), 0, R(28))
    for o in q: COL.objects.link(o); o.vertex_groups.clear(); o.data.transform(Matrix.Translation((0, -YCAM, -ZCAM - .02))); o.parent = cg
    N = []
    for t, x, y, rz, tt, w in (("PETER DAVID", -.03, -.345, 4, 13.92, .40), ("BOB McLEOD", .05, -.475, -3, 15.10, .40)):
        n = grupo("nota", (x, y, .76)); a = [caja((0, 0, 0), (.47, .105, .004), mat("nota_" + t[:3], ((.86, .72, .20), (.36, .66, .62))[t[0] == "B"], .7), bisel=0), texto(t, .05, (0, 0, .0032), TIN, 0, w, incl=0, extr=0)]; [setattr(o, "parent", n) for o in a]; N.append((n, tt, x, y, rz))
    def extra(s, fr, c):
        for n, tt, x, y, rz in N: k = lim((s - tt) / .22); poner(n, fr, c, (x + .5 * (1 - sale(k)), y - 1.0 * (1 - sale(k)), .752 + .10 * (1 - k)), (0, 0, R(rz + 25 * (1 - sale(k)))))
    def cam(s): u = K(s, (11.42, 0), (13.3, .42), (16.42, 1)); return lente(V((-.20 + .28 * u, -.62 - .12 * u, 1.80 + .22 * u)) + vivo(s, 1, .002), V((.02 * u, .05 - .16 * u, .74)), 31.5 - 2.5 * u, None, 4.0, -5 + 8 * u)
    return {}, lambda s: {}, cam, extra
# 6 ── no hay nada alto
@toma(16.42, 20.72)
def T06():
    barrio(xmin=-20, xmax=16, panel=False, ciudad=False); f = fotografo(); p = V((.55, 0, 0))
    def actua(s):
        cy = K(s, (16.42, 0), (16.9, 4), (17.15, 44), (17.75, 40), (18.1, -48), (18.75, -44), (19.05, 0)); cyr = K(s - .09, (16.42, 0), (16.9, 0), (17.2, 44), (17.75, 40), (18.15, -48), (18.75, -44), (19.1, 0)); en = K(s, (19.15, 0), (19.32, -.35), (19.55, 1.12), (19.75, 1), (20.3, 1), (20.6, .55)); dip = K(s, (16.5, 0), (16.72, .03), (17.0, 0), (19.1, 0), (19.28, .03), (19.55, 0))
        e = de_pie(p, 22, s); e["pos"].z -= dip; e["pos"] += V((.018 * math.sin(R(cyr)), 0, 0)); e["spin"] = (K(s, (16.5, 0), (17.0, -6), (18.8, -5), (19.2, 3), (19.6, -2)), 0, cyr * .32); e["cab"] = (K(s, (16.42, -4), (16.72, 6), (17.05, -22), (18.75, -20), (19.1, 5)), 9 * max(0, en) * .8, cy); e["hombros"] = .038 * en; vis_ = V((-.085, -.155, S["c"] + S["n"] + .155)); kv = K(s, (16.62, 0), (16.98, 1), (18.78, 1), (19.08, 0)); mn, md, po = {}, {}, {}
        for l, g in SG.items():
            alz = V((g * (S["sx"] + .27), -.20, S["sz"] - .20)); b = REPO(g).lerp(alz, max(0, en)); 
            if l == "R" and kv > 0: b = REPO(g).lerp(vis_, kv) + V((-.10 * math.sin(math.pi * kv), -.08 * math.sin(math.pi * kv), 0)); 
            mn[l] = ("pecho", b)
            if en > .3: md[l] = (V((g * .8, -.55, .25)), V((g * .3, .9, .1)), "pecho"); po[l] = V((g * .3, .7, -1))
        if kv > .55: md["R"] = (V((1, -.25, .12)), V((0, .3, -1)), "pecho"); po["R"] = V((-1, .2, -.4))
        return {"foto": dict(e, manos=mn, mdir=md, polo=po)}
    def cam(s): u = K(s, (16.42, 0), (19.0, .55), (19.5, 1), (20.72, 1.15)); return lente(V((1.40 - .20 * u, -3.15 + .62 * u, 1.16 + .10 * u)) + vivo(s, 2), V((.52, 0, 1.27 + .06 * u)), 33, None, 2.8)
    return {"foto": f}, actua, cam, None
# 7 ── sobre el buzón
def buzon():
    g = grupo("buzon", (3.6, 1.75, 0)); q = [caja((0, 0, .5), (.13, .13, 1.0), BLA), caja((0, 0, 1.14), (.34, .58, .32), PUE[1], bisel=.07, seg=4), caja((.18, .12, 1.22), (.02, .05, .2), ROJ), caja((0, -.292, 1.14), (.2, .01, .03), NEG)]; [setattr(o, "parent", g) for o in q]; return g
@toma(20.72, 24.92, piso=None)
def T07():
    barrio(xmin=-20, xmax=22, panel=False, ciudad=False, valla=False); f = fotografo(); b = buzon(); T = 1.30; FA = 24.40; L, fl = foco_flash((3.5, 1.2, 2.9), 120); FL = 22.62
    inc = lambda s: K(s, (20.7, 2), (21.3, -3), (22.0, 3), (22.9, -4), (23.4, 6), (23.8, -8), (24.15, 11), (24.4, 13), (24.75, 24))
    def actua(s):
        a = R(inc(s)); w = K(s, (20.72, .8), (21.6, .35), (22.7, .3), (23.4, 1), (24.4, 2.2)); o = lambda x, y, z: V((3.6, 1.75, 0)) + Matrix.Rotation(a, 3, "Y") @ V((x, y, z)); ba = 13 * w * math.sin(s * 5.2); hip = S["hip"] - .16 - .05 * w
        if s < FA:
            e = de_pie((0, 0, 0), 6, s); e["pos"] = o(-.55 * math.sin(a) * hip, 0, T + hip); e["roll"] = -inc(s) * .8 + ba * .35; e["spin"] = (6, -ba * .6, 5 * math.sin(s * 3)); e["pies"] = {l: (o(g * .095, -.02 + g * .07, T + PIE), 0, 6 + g * 16) for l, g in SG.items()}; e["rodilla"] = V((0, -1, 0)); e["cab"] = (K(s, (21, 6), (21.6, -4), (23.2, 0), (23.8, 26)), ba * .5, K(s, (21, 20), (21.8, 0), (23.2, 0)))
            e["manos"] = {l: ("pecho", V((g * (S["sx"] + LARGO * .86), -.06, S["sz"] - .06 + g * .16 * w * math.sin(s * 5.2 + .7)))) for l, g in SG.items()}; e["polo"] = {l: V((g * .1, .6, -1)) for l, g in SG.items()}; k = K(s, (21.75, 0), (22.25, 1), (22.95, 1), (23.25, 0)); e = apunta(e, k); e["flash"] = flash(s, FL); return {"foto": e}
        t = s - FA; e = actua(FA - .001)["foto"]; d = V((.55 * t, -.25 * t, -.5 * 9.8 * t * t - .2 * t)); e["pos"] = e["pos"] + d; e["roll"] += 95 * t; bl = su(t / .16); e["pitch"] = -40 * t; e["cab"] = tuple(x * (1 - bl) + y * bl for x, y in zip(e["cab"], (-14, 0, 0))); e["flash"] = 0; m0 = e["manos"]
        e["pies"] = {l: (e["pies"][l][0] + d + V((g * .10 * min(1, t * 5), -.35 * min(1, t * 4), .30 * min(1, t * 4))), 35, 6 + g * 16) for l, g in SG.items()}; e["manos"] = {l: ("pecho", V(m0[l][1]).lerp(V((g * .40, -.10, .45 + .12 * math.sin(s * 22 + g))), bl)) for l, g in SG.items()}; return {"foto": e}
    def extra(s, fr, c): fl(s, FL, fr, c); poner(b, fr, c, None, (0, R(inc(s)), 0))
    def cam(s): u = K(s, (20.72, 0), (23, 1), (24.4, 1.4)); return lente(V((2.75 + .25 * u, -2.55 + .3 * u, .78 + .12 * u)) + vivo(s, 3), V((3.56, 1.6, 1.72 + .05 * u - .55 * cae((s - 24.45) / .45))), 26, None, 3.5, K(s, (23, 0), (24.4, 4)))
    return {"foto": f}, actua, cam, extra
@toma(24.92, 26.22)
def T08():
    barrio(xmin=-20, xmax=22, panel=False, ciudad=False, valla=False); f = fotografo(); b = buzon(); b.rotation_euler = (0, R(26), 0); H = hojas_sueltas(16)
    def actua(s):
        a = camina(s, 24.4, (3.35, .95, 0), 26, 1.25, .44, 1.25); k = K(s, (24.92, 0), (25.35, 1)); a["pos"].z -= .10 * (1 - k); a["spin"] = (a["spin"][0] + 16 * (1 - k), 0, a["spin"][2]); a["cab"] = (a["cab"][0] + 14 * (1 - k) - 6 * k, 0, a["cab"][2]); q = K(s, (24.92, 1), (25.4, 0)); a["manos"]["R"] = ("pecho", a["manos"]["R"][1].lerp(V((-.02, -.17, .02 + .05 * math.sin(s * 24))), q)); return {"foto": a}
    def extra(s, fr, c):
        for i, (o, r, u) in enumerate(H): t = max(0, s - 24.8 - u[0] * .2); poner(o, fr, c, (3.6 + r[0] * .7 + r[1] * .5 * t, 1.5 + r[2] * .5, max(.03, .5 + u[1] * .9 - 1.0 * t)), (r[3] * 3 + t * 4, r[4] * 3 + t * 3, r[5] * 3))
    def cam(s): u = su((s - 24.92) / 1.3); return lente(V((4.15 + .2 * u, -2.75 - .35 * u, .95)) + vivo(s, 4), V((3.72 + .25 * u, .6, 1.02)), 27, None, 3.5)
    return {"foto": f}, actua, cam, extra
# 9 ── la rama
CR, RO = 29.17, 29.43; SU = RO + .53
def rama_z(s): return .05 * math.sin((s - 26.2) * 3.3) + .03 + K(s, (CR, 0), (CR + .07, .16, "o"), (RO, .21))
@toma(26.22, 30.95)
def T09():
    barrio(xmin=-8, xmax=22, panel=False, ciudad=False, valla=False); f = fotografo(); FI, RT, AS = arbol_chiste(); H = hojas_sueltas(44); pasto(GX - 1.6, GX + 1.4, 2.0, 5.4, 60000, .085); XR = TX + .62; tor = S["a"] + S["b"] + S["sz"]; alc = LARGO * .985 + S["ha"] * .45
    def cuelga(s):
        yaw = 8; fz = K(s, (CR, 1), (RO, .25)); am = K(s, (26.22, 11), (27.4, 19), (28.9, 20)); an = am * math.sin((s - 26.22) * 2.5 + .5) * fz; an2 = am * math.sin((s - .16 - 26.22) * 2.5 + .5) * fz; G = V((GX, TY, BR_Z - rama_z(s))); P0 = G - rot(-an, 0, yaw) @ V((0, 0, alc * .97 + tor)); su_ = K(s, (27.5, 0), (27.75, .10), (28.0, 0))
        e = dict(pos=P0 + V((0, 0, su_ * .5)), yaw=yaw, pitch=-an * .9 - 4, roll=1.5 * math.sin(s * 2.1), spin=(an * .35, 0, 3 * math.sin(s * 2.5)), cab=(K(s, (26.22, -24), (27.0, -8), (CR, -4), (CR + .10, -36, "o")), 0, K(s, (26.22, -10), (27.2, 18), (28.4, -8), (CR, 0), (CR + .1, 14))), rodilla=rot(0, 0, yaw) @ V((0, -1, 0)), manos={}, mdir={}, polo={}, pies={}, mano={"L": "puno", "R": "puno"})
        for l, g in SG.items():
            e["manos"][l] = ("mundo", G + V((g * .21, 0, -.055))); e["mdir"][l] = ((0, -.10, 1), (g, 0, 0), "mundo"); e["polo"][l] = (g, .25, 0); fr_ = 6.6 if s < CR else 17; a2 = -an2 * 1.5 + 13 * math.sin(s * fr_ + (0 if l == "L" else 2.7)) * (1 if s < CR else 1.5)
            e["pies"][l] = (P0 + rot(a2 - 6, 0, yaw) @ V((g * (S["hx"] + .02), .10, -PIERNA * .95)), 38, yaw)
        return e
    EF = cuelga(RO); fin = EF["pos"]; PF = EF["pies"]
    def actua(s):
        if s < RO: return {"foto": cuelga(s)}
        yaw = 8; zs = .125; t = (s - RO) / (SU - RO); q = s - SU; zz = fin.z + (zs - fin.z) * t * t if t < 1 else zs + .09 * abs(math.sin(q * 11.5)) * math.exp(-q * 7.5); Rl = rot(0, 0, yaw)
        pit = K(s, (RO, 4), (SU, -26, "c"), (SU + .30, -85, "c"), (SU + .42, -78, "o"), (SU + .60, -86)); P0 = V((fin.x, K(s, (RO, fin.y), (SU, fin.y - .05), (SU + .33, fin.y - .16)), zz)); e = dict(pos=P0, yaw=yaw, pitch=pit, roll=0, spin=(K(s, (RO, -8), (SU, 10), (SU + .07, 38, "o"), (SU + .33, 0)), 0, 0), cab=(K(s, (RO, -34), (SU, -6), (SU + .10, 34, "o"), (SU + .38, -4), (SU + .5, 3)), 0, K(s, (SU + .4, 0), (SU + .8, -14))), rodilla=Rl @ V((0, -.35, 1)), polo={"L": (.7, .5, -.3), "R": (-.7, .5, -.3)}, manos={}, pies={})
        for l, g in SG.items():
            d = .04 if l == "L" else 0; arr = V((g * .24, -.10, S["sz"] + LARGO * .9)); sue = V((g * (S["sx"] + LARGO * .72), -.03, S["sz"] + LARGO * .40)); e["manos"][l] = ("pecho", K(s, (RO, arr), (SU + .03 + d, V((g * .44, -.24, .28))), (SU + .40 + d, sue)))
            aire = P0 + Rl @ V((g * (S["hx"] + .10), -PIERNA * .45, -PIERNA * .72)); sent = P0 + Rl @ V((g * (S["hx"] + .10), -PIERNA * .86, PIE + .02 - P0.z)); alto = P0 + Rl @ V((g * (S["hx"] + .13), -PIERNA * .55, PIERNA * .72)); fi = P0 + Rl @ V((g * (S["hx"] + .16), -PIERNA * (.93 if l == "L" else .72), PIE + .02 - P0.z))
            e["pies"][l] = (K(s, (RO, V(PF[l][0]) + V((0, 0, P0.z - fin.z))), (RO + .22, aire), (SU, sent), (SU + .20 + d, alto), (SU + .52 + d, fi, "c")), K(s, (RO, 38), (SU, -50), (SU + .52, -75 if l == "L" else -8)), yaw + g * 18)
        return {"foto": e}
    def extra(s, fr, c):
        z = rama_z(s); a = math.atan2(z, GX - TX); av = a if s <= RO else .5 * a * math.exp(-(s - RO) * 5) * math.cos((s - RO) * 17); poner(FI, fr, c, None, (0, av, 0)); poner(AS, fr, c, None, (0, av, 0)); AS.hide_render = s < RO; c and AS.keyframe_insert("hide_render", frame=fr); dx = XR - TX
        if s <= RO: poner(RT, fr, c, (TX + dx * math.cos(a), TY, BR_Z - dx * math.sin(a)), (0, a * 1.15, 0))
        else: g = min(1, max(0, s - RO - .12) / .60); z0 = BR_Z - .09; bo = .05 * abs(math.sin((s - RO - .72) * 14)) * math.exp(-(s - RO - .72) * 7) if g >= 1 else 0; poner(RT, fr, c, (XR - .02, TY - .80 * g, z0 + (.09 - z0) * g * g + bo), (.5 * g, .16 - .32 * g, -.28 * g))
        for i, (o, r, u) in enumerate(H): t = s - CR - u[0] * .75; p = V((GX + r[0] + .12 * math.sin(t * 5 + r[4] * 6), TY + r[1] * .7, max(.05, 2.9 + r[2] * .4 - max(0, t) * 1.05 * (1 + .3 * r[3])) if t > 0 else -5)); poner(o, fr, c, p, (r[2] * .5 + .5 * math.sin(t * 4.3 + r[3] * 5), r[4] * .4 + .5 * math.cos(t * 3.8), r[5] * 3 + t * 1.5))
    def cam(s):
        t = su((s - RO) / .55); u = su((s - 26.22) / 2.9); q = V((GX - .95 + .22 * u, TY - 4.55 + .35 * u, .60 + .06 * u)); m = V((GX - .16, TY, 1.84 - .06 * u - .98 * t)); return lente(q + vivo(s, 5) + V((0, 0, golpe(s, SU, .055))), m, 25, 4.3, 4.0, golpe(s, SU, 1.0))
    return {"foto": f}, actua, cam, extra
@toma(30.95, 32.55)
def T10():
    barrio(xmin=2, xmax=16, panel=False, ciudad=False, valla=False, hierba=.3); f = fotografo(); FI, RT, AS = arbol_chiste(); FI.rotation_euler = (0, 0, 0); poner(RT, 1, False, (GX + .62, TY + .55, .05), (.3, -.02, -1.4)); H = hojas_sueltas(46); pasto(GX - 1.4, GX + 1.4, 2.2, 5.6, 150000, .075); FL = 31.72; L, fl = foco_flash((GX, TY - .4, 1.4))
    def actua(s):
        zs = .125; P0 = V((GX, TY - .55, zs)); r = math.sin(s * 2.6); k = K(s, (31.05, 0), (31.55, 1)); e = dict(pos=P0, yaw=0, pitch=-88, roll=0, spin=(-2 + .5 * r, 0, 0), cab=(K(s, (30.95, 0), (31.3, 10), (31.6, 6)), K(s, (31.8, 0), (32.2, 7)), K(s, (30.95, 20), (31.15, 22), (31.5, 0))), rodilla=V((0, -.3, 1)), polo={"L": (1, .5, -.3), "R": (-1, .5, -.3)}, tira=False,
            pies={l: (P0 + V((g * (S["hx"] + .16), -PIERNA * (.95 if l == "L" else .74), PIE + .02 - zs)), -78 if l == "L" else 0, g * 20) for l, g in SG.items()}, manos={l: ("pecho", V((g * (S["sx"] + LARGO * .72), -.03, S["sz"] + LARGO * .36))) for l, g in SG.items()}); e = apunta(e, k)
        en = lambda P: mundo(P["_c"] + P["_Rc"] @ V((.02, -.145, .10)), P["_c"] + P["_Rc"] @ V((.02, -.145, 0)), P["_Rc"] @ V((0, -1, 0))); m = e.get("cam", (None, 0))[1]; e["cam"] = (lambda P: en(P) if m == 0 else mezcla_(en(P), cam_manos(P), m), 1); e["flash"] = flash(s, FL); return {"foto": e}
    def extra(s, fr, c):
        fl(s, FL, fr, c)
        for i, (o, r, u) in enumerate(H):
            t = s - 30.95 + u[1] * 1.6; p = V((GX + r[0] * .85, TY - .3 + r[1] * 1.15, .07)); e = 7 * i
            if i % 3 == 0: p.z = max(.07, 1.35 - t * .6); e = t * 30; p.x += .1 * math.sin(t * 4 + r[4] * 6)
            if p.z < .35 and abs(p.x - GX) < .32 and TY - 1.4 < p.y < TY + .6: p.x += .46 * (1 if r[0] > 0 else -1)
            poner(o, fr, c, p, (r[2] * .5 + .5 * math.sin(e / 7 + r[3] * 5), r[4] * .4 + .5 * math.cos(e / 8), r[5] * 3 + e * .05))
    def cam(s): u = su((s - 30.95) / 1.6); yc = TY - .13; q = V((GX + .06, yc - .55, 2.66 - .34 * u)); return lente(q + vivo(s, 6, .004), V((GX, yc + .04, .15)), 27, q.z - .3, 3.2, -4 + 5 * u)
    return {"foto": f}, actua, cam, extra
def mezcla_(a, b, t): q = a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix().to_4x4(); q.translation = a.translation.lerp(b.translation, t); return q
