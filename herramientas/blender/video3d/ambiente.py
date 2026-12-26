"""AMBIENTE QUE SE MUEVE, barato: solo mueve o gira piezas, así que Three.js lo dibuja. Todas devuelven fn(s, fr, clave) para `extra`; júntalas con  extra = a_la_vez(viento(), pajaros(), …)"""
from actuacion import *
import json, motor as _M
def pide(tipo, pos=(0, 0, 0), giro=0., escala=1., semilla=1, reemplaza=(), **datos):
    """pide a Three.js (naturaleza.ts) una pieza de naturaleza o ciudad. reemplaza = nombres de las mallas sencillas que no deben salir en el video"""
    sc = bpy.context.scene; L = json.loads(sc.get("naturaleza", "[]")); L.append(dict(tipo=tipo, semilla=int(semilla), pos=[float(q) for q in pos], giro=float(giro), escala=float(escala), datos=dict(datos, reemplaza=list(reemplaza)))); sc["naturaleza"] = json.dumps(L)
def a_la_vez(*fs):
    fs = [f for f in fs if callable(f)]
    def g(s, fr, c): [f(s, fr, c) for f in fs]
    return g
def _pivote(o, p):
    """cambia el centro de giro de una malla sin moverla"""
    if o.data.users > 1: o.data = o.data.copy()
    M = o.matrix_basis.copy(); o.data.transform(Matrix.Translation(-(M.inverted() @ V(p)))); o.location = V(p)
def _raiz(n): return n.split(".")[0]
def _centro(o): B = [o.matrix_basis @ V(b) for b in o.bound_box]; return V([(min(b[i] for b in B) + max(b[i] for b in B)) / 2 for i in range(3)]), max(b.z for b in B)
def viento(fuerza=1.):
    """mece copas de palmeras, lonas de sombrillas y cortinas que ya estén en la escena. Llámala después de armar el lugar. fuerza .5 brisa · 1 normal · 2 tormenta"""
    T = list(_M.COL.objects); cocos = [_centro(o)[0] for o in T if _raiz(o.name) == "cocos"]; X = []
    for o in T:
        n = _raiz(o.name)
        if n == "palma_h" and cocos: c = _centro(o)[0]; p = min(cocos, key=lambda q: (q - c).length); _pivote(o, p); X.append((o, V(o.rotation_euler), 2.6, p.x * .35 + p.y * .2))
        elif n == "sombrilla": X.append((o, V(o.rotation_euler), .5, o.location.x * .35))
        elif n == "cortina" and o.type == "MESH" and o.parent: c, z = _centro(o); _pivote(o, (c.x, c.y, z)); X.append((o, V(o.rotation_euler), 1.3, c.x))
    def g(s, fr, clave):
        for o, e, a, k in X: r = .55 + .45 * math.sin(s * .55 + k); b = R(a * fuerza) * r; poner(o, fr, clave, eul=(e.x + b * math.sin(s * 1.9 + k), e.y + b * (.45 + .8 * math.sin(s * 1.35 + k * 1.3)), e.z))
    g.piezas = len(X); return g
def pajaros(n=5, centro=(0, 40, 14), vel=4.5, t0=0., sem=0, e=1., col=(.05, .05, .06), lado=1):
    """bandada en V que cruza el cielo aleteando y planeando. t0 = segundo en que pasa por `centro`"""
    r = np.random.default_rng(sem + 71); m = mat("pajaro%d" % int(col[0] * 99), col, .8); L = []
    for i in range(n):
        G = grupo("pajaro"); bm = _M.Masa(); esfera(bm, (0, 0, 0), (.30 * e, .065 * e, .06 * e), 2); esfera(bm, (.27 * e, 0, .03 * e), (.08 * e, .05 * e, .05 * e), 2); me = bm.malla("pajaro_c"); me.materials.append(m); o = bpy.data.objects.new("pajaro_c", me); _M.COL.objects.link(o); o.parent = G; al = []
        for s_ in (-1, 1): w = obj("pajaro_a", [(.12 * e, 0, 0), (-.12 * e, 0, 0), (-.13 * e, s_ * .34 * e, .03 * e), (.13 * e, s_ * .36 * e, .03 * e), (-.16 * e, s_ * .78 * e, 0)], [(0, 1, 2, 3), (3, 2, 4)], m); q = w.modifiers.new("s", "SOLIDIFY"); q.thickness = .012 * e; w.parent = G; al.append((w, s_))
        k = (i + 1) // 2; L.append((G, al, V((-k * 1.3 * e, (1 if i % 2 else -1) * k * 1.1 * e, r.uniform(-.3, .3))), r.uniform(0, 6), r.uniform(7.5, 9.5)))
    def g(s, fr, clave):
        for G, al, d, f, w in L:
            pl = su(.5 + 1.4 * math.sin(s * .8 + f)); poner(G, fr, clave, V(centro) + V((lado * (vel * (s - t0) + d.x), d.y, d.z + .25 * math.sin(s * .9 + f))), (0, 0, 0 if lado > 0 else math.pi))
            for o, s_ in al: poner(o, fr, clave, eul=(s_ * (R(12) + R(34) * pl * math.sin(s * w + f)), 0, 0))
    return g
def cruza(objeto, y, vel=7., x0=-30., t0=0., z=0., ruedas=(), dura=4.):
    """hace pasar un auto, autobús o carrito por el fondo. objeto = el grupo (taxi()["g"], autobus()["g"]…) con el frente a +X; vel negativa = al revés.
    Llámala con el lugar ya armado: revisa el recorrido de `dura` segundos y, si algo estorba, usa la y libre más cercana y lo avisa; si no hay ninguna, falla"""
    from choques import mapa, carril
    bpy.context.view_layer.update(); B = np.array([(o.matrix_world @ V(b))[:] for o in [objeto, *objeto.children_recursive] if o.type == "MESH" for b in o.bound_box]) - np.array(objeto.matrix_world.translation); la, an = np.ptp(B[:, 0]), np.ptp(B[:, 1]); a, b = sorted((x0, x0 + vel * dura)); q = carril(mapa({objeto}, z), y, a - la / 2, b + la / 2, an)
    if q is None: raise ValueError("cruza: no hay paso libre entre x %.0f y %.0f cerca de y=%.1f; cambia x0, dura o el lugar" % (a, b, y))
    if q != y: print("RECORRIDO: en y=%.1f chocaba con algo; pasa por y=%.2f" % (y, q))
    def g(s, fr, clave):
        x = x0 + vel * (s - t0); poner(objeto, fr, clave, (x, q, z + .006 * math.sin(s * 13)), (0, 0, 0 if vel > 0 else math.pi)); [poner(w, fr, clave, eul=(0, abs(x - x0) / r, 0)) for w, r in ruedas]
    g.y = q; return g
def polvo(centro=(0, .5, 1.5), ancho=2.6, fondo=2.4, alto=2.2, n=110, col=(1, .86, .62), brillo=.30, r=.0019, sem=0):
    """motas que flotan en la luz: tres capas que derivan distinto. Mejor delante de algo oscuro o dentro de un haz()"""
    a = np.random.default_rng(sem + 5); m = mat("mota", col, .5, emi=brillo); L = []
    for c in range(3):
        bm = _M.Masa(); [esfera(bm, tuple(a.uniform(-.5, .5, 3) * (ancho, fondo, alto)), r * float(a.uniform(.6, 1.5)), 1) for _ in range(n // 3)]; me = bm.malla("motas"); me.materials.append(m); o = bpy.data.objects.new("motas", me); _M.COL.objects.link(o); L.append((o, 1.7 * c))
    def g(s, fr, clave): [poner(o, fr, clave, V(centro) + V((.10 * math.sin(s * .31 + k), .08 * math.sin(s * .23 + 2 * k), .09 * math.sin(s * .27 + 3 * k) + .012 * s)), (0, 0, .05 * math.sin(s * .2 + k))) for o, k in L]
    return g
def espia(cam, s, ancho=.62, col=(.05, .035, .025), d=.55, solo=None):
    """primer plano oscuro y borroso a los lados, como quien mira por una puerta entreabierta. Solo con cámara fija. ancho = parte del cuadro que queda libre · solo = -1 o 1 pone un único lado"""
    q, m, L = cam(s)[:3]; e = (m - q).normalized(); r = e.cross(V((0, 0, 1))).normalized(); w = 6.75 / L * d; an = 1.6 * w; ma = mat("jamba", col, .8); O = []
    for k in ((solo,) if solo else (-1, 1)): o = caja((0, 0, 0), (an, .04, 6 * w), ma, "jamba", bisel=.004); o.location = q + e * d + r * k * (w * ancho + an / 2); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Matrix((r, e, r.cross(e))).transposed().to_quaternion(); O.append(o)
    return O
def efectos(resplandor=.38, umbral=1., grano=.030, vineta=.30, niebla=None):
    """acabado de cine de toda la toma; solo lo dibuja Three.js. 0 quita un efecto. niebla=dict(dens=.05, alto=1., caida=.35, col=(.05, .06, .08), luz=1.) pone aire con volumen: las luces dejan rayos"""
    import json
    f = {k: v for k, v in dict(resplandor=resplandor, umbral=umbral, grano=grano, vineta=vineta).items() if v}
    if niebla: f["niebla"] = dict(dict(dens=.05, alto=1., caida=.35, col=(.05, .06, .08), luz=1.), **niebla)
    bpy.context.scene["fx"] = json.dumps(f)
def ondea(pasto=.045, hojas=.022):
    """césped y hojas que se mecen dentro del motor (no crea animación en Blender). Llámala después de armar el lugar"""
    for n, a, t in (("pasto", pasto, 0.), ("hoja", hojas, 1.), ("petalo", hojas, 1.)):
        m = bpy.data.materials.get(n)
        if m and a: m["ondea"] = [a, t]
_TELA_M = [(.10, .16, .28), (.42, .10, .12), (.08, .26, .24), (.34, .28, .20), (.50, .20, .05), (.26, .08, .16), (.44, .36, .10), (.62, .58, .50)]; _GALA_M = [(.30, .03, .05), (.03, .13, .10), (.05, .07, .20), (.46, .34, .14), (.20, .04, .16), (.42, .40, .38), (.05, .05, .06), (.40, .16, .14)]; _dirs_m = lambda n: [(math.cos(i * 2.39996) * math.sqrt(1 - z * z), math.sin(i * 2.39996) * math.sqrt(1 - z * z), z) for i in range(n) for z in (1 - 2 * (i + .5) / n,)]
_PELO_M = [(.05, .03, .02), (.16, .07, .03), (.30, .16, .05), (.40, .38, .36)]
def multitud(n, t0, x=(-8, 8), y=(4, 16), camina_=.6, piso=0., eje="x", sem=2, libre=None, dura=4., clima=None):
    """gente de fondo ligera, a más de 4 m de la cámara: n personas que comparten mallas, con ropa variada según el lugar. clima = "diario", "gala", "calor" o "frio"; si no se dice, se deduce del lugar. camina_ = parte que camina; el resto conversa de a dos. libre(x, y) → True donde no puede haber nadie. Cada recorrido de `dura` segundos esquiva solo lo que hay en el lugar y a las demás personas; si no caben todas, avisa. Llámala con el lugar ya armado. Devuelve fn(s, fr, clave) para `extra`"""
    import os
    if "multitud" in os.getenv("TV_SIN", ""): n = 0      # solo para medir cuánto cuesta
    r = np.random.default_rng(sem + 11); tin = mat("tinta", (.02, .018, .022), .46, var=0); mar = mat("marfil_multi", (.66, .63, .57), .5, var=.03); P = []; hechos = []; mallas = {}
    import prendas as PR
    if clima is None: N_ = {_raiz(o.name) for o in _M.COL.objects} | {m.name for m in bpy.data.materials}; clima = "gala" if "silla_gala" in {m.name for m in bpy.data.meshes} else "frio" if any("nieve" in q for q in N_) else "calor" if N_ & {"arena", "tumbona", "sombrilla", "palma_h"} else "diario"
    def malla(nom, m, f):
        if nom not in mallas: bm = _M.Masa(); f(bm); o = _M.fundir(nom, bm, m, .009 if nom == "m_ojos" else .014, 3); mallas[nom] = o.data; bpy.data.objects.remove(o)
        return mallas[nom]
    def pieza(nom, m, L):
        """L = lista de (puntos, caras) de prendas.py"""
        if nom not in mallas:
            V_, F_ = [], []
            for P, C in L(): F_ += [tuple(q + len(V_) for q in c) for c in C]; V_ += [tuple(map(float, p)) for p in P]
            o = obj(nom, V_, F_, m, True); mallas[nom] = o.data; bpy.data.objects.remove(o)
        return mallas[nom]
    def pon(me, G, loc=(0, 0, 0)): o = bpy.data.objects.new(me.name, me); _M.COL.objects.link(o); o.parent = G; o.location = loc; return o
    tm = lambda c: mat("tela_m" + "_".join("%d" % (q * 99) for q in c), c, .88); PA = _GALA_M if clima == "gala" else _TELA_M; HOM = [(.05, .05, .06), (.07, .09, .15), (.16, .15, .15), (.20, .13, .08)]
    def manga(c, larga, falda_=False):      # brazo que cuelga desde el hombro: tela hasta el codo o la muñeca y mano
        t = tm(c); k = "m_br%s%d" % (t.name, larga); fin = -.50 if larga else -.17; b = pieza(k, t, lambda: [_tubo_y([(0, 0, .034), (0, 0, .020), (0, 0, -.005), (0, -.004, -.10), (0, -.02, -.27)] + ([(0, -.07, fin)] if larga else []), [.010, .028, .036, .040, .036, .031] if larga else [.010, .028, .036, .041, .040], fin)]); q = malla("m_mano%d" % larga, tin, lambda b: ([tubo(b, (0, -.01, -.12), (0, -.02, -.27), .022, .022), tubo(b, (0, -.02, -.27), (0, -.07, -.52), .022, .021)] if not larga else []) + [tubo(b, (0, -.068, -.47), (0, -.075, -.54), .021, .022), esfera(b, (0, -.082, -.565), (.024, .034, .044), 1)]); return b, q
    def _tubo_y(P, r, fin):
        z = np.linspace(P[0][2], fin, 14); y = np.interp(-z, [-p[2] for p in P], [p[1] for p in P]); rr = np.interp(-z, [-p[2] for p in P], r); a = np.linspace(0, 6.2832, 16, False); V_ = [(q * math.cos(b), v + q * math.sin(b), w) for w, v, q in zip(z, y, rr) for b in a] + [((q - .006) * math.cos(b), v + (q - .006) * math.sin(b), w) for w, v, q in zip(z, y, rr) for b in a]; m = 16 * 14; F = [(j * 16 + i, (j + 1) * 16 + i, (j + 1) * 16 + (i + 1) % 16, j * 16 + (i + 1) % 16) for j in range(13) for i in range(16)]; return V_, F + [tuple(q + m for q in c[::-1]) for c in F] + [(13 * 16 + i, m + 13 * 16 + i, m + 13 * 16 + (i + 1) % 16, 13 * 16 + (i + 1) % 16) for i in range(16)] + [tuple(range(16))[::-1]]
    def persona(i, px, py):
        G = grupo("multi", (px, py, piso)); G.scale = (float(r.uniform(.92, 1.06)),) * 3; c = int(r.integers(len(PA))); h = int(r.integers(len(_PELO_M))); ella = bool(r.random() < .52); co = PA[c]; tipo = int(r.integers(4)); c2 = PA[(c + 3 + tipo) % len(PA)]; paso = 1.; tl = lambda f, n=30, v=16: PR.tela(f, n, v)
        pon(malla("m_cab", mar, lambda b: esfera(b, (0, 0, 1.675), (.150, .150, .160), 3)), G); pon(malla("m_ojos", tin, lambda b: [esfera(b, (s_ * .047, -.142, 1.69), (.015, .008, .024), 1) for s_ in (-1, 1)] + [tubo(b, (0, 0, 1.40), (0, 0, 1.55), .024)]), G)
        pe = int(r.integers(3)) if ella else 3; mp = mat("pelo_m%d" % h, _PELO_M[h], .6); casco = lambda b: [esfera(b, (V(d) * (.157 + .006 * math.sin(9 * d[0] + 5 * d[2]))) + V((0, .004, 1.685)), .020, 1) for d in _dirs_m(420) if d[2] > (.42 if d[1] < -.35 else -.05 if d[1] < .15 else -.42) + .05 * math.sin(7 * d[0])]
        pon(malla("m_pelo%d_%d" % (h, pe), mp, lambda b: (casco(b), [tubo(b, (.150 * math.cos(a), .02 + .135 * math.sin(a), 1.68), (.158 * math.cos(a) + .008 * math.sin(a * 9), .03 + .135 * math.sin(a), 1.47 if pe == 0 else 1.57), .026, .017) for a in np.linspace(-.25, math.pi + .25, 17)] if pe < 2 else [esfera(b, (0, .10, 1.83), (.058, .058, .054), 2)] if pe == 2 else None)), G)
        larga = clima != "calor" and (not ella or tipo != 0 or clima == "frio"); pant = None
        if ella and clima != "frio":
            if clima == "gala" or tipo in (0, 1):
                la = clima == "gala" and tipo != 3; f = PR.forma(.12 if la else .50, escote=.045, vuelo=(.215, .235) if la else (.185, .200), pliegues=9, hondo=.07); paso = .42 if la else .78; pon(pieza("m_ves%d%d" % (c, la), tm(co), lambda: [tl(f, 40, 24)]), G); g = PR.forma(1.155, arriba=1.185, escote=0, espalda=0, fuera=.007); pon(pieza("m_cin%d" % c, tm(tuple(q * .5 for q in co)), lambda: [tl(g, 30, 3)]), G); larga = larga and clima != "gala" and tipo == 1
                if clima == "calor" and tipo == 0: k = "lunares"; f0 = PR.forma(.50, escote=.045, vuelo=(.185, .200), pliegues=9, hondo=.07); pon(pieza("m_lun%d" % c, tm(PR.claro(co, .8)), lambda: [PR.estampa(f0, "lunares", 90)[0]]), G)
            elif tipo == 2: f = PR.forma(.50, arriba=1.15, escote=0, espalda=0, fuera=.006, vuelo=(.180, .195), pliegues=9, hondo=.07, talle=1.02); g = PR.forma(1.05, talle=0); paso = .78; pon(pieza("m_fal%d" % ((c + 5) % len(PA)), tm(c2), lambda: [tl(f, 40, 18)]), G); pon(pieza("m_blu%d" % c, tm(co), lambda: [tl(g)]), G)
            else: g = PR.forma(.93, talle=0); pon(pieza("m_blp%d" % c, tm(co), lambda: [tl(g)]), G); pant = HOM[tipo % 2 + 1]
        elif ella: f = PR.forma(.48, escote=.0, fuera=.014, vuelo=(.170, .185), pliegues=6, hondo=.04); paso = .78; pon(pieza("m_abr%d" % c, tm(co), lambda: [tl(f, 40, 22)]), G); pant = HOM[0]
        else: sa = clima == "gala" or tipo == 0; cs = HOM[h % 3] if sa else co; f = PR.forma(.86 if sa else .90, PR.HOMBRE, escote=.075 if sa else .012, ancho=22, fuera=.006 if sa else 0, talle=0); pon(pieza("m_tor%d%d" % (sa, h % 3 if sa else c), tm(cs), lambda: [tl(f)]), G); pant = cs if sa else HOM[(c + h) % 4]; co = cs; sa and pon(pieza("m_cam", tm((.62, .60, .55)), lambda: [tl(PR.forma(1.2, PR.HOMBRE, escote=.012, talle=0), 30, 8)]), G)
        if clima == "frio": b_ = PA[(c + 2) % len(PA)]; pon(malla("m_buf%d" % ((c + 2) % len(PA)), tm(b_), lambda b: [esfera(b, (.052 * math.cos(a), .004 + .048 * math.sin(a), 1.475), (.024, .024, .032), 1) for a in np.linspace(0, 6.28, 18)] + [tubo(b, (.03, -.055, 1.46), (.035, -.075, 1.22), .026, .022)]), G)
        if pant: cad = PR.forma(.84, PR.HOMBRE if not ella else PR.MUJER, arriba=1.06, escote=0, espalda=0, fuera=-.004, vuelo=(.070, .046), hondo=0, talle=.93); (not (ella and clima == "frio")) and pon(pieza("m_cad%d%s" % (ella, tm(pant).name), tm(pant), lambda: [tl(cad, 26, 10)]), G)
        mp_ = tm(pant) if pant else tin; L = [(pon(malla("m_pier" + (mp_.name if pant else "na"), mp_, lambda b: [tubo(b, (0, 0, 0), (0, 0, -.86), .046 if pant else .025, .038 if pant else .022)]), G, (s_ * .045, 0, .93)), s_) for s_ in (-1, 1)]
        for o, s_ in L: q = pon(malla("m_pie", tin, lambda b: tubo(b, (0, .012, -.892), (0, -.115, -.898), .034, .030)), G); q.parent = o
        bz, mn = manga(co, larga); B = [(pon(bz, G, (s_ * (.072 if ella else .084), 0, 1.418)), s_) for s_ in (-1, 1)]
        for o, s_ in B: q = pon(mn, G); q.parent = o
        G["paso"] = paso; return G, L, B
    from choques import mapa, persona_libre
    mapa_ = mapa((), piso) if n else None; tt = np.linspace(0, dura, 21)
    def sitio(v=(0., 0.), r_=.0):
        for _ in range(400):
            q = np.array((float(r.uniform(*x)), float(r.uniform(*y)))); R_ = q + tt[:, None] * np.array(v)
            if libre and any(libre(*p) for p in R_): continue
            if any(np.hypot(*(R_ - B - tt[:, None] * np.array(w)).T).min() < .78 + r_ + k for B, w, k in hechos): continue
            if any(persona_libre(mapa_, *p, .27 + r_) for p in R_[::1 if v != (0., 0.) else 21]): continue
            hechos.append((q, v, r_)); return tuple(q)
        return None
    nc = int(n * camina_); D = 1 if eje == "x" else 0; rg = x if eje == "x" else y
    for i in range(nc):
        a = 1 if r.random() < .5 else -1; vel = float(r.uniform(.75, 1.05)); q = sitio((a * vel, 0.) if eje == "x" else (0., a * vel))
        if q: P.append(("c", persona(i, *q), q, a, vel, float(r.uniform(0, 6.28))))
    for i in range((n - nc) // 2):
        q = sitio(r_=.45)
        if q:
            a = float(r.uniform(0, 6.28))
            for sg in (-1, 1): z = (q[0] + sg * .42 * math.cos(a), q[1] + sg * .42 * math.sin(a)); P.append(("p", persona(i, *z), z, a + (math.pi / 2 if sg < 0 else -math.pi / 2), 0, float(r.uniform(0, 6.28))))
    if len(P) < n - 1: print("MULTITUD: caben %d de %d personas sin chocar" % (len(P), n))
    W = rg[1] - rg[0]
    def g(s, fr, clave):
        for t, (G, L, B), q, a, v, f in P:
            if t == "c":
                w = (rg[0] + (q[1 - D] - rg[0] + a * v * (s - t0))); fa = (s - t0) * math.pi * v / .62 + f; loc = (w, q[1]) if eje == "x" else (q[0], w); yaw = (math.pi / 2 * a) if eje == "x" else (math.pi if a > 0 else 0)
                poner(G, fr, clave, (loc[0], loc[1], piso + .018 * abs(math.cos(fa)) - .012), (R(3), 0, yaw)); [poner(o, fr, clave, eul=(sg * .46 * G["paso"] * math.sin(fa), 0, 0)) for o, sg in L]; [poner(o, fr, clave, eul=(-sg * .38 * math.sin(fa), sg * -.10, 0)) for o, sg in B]
            else:
                h = max(0, math.sin(s * 1.1 + f)); poner(G, fr, clave, eul=(R(1.5 * math.sin(s * .9 + f)), R(1.8 * math.sin(s * .6 + f)), a + R(5 * math.sin(s * .5 + f)))); [poner(o, fr, clave, eul=(-(.25 + .75 * h + .12 * math.sin(s * 5 + f) * h) if sg > 0 else .03, sg * -.12, 0)) for o, sg in B]
    g.personas = len(P); return g
def junta_luces(maximo=8, sombras=1, cerca=4.):
    """une las luces de punto vecinas hasta dejar `maximo` (suman su energía y se quedan donde estaba la más fuerte: en medio pueden quedar pegadas a un muro) y deja con sombra solo las más fuertes. Llámala al final de la toma: cada luz se calcula en cada punto de la imagen y es lo que más alarga el dibujo de noche.
    No toca las que se mueven ni une las que están a menos de `cerca` metros de donde se actúa con las lejanas"""
    import math as m_
    P = [o for o in _M.COL.objects if o.type == "LIGHT" and o.data.type == "POINT"]; [bpy.data.objects.remove(o) for o in P if o.data.energy <= 0]; P = [o for o in _M.COL.objects if o.type == "LIGHT" and o.data.type == "POINT" and not o.animation_data and not o.data.animation_data and not o.parent]; antes = len(P)
    lejos = lambda p: m_.hypot(p.x, p.y) > cerca
    while len(P) > maximo:
        mejor = None
        for i, a in enumerate(P):
            for b in P[i + 1:]:
                d = (a.location - b.location).length * (1 if lejos(a.location) == lejos(b.location) else 4) * (min(a.data.energy, b.data.energy) ** .5) / (1 + .05 * min(m_.hypot(*a.location[:2]), m_.hypot(*b.location[:2])))
                if mejor is None or d < mejor[0]: mejor = (d, a, b)
        _, a, b = mejor; ea, eb = a.data.energy, b.data.energy; k = eb / (ea + eb); a.data = a.data.copy(); a.location = b.location.copy() if eb > ea else a.location; a.data.color = [x * (1 - k) + y * k for x, y in zip(a.data.color, b.data.color)]; a.data.energy = ea + eb; a.data.shadow_soft_size = max(a.data.shadow_soft_size, b.data.shadow_soft_size); a.data.use_shadow = a.data.use_shadow or b.data.use_shadow; P.remove(b); bpy.data.objects.remove(b)
    con = sorted((o for o in P if o.data.use_shadow), key=lambda o: -o.data.energy / (1 + o.location.length_squared))
    for o in con[sombras:]: o.data.use_shadow = False
    print("LUCES DE PUNTO", antes, "->", len(P), "con sombra", min(sombras, len(con)))
_ESCENAS = {}
def escena(lugar, *a, cambio="", **k):
    """fija el lugar y su hora para todo el video:  PLAYA = escena(playa, "atardecer")  y usa PLAYA en cada toma de ese lugar, así el cielo, la luz y el color no cambian de un corte a otro.
    Si el mismo lugar se pide con otra hora, falla; cuando la historia sí cambia de momento, dilo: escena(playa, "noche", cambio="esa noche")"""
    n = lugar.__name__; v = (a, tuple(sorted(k.items())))
    if n in _ESCENAS and v != _ESCENAS[n] and not cambio: raise ValueError("%s ya se usa con %s y ahora se pide con %s: el cielo cambiaría entre tomas. Usa la misma escena o explica el salto con cambio=" % (n, _ESCENAS[n], v))
    _ESCENAS[n] = v
    def arma(): return lugar(*a, **k)
    arma.__name__ = n; return arma
