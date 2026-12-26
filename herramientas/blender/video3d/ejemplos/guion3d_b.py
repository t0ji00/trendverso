from guion3d import *
CHO = dict(arriba=(.30, .42, .55), abajo=(.03, .035, .05), tipo="camisa", gorra=(.04, .07, .13), manos=("rel", "puno", "palma")); BASU = dict(arriba=(.62, .22, .03), abajo=(.05, .06, .05), tipo="camisa", gorra=(.10, .28, .15), chaleco=(.75, .80, .05), manos=("rel", "puno", "palma"), piel=(.62, .46, .36))
def gente(): return [Actor("p%d" % i, r) for i, r in enumerate((dict(arriba=(.55, .16, .13), abajo=(.08, .08, .10), tipo="camisa", pelo=("largo", (.10, .05, .03))), dict(arriba=(.16, .22, .40), abajo=(.12, .10, .08), gorro=(.50, .30, .06), piel=(.55, .40, .31)), dict(arriba=(.62, .54, .40), abajo=(.05, .07, .13), tipo="camisa", pelo=("corto", (.45, .44, .42))), dict(arriba=(.24, .13, .30), abajo=(.04, .04, .05), pelo=("mono", (.03, .025, .02)), piel=(.66, .50, .40)), dict(arriba=(.10, .33, .36), abajo=(.20, .17, .13), tipo="camisa", gorra=(.35, .06, .05))))]
def cascara():
    g = grupo("cascara"); q = fundir("cas", pz(lambda bm: [[esfera(bm, (r * math.cos(a), r * math.sin(a), .034 - 3.4 * r * r), (.027 - .06 * r, .027 - .06 * r, .009), 2) for r in np.linspace(0, .16, 14)] for a in (.3, 1.9, 3.4, 5.0)] + [tubo(bm, (0, 0, .03), (.012, 0, .085), .015, .010)]), mat("platano", (.86, .62, .06), .5), .005, 2); q.parent = g; return g
# 11 ── el edificio baja hasta el césped
@toma(32.55, 36.30, piso=None)
def T11():
    barrio(xmin=-8, xmax=24, panel=False, ciudad=False, valla=False, hierba=.8); f = fotografo(); C = V((8.2, 3.6, 0)); W = 3.0; g = grupo("torre", C); q = [caja((0, 0, -10), (W, W, 20), ventanas("fach_t", (.42, .43, .45), (.04, .08, .11), 1.0, 1.35, .6, 0, .20), bisel=.02), caja((0, 0, -.02), (W + .16, W + .16, .14), BOR, bisel=.02), caja((0, 0, .055), (W - .1, W - .1, .03), mtex("concreto", "concreto", (.95, .92, .88)))]; [setattr(o, "parent", g) for o in q]
    alto = lambda s: K(s, (32.55, 9.5), (33.0, 9.6), (35.06, .06, "s"), (35.16, .10), (35.30, .06))
    def actua(s):
        z = alto(s) + .07; v = (alto(s + .033) - alto(s - .033)) / .066; ag = K(s, (35.0, 0), (35.10, .22, "o"), (35.5, 0)); le = lim(-v / 7); e = de_pie((C.x, C.y - .55, 0), 4, s, piso=z); e["pos"].z -= ag + .05 * le; e["spin"] = (K(s, (32.55, 5), (33.0, 0), (35.08, 0), (35.16, 20), (35.6, 0)), 0, 0); e["cab"] = (K(s, (32.55, 24), (33.4, 16), (34.6, 20), (35.1, 26), (35.55, 0)), 0, K(s, (32.55, -26), (33.1, 24), (34.0, -14), (35.0, 0))); pu = K(s, (35.36, 0), (35.54, -.10), (35.90, 1, "p"), (36.5, 1)); mn, md, po = {}, {}, {}
        for l, g_ in SG.items():
            b = REPO(g_).lerp(V((g_ * (S["sx"] + LARGO * .72), -.10, .02 + .07 * math.sin(s * 9 + g_))), le + ag * 2.5 if le + ag * 2.5 < 1 else 1)
            if l == "R" and pu != 0: b = REPO(g_).lerp(V((-.10, -.52, .17)), pu)
            mn[l] = ("pecho", b)
        if pu > .6: md["R"] = (V((.06, -1, .02)), V((-1, 0, .2)), "pecho"); po["R"] = V((-1, .3, -.8))
        return {"foto": dict(e, manos=mn, mdir=md, polo=po, mano={"L": "rel", "R": "indice" if pu > .3 else "rel"})}
    def extra(s, fr, c): poner(g, fr, c, (C.x, C.y, alto(s)))
    def cam(s):
        z = alto(max(32.55, s - .10)); u = su((s - 34.6) / 1.3); q = V((C.x + 1.9 - 1.5 * u, C.y - 5.6 + 1.9 * u, z + 1.0 + .75 * (1 - su((s - 32.6) / 2.2)))); m = V((C.x - .02, C.y - .5, z + .95 + .25 * u - .5 * (1 - su((s - 32.6) / 2.2)))); return lente(q + vivo(s, 7) + V((0, 0, golpe(s, 35.06, .05))), m, 25 + 4 * u, None, 4.0)
    return {"foto": f}, actua, cam, extra
# 13 ── salta al autobús (la puerta mira a la acera; el frente a -X)
BY = -2.75
def bus_en(x, xmin=-26, xmax=22, **k): barrio(xmin=xmin, xmax=xmax, panel=False, ciudad=False, valla=False, hierba=.35, **k); b = autobus(); b["g"].location = (x, BY, -.14); b["g"].rotation_euler.z = math.pi; return b
def puertas(b, k, fr, c):
    for h, x, sg in b["puertas"]: poner(h, fr, c, (x + sg * .30 * k, -b["W"] / 2 + .03 - .035 * k, 0))
@toma(36.30, 36.93, piso=None)
def T12(): return salto(lambda s: s - 36.92 + 42.93)
@toma(41.70, 43.05, piso=None)
def T13(): return salto(lambda s: s - 41.70 + 42.93)
def salto(TT):
    b = bus_en(0, hacia=(.45, .85)); f = fotografo(); ch = Actor("chofer", CHO); bx = lambda s: K(s, (41.0, 5.0), (42.35, 0, "o")); px = -b["px"]; zb = b["piso"] - .14
    def actua(s):
        s = TT(s); x = bx(s); T0 = 42.72; T1 = 43.12
        if s < T0: e = camina(s, 41.55, (px + 2.55 - .0, 1.12, 0), -65, 2.0, .30, 1.5, 0, 9); e["cab"] = (-6, 0, -12)
        else:
            t = (s - T0) / (T1 - T0); u = lim(t); A = camina(T0, 41.55, (px + 2.55, 1.12, 0), -65, 2.0, .30, 1.5, 0, 9); B = V((px, BY + 1.02, zb)); e = de_pie(B, 0, s, piso=zb); p0, p1 = A["pos"], e["pos"]; q = p0.lerp(p1, u); q.z += .30 * 4 * u * (1 - u) * .8 - aplasta(s - T1, .12, 8); e["pos"] = q; e["yaw"] = -65 + 65 * su(u); e["pitch"] = 12 * (1 - su(u)); e["cab"] = (-4, 0, 0)
            for l, g in SG.items(): a0, a1 = A["pies"][l], e["pies"][l]; r = a0[0].lerp(a1[0], su(u)); r.z += (.42 if l == "R" else .30) * math.sin(math.pi * u); e["pies"][l] = (r, 25 * math.sin(math.pi * u), -65 + (a1[2] + 65) * su(u)); h = V(A["manos"][l][1]).lerp(REPO(g), su(t)).lerp(V((g * .42, -.22, .22)), math.sin(math.pi * lim(t * .8)) ** 2); e["manos"][l] = ("pecho", h)
        c = sentado((-(b["X"] - .95) + x, BY - .62, 0), 90 + 180, .92 - .14 - .0, s, zb); c["yaw"] = -90; c = sentado((-(b["X"] - .95) + x, BY - .62, 0), -90, .92 - b["piso"], s, zb); c["cab"] = (0, 0, K(s, (42.3, 0), (42.8, -48))); c["manos"] = {l: ("pecho", V((g * .17, -.36, -.04))) for l, g in SG.items()}; return {"foto": e, "chofer": c}
    def extra(s, fr, c):
        s = TT(s); x = bx(s); poner(b["g"], fr, c, (x, BY, -.14)); puertas(b, K(s, (42.2, 0), (42.55, 1)), fr, c); [poner(r, fr, c, None, (0, x / .46, 0)) for r in b["ruedas"]]
    def cam(s): s = TT(s); u = su((s - 41.9) / 1.9); return lente(V((px + 1.15 - 1.0 * u, 3.55 - .75 * u, 1.15)) + vivo(s, 9), V((px + .55 - .5 * u, -1.0, 1.12)), 24, None, 4.)
    return {"foto": f, "chofer": ch}, actua, cam, extra
# 14 ── el chofer cobra
@toma(43.05, 47.55, piso=None)
def T14():
    b = bus_en(0); f = fotografo(); ch = Actor("chofer", CHO); G = gente()[:3]; px = -b["px"]; zb = b["piso"] - .14; luz_area((px, BY, 2.55), (px - .2, BY, 0), 26, 1.2, (1, .95, .88)); X = b["X"]; [setattr(o, "hide_render", True) for o in COL.objects if o.name.startswith("parabrisas")]; luz_area((-7.4, BY + 1.2, 2.6), (px, BY, 1.4), 60, 1.6, (1, .95, .88))
    def actua(s):
        p = (px + .02, BY + .50, zb); e = de_pie(p, -58, s, piso=zb); k1 = K(s, (44.7, 0), (45.0, 1), (45.55, 1), (45.8, .0)); k2 = K(s, (45.75, 0), (46.05, 1), (46.25, 1)); k3 = K(s, (46.2, 0), (46.5, 1, "p")); mn, md, po = {}, {}, {}
        e["cab"] = (K(s, (43.65, 0), (44.7, 0), (45.0, 24), (45.6, 20), (46.0, 26), (46.5, 0)), 8 * k3, K(s, (43.7, 10), (44.2, -14), (44.8, -10), (45.1, 20), (45.8, -20), (46.4, -12))); e["spin"] = (5 * k1 + 4 * k2 * (1 - k3), 0, 9 * math.sin((s - 44.7) * 9) * k1); e["hombros"] = .036 * max(0, k3)
        for l, g in SG.items():
            pat = V((g * .19, -.13, -.19 + .035 * math.sin(s * 26 + g))); bol = V((g * .23, -.08, -.30)); al = V((g * .43, -.22, -.03)); h = REPO(g).lerp(pat, k1).lerp(bol, k2).lerp(al, max(0, k3)); mn[l] = ("pecho", h)
            if k3 > .3: md[l] = palma(l, (g * .8, -.55, .1), (0, -.2, 1)); po[l] = V((g * .3, .7, -1))
        c = sentado((-(X - .95), BY - .62, 0), -90, .92 - b["piso"], s, zb); q = K(s, (43.85, 0), (44.2, 1, "p"), (46.9, 1), (47.2, .6)); c["cab"] = (K(s, (46.4, 0), (46.7, 10)), K(s, (46.9, 0), (47.1, 6), (47.3, -6), (47.5, 4)), K(s, (43.7, -20), (44.1, -52))); c["spin"] = (2, 0, -20); to = K(s, (44.4, 0), (44.5, .05), (44.6, 0), (44.75, .05), (44.85, 0)); c["manos"] = {"L": ("pecho", V((.17, -.36, -.04))), "R": ("pecho", V((-.17, -.36, -.04)).lerp(V((-.34, -.34, .10 + to)), q))}; c["mdir"] = {"R": palma("R", (-.75, -.6, .05), (0, 0, 1))} if q > .4 else {}; c["mano"] = {"R": "palma" if q > .4 else "rel", "L": "puno"}
        R_ = {"foto": dict(e, manos=mn, mdir=md, polo=po, mano={"L": "palma", "R": "palma"} if k3 > .3 else {}), "chofer": c}
        for i, a in enumerate(G): xs = -(-X + .9 + .95 * (4 - i)); q_ = sentado((xs, BY - (.72 if i != 1 else -.72) + .10 * i, 0), -90, .85 - b["piso"], s + i, zb); q_["cab"] = (K(s, (44.3, 4), (44.8 + .2 * i, -2)), 0, K(s, (45.0 + .25 * i, 0), (45.4 + .25 * i, 14 - 12 * i))); R_[a.nom] = q_
        return R_
    def extra(s, fr, c): puertas(b, 1, fr, c)
    def cam(s): u = su((s - 43.05) / 4.4); return lente(V((-7.30 + .45 * u, BY + .26 - .30 * u, 1.92)) + vivo(s, 10, .004), V((-3.2, BY - .05, 1.57)), 27 + 1.5 * u, None, 4.5)
    return dict([("foto", f), ("chofer", ch)] + [(a.nom, a) for a in G]), actua, cam, extra
# 15 ── uno más
@toma(47.55, 51.75, piso=None)
def T15():
    b = bus_en(0, -44, 30); f = fotografo(); G = gente(); zb = b["piso"] - .14; X = b["X"]; SY = 1; mv = lambda s: -5.2 * (s - 47.55) + 9; luz_area((.4, BY, 2.5), (.4, BY, 0), 95, 2.6, (1, .95, .88)); [setattr(o, "hide_render", True) for o in COL.objects if o.name.startswith("barra")]; pp = [(-.72, 3), (.72, 3), (-.72, 2), (.72, 2), (-.72, 1), (.72, 1)]; A = [G[0], f, G[1], G[2], G[3], G[4]]; LU = [o for o in COL.objects if o.type == "LIGHT" and o.data.type == "AREA"]
    def actua(s):
        R_ = {}
        for i, (a, (y, j)) in enumerate(zip(A, pp)):
            bo = .012 * math.sin(s * 11 + j * .8) + .006 * math.sin(s * 23 + i); vi = 2.2 * math.sin(s * 3.1 + .3); e = sentado((-(-X + .9 + .95 * j), BY + y * .92, 0), -90, .85 - b["piso"], s + i * .7, zb); e["pos"].z += bo; e["roll"] = vi; e["spin"] = (4, -vi * .6, 0); e["cab"] = (K(s, (47.6, 14), (48.6, 2)) if a is f else 3 * math.sin(s * .8 + i * 2), vi * .8, (K(s, (48.3, 0), (48.7, 30), (49.4, 26), (49.9, -32), (50.4, -28), (50.8, 0)) if a is f else 14 * math.sin(s * .55 + i * 1.9)))
            if a is f: k = K(s, (50.9, 0), (51.15, 1, "p")); e["manos"]["R"] = ("pecho", e["manos"]["R"][1].lerp(V((-.27, -.36, .14)), k)); e["mano"] = {"L": "rel", "R": "palma" if k > .4 else "rel"}; e["mdir"] = {"R": palma("R", (-.15, -.1, 1), (0, -1, 0))} if k > .4 else {}
            R_[a.nom] = e
        return R_
    L0 = [o.location.copy() for o in LU]
    def extra(s, fr, c):
        x = mv(s); poner(b["g"], fr, c, (x, BY, -.14 + .012 * math.sin(s * 11))); [poner(r, fr, c, None, (0, x / .46, 0)) for r in b["ruedas"]]
        for a in A: poner(a.arm, fr, c, (x, 0, 0))
        for o, l in zip(LU, L0): poner(o, fr, c, l + V((x, 0, 0)))
    def cam(s): u = su((s - 47.6) / 3.3); x = mv(s); fx = -(-X + .9 + .95 * 3); return lente(V((x + fx - 1.35 - .95 * u, BY + .12 - .02 * u, 1.84 + .24 * u)) + vivo(s, 11, .008), V((x + fx + .1 + .6 * u, BY + SY * (.62 - .50 * u), 1.45 - .06 * u)), 24 - 5.5 * u, None, 4.0)
    return {a.nom: a for a in A}, actua, cam, extra
# 16 ── camión de basura
CY = -2.8
@toma(51.75, 53.72, piso=None)
def T16():
    barrio(hacia=(-.75, .55), xmin=-20, xmax=34, panel=False, ciudad=False, valla=False, hierba=.6); c_ = camion(); f = fotografo(); w = Actor("basurero", BASU); mv = lambda s: 6.0 * (s - 51.75); ez = .56 - .14
    def actua(s):
        R_ = {}; bo = .018 * math.sin(s * 12) + .008 * math.sin(s * 27)
        for n, y, la in (("foto", .55, 1), ("basurero", -.55, -1)):
            e = de_pie((-3.44, CY + y, 0), -90 if False else 90, s, piso=ez); e["pies"] = {l: (V((-3.42, CY + y + g * .12, ez + PIE)), 0, 90 + g * 10) for l, g in SG.items()}; e["yaw"] = 90; e["rodilla"] = V((1, 0, 0)); e["pos"] = V((-3.52, CY + y, ez + S["hip"] - .06 + bo)); e["pitch"] = 4; ot = "L" if la < 0 else "R"; ba = V((-3.30, CY + la * 1.02, 1.80 - .14 + .02 * la)); cer = "L" if y > 0 else "R"; le = "R" if cer == "L" else "L"
            e["manos"] = {cer: ("mundo", ba + V((-.04, 0, .06))), le: ("mundo", V((-3.24, CY + y - la * .20, 1.70)))}; e["mdir"] = {cer: ((1, 0, 0), (0, 0, 1 if cer == "L" else -1), "mundo")}; e["mano"] = {cer: "puno", le: "palma"}; e["roll"] = 0; e["cab"] = (0, 0, 0); g = SG[le]
            if n == "foto": sa = K(s, (52.15, 0), (52.8, 1)); e["spin"] = (-6 * sa, 0, SG[le] * -34 * sa); e["cab"] = (-8 * sa, 6 * math.sin(s * 9) * sa, SG[le] * -46 * sa); e["manos"][le] = ("mundo", V((-3.24, CY + y - la * .20, 1.70)).lerp(V((-3.86, CY + y - .18, 1.84 + .06 * math.sin(s * 14))), sa)); e["mdir"][le] = ((-.2, 0, 1), (0, -g, 0), "mundo")
            else: e["cab"] = (0, 0, K(s, (52.3, 0), (52.7, 38), (53.5, 30)))
            R_[n] = e
        return R_
    H = hojas_sueltas(18)
    def extra(s, fr, c):
        x = mv(s); poner(c_["g"], fr, c, (x, CY, -.14 + .018 * math.sin(s * 12))); [poner(r, fr, c, None, (0, x / .5, 0)) for r in c_["ruedas"]]; [poner(a.arm, fr, c, (x, 0, 0)) for a in (f, w)]
        for i, (o, r, u) in enumerate(H): t = (s - 51.6 + u[0] * 1.2) % 1.3; poner(o, fr, c, (x - 3.6 - t * (2.0 + r[0]), CY + r[1] * .9 + .3 * math.sin(t * 5 + i), .25 + u[1] * .9 + .3 * math.sin(t * 6 + r[2] * 3)), (r[3] * 3 + t * 9, r[4] * 3 + t * 7, t * 5))
    def cam(s): u = su((s - 51.75) / 1.95); x = mv(s); return lente(V((x - 7.5 + .5 * u, CY + 1.25 - .55 * u, 1.15 + .15 * u)) + vivo(s, 12, .014), V((x - 3.4, CY + .04, 1.36)), 27, None, 3.4)
    return {"foto": f, "basurero": w}, actua, cam, extra
# 17 ── taxi
@toma(53.72, 54.95, piso=None)
def T17():
    barrio(xmin=-26, xmax=30, panel=False, ciudad=False, valla=False, hierba=.4); t_ = taxi(); f = fotografo(); mv = lambda s: -9.5 + 9.2 * (s - 53.72); TYY = -2.35; 
    def actua(s):
        bo = .012 * math.sin(s * 15); e = de_pie((-.86, TYY + .30, 0), 90, s, piso=-.14); e["pos"] = V((-.86, TYY + .52, .88 + bo)); e["roll"] = 0; e["yaw"] = 128; e["pitch"] = 16; e["spin"] = (6, 0, -18); e["cab"] = (-10, 0, -14); e["pies"] = {l: (V((-.95 + g * .1, TYY - .15, .35)), 40, 120) for l, g in SG.items()}; e["rodilla"] = V((.4, 1, 0)); return {"foto": apunta(e, 1)}
    def extra(s, fr, c): x = mv(s); poner(t_["g"], fr, c, (x, TYY, -.14 + .012 * math.sin(s * 15))); [poner(r, fr, c, None, (0, x / .34, 0)) for r in t_["ruedas"]]; poner(f.arm, fr, c, (x, 0, 0))
    def cam(s): x = mv(s); return lente(V((1.9, 1.5, .92)) + vivo(s, 13), V((x * .92 - .55, TYY + .3, 1.10)), 25, None, 4.)
    return {"foto": f}, actua, cam, extra
# 18 ── la foto atrapa al ladrón
@toma(54.95, 57.0)
def T18():
    barrio(xmin=-24, xmax=18, panel=False, ciudad=False, valla=False, hierba=.6); f = fotografo(); la = Actor("ladron", dict(arriba=(.030, .030, .035), abajo=(.05, .05, .055), zapato=(.10, .10, .11), gorro=(.03, .03, .035), piel=(.60, .57, .53), manos=("rel", "puno", "palma"))); FL = 55.62; L, fl = foco_flash((1.0, -.1, 1.62), 420); bol = grupo("bolsa"); cu = mat("bolsa", (.50, .33, .10), .7, bump=.3, esc=90); q = [fundir("saco", pz(lambda bm: (esfera(bm, (0, 0, -.20), (.17, .13, .17)), esfera(bm, (0, 0, -.05), (.07, .06, .08)), esfera(bm, (0, 0, .03), (.09, .08, .03)))), cu, .012, 4), texto("$", .16, (0, -.137, -.20), TIN, 0, .09)]; [setattr(o, "parent", bol) for o in q]; BR = lambda s: V((-.19, -.24, .10 + .04 * math.sin(s * 26))); P1 = V((-4.15, .15, 0)); T0 = 55.0; V0 = 3.0
    def actua(s):
        e = camina(min(s, FL + .04), T0 - .6, (P1.x - .2, .15, 0), 90, V0, .24, 1.9, 0, 15) if s < FL + .04 else None
        if e is None:
            A = camina(FL + .04, T0 - .6, (P1.x - .2, .15, 0), 90, V0, .24, 1.9, 0, 15); t = s - FL - .04; A["manos"]["R"] = ("pecho", BR(FL + .04)); k = su(t / .28); e = de_pie((A["pos"].x + .34, .15, 0), 90, s); e["pos"] = A["pos"].lerp(e["pos"] + V((0, 0, -.07 * math.exp(-t * 5))), sale(t / .3)); e["pitch"] = 15 * (1 - k) - 7 * math.sin(math.pi * lim(t / .5)); e["cab"] = (-6, 0, 0); e["yaw"] = 90 - 16 * k
            for l, g in SG.items(): r = A["pies"][l][0].lerp(e["pies"][l][0], k); r.z += .06 * math.sin(math.pi * k); e["pies"][l] = (r, A["pies"][l][1] * (1 - k), e["pies"][l][2]); e["manos"][l] = ("pecho", A["manos"][l][1].lerp(V((g * .34, -.20, .52 + .012 * math.sin(s * 40))), su((s - FL - .06) / .42)))
            if t > .2: e["mdir"] = {l: palma(l, (g * .15, -.05, 1), (0, -1, 0)) for l, g in SG.items()}; e["mano"] = {"L": "palma", "R": "palma"}
        else: e["cab"] = (-8, 0, K(s, (55.0, 40), (55.35, 0))); e["manos"]["R"] = ("pecho", BR(s)); e["mano"] = {"L": "puno", "R": "puno"}
        h = de_pie((1.35, -.10, 0), -86, s); h["pos"].z -= .05; h["spin"] = (6, 0, 0); h = apunta(h, K(s, (54.6, .5), (55.1, 1), (56.2, 1), (56.6, .35))); h["cab"] = (K(s, (56.2, 4), (56.6, -6)), 0, 0); h["flash"] = flash(s, FL); return {"foto": h, "ladron": e}
    def mano_l(s): P = huesos(actua(s)["ladron"]); return P["_wR"] + (P["manoR"].to_3x3() @ V((0, .08, 0)))
    M0 = mano_l(FL + .10)
    def extra(s, fr, c):
        fl(s, FL, fr, c)
        if s < FL + .10: poner(bol, fr, c, mano_l(s), (0, .25 * math.sin(s * 26), R(90)))
        else: t = s - FL - .10; z = M0.z - 4.9 * t * t; pi_ = .37; te = math.sqrt((M0.z - pi_) / 4.9); z = z if t < te else pi_ + .07 * abs(math.sin((t - te) * 14)) * math.exp(-(t - te) * 8); poner(bol, fr, c, (M0.x + .5 * min(t, te), M0.y - .10 * min(t, te), z), (.25 * lim(t / te), .3 * lim(t / te), R(90)))
    def cam(s): u = su((s - 54.95) / 2.0); return lente(V((3.85 - .30 * u, 1.05 - .10 * u, 1.50)) + vivo(s, 14), V((0, -.03, 1.13)), 27, 4.0, 4.5)
    return {"foto": f, "ladron": la}, actua, cam, extra
# 19 ── la mano que ayuda
@toma(57.0, 63.25, piso=None)
def T19():
    barrio("atardecer_calido", (-.45, .85), 4.6, panel=False, ciudad=False, valla=False, xmin=-26, xmax=24, hierba=.7, brillo=1.35); c_ = camion(); f = fotografo(); w = Actor("basurero", BASU); ez = .56 - .14; X0 = 3.4; SA = 62.35; mv = lambda s: X0 + .9 * max(0, s - SA) ** 2; luz_area((-3.6, 2.6, 2.6), (-.4, CY + .6, 1.1), 240, 2.2, (1, .84, .66)); pl = cascara()
    F0_ = V((X0 - 4.75, CY + 1.28, -.14)); SI = 61.35
    def actua(s):
        of = K(s, (58.85, 0), (59.55, 1), (61.6, 1), (62.1, 0)); st = 57.0; ll = 58.75
        if s < ll: e = camina(s, 57.0 - .35, (X0 - 6.75, CY + 1.95, 0), 72, .95, .62, .55, -.14 if False else 0, 8); e["cab"] = (22 - 4 * math.sin(s * 5), 0, e["cab"][2])
        A = camina(ll, 57.0 - .35, (X0 - 6.75, CY + 1.95, 0), 72, .95, .62, .55, 0, 8); PP = V((A["pos"].x + .42, A["pos"].y - .06, 0))
        if s >= ll:
            k = su((s - ll) / .5); e = de_pie(PP, 62, s); e["pos"] = A["pos"].lerp(e["pos"], k); e["pitch"] = 8 * (1 - k); e["yaw"] = A["yaw"] + (62 - A["yaw"]) * k
            for l in "LR": r = A["pies"][l][0].lerp(e["pies"][l][0], k); r.z += .04 * math.sin(math.pi * k); e["pies"][l] = (r, A["pies"][l][1] * (1 - k), e["pies"][l][2])
            e["cab"] = (K(s, (ll, 18), (59.2, -12), (59.7, -12), (60.0, 16), (60.35, 14), (60.65, -10)), K(s, (59.3, 0), (59.6, 8), (60.6, 0)), K(s, (59.0, 0), (59.2, 6), (59.75, 6), (60.0, -30), (60.35, -26), (60.65, 4)))
        ma = V((X0 - 4.02, CY + .88, 1.20)); al = K(s, (60.45, 0), (60.95, 1)); hv = {l: e["manos"][l][1] for l in "LR"}
        if al > 0 and s < SI + .9: e["manos"]["R"] = ("mundo", (lambda P: P["_c"] + P["_Rc"] @ REPO(-1))(huesos(e)).lerp(ma + V((-.05, 0, -.05)), al)); e["mano"] = {"R": "puno" if al > .9 else "rel", "L": "rel"}
        if s >= SI:   # sube al estribo
            t = lim((s - SI) / .85); B = de_pie((X0 - 3.44, CY + .55, 0), 90, s, piso=ez); B["pos"] = V((X0 - 3.52, CY + .55, ez + S["hip"] - .06)); a0 = {l: e["pies"][l][0].copy() for l in "LR"}; p0 = e["pos"].copy(); e["pos"] = p0.lerp(B["pos"], su(t)); e["pos"].z = p0.z + (B["pos"].z - p0.z) * su((t - .2) / .7) - .05 * math.sin(math.pi * lim(t / .4)); e["yaw"] = 62 + 28 * su(t); e["pitch"] = 14 * math.sin(math.pi * t) + 4 * t
            for l, g in SG.items(): u = su((t - (.0 if l == "R" else .42)) / .52); de = V((X0 - 3.42, CY + .55 + g * .12, ez + PIE)); r = a0[l].lerp(de, u); r.z = a0[l].z + (de.z - a0[l].z) * su(u * 1.5) + .10 * math.sin(math.pi * u); e["pies"][l] = (r, 30 * math.sin(math.pi * u), 62 + 28 * u)
            e["rodilla"] = V((1, 0, 0)).lerp(V((.5, .8, 0)), 1 - t); ba = V((X0 - 3.34, CY + 1.02, 1.74)); u = su((s - SI - .25) / .5); h0 = (lambda P: P["_c"] + P["_Rc"] @ REPO(1))(huesos(dict(e, manos={l: ("pecho", REPO(g)) for l, g in SG.items()}))); e["manos"]["L"] = ("mundo", h0.lerp(ba, u)); e["mano"] = {"L": "puno" if u > .8 else "rel", "R": "puno"}; e["cab"] = (K(s, (SI, -8), (62.0, 0), (62.5, -8)), 0, K(s, (62.1, 4), (62.45, -44)))
            if u > .8: e["mdir"] = {"L": ((1, 0, 0), (0, 0, 1), "mundo")}
            if s > SI + .9: h1 = (lambda P: P["_c"] + P["_Rc"] @ REPO(-1))(huesos(dict(e, manos={l: ("pecho", REPO(g)) for l, g in SG.items()}))); e["manos"]["R"] = ("mundo", (ma + V((-.05, 0, -.05))).lerp(h1, su((s - SI - .9) / .4))); e["mano"]["R"] = "rel"
        b = de_pie((X0 - 3.44, CY - .45, 0), -90, s, piso=ez); ofb = K(s, (58.7, 0), (59.5, 1), (61.25, 1), (61.8, 0)); y0 = CY - .42 + .74 * ofb; b["yaw"] = -90 - 30 * of if False else K(s, (57, -60), (58.8, -70), (59.3, -112), (61.6, -112), (62.0, -90)); b["pies"] = {l: (V((X0 - 3.40, y0 - g * .13, ez + PIE)), 0, -90 + g * 10) for l, g in SG.items()}; b["pos"] = V((X0 - 3.42 - .10 * of, y0 + .10 * of, ez + S["hip"] - .05 - .10 * of)); b["rodilla"] = V((-1, 0, 0)); b["pitch"] = 16 * of; b["spin"] = (12 * of, 0, 0); b["cab"] = (K(s, (58.7, 0), (59.0, 14), (61.4, 10), (62.0, 0)), K(s, (59.6, 0), (59.8, 9), (60.4, 0)), K(s, (57.0, 20), (58.3, -10), (59.0, 0)))
        P_ = huesos(dict(b, manos={l: ("pecho", REPO(g)) for l, g in SG.items()})); r0 = P_["_c"] + P_["_Rc"] @ REPO(-1); be = .03 * math.sin((s - 59.6) * 9) * (59.6 < s < 60.4); b["manos"] = {"L": ("mundo", V((X0 - 3.26, y0 - .34, 1.52))), "R": ("mundo", r0.lerp(ma + V((.05, -.02, .04 + be)), of))}; b["mano"] = {"L": "rel", "R": "puno" if 60.95 < s < 61.75 else ("palma" if of > .3 else "rel")}
        if .3 < of and not 60.95 < s < 61.75: b["mdir"] = {"R": palma("R", (-1, .45, -.15), (.2, .4, .9), "mundo")}
        return {"foto": e, "basurero": b}
    def extra(s, fr, c):
        x = mv(s); dx = x - X0; poner(c_["g"], fr, c, (x, CY, -.14)); [poner(r, fr, c, None, (0, dx / .5, 0)) for r in c_["ruedas"]]; [poner(a.arm, fr, c, (dx, 0, 0)) for a in (f, w)]; P = huesos(actua(s)["foto"]); T = P["cabeza"]; to = T.translation + T.to_3x3() @ V((0, .262, 0)); TC = 62.02
        if s < TC: k = (TC - s); poner(pl, fr, c, to + V((-.25 * k, -.9 * k, 4.9 * k * .55 - 4.9 * k * k + .0 if k < .55 else -3)), (4 * k, 5 * k, 0))
        else: poner(pl, fr, c, to + V((dx, 0, 0)), T.to_3x3().to_euler().to_quaternion().to_euler() if False else (R(-90) + 0, 0, 0))
        if s >= TC: q_ = T.to_3x3() @ Matrix.Rotation(R(-90), 3, "X"); poner(pl, fr, c, None, q_.to_euler())
    def cam(s): u = su((s - 57.0) / 3.6); v = su((s - 61.0) / 1.6); return lente(V((X0 - 6.3 + 1.3 * u + .35 * v + .6 * (mv(s) - X0), CY + 5.2 - .75 * u - .2 * v, 1.30 + .06 * u)) + vivo(s, 15), V((X0 - 5.35 + 1.15 * u + .45 * v + .7 * (mv(s) - X0), CY + .8, 1.06 + .06 * u + .16 * v)), 25 + 2.5 * u, None, 3.4)
    return {"foto": f, "basurero": w}, actua, cam, extra
