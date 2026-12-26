"""ESCENARIOS NUEVOS para los videos dibujados con Three.js. Código propio, sin modelos descargados.
Uso en guion.py:  from actuacion import *;  from escenarios import *
Todos se arman alrededor de (0, 0): ahí se actúa, con la cámara en −Y mirando a +Y.

  club(hora)            terraza de un club privado: arcos, piscina, tumbonas, palmeras y campo de golf   dia | atardecer | noche
  entrada_club(hora)    rotonda con fuente, autos, carritos de golf y fachada                             dia | atardecer | noche
  casa_ventanal()       jardín de noche frente a una casa moderna: lo que pasa adentro se ve desde afuera
  salon_gala(hora)      salón con arañas, mesas vestidas, columnas y ventanas en arco                     dia | noche
  despacho(hora)        oficina del jefe: madera, trofeos, butacas y ventana al campo                     dia | noche
  vestidor()            cuarto de empleados: casilleros, uniformes, carrito, avisos y máquina de bebidas
  apartamento(noche)    apartamento pequeño de una pareja joven

Piezas sueltas: palmera seto tumbona sombrilla arcada fuente carrito_golf arana mesa_vestida butaca chimenea trofeo
casillero perchero cama lampara_jardin ventana_arco bandera_golf maquina_bebidas
"""
from actuacion import *
import motor as _M

TAU = 2 * math.pi
_az = lambda n: np.random.default_rng(n)
ESTUCO = lambda: mat("estuco", (.68, .64, .56), .92, bump=.35, esc=22)
CALIDA = lambda k=1.6: mat("calida%d" % int(k * 10), (1, .66, .32), .4, emi=k)
LATON = lambda: mat("laton", (.60, .42, .14), .3, .9)
LINO = lambda: mat("lino", (.70, .67, .60), .95, bump=.4, esc=150)
NOGAL = lambda: mtex("nogal", "madera", (.95, .58, .38))


def _pt(loc, e, r=.08, c=(1, .72, .42), sombra=False):
    """luz de relleno: sin sombra salvo que se pida (cada sombra de punto cuesta seis dibujos)"""
    o = luz_punto(loc, e, r, c); o.data.use_shadow = sombra; return o


def _suave(o):
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); return o


# ───────── exterior: plantas y horizonte
def palmera(x, y, h=6.5, sem=0, piso=0., luz=False):
    """palmera con tronco curvo y hojas con peine; luz=True la ilumina desde el pie"""
    r = _az(sem + 40); inc = r.uniform(-.7, .7, 2); C = lambda u: V((x + inc[0] * u * u, y + inc[1] * u * u, piso + h * u))
    tronco("palma_t", [(C(u), .19 - .07 * u + .015 * (i % 2)) for i, u in enumerate(np.linspace(0, 1, 15))], vox=.045)
    top = C(1); vv, cc = [], []; n = 24
    for i in range(n):
        a = TAU * i / n + r.uniform(-.12, .12); sube = r.uniform(-.25, .95); L = r.uniform(2.1, 2.8); d = np.array((math.cos(a), math.sin(a), 0)); lado = np.array((-math.sin(a), math.cos(a), 0))
        P = lambda t: np.array(top) + d * L * t * (1 - .16 * t) + np.array((0, 0, L * (sube * t - (.62 + .45 * sube) * t * t)))
        col = np.array((.10, .22, .045)) * r.uniform(.7, 1.3) if sube > -.1 else np.array((.30, .22, .08)) * r.uniform(.7, 1.1)
        for t in np.linspace(.07, .985, 30):
            p, q = P(t), P(min(1, t + .034)); w = .62 * math.sin(math.pi * min(.97, t * .88 + .12)) ** .8
            for s in (-1, 1):
                b = p + lado * s * w + d * w * .55 - np.array((0, 0, w * (.30 + .25 * t))); vv += [p, q, b + (q - p) * .22, b]; cc += [col * .7, col * .7, col * 1.35, col * 1.35]
    F = np.arange(len(vv)).reshape(-1, 4); _M.masa("palma_h", np.array(vv), F, np.array(cc), mat("hoja", (.1, .2, .05), .55, vcol=True))
    bm = _M.Masa(); [esfera(bm, top + V((.16 * math.cos(k), .16 * math.sin(k), -.12)), .10, 2) for k in np.linspace(0, 5.2, 6)]; me = bm.malla("cocos"); me.materials.append(mat("coco", (.20, .12, .05), .8)); _M.COL.objects.link(bpy.data.objects.new("cocos", me))
    if luz: cil((x + .5, y - .5, piso + .06), .07, .12, NEG); _pt((x + .45, y - .55, piso + .9), 46, .1, (1, .74, .42))


def seto(x0, x1, y, alto=.9, fondo=.6, col=(.075, .165, .035)):
    """seto recortado, con hojas"""
    w = x1 - x0; caja(((x0 + x1) / 2, y, alto / 2 - .02), (w - .08, fondo - .08, alto - .06), mat("seto_in", (.02, .05, .012), 1), bisel=.05); r = _az(int(abs(x0 * 7 + y * 3)) + 5); A = [(w * alto, 1, -1), (w * alto, 1, 1), (w * fondo, 2, 1), (fondo * alto, 0, -1), (fondo * alto, 0, 1)]; P, N = [], []
    for a, eje, s in A:
        n = int(a * 330); u = r.uniform(-.5, .5, (n, 3)) * (w, fondo, alto); u[:, eje] = s * .5 * (w, fondo, alto)[eje] + r.normal(0, .018, n); q = np.zeros((n, 3)); q[:, eje] = s; P.append(u + ((x0 + x1) / 2, y, alto / 2)); N.append(q + r.normal(0, .45, (n, 3)))
    P = np.concatenate(P); C = verdes(len(P), col) * (.55 + .6 * P[:, 2:3] / alto); return nube("seto", P, np.concatenate(N), .085 * r.uniform(.7, 1.3, len(P)), C, mat("hoja", (.1, .2, .05), .55, vcol=True), _M.HOJA)


def _horizonte(c, noche=False, verde=(.115, .225, .045), cy=0, luces=0):
    """césped que llega a colinas con árboles: cierra el lugar sin casas pegadas"""
    aire = np.array((.03, .045, .10)) if noche else np.clip(np.array((c or {}).get("horizonte", (.6, .7, .8)))[:3], .02, 2); aire = aire if noche else mezc(aire / aire.max(), (.75, .75, .75), .35) * .52; k0 = .30 if noche else 1.; ver = np.array(verde) * k0; n = 140; an = np.linspace(0, TAU, n, False); rs = np.array((.5, 26, 45, 70, 100, 150, 240, 420, 700)); X = (rs[:, None] * np.cos(an)).ravel(); Y = cy + (rs[:, None] * np.sin(an)).ravel(); d = np.repeat(rs, n)
    alt = lambda x, y: np.clip((np.hypot(x, y - cy) - 42) / 60, 0, 1) * (1.6 * np.sin(x * .031 + 1) * np.cos(y * .027) + 1.2)
    C = mezc(ver, aire, 0) * (1 + .16 * np.sin(an * 11 + 1))[None, :, None].repeat(len(rs), 0).reshape(-1, 1); k = np.clip((d - 60) / 500, 0, .85)[:, None]; C = C * (1 - k) + aire * k; I = np.arange(n); F = np.concatenate([np.stack([I + n * j, (I + 1) % n + n * j, (I + 1) % n + n * (j + 1), I + n * (j + 1)], 1) for j in range(len(rs) - 1)])
    _suave(_M.masa("campo", np.c_[X, Y, alt(X, Y) - .16], F, C, mat("lejos", (.2, .3, .2), 1, vcol=True))); r = _az(8)
    for j, (q, h, kk) in enumerate(((190, 15, .22), (300, 34, .45), (440, 62, .68))):
        a = np.linspace(0, TAU, 240, False); hh = np.maximum(h * .2, h * (.55 + .26 * np.sin(a * 3 + j) + .16 * np.sin(a * 7 + 2 * j) + .07 * np.sin(a * 17))); f = ((0, 0), (.10, .45), (.20, .82), (.30, 1.), (.45, .9)); vv = np.concatenate([np.c_[q * (1 + dr) * np.cos(a), cy + q * (1 + dr) * np.sin(a), hh * dz - .5] for dr, dz in f]); cc = np.concatenate([np.repeat(mezc(ver * (.6, .62, .8) * (.75 + .5 * dz), aire, kk)[None], 240, 0) for _, dz in f]); I = np.arange(240)
        _suave(_M.masa("loma%d" % j, vv, np.concatenate([np.stack([I + 240 * s, (I + 1) % 240 + 240 * s, (I + 1) % 240 + 240 * (s + 1), I + 240 * (s + 1)], 1) for s in range(4)]), cc, mat("lejos", (.2, .3, .2), 1, vcol=True))); m = 1500; t = r.uniform(0, TAU, m); e = r.uniform(.02, .30, m); z = np.interp(t, np.r_[a, TAU], np.r_[hh, hh[0]]) * np.interp(e, (0, .1, .2, .3), (0, .45, .82, 1)); arboleda("monte_c%d" % j, np.c_[q * (1 + e) * np.cos(t), cy + q * (1 + e) * np.sin(t), z - .8], r.uniform(2.4, 5, m) * (1 + .35 * j), ver * .62, aire, kk * .85, 1, (.2, .6))
    m = 260; t = r.uniform(0, TAU, m); q = r.uniform(58, 150, m); x, y = q * np.cos(t), cy + q * np.sin(t); arboleda("arboles_c", np.c_[x, y, alt(x, y) - .3], r.uniform(1.8, 3.6, m), ver * .75, aire, .12, 2)
    if luces:      # ventanas y faroles lejanos: puntos cálidos en las lomas
        t = r.uniform(0, TAU, luces); q = r.uniform(120, 235, luces); [caja((a * math.cos(b), cy + a * math.sin(b), float(r.uniform(2, 11))), (.8, .8, .5), CALIDA(3.), "lucecita", bisel=0) for a, b in zip(q, t)]
    return aire


def bandera_golf(x, y, z=0., col=(.60, .05, .04)):
    cil((x, y, z + 1.1), .012, 2.2, BLA); o = obj("bandera", [(x + .5 * u, y + .05 * math.sin(u * 6), z + 2.18 - .34 * v - .06 * u) for v in (0, 1) for u in np.linspace(0, 1, 9)], [(i, i + 1, i + 10, i + 9) for i in range(8)], mat("bandera", col, .8), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .006; cil((x, y, z + .006), 4.2, .012, mat("green", (.16, .34, .07), .95), n=60, bisel=False)


# ───────── exterior: piezas
def arcada(x0, n, paso, radio, z_arco, alto, y, prof=.45, m=None, seg=20):
    """muro con n arcos de medio punto. x0 = borde izquierdo; z_arco = donde arranca la curva"""
    m = m or ESTUCO(); vv, ff = [], []
    def cara(p): i = len(vv); vv.extend(p); ff.append((i, i + 1, i + 2, i + 3))
    for i in range(n):
        a, b = x0 + i * paso, x0 + (i + 1) * paso; c = (a + b) / 2; cara([(a, y, 0), (c - radio, y, 0), (c - radio, y, z_arco), (a, y, z_arco)]); cara([(c + radio, y, 0), (b, y, 0), (b, y, z_arco), (c + radio, y, z_arco)]); cara([(a, y, z_arco), (c - radio, y, z_arco), (c - radio, y, alto), (a, y, alto)]); cara([(c + radio, y, z_arco), (b, y, z_arco), (b, y, alto), (c + radio, y, alto)])
        t = np.linspace(math.pi, 0, seg + 1)
        for p, q in zip(t, t[1:]): x1, x2 = c + radio * math.cos(p), c + radio * math.cos(q); cara([(x1, y, z_arco + radio * math.sin(p)), (x2, y, z_arco + radio * math.sin(q)), (x2, y, alto), (x1, y, alto)])
    o = obj("arcada", vv, ff, m); q = o.modifiers.new("w", "WELD"); q.merge_threshold = .001; q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = prof; q.offset = -1
    L = []; e = paso / 2 - radio      # molduras de los pilares; en las puntas no salen del muro
    for i in range(n + 1): a, b = x0 + i * paso - (e if i else 0) - .05, x0 + i * paso + (e if i < n else 0) + .05; L += [caja(((a + b) / 2, y - .02, z), (b - a, prof * .5, h), BOR) for z, h in ((z_arco - .06, .12), (.14, .28))]
    junta(L, "impostas"); return o


def _tejado(x0, x1, y0, y1, z, alto=1.6, vuelo=.7):
    """tejado de teja a cuatro aguas con alero y canes de madera"""
    t = mtex("teja_club", "techo_tejas", (1.25, .74, .52)); d = (y1 - y0) / 2 + vuelo; a, b, c, e = x0 - vuelo, x1 + vuelo, y0 - vuelo, y1 + vuelo; ym = (y0 + y1) / 2; o = obj("tejado_c", [(a, c, z), (b, c, z), (b, e, z), (a, e, z), (a + d, ym, z + alto), (b - d, ym, z + alto)], [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)], t); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .16
    ma = NOGAL(); junta([caja((x, c + .35, z - .12), (.10, .7, .14), ma, bisel=.01) for x in np.arange(a + .4, b, .8)] + [caja(((a + b) / 2, c + .05, z - .02), (b - a, .10, .16), ma)], "canes")


def tumbona(x, y, g=0., toalla=None):
    ma = NOGAL(); L = [caja((s * .30, 0, .30), (.05, 1.9, .06), ma) for s in (-1, 1)] + [caja((s * .30, d, .15), (.05, .05, .30), ma) for s in (-1, 1) for d in (-.8, .8)] + [caja((0, -.32, .38), (.60, 1.22, .11), LINO(), bisel=.045, seg=4)]
    r = caja((0, .60, .62), (.60, .80, .11), LINO(), bisel=.045, seg=4); r.rotation_euler.x = R(42); c = caja((0, .80, .86), (.40, .22, .10), mat("cojin_c", (.62, .47, .15), .95, bump=.4, esc=140), bisel=.045, seg=4); c.rotation_euler.x = R(42); L += [r, c]
    if toalla: L.append(caja((.02, -.45, .442), (.62, .5, .02), mat("toalla%d" % int(toalla[0] * 99), toalla, 1, bump=.6, esc=200), bisel=.008))
    bpy.context.view_layer.update(); o = junta(L, "tumbona"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def sombrilla(x, y, r=1.45, h=2.55, col=(.66, .52, .20), col2=(.70, .66, .57)):
    a = np.linspace(0, TAU, 9); vv = [(0, 0, h + .02)] + [(r * k * math.cos(t), r * k * math.sin(t), h - .50 * k * k - (.0 if i % 2 == 0 else .03)) for k in (.5, 1) for i, t in enumerate(np.linspace(0, TAU, 16, False))] + [(r * 1.005 * math.cos(t), r * 1.005 * math.sin(t), h - .68) for t in np.linspace(0, TAU, 16, False)]
    A, B = [], []
    for i in range(16): j = (i + 1) % 16; (A if (i // 2) % 2 else B).extend([(0, 1 + i, 1 + j), (1 + i, 17 + i, 17 + j, 1 + j), (17 + i, 33 + i, 33 + j, 17 + j)])
    for F, c in ((A, col), (B, col2)): o = obj("sombrilla", vv, F, mat("lona%d" % int(c[0] * 99 + c[2] * 9), c, .9, bump=.3, esc=120)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .012; o.location = (x, y, 0)
    junta([cil((x, y, h / 2), .022, h, NOGAL()), cil((x, y, .05), .26, .10, BOR), cil((x, y, h + .06), .035, .09, NOGAL())], "sombrilla_p")


def lampara_jardin(x, y, h=.55, luz=7):
    junta([caja((x, y, h / 2), (.09, .09, h), NEG), caja((x, y, h + .03), (.15, .15, .03), NEG)], "farolito"); caja((x, y, h - .06), (.095, .095, .10), CALIDA(3.), "farolito_l", bisel=.004); luz and _pt((x, y - .18, h - .02), luz, .05)


def piscina(x0, x1, y0, y1, noche=False):
    """agua que refleja, borde de piedra, azulejo y escalera"""
    az, bo = mat("azulejo_p", (.10, .36, .42), .3), mtex("borde_p", "marmol", (.95, .90, .80)); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; ag = mat("agua", (.045, .30, .36) if not noche else (.03, .34, .42), .05, 0, bump=.55, esc=1.6)
    if noche: ag.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (.02, .42, .50, 1); ag.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = .55
    ag["agua"] = [.06, 1., 0.]; caja((cx, cy, -.03), (x1 - x0, y1 - y0, .06), ag, "agua", bisel=0); L = []
    for s in np.arange(x0 - .2, x1 + .2, .8): L += [caja((s + .4, y, .045), (.785, .42, .09), bo, bisel=.018) for y in (y0 - .2, y1 + .2)]
    for s in np.arange(y0, y1 - .01, .8): L += [caja((x, min(s + .4, y1 - .3), .045), (.42, .785, .09), bo, bisel=.018) for x in (x0 - .2, x1 + .2)]
    L += [caja((cx, y0 + .02, .0), (x1 - x0, .03, .10), az, bisel=0), caja((cx, y1 - .02, .0), (x1 - x0, .03, .10), az, bisel=0)]; junta(L, "borde_p")
    for s in (-.24, .24): b = [(x1 - 1.4 + s, y1 + dy, z) for dy, z in ((.45, .05), (.42, .75), (.25, .90), (-.05, .84), (-.22, .60), (-.24, -.05))]; fundir("pasamano", pz(lambda bm: [tubo(bm, p, q, .021) for p, q in zip(b, b[1:])]), MET, .010, 3)
    if noche: [_pt((x, cy, .5), 34, .5, (.20, .85, 1)) for x in (cx - (x1 - x0) * .28, cx + (x1 - x0) * .28)]


def fachada_club(y=15., n=9, paso=3.6, noche=False, cx=0.):
    """casa club: dos pisos, arcos, balcones, tejado de teja y torre"""
    W = n * paso; x0 = cx - W / 2; es = ESTUCO(); lz = CALIDA(1.5) if noche else mat("vidrio", (.05, .09, .12), .06, .2); arcada(x0, n, paso, 1.30, 2.05, 4.1, y, m=es); caja((cx, y + 3.2, 2.05), (W, .2, 4.1), mat("fondo_arco", (.52, .40, .26), .9), bisel=0); caja((cx, y + 1.7, 4.02), (W, 3.2, .16), NOGAL(), bisel=0); [caja((cx + s * (W / 2 - .1), y + 1.7, 2.05), (.2, 3.2, 4.1), es, bisel=0) for s in (-1, 1)]; suelo(cx - W / 2, cx + W / 2, y - 1.2, y + 3.2, -.05, .02, mtex("baldosa_c", "baldosa", (1.15, .82, .62)), "porche")
    caja((cx, y + 5.7, 5.7), (W, 10, 3.3), es, bisel=.02); caja((cx, y + .62, 4.18), (W + .2, .5, .22), BOR); L = []
    for i in range(n):
        c = x0 + (i + .5) * paso; _encendida(c, y + 3.02, 1.35, 1.5, 2.6, i) if noche else caja((c, y + 3.06, 1.35), (1.5, .06, 2.6), lz, "puerta_v", bisel=0); L += [caja((c + q, y + 3.0, 1.35), (.07, .06, 2.6), NOGAL()) for q in (-.75, 0, .75)] + [caja((c, y + 3.0, z), (1.5, .05, .06), NOGAL()) for z in (.9, 1.8, 2.64)]
        _encendida(c, y + .635, 5.75, 1.05, 1.75, i + 1) if noche and (i * 7) % 5 != 1 else caja((c, y + .67, 5.75), (1.05, .06, 1.75), lz if (i * 7) % 5 != 1 else mat("vidrio", (.05, .09, .12), .06, .2), "ventana_v", bisel=0); L += [caja((c + q, y + .64, 5.75), (.06, .06, 1.8), BLA) for q in (-.53, 0, .53)] + [caja((c, y + .64, z), (1.12, .06, .06), BLA) for z in (4.87, 5.75, 6.63)] + [caja((c + s * .80, y + .63, 5.75), (.44, .05, 1.8), mat("contraven", (.10, .20, .17), .6)) for s in (-1, 1)] + [caja((c, y + .52, 4.80), (1.3, .26, .08), BOR)]
        if i % 2 == 0:
            L += [caja((c, y + .28, 4.72), (2.3, .75, .10), BOR)] + [cil((c + q, y - .05, 5.18), .012, .85, NEG, n=8, bisel=False) for q in np.linspace(-1.1, 1.1, 14)] + [caja((c, y - .05, 5.62), (2.3, .04, .04), NEG)]; copa("macetero", [((c + q, y - .02, 4.92), (.30, .16, .17)) for q in (-.8, -.3, .3, .8)], 1500, .06, (.12, .24, .06), False); r = _az(i); nube("flor_c", np.c_[r.uniform(c - 1.05, c + 1.05, 90), r.uniform(y - .2, y + .1, 90), r.uniform(4.95, 5.12, 90)], r.normal(0, 1, (90, 3)), r.uniform(.05, .09, 90), np.tile((.62, .10, .22), (90, 1)), mat("petalo", (.6, .1, .2), .7, vcol=True), _M.HOJA)
    for i in range(1, n): x = x0 + i * paso; L += [caja((x, y - .12, 2.55), (.14, .14, .26), NEG)]; caja((x, y - .14, 2.55), (.10, .14, .18), CALIDA(3. if noche else .5), "aplique", bisel=0); noche and i % 2 == 0 and _pt((x, y - .55, 2.6), 42, .1)
    junta(L, "carpinteria"); _tejado(x0, x0 + W, y + .7, y + 10.7, 7.35, 2.7); tx = x0 + W * .80; caja((tx, y + 5, 7.4), (4.2, 4.2, 7.6), es, bisel=.02); arcada(tx - 2.0, 1, 4.0, .95, 9.2, 11.1, y + 2.80, .2, es); caja((tx, y + 2.86, 9.4), (2.0, .04, 2.4), CALIDA(.9) if noche else mat("sombra_t", (.05, .045, .04), .9), bisel=0); _tejado(tx - 2.1, tx + 2.1, y + 2.9, y + 7.1, 11.2, 1.7, .5)
    if noche: [_pt((x, y + 1.6, 2.9), 60, .3) for x in np.linspace(x0 + paso, x0 + W - paso, 3)]


def _cielo_hora(hora, hacia):
    if hora == "noche": return cielo("noche", hacia, 2.6, 0, None, camara=False, color_fondo=(.012, .020, .060))
    return cielo("atardecer_calido", hacia, 1.15, 4.2, 20) if hora == "atardecer" else cielo("dia_nubes", hacia, 1.05, 4.6, 46)


def club(hora="dia", cerca=True):
    """terraza de un club privado. cerca=False quita las plantas de primer plano. Libre para actuar: x −3.2..3.2, y −3..2.4. Piscina en y 3.6..9.4, fachada en y=17"""
    no = hora == "noche"; c = _cielo_hora(hora, (-.72, -.60) if hora == "dia" else (-.62, -.70)); aire = _horizonte(c, no, luces=40 if no else 0)
    suelo(-20, 20, -9, 15.8, -.12, -.005, mtex("terraza", "baldosa", (1.20, 1.0, .80)), "terraza"); piscina(-6.8, 6.8, 3.6, 9.4, no); fachada_club(17, 9, 3.6, no)
    for s in (-1, 1):
        for i, y in enumerate((10.9, 10.9, 10.9)): tumbona(s * (2.0 + 2.0 * i), y, 180, ((.62, .30, .20), None, (.16, .36, .42))[i])
        sombrilla(s * 3.0, 11.3); sombrilla(s * 7.9, 5.4, 1.5); tumbona(s * 7.7, 6.6, 90 * s, (.62, .48, .14)); seto(s * 11.5 - 2.5, s * 11.5 + 2.5, 2.6, .85, .7); seto(s * 12.5 - 3.5, s * 12.5 + 3.5, 13.4, 1.0, .8); palmera(s * 10.2, 8.4, 7.4, 1 + s, luz=no); palmera(s * 14.2, 12.0, 8.6, 5 + s, luz=no); palmera(s * 12.6, 3.9, 6.2, 9 + s)
        mx, my = s * 4.7, .9; junta([cil((mx, my, .73), .48, .035, mtex("borde_p", "marmol", (.95, .90, .80))), cil((mx, my, .37), .035, .70, NEG), cil((mx, my, .02), .27, .03, NEG)], "mesita"); sombrilla(mx, my, 1.35, 2.6)
        for a in (20, 150, 265): butaca_jardin(mx + .92 * math.cos(R(a)), my + .92 * math.sin(R(a)), a - 90)
        cil((mx + .15, my - .12, .82), .033, .13, mat("jugo", (.75, .32, .05), .15), n=16); cil((mx - .16, my + .02, .82), .033, .13, mat("jugo2", (.60, .52, .12), .15), n=16); maceton(s * 3.6, 3.0)
    for s in (-1, 1): palmera(s * 5.3, 13.6, 8.4, 20 + s, luz=no); palmera(s * 3.4, 33, 13, 30 + s)
    p, q = mat("cenefa1", (.14, .30, .30), .6), mat("cenefa2", (.66, .56, .38), .6); junta([caja((0, y, .0), (40, w, .012), m, bisel=0) for y, w, m in ((2.75, .34, p), (2.46, .08, q), (3.04, .08, q))] + [cil((0, 0, .001 * k), r_, .012, m, n=96, bisel=False) for k, (r_, m) in enumerate(((1.75, p), (1.62, q), (1.22, p), (1.15, q)))] + [obj("estrella", [(0, 0, .0125)] + [((1.12 if k % 2 == 0 else .46) * math.sin(TAU * k / 16 + g), (1.12 if k % 2 == 0 else .46) * math.cos(TAU * k / 16 + g), .0125 + dz) for k in range(16)], [(0, 1 + (k + 1) % 16, 1 + k) for k in range(16)], m) for g, dz, m in ((0, 0, p),)] + [cil((0, 0, .008), .24, .012, q, n=48, bisel=False)], "cenefa")
    if cerca: maceton(-1.75, -2.5, 1.15); maceton(2.15, -2.2, 1.0)
    [lampara_jardin(x, y, luz=9 if no and abs(x) < 7 else 0) for x in (-9.2, -4.8, 4.8, 9.2) for y in (2.9, 10.0)]; bandera_golf(-26, 44, .4); bandera_golf(24, 50, .4)
    if no:
        for a, b in (((-9, 3.0, 3.6), (0, 2.6, 3.9)), ((0, 2.6, 3.9), (9, 3.0, 3.6))): guirnalda(a, b, 12, .42, ((1, .70, .34),), .05, 10)
        [cil((x, 2.8, 1.9), .03, 3.8, NEG) for x in (-9, 0.02, 9) if x != .02]; luz_area((-3, -5, 4.2), (0, 0, 1.2), 85, 2.2, (1, .78, .52)); luz_area((5, 3, 6), (0, 0, 1), 60, 4, (.40, .55, 1)); bruma(tuple(aire * 1.1), 30, 330, .8)
    else: luz_area((-3.5, -5, 3.6), (0, 0, 1.2), 70, 3, (1, .92, .80)); bruma(tuple(np.clip(aire * 1.35, 0, 1)), 45, 520, .7)
    return c


def butaca_jardin(x, y, g=0.):
    ma = NOGAL(); L = [caja((0, 0, .42), (.48, .46, .07), LINO(), bisel=.03, seg=4), caja((0, .22, .72), (.46, .05, .42), ma)] + [caja((a * .22, b * .21, .21), (.04, .04, .42), ma) for a in (-1, 1) for b in (-1, 1)] + [caja((a * .25, 0, .62), (.05, .46, .035), ma) for a in (-1, 1)]; o = junta(L, "silla_j"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def maceton(x, y, e=1., piso=0.):
    cil((x, y, piso + .27 * e), .20 * e, .54 * e, mat("barro", (.50, .24, .13), .85, bump=.3, esc=30), r2=.30 * e); copa("boj", [((x, y, piso + .84 * e), .36 * e)], 3600, .042 * e, (.09, .20, .04))


def fuente(x, y, e=1., noche=False):
    p = mtex("borde_p", "marmol", (.95, .90, .80)); ag = mat("agua_f", (.10, .30, .34), .05, bump=.5, esc=3); ag["agua"] = [.09, 1.3, float(e)]; L = [cil((x, y, .05), 2.1 * e, .10, p, n=64), cil((x, y, .62 * e), .22 * e, 1.0 * e, p, r2=.15 * e), cil((x, y, 1.12 * e), .35 * e, .22 * e, p, r2=.95 * e, n=48), cil((x, y, 1.55 * e), .12 * e, .7 * e, p, r2=.08 * e), cil((x, y, 1.92 * e), .16 * e, .14 * e, p, r2=.46 * e, n=40)]; junta(L, "fuente"); bpy.context.view_layer.update()
    n = 72; an = np.linspace(0, TAU, n, False); per = ((1.72, .06), (1.72, .50), (1.68, .56), (1.98, .56), (2.02, .50), (2.02, .06)); o = obj("brocal", [(x + e * r * math.cos(a), y + e * r * math.sin(a), z * e) for r, z in per for a in an], [(i + n * j, (i + 1) % n + n * j, (i + 1) % n + n * (j + 1), i + n * (j + 1)) for j in range(5) for i in range(n)], p); o.modifiers.new("n", "WELD"); cil((x, y, .40 * e), 1.72 * e, .02, ag, n=60, bisel=False); cil((x, y, 1.235 * e), .90 * e, .02, ag, n=48, bisel=False)
    r = _az(3); vv = []; U = np.linspace(0, 1, 9)
    for R0, z0, z1, q in ((.95, 1.24, .42, 170), (.46, 2.0, 1.26, 80)):      # hilos de agua que caen de cada plato, enteros: el motor hace correr las gotas por ellos
        for a in np.linspace(0, TAU, q, False) + r.uniform(-.4, .4, q) * TAU / q:
            f = lambda u: np.array((e * (R0 + .16 * u) * math.cos(a), e * (R0 + .16 * u) * math.sin(a), e * (z0 + (z1 - z0) * u * u))); w = float(r.uniform(.005, .011)) * np.array((-math.sin(a), math.cos(a), 0))
            for u0, u1 in zip(U, U[1:]): vv += [f(u0) - w, f(u0) + w, f(u1) + w, f(u1) - w]
    m = mat("chorro", (.72, .86, .95), .2, emi=.55 if not noche else .9, alfa=.75); m["cae"] = [float(e)]; o = _M.masa("chorro", np.array(vv), np.arange(len(vv)).reshape(-1, 4), np.ones((len(vv), 3)), m); o.location = (x, y, 0); o.visible_shadow = False
    if noche: [_pt((x + 1.2 * math.cos(a), y + 1.2 * math.sin(a), .75), 26, .15, (1, .80, .52)) for a in (3.6, 5.6)]


def carrito_golf(x, y, g=0., col=(.68, .65, .56)):
    m = mat("carro%d" % int(col[0] * 99), col, .28, .1); c = mtex("cuero_c", "cuero", (1.25, .85, .5)); L = [caja((-.2, 0, .46), (2.0, 1.08, .20), m, bisel=.07, seg=4), caja((.92, 0, .66), (.52, 1.10, .52), m, bisel=.16, seg=5), caja((-.62, 0, .66), (.80, 1.06, .34), m, bisel=.09, seg=4), caja((-.35, 0, .84), (.56, 1.0, .13), c, bisel=.05, seg=4), caja((-.62, 0, 1.12), (.12, 1.0, .46), c, bisel=.05, seg=4), caja((-.10, 0, 1.96), (1.9, 1.20, .07), m, bisel=.03, seg=3)]
    for a, b in (((.80, .90), (.62, 1.94)), ((-.86, .75), (-.92, 1.94))): L += [cil(((a[0] + b[0]) / 2, s * .52, (a[1] + b[1]) / 2), .018, b[1] - a[1], NEG, n=10) for s in (-1, 1)]
    for a in (.82, -.78): L += [o for s in (-1, 1) for o in (cil((a, s * .50, .23), .23, .16, GOM, "Y"), cil((a, s * .585, .23), .12, .02, MET, "Y"))]
    vo = cil((.42, -.26, 1.06), .16, .025, NEG, "X"); vo.rotation_euler.y = R(-35); L += [vo, cil((1.19, -.36, .70), .06, .03, BLA, "X"), cil((1.19, .36, .70), .06, .03, BLA, "X")]; bol = [cil((-1.12, s * .24, .86), .13, .78, mat("bolsa%d" % (s > 0), (.10, .20, .17) if s > 0 else (.42, .12, .08), .7), n=20) for s in (-1, 1)]; L += bol + [cil((-1.12 + .05 * math.cos(k), s * .24 + .05 * math.sin(k), 1.38), .008, .34, MET, n=8, bisel=False) for s in (-1, 1) for k in (0, 2, 4)]
    bpy.context.view_layer.update(); o = junta(L, "carrito"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def entrada_club(hora="atardecer"):
    """llegada al club: rotonda con fuente, autos y carritos. Libre: x −4..3, y −3..1.5. Fuente en (1.3, 8.2), fachada en y=17"""
    no = hora == "noche"; luces = no or hora == "atardecer"; c = _cielo_hora(hora, (-.72, -.60) if hora == "dia" else (-.62, -.70)); aire = _horizonte(c, no, luces=40 if no else 0); suelo(-26, 26, -11, 15.8, -.12, -.005, mtex("adoquin", "adoquin", (1.05, .95, .85)), "rotonda"); fachada_club(17, 9, 3.6, luces); fuente(1.3, 8.2, 1.15, no)
    auto(-3.9, 5.6, (.05, .06, .07), R(24)); auto(-8.6, 9.2, (.42, .05, .05), R(8), True); auto(8.2, 9.6, (.55, .54, .50), R(160)); carrito_golf(3.2, 3.6, 215); carrito_golf(6.4, 4.2, 205, (.14, .30, .27))
    for s in (-1, 1): palmera(s * 12.5, 10.5, 8.2, 3 + s, luz=no); palmera(s * 5.4, 14.4, 8.2, 7 + s, luz=no); palmera(s * 16, 4, 7.6, 12 + s); seto(s * 11 - 4.5, s * 11 + 4.5, 14.6, .8, .7); seto(s * 17 - 4, s * 17 + 4, 1.8, 1.0, .8); maceton(s * 1.9, 15.3, 1.4)
    ma = NOGAL(); junta([caja((-1.9, 2.6, .55), (.95, .5, 1.1), ma, bisel=.02), caja((-1.9, 2.55, 1.13), (1.1, .62, .05), ma), caja((-1.9, 2.34, .62), (.80, .02, .7), mat("contraven", (.10, .20, .17), .6))], "atril"); texto("VALET", .19, (-1.9, 2.32, .70), LATON()); sombrilla(-1.9, 2.9, 1.25, 2.6, (.10, .22, .19)); junta([caja((-1.9 + i * .11 - .33, 2.40, 1.24), (.05, .02, .10), LATON(), bisel=.004) for i in range(7)], "llaves")
    [lampara_jardin(x, 3.2 + .5 * abs(x) / 4, .7, 9 if no and abs(x) < 8 else 0) for x in (-10, -2.3, 7.8, 12)]
    if no: luz_area((-3, -5, 4.2), (0, 0, 1.2), 85, 2.2, (1, .78, .52)); luz_area((6, 2, 6), (0, 0, 1), 60, 4, (.4, .55, 1)); mojado(("adoquin",), .30); bruma(tuple(aire * 1.1), 30, 330, .8)
    else: luz_area((-3.5, -5, 3.6), (0, 0, 1.2), 70, 3, (1, .90, .76)); bruma(tuple(np.clip(aire * 1.35, 0, 1)), 45, 520, .7)
    return c


# ───────── la casa vista desde el jardín
def casa_ventanal():
    """noche: casa moderna con un ventanal de 8 m; adentro hay una sala iluminada donde se actúa y se ve desde el jardín.
    AFUERA: libre x −4..4, y −3..1.6 (el seto donde esconderse está en y=2.1, alto .95). ADENTRO: x −3..3, y 7.4..9.4, piso z=.15. Vidrio en y=6.5"""
    c = _cielo_hora("noche", (.5, .6)); aire = _horizonte(c, True, luces=26, cy=0); hierba(15, 90000, .09, (.10, .20, .05), ((0, 9.5, 6.0),)); es = mat("muro_m", (.60, .57, .51), .9, bump=.25, esc=26); osc = mat("panel_m", (.24, .17, .12), .7, bump=.3, esc=14); ma = mtex("piso_madera", "piso_madera", (.95, .72, .52)); Z = .15
    suelo(-9, 9, 4.6, 13.2, -.1, Z - .02, mtex("terraza", "marmol", (.85, .82, .76)), "base_c"); suelo(-4.6, 4.6, 6.5, 12, 0, Z, ma, "piso_c"); caja((0, 12, 1.75), (9.4, .2, 3.3), mat("muro_int", (.58, .44, .28), .92, bump=.15, esc=30), bisel=0); [caja((s * 4.65, 9.25, 1.75), (.2, 5.5, 3.3), es, bisel=0) for s in (-1, 1)]; caja((0, 9.2, 3.42), (9.4, 5.9, .10), mat("techo", (.72, .71, .67), .95), bisel=0)
    caja((-.6, 8.4, 3.64), (12.4, 8.4, .34), es, "losa", bisel=.02); caja((-6.9, 9.6, 1.75), (4.3, 6, 3.3), osc, bisel=.02); caja((6.6, 9.8, 1.75), (3.7, 5.6, 3.3), es, bisel=.02); caja((2.0, 9.6, 5.35), (8.2, 6.2, 3.1), osc, "alto_c", bisel=.02); caja((1.6, 9.2, 7.02), (9.6, 7.4, .24), es, bisel=.02)
    junta([caja((-8.95 + i * .30, 6.57, 1.75), (.05, .05, 3.2), NOGAL(), bisel=.01) for i in range(14)], "listones"); lz = mat("vent_alta", (1, .52, .20), .4, emi=.42); caja((.4, 6.46, 5.4), (2.6, .05, 1.7), lz, bisel=0); cortinas(.4, 6.50, 2.3, 4.6, 6.22, (.60, .38, .20)); caja((.4, 6.425, 4.72), (1.0, .01, .34), mat("mueble_s", (.05, .025, .015), .9), bisel=0); esf_luz((.72, 6.42, 5.08), .13, 2.0); caja((.72, 6.42, 4.93), (.03, .01, .12), NEG, bisel=0); caja((4.4, 6.46, 5.4), (1.2, .05, 1.7), mat("vidrio", (.05, .09, .12), .06, .2), bisel=0); L = [caja((x, 6.42, 5.4), (.06, .08, 1.8), NEG) for x in (-.9, .4, 1.7, 3.8, 5.0)] + [caja((x, 6.42, z), (w, .08, .06), NEG) for x, w in ((.4, 2.66), (4.4, 1.26)) for z in (4.53, 6.27)]
    L += [caja((x, 6.5, 1.78), (.06, .10, 3.26), NEG) for x in (-4.5, -1.5, 1.5, 4.5)] + [caja((0, 6.5, z), (9.0, .10, .07), NEG) for z in (Z + .03, 3.38)]; junta(L, "marcos"); vi = caja((0, 6.5, 1.78), (8.9, .012, 3.2), mat("cristal_c", (.42, .52, .58), .6, 0, alfa=.07), "ventanal", bisel=0); vi.visible_shadow = False
    # sala de adentro
    g0 = len(_M.COL.objects); antes = set(_M.COL.objects); sofa(-2.3, 11.2, 0, (.36, .20, .12), 2.2); lampara_pie(-3.9, 11.2, 30); lampara_pie(3.9, 11.3, 30); alfombra(0, 9.0, 3.6, 2.4, (.42, .33, .20), (.60, .52, .40)); junta([q for i, k in enumerate(((-2.7, 1.95, .62, .85), (-1.9, 2.1, .5, .6), (-1.9, 1.45, .5, .5))) for q in cuadro_p(k[0], 11.9, k[1], k[2], k[3], i)], "cuadros_c"); librero(2.2, 11.72, 1.9, 2.3)
    junta([caja((0, 9.9, .40), (1.2, .6, .05), NOGAL()), *[caja((a * .52, 9.9 + b * .24, .19), (.05, .05, .38), NEG) for a in (-1, 1) for b in (-1, 1)], cil((.2, 9.85, .53), .05, .22, mat("jarron", (.10, .26, .28), .25), r2=.08), caja((-.25, 9.9, .44), (.3, .22, .04), PAP)], "mesa_c"); planta(3.4, 10.2, 0, 3.6)
    for o in set(_M.COL.objects) - antes:
        if o.parent is None: o.location.z += Z
    [cil((x, 9.0, 2.95), .004, .9, NEG, n=6, bisel=False) for x in (-.5, 0, .5)]; [esf_luz((x, 9.0, 2.45 + .12 * (i % 2)), .11, 2.6) for i, x in enumerate((-.5, 0, .5))]
    _pt((0, 8.9, 2.3), 210, .14, (1, .72, .42), True); luz_area((0, 6.9, 3.1), (0, 9.2, 1.1), 130, 2.0, (1, .80, .55)); luz_area((0, 6.3, 2.2), (0, 0, .2), 190, 3.2, (1, .66, .34)); luz_area((-2.6, -3.4, 2.0), (0, .8, 1.3), 34, 1.2, (.80, .86, 1)); luz_area((1.2, 4.2, 6.6), (1.2, 6.5, 4.6), 26, 2, (1, .72, .46))
    # jardín
    seto(-5.6, -.55, 2.1, .95, .7); seto(.55, 5.6, 2.1, .95, .7); [maceton(s * 5.2, 5.4, 1.3) for s in (-1, 1)]; [caja((x, y, .03), (1.0, .62, .06), mtex("laja", "concreto", (.95, .92, .86)), rot=.05 * (i % 3 - 1), bisel=.02) for i, (x, y) in enumerate(((0, .6), (.05, 1.5), (-.04, 2.4), (.03, 3.3), (0, 4.2)))]; [lampara_jardin(x, y, .5, 8) for x, y in ((-1.0, 3.2), (1.0, 3.2))]; [lampara_jardin(x, y, .5, 0) for x, y in ((-6.4, 1.2), (6.4, 1.2))]
    arbol(-7.6, 3.4, 1.35, (.07, .15, .04)); arbol(8.0, 1.6, 1.5, (.07, .15, .04)); palmera(7.6, 5.2, 7.0, 4, luz=True); palmera(-10.5, 6.5, 7.8, 6, luz=True); seto(-13, 13, -9.5, 2.4, 1.0, (.05, .11, .03)); [arbol(x, -12, 1.7, (.06, .13, .035)) for x in (-9, -3, 4, 10)]
    luz_area((-4, -5, 5), (0, 0, 1), 42, 3, (.42, .56, 1)); luz_area((5, 1, 6), (0, 0, 1), 34, 4, (.42, .56, 1)); bruma(tuple(aire * 1.1), 26, 300, .8); return c


def esf_luz(p, r=.1, k=2.4, c=(1, .74, .42)):
    bm = _M.Masa(); esfera(bm, (0, 0, 0), r, 3); me = bm.malla("globo"); me.materials.append(mat("globo%d" % int(k * 10), c, .4, emi=k)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("globo", me); _M.COL.objects.link(o); o.location = p; o.visible_shadow = False; return o


# ───────── interiores: piezas
def _cuarto(x0, x1, y0, y1, z, muro, piso, tinte, nom, techo=(.70, .68, .63), lados=(-1, 1), fondo=True):
    m = mat("mu_" + nom, muro, .92, bump=.15, esc=30); piso and suelo(x0, x1, y0, y1, -.05, 0, mtex("pi_" + nom, piso, tinte), "piso"); L = []; fondo and L.append(caja(((x0 + x1) / 2, y1 + .06, z / 2), (x1 - x0 + .2, .12, z), m, bisel=0))
    for s in lados: x = x0 if s < 0 else x1; L.append(caja((x + s * .06, (y0 + y1) / 2, z / 2), (.12, y1 - y0, z), m, bisel=0)); L.append(caja((x - s * .015, (y0 + y1) / 2, .07), (.03, y1 - y0, .14), BLA, bisel=0))
    if fondo: L += [caja(((x0 + x1) / 2, y1 - .015, .07), (x1 - x0, .03, .14), BLA, bisel=0), caja(((x0 + x1) / 2, y1 - .04, z - .06), (x1 - x0, .08, .12), BLA, bisel=.02)]
    caja(((x0 + x1) / 2, (y0 + y1) / 2, z + .04), (x1 - x0 + .2, y1 - y0, .08), mat("te_" + nom, techo, .95), "techo", bisel=0); return junta(L, "muros")


def ajedrez(x0, x1, y0, y1, paso, c1, c2, z=0., brillo=.2, junta_=.006, rombo=False, nom="aj", borde=None):
    """piso de losas a dos colores, con junta y brillo: refleja en Three.js. borde = color de una franja que recorre el cuarto"""
    q = []; C = []; r = _az(12); nx, ny = int(math.ceil((x1 - x0) / paso)), int(math.ceil((y1 - y0) / paso))
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + i * paso, y0 + j * paso; g = junta_ / 2; m, n = min(x1, a + paso), min(y1, b + paso); q += [(a + g, b + g, z), (m - g, b + g, z), (m - g, n - g, z), (a + g, n - g, z)]; en = borde and (i in (1, nx - 2) or j in (1, ny - 2)); C += [np.array(borde if en else (c1 if (i + j) % 2 else c2)) * r.uniform(.86, 1.08)] * 4
    suelo(x0, x1, y0, y1, z - .06, z - .003, mat("junta_" + nom, tuple(np.array(c2) * .45), .9), "junta"); return _M.masa("losas", np.array(q), np.arange(len(q)).reshape(-1, 4), np.array(C), mat("losa_" + nom, c1, brillo, vcol=True))


def ventilador(x, y, z=2.6, e=1.):
    """ventilador de techo. Devuelve fn(s, fr, clave) para que gire: llámala en `extra`"""
    ma = NOGAL(); la = LATON(); cil((x, y, z - .12), .018, .26, la); G = grupo("ventil", (x, y, z - .28)); q = junta([cil((0, 0, 0), .11, .12, la), cil((0, 0, -.09), .085, .07, mat("globo14", (1, .74, .42), .4, emi=1.4), r2=.10)] + [caja((.40 * e * math.cos(a), .40 * e * math.sin(a), .0), (.62 * e, .14, .014), ma, rot=a, bisel=.006) for a in np.linspace(0, TAU, 5, False)], "aspas"); q.parent = G
    return lambda s, fr, clave: poner(G, fr, clave, eul=(0, 0, s * 5.2))


def tuberias(x0, x1, y, z):
    m = mat("tubo_p", (.42, .44, .42), .5, .5); co = mat("cobre", (.52, .24, .12), .35, .8); junta([cil(((x0 + x1) / 2, y, z), .085, x1 - x0, m, "X", n=24), cil(((x0 + x1) / 2, y - .22, z + .05), .03, x1 - x0, co, "X", n=16), cil(((x0 + x1) / 2, y - .31, z + .05), .022, x1 - x0, m, "X", n=16)] + [cil((x, y, z), .10, .05, m, "X", n=24) for x in np.arange(x0 + .5, x1, 1.1)] + [caja((x, y - .14, z + .10), (.03, .46, .02), NEG) for x in np.arange(x0 + .9, x1, 1.1)], "tuberias")


def _lamina(n):
    """imágenes propias que van con los escenarios (carpeta laminas junto a este archivo)"""
    import os
    for d in (os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.realpath(__file__)), os.path.join(os.getenv("TV_POLYHAVEN", "."), "..", "video3d"), os.path.join(os.path.dirname(os.path.realpath(__file__)), "prueba")):
        r = os.path.join(d, "laminas", n + ".jpg")
        if os.path.exists(r): return os.path.realpath(r)
    raise FileNotFoundError("falta laminas/%s.jpg junto a escenarios.py" % n)
def _mlam(n): return bpy.data.materials.get(n) or mat_foto(n, _lamina(n))
def _vista(x, y, z, w, h, hora="dia"):
    """lo que se ve por una ventana: un jardín con árboles, setos y faroles. Todas las ventanas de una pared enseñan partes del mismo jardín"""
    hora = hora if hora in ("dia", "atardecer", "noche") else "dia"; m = _mlam("jardin_" + hora); m["luz_propia"] = dict(dia=1.15, atardecer=.85, noche=.80)[hora]; o = _M.foto((x, y, z), w, h, m, n="vista"); a = [((x + q * w / 2) / 16 + .5) % 1.0001 for q in (-1, 1)]; b = [(z + q * h / 2) / 4.6 for q in (-1, 1)]; o.data.uv_layers["UV"].data.foreach_set("uv", [a[0], b[0], a[1], b[0], a[1], b[1], a[0], b[1]]); return o
def cortinas_gala(x, y, an, z1, c):
    """dos paños con caída, recogidos a los lados con un lazo; barra de latón con remates y anillas"""
    m = mat("cortina%d" % int(c[0] * 99), c, .92, bump=.3, esc=120); la = LATON(); G = grupo("cortinas", (x, y, 0)); n, nz = 84, 34; zt = 1.22; zs = np.linspace(z1, .015, nz); L = []
    for s in (-1, 1):
        P = []
        for z in zs:
            k = math.exp(-((z - zt) / .20) ** 2) if z > zt else math.exp(-((z - zt) / .42) ** 2); ca = su(lim((z - zt) / (z1 - zt))) if z > zt else 0; an_ = (.27 + .15 * ca) * an * (1 - .62 * k) + (.04 * (zt - z) if z < zt else 0); hon = .055 * (1 - .55 * k)
            for q in np.linspace(0, 1, n): f = q * 46 + .5 * math.sin(q * 9); P.append((s * (an / 2 + .16 - q * an_), -.10 - hon * math.sin(f) - .018 * math.sin(f * .37 + z * 2.) - .03 * k, z + .016 * math.sin(f * .5) * (z < .1)))
        o = obj("cortina", P, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(nz - 1) for i in range(n - 1)], m, True); o.parent = G; lz = caja((s * (an / 2 + .115), -.145, zt), (an * .125, .15, .07), la, "lazo_c", bisel=.03, seg=3); lz.parent = G
    L = [cil((0, -.10, z1 + .035), .021, an + .56, la, "X")] + [cil((s * (an / 2 + .31), -.10, z1 + .035), .040, .07, la, "X", r2=.018 if s > 0 else .040) for s in (-1, 1)] + [cil((s * (an / 2 + .15 - i * an * .060), -.10, z1 + .028), .036, .012, la, "X", n=16) for s in (-1, 1) for i in range(8)] + [caja((s * (an / 2 + .22), -.03, z1 + .035), (.03, .15, .05), la) for s in (-1, 1)]
    for o in L: o.parent = G
    return G
def _encendida(x, y, z, w, h, i=0, k=1.25):
    """ventana encendida vista desde fuera: se ve el cuarto, no un cuadro blanco"""
    m = _mlam("interior_%d" % (i % 3)); m["luz_propia"] = k; return _M.foto((x, y, z), w, h, m, n="ventana_v")
def ventana_cuarto(x, y, z, an, al, hora="noche", c=(.58, .44, .20)):
    """ventana de casa con dos hojas, vidrio, repisa con cosas, cortinas recogidas y la ciudad detrás (mira a −Y)"""
    m = _mlam("ciudad_" + ("noche" if hora == "noche" else "dia")); m["luz_propia"] = .95 if hora == "noche" else 1.2; _M.foto((x, y - .012, z), an, al, m, n="vista"); b = mat("marco_vc", (.66, .63, .56), .5); q = lambda p, t, bi=.004: caja(p, t, b, bisel=bi, seg=1)
    L = [q((x + s * (an / 2 + .035), y - .05, z), (.09, .11, al + .16), .012) for s in (-1, 1)] + [q((x, y - .05, z + s * (al / 2 + .035)), (an + .16, .11, .09), .012) for s in (-1, 1)] + [q((x + s * (an / 4 + k * (an / 4 - .02)), y - .035, z), (.045, .045, al)) for s in (-1, 1) for k in (-1, 1)] + [q((x, y - .035, z + k * (al / 2 - .025)), (an, .045, .05)) for k in (-1, 1)] + [q((x + s * an / 4, y - .030, z + al * .14), (an / 2, .03, .024)) for s in (-1, 1)] + [q((x, y - .10, z - al / 2 - .07), (an + .24, .22, .045), .012)]; L.append(cil((x + .05, y - .068, z - .05), .010, .10, LATON(), n=12)); junta(L, "marco_vc")
    zr = z - al / 2 - .047; junta([caja((x + an * .30, y - .12, zr + .016 + .030 * i), (.20 - .012 * i, .13, .028), PAR[i], rot=.12 * i, bisel=.004) for i in range(3)] + [cil((x - an * .30, y - .12, zr + .05), .045, .10, mat("maceta_vc", (.50, .22, .12), .7), r2=.060)], "repisa_vc"); copa("planta_vc", [((x - an * .30, y - .12, zr + .17), (.09, .07, .09))], 160, .035, (.14, .28, .08), False)
    caja((x, y - .026, z), (an, .003, al), mat("vidrio_v", (.75, .85, .92), .06, alfa=.07), "vidrio", bisel=0); cortinas_gala(x, y - .12, an + .10, z + al / 2 + .16, c)
def ventana_arco(x, y, w=1.5, z0=.5, z1=2.6, hora="dia", cort=None):
    """ventana alta en arco (mira a −Y): marco, hojas con palillaje, vidrio, repisa y jardín detrás. z1 = donde arranca la curva"""
    r = w / 2; h = z1 + r - z0; _vista(x, y - .01, z0 + h / 2, w + .02, h, hora); m = mat("arco_m", (.70, .68, .62), .7); t = np.linspace(math.pi, 0, 25); vv, ff = [], []
    mu = next((q for q in bpy.data.materials if q.name.startswith("mu_")), m)      # enjuta: tapa las esquinas de la vista
    for a, b in zip(t, t[1:]): i = len(vv); vv += [(x + r * math.cos(a), y - .07, z1 + r * math.sin(a)), (x + r * math.cos(b), y - .07, z1 + r * math.sin(b)), (x + r * math.cos(b), y - .07, z1 + r + .02), (x + r * math.cos(a), y - .07, z1 + r + .02)]; ff.append((i, i + 1, i + 2, i + 3))
    obj("enjuta", vv, ff, mu); L = [caja((x + s * (r + .05), y - .09, (z0 + z1) / 2), (.12, .16, z1 - z0), m) for s in (-1, 1)] + [caja((x, y - .11, z0 - .04), (w + .30, .22, .07), m, bisel=.015), caja((x, y - .08, z0 - .14), (w + .26, .14, .13), m, bisel=.01)]
    for a, b in zip(t, t[1:]): k = (a + b) / 2; o = caja((x + (r + .05) * math.cos(k), y - .09, z1 + (r + .05) * math.sin(k)), (.12, .16, r * .150), m, bisel=0); o.rotation_euler.y = -k; L.append(o)
    c = lambda p, q: caja(p, q, m, bisel=.004, seg=1); L += [c((x + s * (r - .03), y - .055, (z0 + z1) / 2), (.06, .06, z1 - z0)) for s in (-1, 1)] + [c((x, y - .058, (z0 + z1) / 2), (.075, .07, z1 - z0)), c((x, y - .060, z1), (w, .085, .085)), c((x, y - .058, z0 + .04), (w, .07, .08))] + [c((x + s * r / 2, y - .045, (z0 + z1) / 2), (.026, .035, z1 - z0)) for s in (-1, 1)] + [c((x, y - .045, z0 + (z1 - z0) * k / 4), (w, .035, .026)) for k in (1, 2, 3)]
    for k in (30, 60, 90, 120, 150): a = R(k); o = caja((x + r * .69 * math.cos(a), y - .045, z1 + r * .69 * math.sin(a)), (r * .62, .035, .026), m, bisel=0); o.rotation_euler.y = -a; L.append(o)
    for a, b in zip(t[::2], t[2::2]): k = (a + b) / 2; o = caja((x + r * .38 * math.cos(k), y - .045, z1 + r * .38 * math.sin(k)), (.030, .04, r * .38 * .268), m, bisel=0); o.rotation_euler.y = -k; L.append(o)
    L += [cil((x + s * .055, y - .115, (z0 + z1) / 2 - .1), .010, .11, LATON(), n=12) for s in (-1, 1)]; bpy.context.view_layer.update(); junta(L, "marco_a"); caja((x, y - .030, z0 + h / 2), (w, .004, h), mat("vidrio_v", (.75, .85, .92), .06, alfa=.07), "vidrio", bisel=0)
    if cort: cortinas_gala(x, y - .24, w + .46, z1 + r + .22, cort)


def arana(x, y, z=3.6, e=1., luz=90, techo=5.):
    """lámpara de araña con dos pisos de brazos, velas y cuentas de cristal"""
    la = LATON(); L = [cil((x, y, (z + techo) / 2 + .2), .012, techo - z, la, n=8, bisel=False), cil((x, y, z + .25 * e), .05 * e, .75 * e, la, r2=.025 * e)]; ve = []; bm = _M.Masa(); cu = _M.Masa()
    for n, r, dz in ((10, .72, 0), (6, .40, .34)):
        for i in range(n):
            a = TAU * i / n + dz; d = V((math.cos(a), math.sin(a), 0)); p = [V((x, y, z + (dz - .02) * e)), V((x, y, z + (dz - .16) * e)) + d * r * .55 * e, V((x, y, z + (dz - .02) * e)) + d * r * e]; [tubo(bm, q, s, .011 * e) for q, s in zip(p, p[1:])]; q = p[2]; L.append(cil(q + V((0, 0, .02 * e)), .035 * e, .025 * e, la, n=12, bisel=False)); ve.append(q + V((0, 0, .12 * e)))
            b = V((x, y, z + (dz - .02) * e)) + V((math.cos(a + TAU / n), math.sin(a + TAU / n), 0)) * r * e; [esfera(cu, q.lerp(b, u) + V((0, 0, -.55 * u * (1 - u) * e)), .014 * e, 1) for u in np.linspace(.08, .92, 9)]; esfera(cu, q + V((0, 0, -.09 * e)), (.014 * e, .014 * e, .032 * e), 1)
    for b, nom, m in ((bm, "brazos", la), (cu, "cuentas", mat("cristal_a", (.95, .84, .66), .1, emi=.55))): me = b.malla(nom); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); _M.COL.objects.link(bpy.data.objects.new(nom, me))
    junta(L, "arana"); junta([cil(v, .014 * e, .13 * e, BLA, n=10, bisel=False) for v in ve], "velas"); fl = _M.Masa(); [esfera(fl, v + V((0, 0, .10 * e)), (.022 * e, .022 * e, .042 * e), 2) for v in ve]; me = fl.malla("llamas"); me.materials.append(mat("llama", (1, .72, .36), .4, emi=7)); o = bpy.data.objects.new("llamas", me); _M.COL.objects.link(o); o.visible_shadow = False
    if luz: _pt((x, y, z - .30 * e), luz, .35, (1, .76, .46))


def _tela_mesa(x, y, r, h, m):
    n = 96; an = np.linspace(0, TAU, n, False); vv = [(x, y, h)] + [(x + q * r * math.cos(a), y + q * r * math.sin(a), h) for q in (.55, .97) for a in an]
    for z, k in ((h - .02, 0.), (h * .72, .35), (h * .4, .75), (.02, 1.)): vv += [(x + (r + k * (.05 + .045 * math.sin(a * 15 + 1))) * math.cos(a), y + (r + k * (.05 + .045 * math.sin(a * 15 + 1))) * math.sin(a), z) for a in an]
    return obj("mantel", vv, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i + n * j, 1 + (i + 1) % n + n * j, 1 + (i + 1) % n + n * (j + 1), 1 + i + n * (j + 1)) for j in range(5) for i in range(n)], m, True)


def mesa_vestida(x, y, r=.80, sillas=7, col=(.70, .66, .57), sem=0):
    """mesa redonda con mantel que cae, platos, copas, centro de flores, vela y sillas"""
    _tela_mesa(x, y, r, .75, mat("mantel%d" % int(col[2] * 99), col, .95, bump=.2, esc=130)); L = []; pl = mat("loza", (.70, .69, .65), .2); la = LATON(); vc = mat("copa_v", (.62, .68, .70), .08, .1, alfa=.35); K = []; rn = _az(sem + int(abs(x * 5 + y * 3)))
    for i in range(sillas):
        a = TAU * i / sillas + .3 + sem; c, s = math.cos(a), math.sin(a); px, py = x + c * (r - .22), y + s * (r - .22); L += [cil((px, py, .757), .135, .012, pl, n=28), cil((px, py, .765), .09, .01, la, n=24), caja((px, py, .785), (.07, .07, .05), mat("servilleta", (.20, .36, .30), .9), rot=a, bisel=.02)]; qx, qy = x + math.cos(a + .28) * (r - .36), y + math.sin(a + .28) * (r - .36); K += [cil((qx, qy, .80), .004, .10, vc, n=8, bisel=False), cil((qx, qy, .755), .03, .006, vc, n=16, bisel=False), cil((qx, qy, .885), .022, .09, vc, r2=.034, n=16, bisel=False)]; silla_gala(x + c * (r + .33 + float(rn.uniform(-.04, .10))), y + s * (r + .33 + float(rn.uniform(-.04, .1))), math.degrees(a) - 90)
    junta(L, "vajilla"); o = junta(K, "copas"); o.visible_shadow = False; cil((x, y, .86), .06, .22, la, r2=.085, n=24); copa("ramo", [((x + a, y + b, 1.06 + c), .13) for a, b, c in ((0, 0, .06), (.10, .04, 0), (-.09, .05, 0), (.02, -.1, 0))], 2400, .05, (.10, .22, .06), False); n = 150; d = rn.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); nube("ramo_f", np.array((x, y, 1.08)) + d * (.21, .21, .16), d + rn.normal(0, .3, (n, 3)), rn.uniform(.05, .085, n), np.array(((.70, .52, .16), (.70, .62, .50), (.62, .26, .20)))[rn.integers(0, 3, n)], mat("petalo", (.6, .1, .2), .7, vcol=True), _M.HOJA)
    for a in (.9, 3.4): cil((x + .30 * math.cos(a), y + .30 * math.sin(a), .795), .03, .08, CALIDA(1.6), n=16)


def silla_gala(x, y, g=0.):
    """silla de banquete dorada con cojín (una malla repetida: casi no pesa)"""
    k = "silla_gala"; me = bpy.data.meshes.get(k)
    if me is None:
        la = LATON(); o = junta([caja((a * .18, b * .18, .23), (.03, .03, .46), la, bisel=.006) for a in (-1, 1) for b in (-1, 1)] + [caja((a * .18, .19, .70), (.03, .03, .50), la, bisel=.006) for a in (-1, 1)] + [caja((0, .19, z), (.36, .022, .03), la, bisel=.006) for z in (.93, .62)] + [caja((q, .19, .77), (.014, .014, .30), la, bisel=0) for q in (-.09, -.03, .03, .09)] + [caja((0, 0, .485), (.41, .41, .06), LINO(), bisel=.028, seg=4)], k); me = o.data; me.name = k
        bpy.data.objects.remove(o)
    o = bpy.data.objects.new(k, me); _M.COL.objects.link(o); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def salon_gala(hora="noche", libre=2.4):
    """salón de fiestas de 16 × 14 m. Pista libre: círculo de `libre` metros alrededor de (0,0). Fondo en y=8"""
    no = hora == "noche"; Zt = 5.2; _cuarto(-8.4, 8.4, -7.5, 8, Zt, (.62, .53, .32), None, None, "gala"); ajedrez(-8.4, 8.4, -7.5, 8, .62, (.60, .54, .43), (.30, .22, .14), brillo=.16, nom="gala", borde=(.10, .20, .17)); [ventana_arco(x, 8, 1.7, .55, 3.0, hora, (.50, .20, .12)) for x in (-6, -3, 3, 6)]
    p = mat("arco_m", (.70, .68, .62), .7); L = []      # columnas, frisos y paneles
    for x in (-7.6, -4.5, -1.55, 1.55, 4.5, 7.6): L += [cil((x, 7.62, 2.4), .19, 4.3, p, r2=.165, n=28), caja((x, 7.62, .15), (.52, .52, .30), p), cil((x, 7.62, 4.60), .20, .16, p, r2=.29, n=28), caja((x, 7.62, 4.76), (.62, .62, .14), p)]
    L += [caja((0, 7.72, 4.95), (16.8, .56, .24), p, bisel=.03), caja((0, 7.93, .92), (16.8, .06, .07), p)]; L += [caja((s * 8.36, y, 2.6), (.05, w, h), p, bisel=.02) for s in (-1, 1) for y in (-5, -1.8, 1.4, 4.6) for w, h in ((2.3, .07),)]; L += [caja((s * 8.36, y + q * 1.15, 1.8), (.05, .07, 1.66), p, bisel=.02) for s in (-1, 1) for y in (-5, -1.8, 1.4, 4.6) for q in (-1, 1)] + [caja((s * 8.36, y, 1.0), (.05, 2.3, .07), p, bisel=.02) for s in (-1, 1) for y in (-5, -1.8, 1.4, 4.6)]; junta(L, "columnas")
    ma = NOGAL(); junta([caja((x, .25, Zt - .10), (.22, 15.5, .20), ma) for x in (-5.4, -1.8, 1.8, 5.4)], "vigas")
    chimenea(0, 7.9, 2.0, fuego=no); [arana(x, y, 3.55, 1.25, l, Zt) for x, y, l in ((0, 1.6, 200), (-4.6, 3.6, 110), (4.6, 3.6, 110), (-4.6, -3.2, 0), (4.6, -3.2, 0))]
    for i, (x, y) in enumerate(((-2.75, 4.0), (2.75, 4.0), (-5.6, 1.2), (5.6, 1.2), (-4.6, -3.6), (4.6, -3.6), (-5.7, 5.0), (5.7, 5.0))):
        if math.hypot(x, y) > libre + 1.2: mesa_vestida(x, y, sem=i, sillas=7)
    interior(b=.55 if not no else .32); luz_area((-2.6, -4.5, 3.6), (0, 0, 1.2), 120, 2.2, (1, .86, .68)); luz_area((3.5, 4.5, 4.2), (0, 0, 1), 110, 2, (1, .76, .48)); not no and [luz_area((x, 7.3, 2.6), (x * .4, 0, .4), 160, 1.7, (.92, .95, 1)) for x in (-4.5, 4.5)]
    [_pt((x, 7.0, .5), 30, .1) for x in (-4.5, 4.5)]


def _llama(m, z=.22, alto=.40): m["llama"] = [z, alto]; return m
def chimenea(x, y, w=1.7, fuego=True):
    """chimenea de piedra en una pared que mira a −Y, con repisa, una pintura y leña"""
    p = mtex("borde_p", "marmol", (.95, .90, .80)); ma = NOGAL(); s_ = w / 2; junta([caja((x + s * (s_ - .16), y - .18, .62), (.32, .40, 1.24), p, bisel=.015) for s in (-1, 1)] + [caja((x, y - .18, 1.12), (w, .40, .26), p, bisel=.015), caja((x, y - .22, 1.29), (w + .3, .54, .09), p, bisel=.02), caja((x, y - .42, .03), (w + .3, .9, .06), p, bisel=.015), caja((x, y - .02, .55), (w - .5, .04, 1.0), mat("hollin", (.02, .017, .015), 1), bisel=0)], "chimenea")
    junta([cil((x + a, y - .22, .11 + b), .055, .62, mat("corteza", (.115, .075, .048), .95, bump=1, esc=14), "X", n=14) for a, b in ((0, 0), (.04, .11), (-.05, .19))], "lena"); la = LATON(); junta([caja((x + a * .62, y - .06, 2.35), (.07, .06, 1.6), la) for a in (-1, 1)] + [caja((x, y - .06, z), (1.31, .06, .07), la) for z in (1.58, 3.12)], "marco_e"); _M.foto((x, y - .062, 2.35), 1.20, 1.50, _mlam("pintura_lago"), n="pintura"); junta([caja((x + a * .585, y - .072, 2.35), (.035, .03, 1.5), NOGAL(), bisel=.005) for a in (-1, 1)] + [caja((x, y - .072, 2.35 + a * .735), (1.17, .03, .035), NOGAL(), bisel=.005) for a in (-1, 1)] + [caja((x, y - .13, 3.25), (.42, .05, .035), la, bisel=.012), cil((x, y - .08, 3.20), .008, .12, la, n=10)], "marco_i"); [cil((x + a * .72, y - .2, 1.43), .07, .20, mat("jarron", (.10, .26, .28), .25), r2=.04) for a in (-1, 1)]
    if fuego:
        bm = _M.Masa(); r = _az(4); [tubo(bm, (x + a, y - .2, .22), (x + a + float(r.uniform(-.05, .05)), y - .2, .40 + float(r.uniform(.05, .28))), .055, .012) for a in np.linspace(-.24, .24, 7)]; me = bm.malla("fuego"); me.materials.append(_llama(mat("fuego", (1, .36, .06), .4, emi=5))); o = bpy.data.objects.new("fuego", me); _M.COL.objects.link(o); o.visible_shadow = False; _pt((x, y - .75, .5), 55, .2, (1, .46, .14))


def trofeo(x, y, z, e=1., k=0):
    la = LATON(); junta([caja((x, y, z + .03 * e), (.13 * e, .13 * e, .06 * e), mat("base_t", (.05, .03, .022), .4)), cil((x, y, z + .11 * e), .012 * e, .11 * e, la, n=12), cil((x, y, z + .24 * e), .035 * e, .17 * e, la, r2=.08 * e, n=28)] + ([cil((x + s * .09 * e, y, z + .25 * e), .035 * e, .012 * e, la, "Y", n=18) for s in (-1, 1)] if k % 2 == 0 else [cil((x, y, z + .35 * e), .022 * e, .05 * e, la, r2=.01 * e, n=12)]), "trofeo")


def butaca(x, y, g=0., tinte=(1.15, .62, .34)):
    """sillón de cuero con brazos redondos, botones y patas de madera"""
    c = mtex("cuero_c%d" % int(tinte[1] * 99), "cuero", tinte); L = [caja((0, 0, .30), (.78, .74, .24), c, bisel=.07, seg=5), caja((0, -.04, .46), (.56, .62, .15), c, bisel=.065, seg=5)] + [caja((s * .37, -.02, .44), (.19, .74, .40), c, bisel=.09, seg=6) for s in (-1, 1)]; b = caja((0, .33, .70), (.80, .20, .74), c, bisel=.095, seg=6); b.rotation_euler.x = R(-9); L += [b] + [cil((a * .32, d * .30, .09), .03, .18, NOGAL(), r2=.02, n=12) for a in (-1, 1) for d in (-1, 1)] + [cil((a * .19, .225 + .02 * j, .66 + .16 * j), .016, .02, c, "Y", n=10) for a in (-1, 0, 1) for j in (0, 1)]; bpy.context.view_layer.update(); o = junta(L, "butaca"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def despacho(hora="dia"):
    """oficina del jefe: escritorio grande en (0, 1.1) (te sientas detrás, en y=1.9; el visitante delante, en y=−.2). Fondo en y=3.6"""
    no = hora == "noche"; Zt = 3.1; _cuarto(-3.9, 3.9, -4.6, 3.6, Zt, (.17, .24, .20), "piso_madera", (.80, .52, .34), "desp"); ma = NOGAL(); L = [caja((0, 3.57, 1.05), (7.8, .05, .07), ma), caja((0, 3.58, .10), (7.8, .05, .20), ma)]      # zócalo alto de madera
    for i in range(10): x = -3.51 + i * .78; L += [caja((x, 3.575, .57), (.74, .03, .88), ma, bisel=.01), caja((x, 3.555, .57), (.52, .03, .64), ma, bisel=.015)]
    for s in (-1, 1): L += [caja((s * 3.87, y, .57), (.03, .74, .88), ma, bisel=.01) for y in np.arange(-4.1, 3.4, .78)] + [caja((s * 3.86, -.5, 1.05), (.05, 8.2, .07), ma)]
    junta(L, "zocalo_m"); ventana_arco(0, 3.6, 1.5, 1.12, 2.0, hora, (.40, .28, .12))
    for s in (-1, 1): librero(s * 2.12, 3.40, 1.5, 2.25, 0, 5)
    junta([caja((0, 1.1, .755), (2.15, .98, .06), ma, bisel=.015), caja((0, 1.1, .715), (2.05, .90, .03), ma), caja((0, .72, .40), (1.95, .04, .60), ma)] + [caja((s * .80, 1.1, .37), (.44, .82, .72), ma, bisel=.01) for s in (-1, 1)] + [caja((s * .52, .69, .40), (.86, .03, .44), ma, bisel=.012) for s in (-1, 1)] + [caja((0, 1.08, .788), (1.0, .58, .006), mtex("cuero_e", "cuero", (.30, .55, .42)), bisel=0)], "escritorio_j"); silla_jefe = butaca(0, 2.15, 0, (.42, .26, .20)); silla_jefe.scale = (1, 1, 1.18)
    lampara(-.82, 1.20, .785); la = LATON(); junta([caja((.12, .74, .82), (.40, .05, .07), la, bisel=.008), caja((.62, 1.18, .80), (.24, .32, .03), PAP), caja((.60, 1.16, .825), (.23, .31, .02), PAP, rot=.12), cil((.92, .96, .84), .035, .11, NEG, n=18)] + [cil((.92 + a, .96 + b, .92), .004, .15, q, n=6, bisel=False) for a, b, q in ((.01, .01, ROJ), (-.012, 0, AZU), (0, -.014, AMA))], "cosas_j"); texto("GERENTE", .042, (.12, .712, .82), TIN); t = portatil(); t.location = (.02, 1.22, .788); t.rotation_euler.z = R(180)
    [butaca(s * .85, -.95, 180 + s * 16) for s in (-1, 1)]; alfombra(0, -.4, 3.6, 2.7, (.20, .055, .045), (.50, .38, .20)); [trofeo(s * 2.12 + d, 3.36, 2.275, 1.0 + .25 * (i % 2), i) for s in (-1, 1) for i, d in enumerate((-.5, -.17, .17, .5))]
    junta([q for i, (y, z, w, h) in enumerate(((1.9, 1.85, .8, .6), (.7, 1.85, .55, .7))) for q in _cuadro_lado(-3.84, y, z, w, h, i)], "cuadros_l"); junta([cil((3.35, -.9 + .10 * i, .52), .013, 1.0, MET, n=8) for i in range(4)] + [cil((3.35, -.75, .36), .17, .72, mtex("cuero_e", "cuero", (.30, .55, .42)), n=24)], "palos"); planta(-3.3, 2.75, 0, 4.2); globo_t(1.75, 2.35); [junta([caja((x, -.5, Zt - .07), (.16, 8.2, .16), ma, bisel=.015) for x in (-2.6, -.87, .87, 2.6)], "vigas_d")]
    gira = ventilador(0, .35, Zt, 1.15); interior(b=.60 if not no else .16); luz_area((-1.9, -3.6, 2.7), (0, .5, 1), 74 if not no else 16, 1.8, (1, .90, .76)); luz_area((0, 3.1, 2.9), (0, -.6, .6), 60 if not no else 12, 1.6, (.92, .95, 1) if not no else (.42, .55, 1)); no and _pt((-.7, .9, 1.35), 32, .1, (1, .70, .38), True); [_pt((s * 2.12, 2.95, 2.85), 14, .08) for s in (-1, 1)]; return gira


def _cuadro_lado(x, y, z, w, h, i=0):
    c = PAR[i % 6]; return [caja((x, y, z), (.04, w + .10, h + .10), LATON(), bisel=.012), caja((x + .022, y, z), (.008, w, h), PAP, bisel=0), caja((x + .028, y, z - h * .22), (.006, w * .98, h * .52), mat("cuadro_v", (.16, .32, .10), .9), bisel=0), caja((x + .032, y - w * .15, z + h * .05), (.005, w * .5, h * .16), mat("cuadro_a", (.08, .20, .06), .9), bisel=0), cil((x + .03, y + w * .25, z + h * .26), h * .08, .006, c, "X", bisel=False)]


def globo_t(x, y):
    bm = _M.Masa(); esfera(bm, (x, y, .92), .26, 3); me = bm.malla("globo_t"); me.materials.append(mat("oceano", (.10, .24, .30), .35)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); _M.COL.objects.link(bpy.data.objects.new("globo_t", me)); r = _az(9); b2 = _M.Masa()
    for _ in range(16): d = r.normal(size=3); d /= np.linalg.norm(d); [esfera(b2, np.array((x, y, .92)) + (lambda q: q / np.linalg.norm(q) * .235)(d + r.normal(0, .18, 3)), float(r.uniform(.03, .055)), 2) for _ in range(5)]
    me = b2.malla("tierra_t"); me.materials.append(mat("continente", (.52, .38, .16), .7)); _M.COL.objects.link(bpy.data.objects.new("tierra_t", me)); ma = NOGAL(); junta([cil((x + .24 * math.cos(a), y + .24 * math.sin(a), .33), .02, .66, ma, n=10) for a in (0, 2.1, 4.2)] + [cil((x, y, .64), .30, .03, ma, n=36)], "pie_t")


def casillero(x, y, n=6, z=1.95, col=(.16, .30, .32), abierto=None):
    """fila de casilleros metálicos con rejillas, cerraduras y nombres"""
    m = mat("casill%d" % int(col[1] * 99), col, .42, .35); W = .42; L = [caja((x + (n - 1) * W / 2, y, z / 2 + .06), (n * W + .02, .50, z), mat("casill_o", tuple(q * .45 for q in col), .6)), caja((x + (n - 1) * W / 2, y, .05), (n * W, .44, .10), NEG)]
    for i in range(n):
        c = x + i * W
        for j in range(2):
            h = z / 2 - .03; zc = .06 + z / 4 + j * z / 2
            if abierto == (i, j): continue
            L.append(caja((c, y - .257, zc), (W - .025, .02, h), m, bisel=.006)); L += [caja((c, y - .270, zc + h * .36 - k * .035), (W * .5, .006, .012), NEG, bisel=0) for k in range(4)] + [caja((c + W * .34, y - .275, zc - .02), (.025, .02, .09), MET), caja((c, y - .270, zc + h * .16), (.16, .006, .045), PAP, bisel=0)]
    return junta(L, "casilleros")


def perchero(x, y, w=1.5, n=8, g=0., cols=((.68, .66, .60), (.12, .28, .25), (.62, .50, .18))):
    """barra con ruedas y uniformes colgados"""
    L = [cil((s * w / 2, 0, .85), .016, 1.6, MET, n=12) for s in (-1, 1)] + [cil((0, 0, 1.65), .016, w, MET, "X", n=12), caja((0, 0, .12), (w, .03, .03), MET)] + [caja((s * w / 2, 0, .10), (.04, .5, .03), MET) for s in (-1, 1)] + [cil((s * w / 2, d, .045), .045, .03, GOM, "X", n=16) for s in (-1, 1) for d in (-.22, .22)]; r = _az(int(abs(x) * 9) + n)
    for i in range(n):
        q = -w / 2 + .12 + (w - .24) * i / (n - 1); m = mat("unif%d" % (i % len(cols)), cols[i % len(cols)], .95, bump=.4, esc=110); la = float(r.uniform(.72, .95)); k = 13; z = np.linspace(1.50, 1.50 - la, 12); vv = []
        for zz in z: u = (1.50 - zz) / la; an = .10 + .13 * min(1, u * 6) + .02 * u; vv += [(q + .035 * (1 + .4 * u) * math.sin(t) + .008 * math.sin(3 * t + 9 * u + i), an * math.cos(t), zz) for t in np.linspace(0, TAU, k, False)]
        o = obj("ropa", vv, [(a + k * j, (a + 1) % k + k * j, (a + 1) % k + k * (j + 1), a + k * (j + 1)) for j in range(11) for a in range(k)], m, True); s = o.modifiers.new("s", "SOLIDIFY"); s.thickness = .006; L += [o, cil((q, 0, 1.58), .004, .14, MET, n=6, bisel=False), caja((q, 0, 1.51), (.012, .30, .012), MET, bisel=0)]
    o = junta(L, "perchero"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def maquina_bebidas(x, y, g=0.):
    m = mat("maq_c", (.55, .10, .06), .35, .1); r = _az(2); P = [mat("lata%d" % i, c, .3) for i, c in enumerate(((.60, .08, .05), (.08, .34, .30), (.70, .46, .06), (.12, .18, .42)))]; L = [caja((0, 0, .95), (.92, .74, 1.86), m, bisel=.04, seg=4), caja((-.12, -.375, 1.15), (.62, .02, 1.2), mat("maq_i", (1, .90, .74), .5, emi=.75), bisel=0), caja((.33, -.385, 1.2), (.16, .02, .5), NEG), caja((-.12, -.385, .30), (.5, .03, .18), NEG)] + [caja((-.12, -.42, .62 + .28 * j), (.62, .07, .015), MET, bisel=0) for j in range(4)] + [cil((-.37 + i * .085, -.42, .70 + .28 * j), .030, .13, P[int(r.integers(4))], n=14) for i in range(7) for j in range(4)] + [caja((.33, -.40, 1.36 - .05 * i), (.09, .01, .03), CALIDA(1.6), bisel=0) for i in range(4)]
    L += [caja((s * .33 - .12, -.45, 1.15), (.03, .10, 1.24), m) for s in (-1, 1)]; o = junta(L, "maquina"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def vestidor():
    """cuarto de empleados. Libre: x −1.9..1.9, y −2.4..1.2. Banca en y=1.55, casilleros en y=2.7"""
    Zt = 2.75; _cuarto(-3.5, 3.5, -4.4, 3, Zt, (.50, .55, .46), None, None, "vest", (.60, .60, .56)); ajedrez(-3.5, 3.5, -4.4, 3, .40, (.60, .60, .53), (.17, .27, .26), brillo=.24, nom="vest"); tuberias(-3.5, 3.5, 2.35, 2.52); az = mat("azulejo", (.72, .72, .66), .25); L = []      # azulejo a media altura en el lado izquierdo
    for i in range(24):
        for j in range(8): L.append(caja((-3.485, -4.2 + i * .30, .30 + j * .152), (.02, .292, .146), az, bisel=.004))
    L.append(caja((-3.475, -.7, 1.50), (.04, 7.3, .05), mat("contraven", (.10, .20, .17), .6))); junta(L, "azulejos"); casillero(-2.30, 2.72, 7, abierto=(4, 1)); ca = -2.30 + 4 * .42; junta([caja((ca - .19, 2.26, 1.525), (.02, .38, .93), mat("casill29", (.16, .30, .32), .42, .35), bisel=.004), caja((ca - .175, 2.26, 1.62), (.004, .14, .18), mat("foto_c", (.62, .40, .24), .6), bisel=0), caja((ca, 2.55, 1.30), (.28, .2, .36), mat("mochila_c", (.12, .16, .30), .9), bisel=.07, seg=4)], "abierto"); [caja((-2.0 + i * .62, 2.70, 2.11), (.44, .38, .17 + .06 * (i % 2)), mat("carton", (.46, .30, .16), .9, bump=.2, esc=60), rot=.08 * (i % 3 - 1)) for i in range(4)]
    ma = NOGAL(); junta([caja((-.3, 1.55 + d, .45), (2.2, .11, .04), ma, bisel=.012) for d in (-.13, 0, .13)] + [caja((-.3 + s * .85, 1.55, .22), (.05, .34, .43), NEG) for s in (-1, 1)], "banca"); junta([caja((-.9 + s * .07, 1.30, .05), (.09, .26, .09), GOM, bisel=.03) for s in (-1, 1)] + [caja((.35, 1.55, .52), (.34, .26, .10), mat("toalla_v", (.62, .50, .18), 1, bump=.6, esc=200), bisel=.04)], "en_banca")
    perchero(1.95, 1.35, 1.5, 9, 62); maquina_bebidas(.98, 2.58); carrito_ropa(-2.75, -.2)
    co = mat("corcho", (.50, .32, .16), .95, bump=.6, esc=90); N_ = ((.70, .66, .55), (.70, .52, .16), (.36, .56, .56), (.68, .34, .26)); r = _az(6); Q = [caja((-3.44, 1.75, 1.95), (.04, 1.3, .85), ma), caja((-3.42, 1.75, 1.95), (.02, 1.2, .76), co, bisel=0)]      # avisos
    for i in range(9): y, z = 1.28 + .24 * (i % 5), 2.12 - .32 * (i // 5); Q.append(caja((-3.405, y + float(r.uniform(-.02, .02)), z), (.004, .16, .21), mat("nota_v%d" % (i % 4), N_[i % 4], .8), bisel=0)); Q.append(cil((-3.40, y, z + .08), .010, .014, ROJ, "X", n=10)); Q += [caja((-3.402, y, z + .03 - .03 * k), (.002, .11, .006), TIN, bisel=0) for k in range(3)]
    junta(Q, "avisos"); reloj(.98, 2.97, 2.22); junta([caja((-3.42, .55, 1.45), (.10, .24, .34), MET, bisel=.02), caja((-3.365, .55, 1.52), (.01, .16, .07), mat("verde_l", (.25, .85, .40), .4, emi=1.6), bisel=0)], "reloj_ch")
    for x in (-1.3, 1.3): junta([caja((x, .1, Zt - .04), (.34, 2.5, .07), MET)], "lum"); [caja((x + q, .1, Zt - .085), (.05, 2.35, .03), mat("tubo", (.90, 1, .92), .4, emi=3.2), bisel=.01) for q in (-.08, .08)]
    interior(b=.42); [luz_area((x, .1, Zt - .14), (x, .1, 0), 62, 1.2, (.92, 1, .90)) for x in (-1.3, 1.3)]; luz_area((-1.4, -3.6, 2.2), (0, .4, 1.1), 42, 1.8, (1, .92, .80)); _pt((.98, 1.8, 1.3), 12, .2, (1, .82, .55))


def carrito_ropa(x, y):
    m = mat("lona_c", (.20, .34, .42), .95, bump=.4, esc=100); L = [caja((x, y + s * .42, .55), (.62, .02, .62), m, bisel=.004) for s in (-1, 1)] + [caja((x + s * .31, y, .55), (.02, .84, .62), m, bisel=.004) for s in (-1, 1)] + [caja((x, y, .26), (.62, .84, .03), m)] + [cil((x + a * .32, y + b * .43, .50), .014, .80, MET, n=10) for a in (-1, 1) for b in (-1, 1)] + [cil((x + a * .32, y + b * .43, .05), .05, .03, GOM, "X", n=16) for a in (-1, 1) for b in (-1, 1)]; r = _az(3)
    L += [caja((x + float(r.uniform(-.12, .12)), y + float(r.uniform(-.24, .24)), .80 + .03 * i), (.40, .34, .13), LINO() if i % 3 else mat("toalla_v", (.62, .50, .18), 1, bump=.6, esc=200), rot=float(r.uniform(-.6, .6)), bisel=.06, seg=4) for i in range(6)]; return junta(L, "carro_ropa")


def cama(x, y, g=0., w=1.45, manta=(.50, .22, .12)):
    """cama con colchón, manta arrugada, almohadas y cabecera"""
    ma = NOGAL(); li = LINO(); m = mat("manta%d" % int(manta[0] * 99), manta, 1, bump=.6, esc=140); L = [caja((0, 0, .20), (w, 2.0, .16), ma), caja((0, 1.0, .55), (w + .06, .06, .90), ma, bisel=.02), caja((0, 0, .38), (w - .02, 1.94, .24), li, bisel=.07, seg=5)] + [caja((a * w * .24, .70, .57), (w * .43, .42, .15), li, bisel=.07, seg=5) for a in (-1, 1)] + [caja((a * (w / 2 - .06), b * .92, .07), (.07, .07, .14), NEG) for a in (-1, 1) for b in (-1, 1)]; n = 46; X, Y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1.02, .42, n)); r = _az(5); H = sum(.012 * np.sin(X * r.uniform(2, 11) + Y * r.uniform(3, 14) + r.uniform(0, 6)) for _ in range(6)); b = np.clip((np.abs(X) - .86) / .14, 0, 1); XX = X * (w / 2 + .035) - np.sign(X) * 0; Z = .525 + H - .30 * b ** 2
    o = obj("manta", list(zip(XX.ravel(), Y.ravel(), Z.ravel())), [(i + n * j, i + 1 + n * j, i + 1 + n * (j + 1), i + n * (j + 1)) for j in range(n - 1) for i in range(n - 1)], m, True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .03; q.offset = 1; L.append(o); o = junta(L, "cama"); o.location = (x, y, 0); o.rotation_euler.z = R(g); return o


def apartamento(noche=True):
    """apartamento de una pareja joven: cama, cocina mínima, ropa colgada, cajas y luces. Libre: x −1.2..1.3, y −2.4..1. Fondo en y=2.6"""
    Zt = 2.6; _cuarto(-3.1, 3.1, -4.2, 2.6, Zt, (.52, .42, .33), "piso_madera", (.72, .55, .42), "apto"); cama(-1.95, 1.45, 0); ventana_cuarto(-.45, 2.6, 1.62, 1.35, 1.25, "noche" if noche else "dia"); ma = NOGAL(); mu = mat("mueble_a", (.62, .58, .48), .6)
    L = [caja((1.85, 2.28, .44), (2.4, .60, .86), mu), caja((1.85, 2.26, .895), (2.46, .66, .05), ma), caja((1.45, 2.42, 1.95), (1.5, .34, .62), mu), caja((.92, 2.26, .925), (.50, .40, .02), MET), caja((2.55, 2.26, .925), (.52, .46, .02), NEG)] + [caja((.93 + i * .60, 1.97, .46), (.56, .02, .72), mu, bisel=.012) for i in range(4)] + [caja((1.09 + i * .60, 1.95, .74), (.16, .02, .016), MET, bisel=.004) for i in range(4)] + [caja((1.08 + i * .74, 2.24, 1.95), (.70, .02, .58), mu, bisel=.012) for i in range(2)] + [cil((2.42 + a, 2.2, .945), .085, .014, MET, n=24) for a in (0, .26)] + [cil((2.42, 2.2, 1.02), .10, .13, mat("olla", (.60, .16, .08), .35), n=28), cil((.92, 2.42, 1.05), .012, .24, MET, n=10), cil((.92, 2.34, 1.17), .012, .17, MET, "Y", n=10)] + [cil((1.45 + i * .13, 2.36, .99), .045, .14 + .03 * (i % 2), PAR[i], n=18) for i in range(4)]; junta(L, "cocinita")
    az = mat("azulejo", (.72, .72, .66), .25); junta([caja((.76 + i * .152, 2.59, 1.0 + j * .152), (.146, .02, .146), az, bisel=.004) for i in range(16) for j in range(4)], "azulejos_a"); perchero(-2.72, -1.0, 1.3, 9, 90, ((.40, .12, .10), (.10, .16, .30), (.62, .58, .48), (.14, .28, .16), (.60, .44, .12)))
    mesa(2.35, .15, .9, .75); gira = ventilador(-.1, .6, Zt, .9); silla_gala(2.35, -.55, 180).scale = (1, 1, .97); silla_gala(1.62, .2, 90); cuentas_papel(2.35, .15, .74, 7); taza(2.62, .32, .74); [setattr(caja_carton(.46, .36, .32), "location", (x, y, z)) for x, y, z in ((2.72, 1.25, 0), (2.70, 1.27, .325), (2.2, 1.45, 0))]
    alfombra(-.1, .1, 2.1, 1.5, (.16, .26, .26), (.60, .50, .34)); planta(.38, 2.32, 0, 2.2); junta([caja((-1.15, 2.2, .26), (.44, .40, .50), ma, bisel=.015)], "mesita_n"); lampara(-1.15, 2.2, .51); r = _az(14)
    junta([q for i in range(9) for q in (lambda x, z, k: [caja((x, 2.585, z), (.17, .008, .21), BLA, rot=0, bisel=0), caja((x, 2.578, z + .02), (.145, .006, .14), mat("instant%d" % k, ((.60, .34, .18), (.18, .36, .42), (.32, .42, .18))[k], .6), bisel=0)])(-2.75 + .22 * (i % 5) + .08 * (i // 5), 1.95 - .27 * (i // 5), i % 3)], "fotos_a")
    for a, b in (((-3.0, 2.5, 2.42), (-1.05, 2.5, 2.38)), ((-3.02, 2.4, 2.42), (-3.02, -1.8, 2.40))): guirnalda(a, b, 11, .13, ((1, .70, .34),), .022, 5)
    if noche: interior(b=.12); luz_area((-1.5, -3.4, 2.3), (0, .3, 1), 24, 1.8, (1, .80, .56)); luz_area((-.35, 2.3, 1.7), (.2, -1, .7), 15, 1.0, (.42, .56, 1)); lampara_techo(2.35, .15, 1.75, 42); _pt((1.8, 1.95, 1.55), 14, .15)
    else: interior(b=.7); luz_area((-.35, 2.2, 1.9), (0, -.4, .6), 75, 1.2, (.94, .96, 1)); luz_area((-1.5, -3.4, 2.4), (0, .3, 1), 80, 2, (1, .92, .80))
    return gira
