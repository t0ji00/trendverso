"""PAISAJES NUEVOS. Se actúa alrededor de (0, 0), con la cámara en −Y. Devuelven fn(s, fr, clave) para `extra` (las olas o las luces se mueven).
  playa(hora)     arena, orilla con espuma que va y viene, palmeras, sombrillas y mar hasta el horizonte      dia | atardecer | noche
  parque(hora) · montana(hora) · mercado(hora, gente_)      sendero con estanque · picos nevados · pasillo de puestos con gente
  mirador(hora)   terraza alta con baranda y catalejo sobre una ciudad que se pierde a lo lejos                dia | atardecer | noche"""
from escenarios import *
from escenarios import _cielo_hora, _suave, _pt, _az
import motor as _M
def _aire(c, no): a = np.clip(np.array((c or {}).get("horizonte", (.6, .7, .8)))[:3], .02, 2); return np.array((.03, .045, .10)) if no else mezc(a / a.max(), (.75, .75, .75), .35) * .52
def playa(hora="atardecer"):
    """libre para actuar: x −3..3, y −3..4. La orilla está en y≈8"""
    no = hora == "noche"; c = _cielo_hora(hora, (-.62, .55) if hora == "atardecer" else (-.72, -.60)); aire = _aire(c, no); r = _az(3); k0 = .35 if no else 1.
    xs, ys = np.linspace(-60, 60, 150), np.concatenate([np.linspace(-14, 11, 90), np.linspace(12, 16, 4)]); X, Y = np.meshgrid(xs, ys); al = lambda x, y: -.075 * np.maximum(0, y - 5) + .035 * np.sin(x * 1.1 + .6 * np.sin(y)) * np.sin(y * .9 + 1) * np.clip((5 - y) / 3, 0, 1) * np.clip((np.hypot(x, y - .5) - 2.2) / 2, 0, 1) + .9 * np.clip((np.abs(x) - 9) / 22, 0, 1) ** 1.4 * np.clip((9 - y) / 8, 0, 1)
    Z = al(X, Y) + .002; moj = np.clip((Y - 6.4) / 1.6, 0, 1)[..., None]; C = (np.array((.60, .47, .31)) * (1 - moj) + np.array((.27, .20, .13)) * moj) * k0 * (1 + r.normal(0, .035, (*X.shape, 1))); nx, ny = len(xs), len(ys); I = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)).ravel()
    _suave(_M.masa("arena", np.c_[X.ravel(), Y.ravel(), Z.ravel()], np.stack([I, I + 1, I + nx + 1, I + nx], 1), C.reshape(-1, 3), mat("arena", (.6, .47, .3), .95, vcol=True))); bpy.data.objects["arena"].visible_shadow = False      # su sombra rayaba la lámina de agua, que va casi pegada
    ag = mat("mar", (.02, .10, .14) if not no else (.008, .02, .045), .12, 0, bump=.8, esc=.9); ag["olas"] = [.62, 11.]; ex, ey = np.concatenate([-np.geomspace(800, 24, 40), np.linspace(-22, 22, 90), np.geomspace(24, 800, 40)]), np.concatenate([np.linspace(6.5, 60, 170), np.geomspace(61, 1200, 60)]); MX, MY = np.meshgrid(ex, ey); I2 = (np.arange(len(ey) - 1)[:, None] * len(ex) + np.arange(len(ex) - 1)).ravel(); mar = _suave(_M.masa("mar", np.c_[MX.ravel(), MY.ravel(), np.full(MX.size, -.27)], np.stack([I2, I2 + 1, I2 + len(ex) + 1, I2 + len(ex)], 1), np.ones((MX.size, 3)), ag)); es = mat("espuma", tuple(np.array((.68, .70, .70)) * (k0 ** .5)), .9); O = []
    for j in range(4):      # orillas de espuma: cintas onduladas que van y vienen
        u = np.linspace(-32, 32, 260); b = .30 * np.sin(u * .33 + 2 * j) + .13 * np.sin(u * 1.1 + j) + .05 * np.sin(u * 3.7 + 3 * j); w = (.10 + .07 * np.sin(u * .9 + j) + .05 * np.sin(u * 4.3 + j)) * (1 + .5 * j); o = obj("espuma", [(x, q, 0) for x, q in zip(u, b)] + [(x, q + abs(v) + .03, 0) for x, q, v in zip(u, b, w)], [(i, i + 1, i + 261, i + 260) for i in range(259)], es, True); O.append((o, j))
    for s_ in (-1, 1): palmera(s_ * 5.2, 5.0, 6.8, 3 + s_, .05, luz=no); palmera(s_ * 8.2, 2.2, 7.8, 13 + s_, .1); palmera(s_ * 11.5, 5.6, 8.6, 23 + s_, .2, luz=no)
    sombrilla(-2.7, 4.3); tumbona(-3.4, 4.6, 180, (.62, .30, .20)); tumbona(-2.0, 4.6, 180); sombrilla(3.1, 5.0, 1.5, 2.6, (.16, .36, .42)); tumbona(3.1, 5.2, 180, (.62, .48, .14))
    bm = _M.Masa(); [esfera(bm, (float(x), float(y), .0), float(q), 2) for x, y, q in zip(r.uniform(-7, 7, 46), r.uniform(-4, 6.4, 46), r.uniform(.012, .035, 46))]; me = bm.malla("conchas"); me.materials.append(mat("concha", (.66, .56, .46), .5)); _M.COL.objects.link(bpy.data.objects.new("conchas", me))
    for x, y, L_, h in ((-190, 420, 150, 34), (150, 520, 210, 52)):      # islas al fondo
        a = np.linspace(0, 1, 60); hh = .62 * h * np.sin(math.pi * a) ** 1.7 * (.74 + .16 * np.sin(a * 13 + x) + .08 * np.sin(a * 29 + x) + .04 * np.sin(a * 61)); cc = mezc(np.array((.10, .16, .08)) * k0, aire, .62); vv = np.concatenate([np.c_[x + L_ * (a - .5), np.full(60, y), np.full(60, -.5)], np.c_[x + L_ * (a - .5), np.full(60, y + 12.), hh]]); I = np.arange(59); _suave(_M.masa("isla", vv, np.stack([I, I + 1, I + 61, I + 60], 1), np.repeat(cc[None], 120, 0), mat("lejos", (.2, .3, .2), 1, vcol=True)))
    if no: guirnalda((-5.2, 5.0, 3.4), (0, 4.6, 3.1), 10, .45, ((1, .70, .34),), .05, 10); guirnalda((0, 4.6, 3.1), (5.2, 5.0, 3.4), 10, .45, ((1, .70, .34),), .05, 10); cil((0, 4.6, 1.55), .03, 3.1, NOGAL()); luz_area((-3, -5, 4), (0, 0, 1.2), 85, 2.2, (1, .78, .52)); luz_area((5, 4, 6), (0, 0, 1), 60, 4, (.40, .55, 1))
    else: luz_area((-3.2, -5, 3.4), (0, 0, 1.2), 95 if hora == "atardecer" else 60, 3, (1, .88, .74))
    bruma(tuple(np.clip(aire * (1.1 if no else 1.35), 0, 1)), 60, 700, .75)
    pide("mar", semilla=3, reemplaza=["mar", "espuma"], luz=float(k0), noche=no)
    def olas(s, fr, clave):
        for o, j in O: f = s * .9 - j * 1.35; y = 7.6 + j * .95 + .42 * math.sin(f); poner(o, fr, clave, (.25 * math.sin(s * .3 + j), y, max(-.255, -.075 * (y - 5) + .012)))
        poner(mar, fr, clave, (0, .42 * .5 * math.sin(s * .9), .012 * math.sin(s * .9)))
    return olas
def mirador(hora="noche"):
    """libre para actuar: x −3..3, y −3..1.6. Baranda en y=2.4; la ciudad empieza 38 m más abajo"""
    no = hora == "noche"; ta = hora == "atardecer"; c = _cielo_hora(hora, (-.62, .55) if ta else (-.72, -.60)); aire = _aire(c, no); r = _az(9); k0 = .16 if no else (.65 if ta else 1.); Z0 = -38.
    suelo(-14, 14, -9, 2.7, -.25, 0, mtex("mirador_p", "adoquin", (1.0, .92, .82)), "mirador"); caja((0, 2.62, -.9), (28, .35, 1.9), BOR, bisel=.02); L = []
    for x in np.arange(-13.5, 13.6, 1.5): L += [caja((x, 2.4, .54), (.07, .07, 1.08), NEG, bisel=.01)]
    L += [caja((0, 2.4, z), (27, .05 if z < 1 else .11, .035 if z < 1 else .06), NEG if z < 1 else NOGAL(), bisel=.008) for z in (.18, .42, .66, .88, 1.10)]; junta(L, "baranda")
    cx, cy = 1.55, 1.75; junta([cil((cx, cy, .55), .05, 1.1, MET), cil((cx, cy, .03), .20, .06, NEG), caja((cx, cy, 1.18), (.12, .12, .16), NEG, bisel=.02), cil((cx - .055, cy + .02, 1.34), .055, .40, MET, "Y"), cil((cx + .055, cy + .02, 1.34), .055, .40, MET, "Y")], "catalejo"); [maceton(s_ * 3.3, 1.7, 1.1) for s_ in (-1, 1)]
    for s_ in (-1, 1): x = s_ * 4.6; junta([caja((x, .9, .44), (1.7, .42, .06), NOGAL()), caja((x, 1.12, .74), (1.7, .05, .34), NOGAL())] + [caja((x + q, .9, .21), (.06, .38, .42), NEG) for q in (-.7, .7)], "banco"); cil((s_ * 2.55, 2.2, 1.5), .035, 3.0, NEG); esf_luz((s_ * 2.55, 2.2, 3.08), .13, 2.6 if no or ta else .4); (no or ta) and _pt((s_ * 2.45, 1.9, 2.85), 46, .12)
    n = 1500; y = 45 + 560 * r.uniform(0, 1, n) ** 1.35; x = r.uniform(-1, 1, n) * (40 + y * .62); x, y = np.round(x / 17) * 17 + r.uniform(-3, 3, n), np.round(y / 19) * 19 + r.uniform(-3, 3, n); w, d = r.uniform(9, 14, n), r.uniform(9, 14, n); cen = np.exp(-((x - 60) ** 2 + (y - 330) ** 2) / 150 ** 2); h = r.uniform(7, 20, n) + cen * r.uniform(10, 95, n); h = np.minimum(h, -Z0 - 5 + np.maximum(0, y - 150) * .35)
    U = np.array([(a, b, e) for e in (0, 1) for a, b in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]); vv = U[None] * np.stack([w, d, h], 1)[:, None] + np.stack([x, y, np.full(n, Z0)], 1)[:, None]; Fc = np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]); pal = np.array(((.42, .36, .30), (.30, .32, .35), (.46, .40, .30), (.24, .26, .30), (.40, .27, .21))); kk = np.clip((y - 90) / 620, 0, .82)[:, None]; col = mezc(pal[r.integers(0, 5, n)] * k0 * r.uniform(.75, 1.2, (n, 1)), aire, kk)
    _M.masa("ciudad", vv.reshape(-1, 3), (Fc[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 4), np.repeat(col, 8, 0), mat("lejos_c", (.3, .3, .3), .9, vcol=True)); suelo(-700, 700, 3, 900, Z0 - .5, Z0, mat("calle_c", tuple(mezc(np.array((.16, .16, .17)) * k0, aire, .35)), .95), "calle_c")
    pide("ciudad", semilla=9, reemplaza=["ciudad", "ventanas_c0", "ventanas_c1", "ventanas_c2"], piso=Z0, oscuro=.22 if no else (.65 if ta else .70), encendidas=.42 if no else (.24 if ta else 0), bruma=[110, 780, .78] + [float(q) for q in np.clip(aire * (1.1 if no else 1.2), 0, 1)], cajas=np.round(np.c_[x, y, w, d, h], 2).tolist())
    P, T = [], []      # ventanas encendidas: las que miran a la cámara, en una sola malla por color
    for i in range(n):
        nv = int(r.uniform(.15, 1) * (h[i] * w[i] / 11) * (1 if no else (.45 if ta else 0)));
        if nv: g = r.integers(0, max(1, int(w[i] / 1.7)), nv); q = r.integers(0, max(1, int(h[i] / 2.6)), nv); P.append(np.c_[x[i] - w[i] / 2 + .9 + g * 1.7, np.full(nv, y[i] - d[i] / 2 - .06), Z0 + 1.6 + q * 2.6]); T.append(r.integers(0, 3, nv))
    if P:
        P, T = np.concatenate(P), np.concatenate(T); F = np.array(((-.42, 0, -.62), (.42, 0, -.62), (.42, 0, .62), (-.42, 0, .62)))
        for j, (cc, e) in enumerate((((1, .66, .32), 2.2), ((1, .82, .55), 1.7), ((.62, .78, 1), 1.3))): Q = P[T == j]; len(Q) and _M.masa("ventanas_c%d" % j, (Q[:, None] + F[None]).reshape(-1, 3), np.arange(len(Q) * 4).reshape(-1, 4), np.ones((len(Q) * 4, 3)), mat("ventana_c%d" % j, cc, .5, emi=e))
    A = []      # avenida con autos: dos filas de luces que avanzan (blancas vienen, rojas van)
    for s_, cc in ((-1, (1, .88, .66)), (1, (1, .06, .03))):
        bm = _M.Masa(); [esfera(bm, (22 + s_ * 2.2 + o_, float(yy), Z0 + .9), .42, 1) for yy in np.arange(40, 420, 13.) for o_ in (-.7, .7)]; me = bm.malla("autos_c"); me.materials.append(mat("auto_c%d" % (s_ + 1), cc, .5, emi=2.6 if no or ta else .5)); o = bpy.data.objects.new("autos_c", me); _M.COL.objects.link(o); A.append((o, s_))
    if no: luz_area((-3, -5, 4), (0, 0, 1.2), 85, 2.2, (1, .78, .52)); luz_area((4, 2, 5), (0, 0, 1.2), 55, 3, (.40, .55, 1))
    else: luz_area((-3.2, -5, 3.4), (0, 0, 1.2), 95 if ta else 60, 3, (1, .88, .74))
    bruma(tuple(np.clip(aire * (1.1 if no else 1.35), 0, 1)), 80, 900, .6)
    return lambda s, fr, clave: [poner(o, fr, clave, (0, s_ * ((s * 9.) % 13.), 0)) for o, s_ in A]
from mundos import _planta_varios, _alto
from ambiente import multitud, ondea, pide
def _pocas_sombras(k=1):
    """apaga las luces sin energía y deja con sombra solo las k más cercanas: con más, los materiales no caben en la tarjeta gráfica"""
    P = [o for o in _M.COL.objects if o.type == "LIGHT" and o.data.type == "POINT"]
    for o in [o for o in P if o.data.energy <= 0]: bpy.data.objects.remove(o); P.remove(o)
    for i, o in enumerate(sorted(P, key=lambda o: o.location.length)): o.data.use_shadow = i < k
def parque(hora="dia", cesped=True):
    """parque con sendero que se aleja, estanque, bancos, faroles y árboles. libre para actuar: x −2..2, y −3..4   (dia | atardecer)"""
    paisaje("campo", "atardecer_calido" if hora == "atardecer" else "dia_nubes", (-.62, -.70), 4.4, casa=False, flores_=False); r = _az(21); ta = hora == "atardecer"
    cx = lambda y: .9 * math.sin(y * .11) * min(1, max(0, y) / 8); Y = np.linspace(-12, 46, 90); vv = [(cx(y) + s_ * 1.7, y, .012) for y in Y for s_ in (-1, 1)]; obj("sendero", vv, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(89)], mtex("sendero", "grava" if False else "tierra", (1.35, 1.12, .88)))
    junta([caja((cx(y) + s_ * 1.76, y, .03), (.10, .66, .10), BOR, bisel=.02) for y in np.arange(-11.6, 45, .68) for s_ in (-1, 1)], "bordillo")
    a = np.linspace(0, TAU, 80, False); q = 1 + .12 * np.sin(a * 3 + 1) + .06 * np.sin(a * 5); L = [(9.2 + 5.4 * k * math.cos(t), 15 + 6.2 * k * math.sin(t), .025) for t, k in zip(a, q)]; ag_e = mat("agua_e", (.03, .10, .10), .06, 0, bump=.35, esc=1.6); ag_e["agua"] = [.045, .8, 0.]; obj("estanque", L, [tuple(range(80))], ag_e); bm = _M.Masa(); [esfera(bm, (x * 1.0, y, .06), (float(r.uniform(.16, .36)), float(r.uniform(.16, .30)), float(r.uniform(.10, .20))), 2) for x, y, _ in L]; me = bm.malla("piedras_e"); me.materials.append(mtex("roca_e", "roca", (1.0, .98, .92))); _M.COL.objects.link(bpy.data.objects.new("piedras_e", me))
    P = np.array([(-4.6, 6.5), (4.5, 8.4), (-5.4, 12.6), (-4.2, 19), (3.9, 25), (-4.8, 27), (5.2, 33), (-7.6, 3.6), (7.4, 4.2), (-9.4, 9.5)]); _planta_varios("arbol", P[:, 0], P[:, 1], np.full(len(P), -.1), r.uniform(1.25, 1.85, len(P)), (.13, .24, .05))
    for y, s_ in ((3.6, -1), (9.6, 1), (15.8, -1)): x = cx(y) + s_ * 2.35; o = junta([caja((0, 0, .44), (1.6, .42, .05), NOGAL()), caja((0, .21, .74), (1.6, .05, .30), NOGAL())] + [caja((q_, 0, .21), (.06, .38, .42), NEG) for q_ in (-.65, .65)], "banco_p"); o.location = (x, y, 0); o.rotation_euler.z = -s_ * math.pi / 2 * -1
    for y, s_ in ((1.8, 1), (8.2, -1), (14.6, 1), (21, -1)): x = cx(y) + s_ * 2.15; cil((x, y, 1.55), .04, 3.1, NEG); esf_luz((x, y, 3.2), .15, 2.4 if ta else .4); ta and _pt((x, y - .2, 3.0), 40, .15)
    [flores(a_, b, y, 80) for a_, b, y in ((-4.2, -2.4, 5.2), (2.6, 4.4, 6.0))]; luz_area((-3.2, -5, 3.4), (0, 0, 1.2), 80, 3, (1, .92, .80))
    o = bpy.data.objects["pasto"]; q = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", q); q = q.reshape(-1, 5, 3); b = q[:, 0]; cen = np.where(b[:, 1] > 0, .9 * np.sin(b[:, 1] * .11) * np.minimum(1, np.maximum(0, b[:, 1]) / 8), 0); fuera = (np.abs(b[:, 0] - cen) < 1.82) | (((b[:, 0] - 9.2) / 6.4) ** 2 + ((b[:, 1] - 15) / 7.2) ** 2 < 1); q[fuera, :, 2] = -.6; o.data.vertices.foreach_set("co", q.ravel())      # sin pasto en el sendero ni en el agua
    if cesped: ondea()
    return lambda s, fr, clave: None
def _pinos(nom, x, y, z, e, col, aire, k):
    """pinos en una sola malla: conos con borde quebrado"""
    r = _az(len(x)); vv, ff, cc = [], [], []; m = 11
    for a, b, c, q, kk in zip(x, y, z, e, k):
        for j in range(5):
            z0, z1, ra = c + q * (.10 + .17 * j), c + q * (.42 + .15 * j), q * (.24 - .042 * j); i0 = len(vv); g = r.uniform(0, 6); vv.append((a, b, z1)); cc.append(mezc(np.array(col) * (1.25 + .1 * j), aire, kk))
            for i in range(m): t = TAU * i / m + g; w = ra * (1 if i % 2 else .74); vv.append((a + w * math.cos(t), b + w * math.sin(t), z0 - (.03 * q if i % 2 else 0))); cc.append(mezc(np.array(col) * (.55 + .08 * j), aire, kk))
            ff += [(i0, i0 + 1 + i, i0 + 1 + (i + 1) % m) for i in range(m)]
    return _M.masa(nom, np.array(vv), np.array(ff), np.array(cc), mat("pino", (.05, .1, .04), .9, vcol=True))
def _rug(x, y, sem=0, oct_=6):
    """ruido de crestas (0..1) para montañas"""
    r = _az(sem + 90); T = r.random((64, 64)); s, a, t = 0., 1., 0.
    for o in range(oct_):
        u, v = x * 2 ** o + 7.3 * o, y * 2 ** o + 3.1 * o; i, j = np.floor(u).astype(int), np.floor(v).astype(int); f, g = u - i, v - j; f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g); q = lambda a_, b_: T[(i + a_) % 64, (j + b_) % 64]
        n = (q(0, 0) * (1 - f) + q(1, 0) * f) * (1 - g) + (q(0, 1) * (1 - f) + q(1, 1) * f) * g; s = s + a * (1 - np.abs(2 * n - 1)) ** 1.6; t += a; a *= .5
    return s / t
def montana(hora="dia"):
    """mirador de roca frente a un valle con pinos y picos nevados. libre para actuar: x −3..3, y −3..2   (dia | atardecer)"""
    ta = hora == "atardecer"; c = _cielo_hora(hora, (-.72, -.50)); aire = _aire(c, False); n, m = 320, 200; a = np.linspace(-1.15, 1.15, n); d = np.geomspace(9, 1500, m); A, D = np.meshgrid(a, d); X, Y = D * np.sin(A), D * np.cos(A)
    h = _rug(X / 420 + 3, Y / 420 + 1); s_ = lambda a_, b_: np.clip((D - a_) / (b_ - a_), 0, 1) ** 2 * (3 - 2 * np.clip((D - a_) / (b_ - a_), 0, 1)); Z = -5 - 48 * s_(8, 90) + 38 * s_(260, 900) + s_(380, 1250) * (390 * h ** 1.7 - 10) + s_(20, 80) * 7 * _rug(X / 60, Y / 60, 3, 4)
    gx, gy = np.gradient(Z, axis=1) / np.maximum(1e-3, np.hypot(np.gradient(X, axis=1), np.gradient(Y, axis=1))), np.gradient(Z, axis=0) / np.maximum(1e-3, np.gradient(D, axis=0)); pen = np.hypot(gx, gy); nieve = np.clip((Z - 120 - 40 * _rug(X / 90, Y / 90, 5, 4)) / 26, 0, 1) * np.clip(1.75 - pen * .95, 0, 1); roca = np.clip((pen - .55) / .4 + (Z - 90) / 60, 0, 1); C = mezc(np.array((.095, .165, .045)), np.array((.24, .22, .21)), roca[..., None]); C = C * (1 - nieve[..., None]) + np.array((.66, .68, .70)) * nieve[..., None]
    I = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).ravel(); _suave(_M.masa("montes", np.c_[X.ravel(), Y.ravel(), Z.ravel()], np.stack([I, I + 1, I + n + 1, I + n], 1), C.reshape(-1, 3), mat("monte_m", (.3, .3, .3), .95, bump=.8, esc=.6, vcol=True)))
    r = _az(4); k = 2600; an, di = r.uniform(-.8, .8, k), 34 * (12 ** r.random(k)); i, j = np.clip(np.searchsorted(d, di), 0, m - 1), np.clip(((an + 1.15) / 2.3 * (n - 1)).astype(int), 0, n - 1); ok = (pen[i, j] < 1.1) & (Z[i, j] < 70); _pinos("pinos", (di * np.sin(an))[ok], (di * np.cos(an))[ok], Z[i, j][ok] - .6, r.uniform(7, 14, k)[ok], (.045, .10, .035), aire, np.zeros(int(ok.sum())))
    _pinos("pinos_c", np.array((-5.4, -7.6, 5.8, 8.4, -9.8)), np.array((5.2, 8.5, 6.4, 9.6, 5.0)), np.array((-1.8, -5, -2.2, -6, -2.)), np.array((8.5, 11, 9.2, 12.5, 9.)), (.045, .10, .035), aire, np.zeros(5))
    w = 46; x, y = np.meshgrid(np.linspace(-11, 11, w), np.linspace(-10, 5.5, w)); bo = 3.1 + .7 * np.sin(x * .8) + .4 * np.sin(x * 2.1 + 1); z = .09 * _rug(x / 2.2, y / 2.2, 7, 4) - .06 - np.maximum(0, y - bo) ** 1.25 * 3.2; I = (np.arange(w - 1)[:, None] * w + np.arange(w - 1)).ravel(); o = _M.masa("saliente", np.c_[x.ravel(), y.ravel(), z.ravel()], np.stack([I, I + 1, I + w + 1, I + w], 1), np.ones((w * w, 3)) * .5, mtex("roca_m", "roca", (1.15, 1.10, 1.02))); _suave(o)
    cerca(-6.4, 6.6, 2.6, 1.0); bm = _M.Masa(); [esfera(bm, (float(a_), float(b_), .05), (float(q), float(q) * .8, float(q) * .6), 2) for a_, b_, q in zip((-3.4, -3.0, 3.5, 4.1, -4.4, 2.9), (1.5, 1.0, 1.7, .8, .2, 1.9), (.42, .22, .50, .30, .5, .2))]; me = bm.malla("rocas_m"); me.materials.append(mtex("roca_m", "roca", (1.15, 1.10, 1.02))); _M.COL.objects.link(bpy.data.objects.new("rocas_m", me)); pasto(-6, 6, -1, 2.4, 900, .16, .0)
    luz_area((-3.2, -5, 3.4), (0, 0, 1.2), 95 if ta else 60, 3, (1, .88, .74)); bruma(tuple(np.clip(aire * 1.35, 0, 1)), 90, 1500, .72); return lambda s, fr, clave: None
def mercado(hora="dia", gente_=26, t0=0.):
    """pasillo de puestos con toldos que se aleja hacia una arcada, con gente. libre para actuar: x −1.5..1.5, y −3..2.5   (dia | noche)"""
    no = hora == "noche"; c = cielo("noche", (-.62, -.70), 5.2, 0, None, camara=False, color_fondo=(.014, .024, .070)) if no else _cielo_hora(hora, (-.62, -.70)); r = _az(6); suelo(-26, 26, -10, 44, -.12, 0, mtex("mercado_p", "adoquin", (1.05, .95, .84)), "mercado"); COL_ = ((.62, .10, .07), (.10, .34, .34), (.66, .44, .08), (.16, .26, .10), (.44, .12, .24)); FRU = ((.60, .07, .04), (.90, .52, .05), (.30, .42, .06), (.62, .30, .04), (.34, .06, .16)); k = 0
    for y in np.arange(1.6, 25, 3.3):
        for s_ in (-1, 1):
            x = s_ * 3.15; L = []; ma = NOGAL(); L += [cil((x + s_ * a, y + b, 1.2), .028, 2.4 + (.35 if a > 0 else 0), ma) for a in (-.75, .95) for b in (-1.35, 1.35)]; L += [caja((x + .1 * s_, y, .72), (1.25, 2.6, .06), ma), caja((x - s_ * .50, y, .36), (.03, 2.6, .70), mat("faldon%d" % (k % 5), tuple(q * .8 for q in COL_[k % 5]), .9, bump=.3, esc=120))]; junta(L, "puesto_m")
            A = [], []; h = lambda u: 2.72 - .62 * u - .10 * math.sin(math.pi * u)      # toldo a rayas
            for i in range(10):
                y0, y1 = y - 1.5 + .30 * i, y - 1.5 + .30 * (i + 1); us = np.linspace(0, 1, 5); vv = [(x + s_ * (1.1 - 2.1 * u), yy, h(u)) for u in us for yy in (y0, y1)] + [(x - s_ * 1.0, yy, h(1) - .20) for yy in (y0, y1)]; o = obj("toldo", vv, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(5)], mat("lona_m%d" % (k % 5), COL_[k % 5], .9) if i % 2 else mat("lona_mb", (.66, .62, .54), .9)); A[i % 2].append(o)
            for B in A: o = junta(B, "toldo"); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .012
            for j, yy in enumerate((-.95, -.32, .32, .95)):
                f = FRU[(k + j) % 5]; caja((x - .05 * s_, y + yy, .82), (.62, .52, .14), mat("cajon_m", (.46, .30, .16), .9)); bm = _M.Masa(); [esfera(bm, (x - .05 * s_ + (a - 2.5) * .10 + float(r.uniform(-.01, .01)), y + yy + (b - 2) * .10, .92 + float(r.uniform(0, .05))), .056, 1 if y > 9 else 2) for a in range(6) for b in range(5)]; me = bm.malla("fruta_m"); me.materials.append(mat("fruta_m%d" % ((k + j) % 5), f, .45)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); _M.COL.objects.link(bpy.data.objects.new("fruta_m", me))
            if no and y < 8.5: _pt((x - s_ * .2, y, 2.05), 22, .08); 
            esf_luz((x - s_ * .2, y, 2.15), .06, 3. if no else .8); k += 1
    for y in np.arange(3.2, 24, 4.0): guirnalda((-2.3, y, 3.2), (2.3, y, 3.2), 8, .35, ((1, .70, .34),), .045, 0)
    fachada_club(30, 9, 3.6, no); [caja((s_ * 11, 18, 4.2), (8, 40, 8.4), ESTUCO(), "medianera") for s_ in (-1, 1)]; [caja((s_ * 6.97, y, 5.0), (.06, 1.0, 1.7), CALIDA(1.4) if no and (int(y) % 3) else mat("vidrio", (.05, .09, .12), .06, .2), "vent_m", bisel=0) for s_ in (-1, 1) for y in np.arange(2, 28, 2.8)]
    if no: luz_area((-3, -5, 4.2), (0, 0, 1.2), 210, 2.2, (1, .80, .56)); luz_area((0, 9, 9), (0, 11, 0), 900, 6, (.62, .70, 1))
    else: luz_area((-3.2, -5, 3.4), (0, 0, 1.2), 60, 3, (1, .92, .80))
    _pocas_sombras(1 if no else 0)
    aire = _aire(c, no); bruma(tuple(np.clip(aire * (1.1 if no else 1.35), 0, 1)), 30, 260, .6); return multitud(gente_, t0, (-1.9, 1.9), (4.5, 26), .7, eje="y", libre=lambda x, y: y < 7 and abs(x) < .8) if gente_ else (lambda s, fr, clave: None)
