"""Lugares del video. Cada función arma un sitio y devuelve lo que las tomas necesitan."""
from motor import *
from fondos import *
BLA = mat("blanco", (.80, .78, .73), .6); NEG = mat("negro", (.02, .02, .023), .45); VID = mat("vidrio", (.05, .09, .12), .06, .2); BOR = mat("bordillo", (.50, .48, .44), .85, bump=.3, esc=40); CHI = mat("chimenea", (.36, .15, .10), .9, bump=.5, esc=30)
PAP = mat("papel", (.80, .77, .69), .8); TIN = mat("tinta", (.015, .015, .018), .7); AZU = mat("azul", (.055, .10, .14), .4); GOM = mat("goma", (.025, .025, .027), .85); MET = mat("metal", (.45, .46, .48), .35, .85); AMA = mat("amarillo", (.80, .47, .03), .35); ROJ = mat("rojo", (.55, .06, .04), .4)
CRI = mat("cristal", (.55, .68, .72), .05, 0, alfa=.16)
def suelo(x0, x1, y0, y1, z0, z1, m, n): return caja(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), m, n, bisel=0)
PAR = [mat("pared%d" % i, c, .8, bump=.12, esc=25) for i, c in enumerate(((.62, .42, .24), (.36, .47, .50), (.66, .58, .44), (.50, .30, .24), (.42, .50, .38), (.70, .64, .55)))]
PUE = [mat("puerta%d" % i, c, .5) for i, c in enumerate(((.30, .07, .05), (.06, .14, .20), (.10, .20, .12)))]
def casa(x, y, w, d, h, k, s, y_calle=0):
    L = []; a = L.append; m = PAR[k % 6]; tej = [mtex("tejado%d" % i, "techo_tejas", t) for i, t in enumerate(((.95, .62, .5), (.55, .58, .66), (.75, .6, .48)))][k % 3]; ace = mtex("acera", "acera", (1.15, 1.1, 1.0))
    a(caja((x, y, h / 2), (w, d, h), m, bisel=.01)); a(caja((x, y, .12), (w + .12, d + .12, .3), BOR)); g = d * .30; e = .45; z0 = h - .02
    o = obj("tejado", [(-w / 2 - e, -d / 2 - e, z0 - .18), (w / 2 + e, -d / 2 - e, z0 - .18), (w / 2 + e, 0, z0 + g), (-w / 2 - e, 0, z0 + g), (-w / 2 - e, d / 2 + e, z0 - .18), (w / 2 + e, d / 2 + e, z0 - .18)], [(0, 1, 2, 3), (3, 2, 5, 4)], tej); o.location = (x, y, 0); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .14; q.offset = 1; a(o)
    o = obj("hastial", [(-w / 2, -d / 2, h - .01), (-w / 2, d / 2, h - .01), (-w / 2, 0, h + g - .06), (w / 2, -d / 2, h - .01), (w / 2, d / 2, h - .01), (w / 2, 0, h + g - .06)], [(0, 1, 2), (3, 5, 4), (0, 2, 5, 3), (1, 4, 5, 2)], m); o.location = (x, y, 0); a(o)
    a(caja((x, y + s * (d / 2 + e), h - .19), (w + 2 * e, .10, .16), BLA)); a(caja((x + w * .28, y - s * d * .15, h + g * .95), (.6, .6, 1.3), CHI)); yf = y + s * d / 2
    def vent(cx, an, al, zc):
        for c, t, mm, b in (((cx, yf + s * .02, zc), (an + .2, .08, al + .2), BLA, .012), ((cx, yf + s * .05, zc), (an, .05, al), VID, 0), ((cx, yf + s * .08, zc), (.05, .04, al), BLA, 0), ((cx, yf + s * .08, zc + al * .1), (an, .04, .05), BLA, 0), ((cx, yf + s * .1, zc - al / 2 - .13), (an + .34, .2, .08), BLA, .012)): a(caja(c, t, mm, bisel=b))
    px = x + (w * .08 if k % 2 else -w * .10)
    for c, t, mm in (((px, yf + s * .02, 1.22), (1.22, .1, 2.34), BLA), ((px, yf + s * .06, 1.18), (1.0, .08, 2.16), PUE[k % 3]), ((px, yf + s * .55, .13), (1.7, 1.1, .26), ace), ((px, yf + s * .6, 2.62), (2.0, 1.3, .12), BLA), ((px - .85, yf + s * 1.1, 1.4), (.12, .12, 2.36), BLA), ((px + .85, yf + s * 1.1, 1.4), (.12, .12, 2.36), BLA)): a(caja(c, t, mm))
    vent(x - w * .33, 1.5, 1.2, 1.65); vent(x + w * .34, 1.7, 1.2, 1.65); yc = 1.35 if s < 0 else -9.9; a(caja((px, (yf + s * 1.1 + yc) / 2, -.008), (1.1, abs(yf + s * 1.1 - yc), .05), ace)); return junta(L, "casa")
def barrio(ciel="dia_nubes", hacia=(.55, -.80), sol=4.6, panel=True, xmin=-62, xmax=40, valla=True, ciudad=True, hierba=1., brillo=1., detalle=True, libre=((-6, 4.5),), autos=True, cables=True, verde=(.12, .22, .05)):
    ces, asf, ace = mtex("cesped", "cesped", (.26, .46, .13)), mtex("asfalto", "asfalto", (.85, .85, .9)), mtex("acera", "acera", (1.15, 1.1, 1.0))
    suelo(xmin - 30, xmax + 20, -7.6, -1.35, -.3, -.14, asf, "calle"); suelo(xmin - 30, xmax + 20, 1.35, 60, -.3, -.012, ces, "cesped1"); suelo(xmin - 30, xmax + 20, -60, -9.9, -.3, -.012, ces, "cesped2"); L = []
    for i in range(int((xmin - 15 * detalle) / 1.5), int((xmax + 15 * detalle) / 1.5)):
        for y0, y1 in ((-1.15, 1.35), (-9.9, -7.8)): L.append(caja((i * 1.5, (y0 + y1) / 2, -.06), (1.485, y1 - y0, .12), ace, bisel=.012))
    for y in (-1.25, -7.7):
        for i in range(int((xmin - 15 * detalle) / 3), int((xmax + 15 * detalle) / 3)): L.append(caja((i * 3, y, -.07), (2.985, .2, .14), BOR, bisel=.02))
    for i in range(int((xmin - 13 * detalle) / 4), int((xmax + 13 * detalle) / 4)): L.append(caja((i * 4, -4.5, -.138), (2, .11, .008), mat("linea", (.75, .62, .25), .8), bisel=0))
    junta(L, "calle_detalle")
    for i, x in enumerate(range(-62, 40, 12)):
        q = [rng.uniform(-.6, .6), rng.uniform(8.4, 9.6), rng.uniform(2.9, 3.3), rng.uniform(-.6, .6), rng.uniform(8.4, 9.6), rng.uniform(2.9, 3.3)]
        if xmin - 6 <= x <= xmax + 6:
            casa(x + q[0], 13.5, q[1], 7, q[2], i, -1); casa(x + 5 + q[3], -17, q[4], 7, q[5], i + 3, 1)
            if detalle: casa_detalle(x + q[0], 13.5, q[1], 7, q[2], i, -1); casa_detalle(x + 5 + q[3], -17, q[4], 7, q[5], i + 3, 1)
    for x, y, e, b in ((-9, 4.2, .85, (.12, .22, .04)), (-21, 4.4, .95, (.10, .21, .05)), (-34, 4.2, .9, (.13, .2, .04)), (-46, 4.3, .9, (.1, .2, .05)), (-14, -12, .95, (.1, .2, .04)), (-28, -12, .9, (.13, .22, .05)), (-42, -12, 1, (.1, .2, .05)), (19, 6, .95, (.1, .22, .05)), (2, 24, 1.3, (.09, .18, .05)), (12, 25, 1.4, (.1, .2, .05)), (-10, 24, 1.3, (.1, .19, .05)), (8, -12.2, .95, (.11, .2, .04))):
        if xmin <= x <= xmax: arbol(x, y, e, b)
    for x0, x1, y in ((-20, -12.5, 9.3), (-6.5, -2.6, 9.4), (4.2, 7.4, 9.3), (10.6, 15, 9.4), (-33, -26, 9.3)):
        if xmin <= x0 <= xmax: copa("seto", [((x0 + i * .75, y, .42), (.52, .45, .50)) for i in range(int((x1 - x0) / .75) + 1)], 900, .10, (.075, .165, .04))
    if valla: junta([caja((x, 2.15, .42), (.085, .025, .82), BLA, bisel=.008) for x in np.arange(-7.6, 3.4, .16)] + [caja((-2.1, 2.18, zz), (11, .03, .07), BLA) for zz in (.25, .64)], "valla")
    pasto(-14, 4, 1.38, 4, int(45000 * hierba), .10); pasto(5.6, 13, 1.38, 7.5, int(95000 * hierba), .10); pasto(-12, 18, 6, 9.2, int(40000 * hierba), .09)
    if panel: cartel(-2.75, 1.06, 90)
    if ciudad:
        L = []
        for i in range(70):
            y = rng.uniform(-75, 75); h = rng.uniform(14, 34) * (1 + 1.1 * math.exp(-((y + 8) / 24) ** 2)); d = rng.uniform(230, 280); L.append(caja((-d, y, h / 2), (8, rng.uniform(5, 10), h), mat("ciudad%d" % (i % 4), tuple(np.array((.40, .47, .55)) * (1 - (i % 4) * .07)), 1), bisel=0))
        junta(L, "ciudad")
    c = cielo(ciel, hacia, brillo, sol, 27 if "atardecer" in ciel else None)
    if detalle: calle_viva(max(xmin, -62), xmax, libre, autos, cables); lejos(c, ((max(xmin, -40) + min(xmax, 30)) / 2, 0), (max(xmin - 8, -70), min(xmax + 8, 48)), verde)
    return c
def cartel(x, y, rz, l1="SPIDER-MAN", l2="SIN EDIFICIOS"):
    """cartel de calle: el nombre se lee de lejos"""
    g = grupo("cartel", (x, y, 0)); g.rotation_euler.z = R(rz - 90); L = [caja((0, 0, 1.22), (.13, 1.06, 1.72), AZU, bisel=.03), caja((0, 0, .2), (.09, .7, .4), NEG), caja((0, 0, .02), (.35, 1.0, .05), NEG), caja((.068, 0, 1.22), (.012, .94, 1.58), PAP, bisel=.002)]; X = .077
    L += [texto(l1, .1, (X, 0, 1.80), TIN, 90, .86), texto(l2, .06, (X, 0, 1.645), TIN, 90, .66), caja((X - .001, 0, 1.05), (.004, .84, 1.02), mat("noche", (.02, .045, .085), .6), bisel=0)]
    for i, h in enumerate((.34, .52, .42, .70, .50, .62, .30)):
        L.append(caja((X + .001, -.36 + i * .12, .54 + h / 2), (.004, .112, h), mat("edif", (.10, .16, .24), .7), bisel=0))
        for a in range(int(h / .07)):
            for b in (-.028, .028):
                if rng.random() < .55: L.append(caja((X + .0035, -.36 + i * .12 + b, .585 + a * .07), (.003, .026, .034), mat("luz", (.95, .70, .25), .5), bisel=0))
    for o in L: o.parent = g
    return g
TX, TY, GX, BR_Z = 8.0, 4.4, 9.45, 2.72
def arbol_chiste():
    """árbol con una rama que se parte. Devuelve (fija, rota, astillas)"""
    XR = TX + .62; tronco("arbol", [((TX - .1, TY, -.1), .30), ((TX - .05, TY, .35), .22), ((TX, TY, 1.5), .185), ((TX - .02, TY, 2.55), .175), ((TX - .25, TY + .05, 3.5), .13), ((TX - .2, TY, 4.4), .08)])
    for q in ([((TX, TY, 2.9), .11), ((TX - 1.0, TY + .2, 3.6), .07), ((TX - 1.9, TY + .3, 4.1), .04)], [((TX - .1, TY, 3.2), .1), ((TX + .7, TY + .5, 4.0), .06), ((TX + 1.3, TY + .8, 4.6), .035)]): tronco("rama_alta", q)
    copa("copa1", [((TX - 1.6, TY + .2, 4.4), 1.0), ((TX - .3, TY, 4.9), 1.25), ((TX + 1.2, TY + .7, 4.8), 1.05), ((TX + .5, TY - .6, 4.4), .8), ((TX - 1.0, TY - .7, 4.2), .75), ((TX + 2.0, TY + .9, 4.3), .7)], 620, .17, (.12, .23, .04)); COR = bpy.data.materials["corteza"]
    def en(f, n, m, x0): o = fundir(n, pz(f), m, .02, 2); o.data.transform(Matrix.Translation((-x0, -TY, -BR_Z))); o.location = (x0, TY, BR_Z); return o
    fija = en(lambda bm: (tubo(bm, (TX - .02, TY, BR_Z - .16), (TX + .3, TY, BR_Z - .02), .10, .072), tubo(bm, (TX + .3, TY, BR_Z - .02), (XR, TY, BR_Z), .072, .058)), "rama_fija", COR, TX)
    rota = en(lambda bm: (tubo(bm, (XR, TY, BR_Z), (GX, TY, BR_Z), .056, .043), tubo(bm, (GX, TY, BR_Z), (GX + .9, TY, BR_Z + .10), .043, .024), tubo(bm, (GX + .55, TY, BR_Z + .05), (GX + .95, TY - .25, BR_Z + .28), .022, .012)), "rama_rota", COR, XR)
    hr = copa("hojas_rama", [((GX + 1.0, TY, BR_Z + .16), (.42, .34, .28)), ((GX + .98, TY - .28, BR_Z + .34), (.26, .24, .2))], 900, .13, (.13, .25, .045), False); hr.data.transform(Matrix.Translation((-XR, -TY, -BR_Z))); hr.parent = rota
    ast = en(lambda bm: [tubo(bm, (XR - .01, TY + .03 * math.cos(a), BR_Z + .03 * math.sin(a)), (XR + .05 + .05 * random.random(), TY + .038 * math.cos(a), BR_Z + .038 * math.sin(a)), .013, .004) for a in np.linspace(0, 5.6, 9)], "astillas", mat("astilla", (.55, .36, .18), .8), TX)
    return fija, rota, ast
def hojas_sueltas(n):
    H = []
    for i in range(n): o = nube("suelta", [(0, 0, 0)], [(0, 0, 1)], [rng.uniform(.10, .17)], verdes(1, (.17, .27, .045), .4), mat("hoja", (.1, .2, .05), .55, vcol=True), HOJA); H.append((o, rng.uniform(-1, 1, 6), rng.uniform(0, 1, 4)))
    return H
def rueda(x, y, r, a=.24, dentro=1):
    g = grupo("rueda", (x, y, r)); L = [cil((0, 0, 0), r, a, GOM, "Y", 40), cil((0, -dentro * a * .5, 0), r * .58, .03, MET, "Y", 30), cil((0, -dentro * a * .53, 0), r * .16, .04, NEG, "Y", 16)] + [cil((r * .36 * math.cos(q), -dentro * a * .54, r * .36 * math.sin(q)), r * .06, .03, NEG, "Y", 10) for q in np.linspace(0, 5.03, 5)]
    for o in L: o.parent = g
    return g
def autobus(col=(.10, .27, .36), largo=8.6):
    """de costado: el lado de la puerta mira a -Y; el frente a +X. Origen: centro, a ras del suelo"""
    g = grupo("bus"); C = mat("bus", col, .32); F = mat("bus_franja", (.80, .74, .60), .4); INT = mat("bus_int", (.62, .62, .58), .7); PIS = mat("bus_piso", (.16, .17, .18), .8, bump=.2, esc=60); W = 2.4; z0, z1 = .34, 2.95; X = largo / 2; L = []; a = L.append
    a(caja((0, 0, z0 + .04), (largo - .1, W - .06, .08), PIS)); a(caja((0, 0, z1), (largo, W, .14), C, bisel=.06)); a(caja((0, 0, z1 - .085), (largo - .1, W - .1, .02), INT, bisel=0)); PX0, PX1 = X - 1.75, X - .72
    for lado in (-1, 1):
        y = lado * (W / 2 - .03); tr = [(-X, PX0), (PX1, X)] if lado < 0 else [(-X, X)]
        for x0, x1 in tr:
            a(caja(((x0 + x1) / 2, y, (z0 + 1.22) / 2), (x1 - x0, .06, 1.22 - z0), C, bisel=.01)); a(caja(((x0 + x1) / 2, y - lado * .035, .8), (x1 - x0, .012, .8), INT, bisel=0)); a(caja(((x0 + x1) / 2, y + lado * .032, .98), (x1 - x0, .012, .16), F, bisel=0)); a(caja(((x0 + x1) / 2, y, 2.70), (x1 - x0, .06, .42), C, bisel=.01))
        xs = list(np.linspace(-X + .06, PX0 - .04, 6)) + [PX1 + .03, X - .06] if lado < 0 else list(np.linspace(-X + .06, X - .06, 8))
        for x in xs: a(caja((x, y, 1.86), (.10, .06, 1.32), C, bisel=.01))
        for x0, x1 in tr: a(caja(((x0 + x1) / 2, y, 1.86), (x1 - x0 - .05, .012, 1.28), CRI, bisel=0))
    a(caja((X - .03, 0, .82), (.06, W, .96), C, bisel=.02)); a(caja((X - .03, 0, 2.74), (.07, W, .36), C, bisel=.02)); a(caja((X, 0, 1.95), (.012, W - .12, 1.25), CRI, "parabrisas", bisel=0)); a(caja((-X + .03, 0, 1.6), (.06, W, 2.6), C, bisel=.02)); a(caja((X + .01, 0, 2.74), (.02, 1.5, .24), NEG)); a(texto("SCARSDALE", .16, (X + .024, 0, 2.74), mat("led", (1, .55, .08), .5, emi=3), 90, .95))
    for y in (-.85, .85): a(cil((X + .01, y, .72), .11, .04, mat("faro", (1, .95, .8), .2, emi=1.5), "X")); a(caja((X + .02, 0, .42), (.10, W, .2), NEG))
    for x in np.arange(-X + .9, PX0 - .5, .95):   # asientos
        for y in (.72, -.72) if x < PX0 - .8 else (.72,): a(caja((x, y, .80), (.46, .86, .10), mat("asiento", (.10, .20, .32), .8, bump=.3, esc=80), bisel=.04)); a(caja((x - .24, y, 1.18), (.09, .86, .74), mat("asiento", (.10, .20, .32), .8), bisel=.04)); a(caja((x, y, .58), (.10, .1, .4), MET))
    for x in (-2.4, -.6, 1.2): a(cil((x, -.26, 1.64), .018, 2.5, AMA, nom="barra")); 
    for y in (-.3, .3): a(cil((-.8, y, 2.42), .016, 6.2, AMA, "X"))
    a(caja((X - .95, .62, .86), (.5, .55, .12), NEG, bisel=.04)); a(caja((X - 1.22, .62, 1.28), (.10, .55, .8), NEG, bisel=.04)); a(cil((X - .95, .62, .6), .06, .4, MET))   # chofer
    a(caja((X - .28, .35, 1.0), (.42, 1.5, .5), NEG, bisel=.08)); bm = bmesh.new()
    for q in np.linspace(0, 2 * math.pi, 40, False): esfera(bm, (X - .62 + .075 * math.cos(q) * .5, .62 + .21 * math.sin(q), 1.36 + .13 * math.cos(q) * 1.1), .016, 1)
    a(fundir("volante", bm, NEG, .012, 2)); a(caja((X - .72, -.22, 1.12), (.26, .24, 1.05), MET, "cobro", bisel=.03)); a(caja((X - .72, -.22, 1.66), (.20, .20, .06), AMA, bisel=.02)); a(caja((X - .845, -.22, 1.46), (.012, .16, .12), mat("pantalla", (.10, .55, .35), .3, emi=1.2), bisel=0)); a(cil((PX0 + .05, -.95, 1.5), .018, 1.9, AMA))
    for o in L: o.parent = g
    hojas = []
    for i, x in enumerate((PX0 + .26, PX1 - .26)):
        h = grupo("puerta", (x, -W / 2 + .03, 0)); q = [caja((0, 0, 1.5), (.50, .035, 2.2), CRI, bisel=0)] + [caja((dx, 0, 1.5), (.04, .05, 2.24), NEG) for dx in (-.24, .24)] + [caja((0, 0, zz), (.5, .05, .05), NEG) for zz in (.42, 2.6)]
        for o in q: o.parent = h
        h.parent = g; hojas.append((h, x, -1 if i == 0 else 1))
    ru = []
    for x in (-X + 1.9, X - 2.55):
        for y, d in ((-W / 2 + .1, 1), (W / 2 - .1, -1)): r = rueda(x, y, .46, .28, d); r.parent = g; ru.append(r); c = cil((x, y - d * .02, .52), .56, .26, NEG, "Y"); c.parent = g
    return dict(g=g, puertas=hojas, ruedas=ru, X=X, W=W, piso=z0 + .08, px=(PX0 + PX1) / 2)
def camion(col=(.12, .30, .17)):
    """camión de basura: frente a +X, estribo atrás (-X)"""
    g = grupo("camion"); C = mat("camion", col, .35); D = mat("camion_caja", (.62, .60, .54), .5, bump=.1, esc=20); L = []; a = L.append
    a(caja((0, 0, .78), (6.6, .9, .22), NEG)); a(caja((2.55, 0, 1.75), (1.6, 2.2, 1.9), C, bisel=.16, seg=4)); a(caja((3.32, 0, 2.05), (.10, 1.95, .86), VID, bisel=.03)); a(caja((3.36, 0, 1.18), (.08, 1.5, .34), NEG))
    for y in (-1.105, 1.105): a(caja((2.75, y, 2.08), (.86, .03, .72), VID, bisel=.02)); a(caja((2.72, y, 1.45), (.95, .02, .05), NEG, bisel=0)); a(caja((3.2, y * 1.12, 2.1), (.08, .16, .42), NEG, bisel=.02))
    for y in (-.8, .8): a(cil((3.37, y, 1.1), .12, .05, mat("faro", (1, .95, .8), .2, emi=1.5), "X"))
    a(caja((-.35, 0, 2.05), (4.1, 2.3, 2.3), D, bisel=.10, seg=3))
    for x in (-1.9, -.95, 0, .95): a(caja((x, 0, 2.05), (.09, 2.38, 2.34), C, bisel=.02))
    a(caja((-.3, -1.17, 2.55), (2.4, .02, .5), C, bisel=0)); a(texto("LIMPIEZA URBANA", .2, (-.3, -1.185, 2.55), BLA, 0, 2.1)); a(texto("LIMPIEZA URBANA", .2, (-.3, 1.185, 2.55), BLA, 180, 2.1))
    a(caja((-2.75, 0, 1.55), (.9, 2.24, 1.3), C, bisel=.10, seg=3)); a(caja((-2.66, 0, 2.62), (.75, 2.24, 1.0), C, bisel=.14, seg=3)); a(caja((-3.21, 0, 1.62), (.04, 1.9, .9), NEG, bisel=.01)); a(caja((-3.38, 0, .52), (.52, 2.2, .07), MET, "estribo", bisel=.015)); a(caja((-3.2, 0, .74), (.06, 2.1, .4), NEG))
    for y in (-1.02, 1.02): a(cil((-3.30, y, 1.9), .022, 1.0, AMA)); [a(caja((-3.25, y, q), (.12, .04, .04), AMA)) for q in (1.42, 2.38)]
    for y in (-.95, .95): a(caja((-3.22, y * .98, 2.72), (.06, .16, .16), mat("faro_rojo", (.8, .03, .02), .3, emi=1.2)))
    a(cil((2.5, 0, 2.80), .12, .16, mat("sirena", (1, .45, .03), .3, emi=2)))
    for o in L: o.parent = g
    ru = []
    for x in (2.35, -1.05, -2.15):
        for y, d in ((-.98, 1), (.98, -1)): r = rueda(x, y, .50, .32, d); r.parent = g; ru.append(r)
    return dict(g=g, ruedas=ru)
def taxi():
    g = grupo("taxi"); Y = mat("taxi", (.80, .46, .02), .28); L = []; a = L.append
    a(caja((0, 0, .62), (4.5, 1.78, .52), Y, bisel=.17, seg=5)); a(caja((-.25, 0, 1.12), (2.5, 1.56, .66), Y, bisel=.22, seg=5)); a(caja((0, 0, .40), (4.3, 1.7, .16), NEG))
    for y in (-.785, .785):
        for x, w in ((-.92, .82), (.18, .92)): a(caja((x, y, 1.14), (w, .03, .40), VID, bisel=.05))
        for i in range(15):
            for j in range(2):
                if (i + j) % 2: a(caja((-1.75 + i * .24, y * 1.139, .70 + j * .09), (.12, .012, .09), NEG, bisel=0))
    a(caja((1.0, 0, 1.12), (.03, 1.3, .44), VID, bisel=.05)); a(caja((-1.5, 0, 1.12), (.03, 1.3, .42), VID, bisel=.05)); a(caja((-.2, 0, 1.55), (.26, .72, .20), mat("letrero", (1, .92, .7), .4, emi=1.4), bisel=.05)); a(texto("TAXI", .15, (-.2, -.368, 1.55), TIN, 0, None)); a(texto("TAXI", .15, (-.065, 0, 1.55), TIN, 90, .4))
    for y in (-.62, .62): a(cil((2.24, y, .68), .10, .05, mat("faro", (1, .95, .8), .2, emi=1.5), "X")); a(caja((-2.24, y, .70), (.04, .3, .12), mat("faro_rojo", (.8, .03, .02), .3, emi=1.2)))
    for o in L: o.parent = g
    ru = []
    for x in (1.38, -1.38):
        for y, d in ((-.80, 1), (.80, -1)): r = rueda(x, y, .34, .22, d); r.parent = g; ru.append(r); c = cil((x, y * .985, .40), .40, .10, NEG, "Y"); c.parent = g
    return dict(g=g, ruedas=ru)
def azotea():
    """azotea de rascacielos con el nombre en una valla"""
    con = mtex("concreto", "concreto", (.95, .92, .88)); suelo(-6, 6, 0, 12, -40, 0, con, "azotea"); L = []; a = L.append
    for c, t in (((0, .15, .35), (12.4, .34, .7)), ((-6, 6, .35), (.34, 12, .7)), ((6, 6, .35), (.34, 12, .7))): a(caja(c, t, con, bisel=.03))
    a(caja((0, .15, .73), (12.6, .46, .08), BOR, bisel=.02))
    for x, y in ((-3.6, 5.2), (3.9, 7)): a(caja((x, y, .6), (1.6, 1.3, 1.2), MET, bisel=.05)); a(cil((x, y, 1.24), .45, .08, NEG)); [a(caja((x, y - .66, .3 + i * .14), (1.3, .02, .05), NEG, bisel=0)) for i in range(6)]
    mad = mtex("madera", "madera", (.8, .6, .45)); a(cil((3.4, 9.5, 4.1), 1.35, 2.4, mad, n=40)); a(cil((3.4, 9.5, 5.75), 1.5, .95, NEG, r2=.08, n=40)); [a(cil((3.4 + dx, 9.5 + dy, 1.45), .07, 2.9, NEG)) for dx in (-.9, .9) for dy in (-.9, .9)]
    junta(L, "azotea_det"); T = []
    F = [ventanas("fach%d" % i, m, v, w, h) for i, (m, v, w, h) in enumerate((((.36, .27, .21), (.03, .05, .07), 2.2, 2.6), ((.42, .43, .45), (.04, .08, .11), 1.8, 2.8), ((.20, .26, .32), (.05, .10, .14), 2.6, 2.4), ((.50, .43, .34), (.04, .06, .08), 2.0, 3.0)))]
    for i in range(130):
        ang = rng.uniform(0, 2 * math.pi); d = rng.uniform(26, 190); x, y = d * math.cos(ang), 5 + d * math.sin(ang)
        if abs(x) < 16 and -14 < y < 24: continue
        w, dd = rng.uniform(9, 17, 2); top = rng.uniform(-26, 6) + (d > 70) * rng.uniform(0, 34)
        o = caja((round(x), round(y), (top - 60) / 2), (w, dd, top + 60), F[i % 4], "torre", bisel=0)
        if rng.random() < .5: caja((round(x), round(y), top + 1.2), (w * .4, dd * .4, 2.4), F[i % 4], "torre", bisel=0)
    suelo(-400, 400, -400, 400, -61, -60, mtex("asfalto", "asfalto", (.6, .6, .65)), "abajo")
    return cielo("dia_despejado", (.7, -.6), 1.0, 4.4)
def interior(cielo_="estudio", b=.55): return cielo(cielo_, (0, -1), b, 0, camara=False, color_fondo=(.30, .27, .23))
