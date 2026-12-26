from guion3d_b import *
COLE = dict(arriba=(.62, .55, .44), abajo=(.05, .06, .09), tipo="camisa", pelo=("mono", (.05, .03, .02)), piel=(.66, .50, .40), manos=("rel", "puno", "indice", "palma"))
def oficina():
    mu = mat("muro_of", (.60, .62, .58), .9, bump=.12, esc=30); suelo(-6, 6, -6, 4, -.05, 0, mtex("piso_madera", "piso_madera", (1.1, .95, .8)), "piso"); caja((0, 3.2, 1.6), (12, .1, 3.4), mu, bisel=0); caja((-4.2, 0, 1.6), (.1, 8, 3.4), mu, bisel=0)
    for x in (-2.6, -.4, 1.8):
        caja((x, 3.13, 1.75), (1.8, .08, 1.7), BLA); caja((x, 3.10, 1.75), (1.64, .06, 1.54), mat("cielo_v", (.50, .72, .95), .4, emi=1.3), bisel=0); caja((x, 3.05, 1.75), (.05, .05, 1.54), BLA)
        for i in range(3): caja((x - .5 + i * .5, 3.065, 1.22 + .1 * i), (.34, .01, .5 + .2 * i), mat("lejos", (.32, .46, .60), .9), bisel=0)
def monitor(x, y, z, rz=0, col=(.10, .32, .42)):
    g = grupo("mon", (x, y, z)); g.rotation_euler.z = R(rz); q = [caja((0, 0, .30), (.54, .03, .33), NEG, bisel=.012), caja((0, -.017, .30), (.50, .004, .29), mat("pant%s" % str(col), col, .3, emi=.8), bisel=0), caja((0, .03, .08), (.05, .03, .16), NEG), caja((0, .02, .008), (.22, .16, .016), NEG)] + [caja((-.12, -.020, .38 - i * .035), (.18 - .03 * (i % 3), .002, .012), BLA, bisel=0) for i in range(5)] + [caja((.13, -.020, .30), (.15, .002, .15), AMA, bisel=0)]; [setattr(o, "parent", g) for o in q]; return g
def luces_of(): interior(b=.75); luz_area((-.4, 2.8, 2.4), (0, .2, .8), 110, 2.4, (.80, .90, 1)); luz_area((2.2, -2.4, 2.8), (0, 0, 1), 90, 1.8, (1, .92, .82))
# 20 ── primer día
@toma(63.25, 67.95)
def T20():
    oficina(); luces_of(); escritorio(0, 0, 1.7, .8); silla(.0, .62); monitor(-.42, .16, .74, -14); caja((.02, -.08, .752), (.42, .15, .02), NEG, bisel=.006); planta(.72, .24, .74, .9)
    for x, y in ((-2.4, 1.7), (2.3, 1.6)): escritorio(x, y, 1.5, .75); silla(x, y + .6); monitor(x, y + .1, .74, 0, (.35, .30, .16))
    f = fotografo(); a = Actor("colega", COLE); b2 = 0 and Actor("otro", dict(arriba=(.16, .22, .40), abajo=(.05, .06, .07), tipo="camisa", pelo=("corto", (.06, .04, .03)))); cj = grupo("carton"); ca = mat("carton", (.46, .30, .16), .9, bump=.2, esc=60); q = [caja((0, 0, .13), (.40, .30, .26), ca, bisel=.006), cil((.10, .02, .34), .035, .2, ROJ), caja((-.09, 0, .30), (.14, .03, .18), PAP)]; [setattr(o, "parent", cj) for o in q]; TS = 65.05
    def actua(s):
        e = sentado((0, .60, 0), 0, .46, s); en = K(s, (63.25, 1), (64.05, .25), (64.45, 0)); e["pos"] += V((.0, .10 * en, .33 * su(en))); e["pitch"] = -3 + 16 * math.sin(math.pi * lim(en)); de = K(s, (64.35, 0), (64.75, 1)); no = K(s, (66.98, 0), (67.15, 1), (67.95, 1))
        e["cab"] = (K(s, (63.25, 12), (64.4, 18), (65.0, 6), (65.35, 10), (66.3, 8), (67.0, 20)), K(s, (65.4, 0), (65.7, 12), (66.4, 12), (66.7, -8)), K(s, (64.4, 0), (65.0, 24), (66.6, 24), (67.0, 0)) + 13 * math.sin((s - 66.98) * 13) * no * math.exp(-(s - 66.98) * 2.2)); e["spin"] = (K(s, (63.25, 6), (65, 6), (66.9, 8), (67.4, 14)), 0, K(s, (64.4, 0), (65.0, 8), (67, 0))); mn, md, mm = {}, {}, {}
        for l, g in SG.items():
            caj = V((g * .235, .02 + .22 * en, .90 + .30 * en)); te = V((g * .11, -.02, .815 + .012 * abs(math.sin(s * 11 + g)) * (65.0 < s < 66.8))); ca_ = V((g * .10, .335, 1.33)); w = caj.lerp(te, de); 
            if no > 0: w = w.lerp(ca_, no)
            mn[l] = ("mundo", w); md[l] = ((-g * .1, -1, -.1), (g * .2, 0, 1), "mundo") if de > .5 and no < .4 else ((0, -.4, 1) if no >= .4 else (-g * .3, -.9, 0), (g, 0, .0), "mundo")
        A = {"foto": dict(e, manos=mn, mdir=md, polo={"L": (.7, .5, -.7), "R": (-.7, .5, -.7)})}
        c = camina(s, 63.0, (-3.5, 1.0, 0), 90, .95, .54) if s < 66.2 else de_pie((-.42, 1.0, 0), 45, s); c["cab"] = (6, 0, 0); 
        if s >= 66.2: k = su((s - 66.2) / .5); z_ = camina(66.2, 63.0, (-3.5, 1.0, 0), 90, .95, .54); c["pos"] = z_["pos"].lerp(c["pos"], k); c["yaw"] = 90 - 45 * k; c["pies"] = {l: (z_["pies"][l][0].lerp(c["pies"][l][0], k), z_["pies"][l][1] * (1 - k), c["pies"][l][2]) for l in "LR"}; c["cab"] = (14 * k, 6 * k, 0); c["manos"] = {l: ("pecho", V(z_["manos"][l][1]).lerp(c["manos"][l][1], k)) for l in "LR"}
        A["colega"] = c; return A
    def extra(s, fr, c): en = K(s, (63.25, 1), (64.05, .25), (64.45, 0)); d2 = K(s, (64.5, 0), (64.9, 1)); poner(cj, fr, c, V((0, -.06 + .24 * en, .745 + .34 * en)).lerp(V((.38, -.10, .745)), d2), (0, 0, .25 * d2))
    def cam(s): u = su((s - 63.25) / 4.3); return lente(V((.85 - .55 * u, -2.75 + 1.0 * u, 1.42 - .06 * u)) + vivo(s, 16, .004), V((-.02, .45, .98 + .12 * u)), 27 + 2 * u, None, 3.2)
    return {"foto": f, "colega": a}, actua, cam, extra
# 21 ── pregunta, anota y pide ayuda
@toma(67.95, 71.45)
def T21():
    oficina(); luces_of(); escritorio(0, 0, 1.7, .8); silla(0, .52); monitor(-.62, .20, .74, -24); planta(.74, .24, .74, .9); f = fotografo(); a = Actor("colega", COLE); li = grupo("libreta", (.02, -.02, .75)); q = [caja((0, 0, 0), (.25, .32, .018), ROJ, bisel=.004), caja((0, 0, .010), (.236, .306, .008), BLA, bisel=0)]; [setattr(o, "parent", li) for o in q]; li.rotation_euler.z = R(8); RG = []
    for i in range(7): o = caja((-.10, .115 - i * .036, .0148), (.2, .006, .0012), TIN, bisel=0); o.data.transform(Matrix.Translation((.1, 0, 0))); o.parent = li; RG.append((o, 69.22 + i * .20))
    lap = grupo("lapiz"); q = [cil((0, 0, .07), .0055, .13, AMA, n=8), cil((0, 0, -.003), .0055, .018, PAP, r2=.0055, n=8)]; [setattr(o, "parent", lap) for o in q]
    def punta(s): i = lim((s - 69.22) / .20, 0, 6.99); r = i % 1; r = r / .72 if r < .72 else 1 - su((r - .72) / .28); p = V((-.10 + .20 * r, .115 - int(i) * .036, .018)); return V((.02, -.02, .75)) + Matrix.Rotation(R(8), 3, "Z") @ p + V((0, 0, .004 * math.sin(s * 60)))
    def actua(s):
        e = sentado((0, .47, 0), 0, .46, s); pr = K(s, (68.15, 0), (68.45, 1, "p"), (68.95, 1), (69.18, 0)); es = K(s, (68.95, 0), (69.22, 1), (70.70, 1), (70.9, 1)); e["spin"] = (K(s, (68, 5), (68.5, 1), (69.2, 17), (70.6, 17), (70.9, 13)), 0, 10 * pr); e["cab"] = (K(s, (68, 6), (68.4, -8), (69.0, 20), (70.2, 22), (70.45, 6), (70.9, 18), (71.2, 26), (71.42, 14)), 4 * pr, K(s, (68, 0), (68.4, 34), (69.0, 2), (70.2, 0), (70.45, 30), (70.85, 4))); p = punta(s); mn = {"L": ("mundo", V((.20, .02, .815))), "R": ("pecho", V((-.24, -.16, .52)))}; lj = p + V((-.045, .085, .085)); rr = (lambda P: P["_c"] + P["_Rc"] @ V((-.24, -.17, .50)))(huesos(dict(e, manos=mn))); ba = V((-.16, .06, .82)); w = ba.lerp(rr, max(0, pr)).lerp(lj, es); mn["R"] = ("mundo", w); md = {"L": ((-.35, -1, -.05), (.2, 0, 1), "mundo")}; mm = {"L": "rel"}
        if pr > .4: md["R"] = ((.02, -.1, 1), (-1, 0, 0), "mundo"); mm["R"] = "indice"
        elif es > .3: md["R"] = ((.35, -.85, -.45), (.3, .5, -.8), "mundo"); mm["R"] = "puno"
        else: md["R"] = ((.3, -1, -.05), (-.2, 0, 1), "mundo"); mm["R"] = "rel"
        A = {"foto": dict(e, manos=mn, mdir=md, mano=mm, polo={"L": (.8, .4, -.5), "R": (-.8, .4, -.5)})}
        k = K(s, (69.7, 0), (70.35, 1)); c = de_pie((.66, .66, 0), -28, s); c["pos"] += V((.10 * (1 - k), .06 * (1 - k), -.02 * k)); c["pitch"] = 30 * k; c["spin"] = (18 * k, 0, 0); c["cab"] = (12 * k, 0, K(s, (70.3, -8), (70.7, 0))); in_ = K(s, (70.05, 0), (70.6, 1)); r0 = (lambda P: P["_c"] + P["_Rc"] @ REPO(-1))(huesos(c)); c["manos"]["R"] = ("mundo", r0.lerp(V((.12, .135, .80 + .012 * math.sin(s * 18) * (s > 70.6))), in_)); c["manos"]["L"] = ("mundo", (lambda P: P["_c"] + P["_Rc"] @ REPO(1))(huesos(c)).lerp(V((.64, .14, .80)), k)); c["mano"] = {"R": "indice" if in_ > .3 else "rel", "L": "rel"}; 
        if in_ > .3: c["mdir"] = {"R": ((-.45, -.85, -.35), (.3, .1, .9), "mundo")}
        A["colega"] = c; return A
    def extra(s, fr, c):
        for o, t in RG: o.scale = (max(.001, lim((s - t) / .19)), 1, 1); c and o.keyframe_insert("scale", frame=fr)
        es = K(s, (68.95, 0), (69.22, 1)); p = V((.17, .02, .757)).lerp(punta(s), es); poner(lap, fr, c, p, (R(-90) * (1 - es) + R(-32) * es, 0, R(40) * (1 - es) + R(32) * es))
    def cam(s): u = K(s, (67.95, 0), (68.9, .15), (69.5, 1), (71.45, 1.15)); return lente(V((-.72 + .22 * u, -1.45 + .32 * u, 1.55 + .12 * u)) + vivo(s, 17, .003), V((.09 + .05 * u, .30 - .12 * u, 1.14 - .13 * u)), 26, None, 2.8)
    return {"foto": f, "colega": a}, actua, cam, extra
# 22 ── llega en el camión
@toma(71.45, 75.6, piso=None)
def T22():
    barrio("atardecer_calido", (-.50, .80), 4.4, panel=False, ciudad=False, valla=False, xmin=-26, xmax=30, hierba=.8, brillo=1.35); c_ = camion(); f = fotografo(); w = Actor("basurero", BASU); ez = .56 - .14; XF = 5.6; mv = lambda s: K(s, (70.9, XF - 11), (73.05, XF, "o")); pl = cascara(); SA = 73.35; CAI = 73.78; luz_area((XF - 6.5, 4.6, 2.8), (XF - 3.6, CY + 1.2, 1), 160, 2.4, (1, .86, .70))
    def actua(s):
        x = mv(s); bo = .012 * math.sin(s * 12) * (s < 73); e = de_pie((x - 3.44, CY + .55, 0), 90, s, piso=ez); e["pies"] = {l: (V((x - 3.42, CY + .55 + g * .12, ez + PIE)), 0, 90 + g * 10) for l, g in SG.items()}; e["yaw"] = 90; e["rodilla"] = V((1, 0, 0)); e["pos"] = V((x - 3.52, CY + .55, ez + S["hip"] - .06 + bo)); e["pitch"] = 4 + K(s, (72.0, 0), (72.8, 8), (73.2, 0)); ba = V((x - 3.34, CY + 1.02, 1.74)); e["manos"]["L"] = ("mundo", ba); e["mano"] = {"L": "puno", "R": "rel"}; e["mdir"] = {"L": ((1, 0, 0), (0, 0, 1), "mundo")}; e["spin"] = (0, 0, K(s, (71.6, -10), (72.4, -30), (73.2, -34))); e["cab"] = (-4, 0, K(s, (71.6, -20), (72.2, -48), (73.3, -40)))
        if s > SA:
            u = lim((s - SA) / (CAI - SA)); A = dict(e); D = V((XF - 4.15, CY + 2.15, 0)); B = de_pie(D, 178, s, piso=0); t = s - CAI; ab = aplasta(t, .26, 5.5); p0 = V((XF - 3.52, CY + .55, ez + S["hip"] - .06)); e = dict(B); e["pos"] = p0.lerp(B["pos"], u); e["pos"].z = p0.z + (B["pos"].z - p0.z) * u + .22 * 4 * u * (1 - u) * .7 - ab; e["yaw"] = 90 + 88 * su(u); e["pitch"] = 10 * math.sin(math.pi * u) + 60 * ab; e["cab"] = (-4 + 30 * ab, 0, 0); e["pies"] = {}
            for l, g in SG.items(): a0 = V((XF - 3.42, CY + .55 + g * .12, ez + PIE)); b0 = B["pies"][l]; r = a0.lerp(b0[0], u); r.z += .20 * math.sin(math.pi * u); e["pies"][l] = (r, 28 * math.sin(math.pi * u), 90 + (b0[2] - 90) * su(u))
            e["manos"] = {l: ("pecho", V((g * .40, -.16, .14)).lerp(REPO(g), su((s - SA - .25) / .6)) if l == "L" else REPO(g).lerp(V((g * .40, -.16, .14)), math.sin(math.pi * lim((s - SA) / .85)) ** 2)) for l, g in SG.items()}; e["mano"] = {"L": "rel", "R": "rel"}; e["mdir"] = {}; h1 = (lambda P: P["_c"] + P["_Rc"] @ V(e["manos"]["L"][1]))(huesos(e)); kb = su((s - SA) / .30); e["manos"]["L"] = ("mundo", ba.lerp(h1, kb)) if kb < 1 else e["manos"]["L"]
            if s > 74.25:   # sigue a pie
                k = su((s - 74.25) / .35); c = camina(s, 74.25 - .15, (D.x, D.y, 0), 178, 1.15, .48, 1, 0); 
                for l in "LR": q0 = e["pies"][l]; c["pies"][l] = (q0[0].lerp(c["pies"][l][0], k), c["pies"][l][1] * k, c["pies"][l][2]); c["manos"][l] = ("pecho", e["manos"][l][1].lerp(c["manos"][l][1], k))
                c["pos"] = e["pos"].lerp(c["pos"], k); e = c; e["cab"] = (K(s, (74.3, -4), (74.8, -12)), 0, 0)
        b = de_pie((x - 3.44, CY - .50, 0), -90, s, piso=ez); b["pies"] = {l: (V((x - 3.42, CY - .5 + g * .12 * (1), ez + PIE)), 0, 90) for l, g in (("L", 1), ("R", -1))}; b["yaw"] = 90; b["rodilla"] = V((1, 0, 0)); b["pos"] = V((x - 3.52, CY - .5, ez + S["hip"] - .06 + bo)); b["manos"]["R"] = ("mundo", V((x - 3.34, CY - 1.02, 1.74))); b["mano"] = {"R": "puno", "L": "rel"}; b["mdir"] = {"R": ((1, 0, 0), (0, 0, -1), "mundo")}; ad = K(s, (74.3, 0), (74.85, 1)); b["spin"] = (0, 0, 45 * ad); b["cab"] = (0, 0, 40 * ad); b["manos"]["L"] = ("pecho", REPO(1).lerp(V((.34, -.24, .46 + .03 * math.sin(s * 15))), ad)); 
        if ad > .4: b["mdir"]["L"] = palma("L", (.25 * math.sin(s * 15), 0, 1), (0, -1, 0)); b["mano"]["L"] = "palma"
        return {"foto": e, "basurero": b}
    def extra(s, fr, c):
        x = mv(s); poner(c_["g"], fr, c, (x, CY, -.14 + .012 * math.sin(s * 12) * (s < 73))); [poner(r, fr, c, None, (0, x / .5, 0)) for r in c_["ruedas"]]; T = huesos(actua(s)["foto"])["cabeza"]; tq = 74.62; to = T.translation + T.to_3x3() @ V((0, .262, 0)); q_ = (T.to_3x3() @ Matrix.Rotation(R(-90), 3, "X")).to_euler()
        if s < tq: poner(pl, fr, c, to, q_)
        else: T0 = huesos(actua(tq)["foto"])["cabeza"]; t = s - tq; p = T0.translation + T0.to_3x3() @ V((0, .262, 0)) + V((-.5 * t, -.6 * t, -4.9 * t * t)); p.z = max(p.z, -.11); poner(pl, fr, c, p, (q_.x + 3 * min(t, .6), 2 * min(t, .6), 0))
    def cam(s): u = K(s, (71.45, 0), (73.1, .6), (75.6, 1)); return lente(V((XF - 5.6 + .35 * u, 2.35 + .25 * u, 1.05 + .10 * u)) + vivo(s, 18), V((XF - 3.55 - .62 * u + (mv(s) - XF) * .28, CY + .9 + 1.2 * u, 1.12)), 25, None, 3.8)
    return {"foto": f, "basurero": w}, actua, cam, extra
# 23 ── la foto a ras del suelo
@toma(75.6, 78.45)
def T23():
    barrio("atardecer_calido", (.85, -.50), 4.4, panel=False, ciudad=False, valla=False, xmin=-14, xmax=26, hierba=.6, brillo=1.35); f = fotografo(); pasto(3.0, 6.4, 1.38, 4.6, 90000, .10); L, fl = foco_flash((4.7, 1.85, .7), 150); FL = 77.95; luz_area((3.0, -1.6, 1.9), (4.7, 2.6, .6), 85, 1.6, (1, .84, .66)); FLO_ = []
    for i in range(26): x, y = rng.uniform(3.6, 5.9), rng.uniform(1.5, 2.25); h = rng.uniform(.13, .22); FLO_.append((x, y)); cil((x, y, h / 2), .003, h, mat("tallo", (.12, .25, .05), .7), bisel=False, n=6); cil((x, y, h), .017, .006, mat("polen", (.85, .50, .05), .6), n=10); copa("flor", [((x, y, h), .024)], 26000, .030, (.75, .72, .62) if i % 3 else (.75, .22, .10), False)
    P0 = V((4.7, 2.75, 0))
    def actua(s):
        k = K(s, (75.6, .15), (76.35, 1)); e = de_pie(P0, -4, s); e["pos"].z = S["hip"] * (1 - k) + .43 * k; e["pos"].y += .10 * k; e["pitch"] = 12 * math.sin(math.pi * k) + 13 * k; e["spin"] = (14 * k, 0, 0); a, b = e["pies"]["L"], e["pies"]["R"]; e["pies"] = {"L": (a[0] + V((.05, -.20 * k, 0)), 0, a[2]), "R": (pie_en((b[0].x - .03, b[0].y + .40 * k, PIE), -8, 62 * k), 62 * k, -8)}; e["rodilla"] = {"L": V((.25, -1, .1)), "R": V((-.15, -1, -.35 * k))}; e = apunta(e, K(s, (76.2, 0), (76.85, 1))); e["cab"] = (K(s, (75.6, 10), (76.6, 16), (77.6, 8), (78.2, 0)), K(s, (76.8, 0), (77.3, 6)), 0); e["flash"] = flash(s, FL); return {"foto": e}
    def cam(s): u = su((s - 75.6) / 2.7); return lente(V((4.95 - .30 * u, .35 + .18 * u, .30 - .05 * u)) + vivo(s, 19, .004), V((4.68, 2.6, .86 - .20 * u)), 26 + 3 * u, K(s, (75.6, 2.2), (77, 2.1)), 2.6)
    return {"foto": f}, actua, cam, lambda s, fr, c: fl(s, FL, fr, c)
# 24 ── la pared de fotos
@toma(78.45, 83.2)
def T24():
    mu = mat("muro_f", (.16, .27, .29), .9, bump=.15, esc=30); caja((0, 1.2, 1.6), (9, .1, 4), mu, bisel=0); suelo(-5, 5, -5, 3, -.05, 0, mtex("piso_madera", "piso_madera", (1.1, .95, .8)), "piso"); caja((0, 1.13, .08), (9, .04, .16), BLA); f = fotografo(); interior(b=.5); luz_area((-2.0, -1.6, 2.9), (0, .8, 1.3), 120, 1.4, (1, .90, .76)); luz_area((2.4, -.4, 2.4), (.2, .8, 1.2), 55, 1.0, (.75, .88, 1)); FO_ = sorted(x for x in os.listdir(os.path.join(AQUI, "fotos")) if x.endswith(".jpg")); pin = mat("chinche", (.75, .08, .05), .3)
    def pola(i, x, z, rz, w=.36):
        g = grupo("pola", (x, 1.135, z)); q = [caja((0, 0, 0), (w, .008, w * 1.2), BLA, bisel=.003), foto((0, -.006, w * .08), w * .88, w * .88, mat_foto("f%d" % i, os.path.join(AQUI, "fotos", FO_[i % len(FO_)])))]; c = cil((0, -.016, w * .56), .012, .02, pin, "Y", n=14); c.parent = g; [setattr(o, "parent", g) for o in q]; g.rotation_euler = (0, R(rz), 0); return g
    for i, (x, z, r) in enumerate(((-1.02, 2.12, -5), (-.52, 2.22, 4), (.0, 2.12, -3), (.52, 2.24, 5), (1.02, 2.10, -4), (-1.05, 1.60, 4), (.98, 1.58, 3), (-1.02, 1.08, -4), (1.04, 1.06, -3), (.50, 1.72, -5))): pola(i, x, z, r)
    nu = pola(10, 0, 0, 0); HX = V((-.50, 1.135, 1.70)); TP = 79.35
    for i in range(24): t = i / 23; x = -1.3 + 2.6 * t; z = 2.60 - .20 * math.sin(math.pi * ((t * 3) % 1)); cil((x, 1.08, z), .016, .03, mat("foquito", (1, .72, .35), .4, emi=9), n=10)
    P0 = V((-.12, .67, 0)); TU = 80.05
    def actua(s):
        gi = K(s, (TU, 0), (TU + .55, 1)); yaw = 172 - 172 * gi if False else K(s, (TU, 168), (TU + .55, 12)); e = de_pie(P0, 168, s); e["yaw"] = yaw; ph = lim((s - TU) / .55); A, B = quieto(P0, 168), quieto(P0, 12); e["pies"] = {}
        for l, a_, b_ in (("L", 0, .6), ("R", .4, 1)): k = su((ph - a_) / (b_ - a_)); r = A[l][0].lerp(B[l][0], k); r.z += .05 * math.sin(math.pi * k); e["pies"][l] = (r, 0, A[l][2] + (B[l][2] - A[l][2]) * k)
        e["rodilla"] = rot(0, 0, yaw) @ V((0, -1, 0)); e["cab"] = (K(s, (78.45, -4), (79.3, -10), (80, -4), (81.0, 0)), 5 * math.sin(s * 1.7) * gi, K(s, (TU - .12, 0), (TU + .18, -30), (TU + .6, 0))); pi_ = K(s, (78.45, .7), (78.9, 1), (79.55, 1), (79.95, 0)); r0 = (lambda P: P["_c"] + P["_Rc"] @ REPO(-1))(huesos(e)); mn = {"L": ("pecho", REPO(1))}; md, mm, po = {}, {}, {}; h = V(HX) + V((.03, -.20 - .10 * (s < 78.9) * (78.9 - s) * 2, -.10)); 
        if pi_ > 0: mn["R"] = ("mundo", r0.lerp(h, pi_)); mm["R"] = "rel"; md["R"] = ((.05, 1, .35), (.9, 0, 0), "mundo") if pi_ > .5 else (V((0, -.2, -1)), V((0, 1, 0)), "pecho")
        else: mn["R"] = ("pecho", REPO(-1))
        q = K(s, (80.55, 0), (80.85, 1, "p"), (81.35, .9), (81.6, 0)); d = K(s, (81.55, 0), (81.85, 1, "p"), (83.0, 1))
        if pi_ <= 0 and (q > 0 or d > 0):
            for l, g in SG.items():
                b = REPO(g).lerp(V((g * .36, -.30, .02)), q)
                if l == "R": b = b.lerp(V((-.20, -.46, .02 + .03 * math.sin((s - 81.8) * 12))), d)
                mn[l] = ("pecho", b)
                if q > .4 and d < .4: md[l] = palma(l, (g * .7, -.65, .1), (0, -.2, 1)); mm[l] = "palma"; po[l] = V((g * .3, .7, -1))
            if d > .4: md["R"] = (V((.1, -.8, -.75)), V((-1, 0, 0)), "pecho"); mm["R"] = "indice"
        return {"foto": dict(e, manos=mn, mdir=md, mano=mm, polo=po)}
    def extra(s, fr, c): k = K(s, (78.45, 0), (78.95, 1)); poner(nu, fr, c, V(HX) + V((.02 * (1 - k), -.16 * (1 - su((s - 78.8) / .4)), -.05 * (1 - k))), (0, R(3 + 6 * (1 - k)), 0))
    def cam(s): u = K(s, (78.45, 0), (79.9, .35), (80.8, 1), (83.2, 1.2)); return lente(V((.62 - .45 * u, -2.0 - .10 * u, 1.62 - .08 * u)) + vivo(s, 20, .004), V((-.10 + .02 * u, .72, 1.58 - .13 * u)), 27 + 2 * u, None, 3.0)
    return {"foto": f}, actua, cam, extra
# 25 ── despedida
@toma(83.2, 88.6)
def T25():
    barrio("atardecer_calido", (.75, -.50), 4.6, panel=True, valla=True, xmin=-50, xmax=14, brillo=1.35); f = fotografo(); p = V((-1.80, -.42, 0))
    def actua(s):
        l_ = K(s, (84.25, 0), (84.44, -.10), (84.80, 1, "p"), (85.3, 1), (85.55, 0)); ab = K(s, (85.5, 0), (85.8, 1, "p"), (86.75, 1), (87.0, 0)); sa = K(s, (86.85, 0), (87.35, 1), (88.6, 1)); e = de_pie(p, 52, s); e["pos"] += V((0, 0, -.018 * math.sin(math.pi * lim((s - 84.3) / .3)))); e["spin"] = (K(s, (83.2, 0), (84.4, -3), (84.75, 4), (86, 5), (87.2, -2)), 0, -8 * max(0, l_) - 5 * sa); e["cab"] = (K(s, (83.2, -6), (83.9, 0), (85.6, 4), (86.6, 8), (87.2, -4)), 7 * max(0, l_) + 7 * sa * math.sin(s * 3), K(s, (83.2, -16), (83.8, 0))); mn, md, mm, po = {}, {}, {}, {}
        for l, g in SG.items():
            b = REPO(g).lerp(V((g * .22, -.33, -.08 + .03 * math.sin((s - 85.7) * 14))), max(0, ab))
            if l == "R": b = b.lerp(V((-.18, -.42, .20)), max(-.15, l_)).lerp(V((-.36 - .05 * math.sin(s * 13), -.20, .50)), max(0, sa))
            mn[l] = ("pecho", b)
            if ab > .4: md[l] = (V((-g * .12, -.45, -1)), V((g, 0, 0)), "pecho"); mm[l] = "indice"; po[l] = V((g, .5, .1))
        if l_ > .3: md["R"] = (V((.55, -.8, 0)), V((0, 0, -1)), "pecho"); mm["R"] = "pulgar"; po["R"] = V((-1, .4, -.8))
        if sa > .3: md["R"] = palma("R", (-.30 * math.sin(s * 13), 0, 1), (0, -1, 0)); mm["R"] = "palma"; po["R"] = V((-1, .2, -.6))
        return {"foto": dict(e, manos=mn, mdir=md, mano=mm, polo=po)}
    def cam(s): u = su((s - 83.2) / 5.0); return lente(V((1.35 - .32 * u, -1.95 + .28 * u, 1.22)) + vivo(s, 21), V((-1.72, -.14, 1.04)), 23.5, None, 3.2)
    return {"foto": f}, actua, cam, None
