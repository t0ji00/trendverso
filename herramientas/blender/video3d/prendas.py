"""PRENDAS con forma: vestidos, blusas, faldas, pantalones y abrigos de una sola pieza cerrada alrededor del cuerpo (el autor, 26 dic 2026: cuidar «la ropa de mujeres en todas las escenas»).
La falda sigue a las dos piernas a la vez, así ninguna la atraviesa al caminar. Las usa palito3d (con huesos) y ambiente.multitud (sin huesos)."""
import math, numpy as np
CIN = .0; PI2 = 2 * math.pi
_sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
# perfil del cuerpo vestido: altura, medio ancho, medio fondo
MUJER = ((1.500, .030, .030), (1.486, .054, .038), (1.462, .076, .045), (1.41, .083, .051), (1.34, .080, .062), (1.26, .068, .053), (1.17, .058, .046), (1.09, .075, .057), (1.01, .090, .068), (.93, .095, .074))
HOMBRE = ((1.500, .032, .031), (1.486, .058, .040), (1.462, .084, .047), (1.41, .092, .053), (1.32, .092, .058), (1.20, .083, .055), (1.08, .082, .056), (.98, .086, .060), (.88, .088, .062))
def _perfil(tabla):
    T = np.array(sorted(tabla)); z = np.linspace(T[0, 0], T[-1, 0], 260); q = [np.interp(z, T[:, 0], T[:, k]) for k in (1, 2)]; k = np.hanning(25); k /= k.sum(); q = [np.convolve(np.pad(v, 12, "edge"), k, "valid") for v in q]; return lambda h: (np.interp(h, z, q[0]), np.interp(h, z, q[1]))
def forma(z0, tabla=MUJER, arriba=1.494, escote=.030, espalda=.006, ancho=38., vuelo=(.18, .16), pliegues=9, hondo=.07, fuera=0., talle=.98, cuadrado=False):
    """superficie f(ángulo, v): v=0 en el cuello (o la cintura), v=1 en el ruedo. vuelo = medio ancho y medio fondo en el ruedo; talle = altura donde la falda se separa del cuerpo"""
    p = _perfil(tabla)
    def f(a, v):
        a, v = np.asarray(a, float), np.asarray(v, float); d = np.abs((a + math.pi / 2 + math.pi) % PI2 - math.pi) / math.radians(ancho); e = np.abs((a - math.pi / 2 + math.pi) % PI2 - math.pi) / math.radians(ancho * 1.3)
        g = (lambda x: 1 / (1 + x ** 6)) if cuadrado else (lambda x: np.exp(-x * x)); za = arriba - escote * g(d) - espalda * g(e); z = za + (z0 - za) * v; s = np.clip((talle - z) / max(1e-3, talle - z0), 0, 1) if z0 < talle else 0 * z
        hx, hy = p(np.maximum(z, tabla[-1][0])); k = _sm(s, 0, 1) * .45 + .55 * s; hx, hy = hx + (vuelo[0] - hx) * k * (z0 < talle), hy + (vuelo[1] - hy) * k * (z0 < talle)
        w = 1 + hondo * s ** 1.1 * (.75 * np.cos(pliegues * a + .6) + .25 * np.cos((pliegues * 2 + 1) * a + 2 * s)); arr = .0016 * np.sin(z * 120 + 3 * a) * np.exp(-((z - 1.17) / .06) ** 2)      # pliegues que nacen en la cintura y arrugas del talle
        return np.stack([(hx + fuera + arr) * w * np.cos(a), .003 + (hy + fuera + arr) * w * np.sin(a), z + .006 * s ** 2 * np.cos(pliegues * a + .6)], -1)
    f.z0 = z0; return f
def _rejilla(P, na, nv, vuelta=True):
    F = []; n = na if vuelta else na - 1
    for j in range(nv - 1): F += [(j * na + i, (j + 1) * na + i, (j + 1) * na + (i + 1) % na, j * na + (i + 1) % na) for i in range(n)]
    return F
def tela(f, na=54, nv=34, v0=0., v1=1., grueso=.005, fuera=0.):
    """pieza cerrada con derecho, revés y canto. Devuelve puntos y caras"""
    a = np.linspace(0, PI2, na, False); v = np.linspace(v0, v1, nv); A, B = np.meshgrid(a, v); P = f(A, B).reshape(-1, 3); r = np.hypot(P[:, 0], P[:, 1])[:, None]; n = np.c_[P[:, :2] / np.maximum(r, 1e-5), 0 * r]; O = P + n * fuera; I = P + n * (fuera - grueso)
    m = na * nv; F = _rejilla(O, na, nv) + [tuple(q + m for q in c[::-1]) for c in _rejilla(I, na, nv)]
    for j, s in ((0, 1), (nv - 1, -1)): F += [((j * na + i, j * na + (i + 1) % na, m + j * na + (i + 1) % na, m + j * na + i)[::s]) for i in range(na)]
    return np.r_[O, I], F
def tubo_x(xs, rs, s=1, z=1.445, na=22, plano=.92, y=0.):
    """manga en reposo (brazos en cruz) a lo largo de X"""
    n = 34; t = np.linspace(0, 1, n); q = np.linspace(0, 1, len(xs)); x = np.interp(t, q, xs); r = np.interp(t, q, rs); k = np.array((.25, .5, .25)); r[1:-1] = np.convolve(r, k, "valid"); a = np.linspace(0, PI2, na, False); A, X = np.meshgrid(a, x); Rr = np.repeat(r[:, None], na, 1) * (1 + .035 * np.sin(X * 90 + 2 * A))
    O = np.stack([s * X, y + Rr * np.cos(A) * plano, z + Rr * np.sin(A)], -1).reshape(-1, 3); I = np.stack([s * X, y + (Rr - .005) * np.cos(A) * plano, z + (Rr - .005) * np.sin(A)], -1).reshape(-1, 3); m = na * n; F = _rejilla(O, na, n); F = (F if s < 0 else [c[::-1] for c in F]); G = [tuple(e + m for e in c[::-1]) for c in F]; j = n - 1; H = [(j * na + i, j * na + (i + 1) % na, m + j * na + (i + 1) % na, m + j * na + i)[::-s] for i in range(na)]; return np.r_[O, I], F + G + H
def _ficha(f, a, v, forma_, fuera=.0022):
    """pequeño polígono pegado a la tela: forma_ = puntos (x, y) en metros"""
    e = 1e-3; p = f(a, v); u = f(a + e, v) - p; w = f(a, v + e) - p; u /= np.linalg.norm(u); w /= np.linalg.norm(w); n = np.cross(w, u); n /= np.linalg.norm(n) + 1e-9; n = n if n[0] * p[0] + n[1] * p[1] > 0 else -n; w = np.cross(n, u); return [p + n * fuera + u * x + w * y for x, y in forma_]
_circ = lambda r, n=7, x=0., y=0.: [(x + r * math.cos(PI2 * i / n), y + r * math.sin(PI2 * i / n)) for i in range(n)]
def estampa(f, tipo, n=150, v=(.10, .97), sem=3):
    """dibujo de la tela: 'lunares' o 'flores'. Devuelve dos grupos (pétalos o lunares, y centros)"""
    r = np.random.default_rng(sem); Q = []; T = []
    for _ in range(n * 30):
        a, b = float(r.uniform(0, PI2)), float(r.uniform(*v) ** .8 * 1.); p = f(a, b)
        if b < v[0] or b > v[1] or (Q and np.linalg.norm(np.array(Q) - p, axis=1).min() < .034): continue
        Q.append(p); T.append((a, b, float(r.uniform(0, 6)), float(r.uniform(.8, 1.2))))
        if len(T) >= n: break
    G = [([], []), ([], [])]
    def mete(k, P): V_, F_ = G[k]; F_.append(tuple(range(len(V_), len(V_) + len(P)))); V_.extend(P)
    for a, b, g, e in T:
        if tipo == "lunares": mete(0, _ficha(f, a, b, _circ(.0062 * e, 10)))
        else: [mete(0, _ficha(f, a, b, _circ(.0050 * e, 7, .0068 * e * math.cos(g + PI2 * i / 5), .0068 * e * math.sin(g + PI2 * i / 5)), .0020 + .0002 * i)) for i in range(5)]; mete(1, _ficha(f, a, b, _circ(.0036 * e, 7), .0040))
    return G
def rayas(f, v=(.06, .98), n=11, lleno=.42):
    V_, F_ = [], []
    for i in range(n):
        a = v[0] + (v[1] - v[0]) * i / n; P, F = tela(f, 54, 4, a, a + (v[1] - v[0]) / n * lleno, .002, .0020); F_ += [tuple(q + len(V_) for q in c) for c in F]; V_ += list(P)
    return V_, F_
# ───────── con huesos
def peso_cuerpo(co, media=.93, piernas=True, ancho=.085):
    """reparto entre huesos: el torso sigue a la espalda y la falda a los dos muslos, mezclados de un lado al otro"""
    x, z = co[:, 0], co[:, 2]; W = {}; pe = _sm(z, 1.24, 1.33); ci = _sm(z, 1.04, 1.13) * (1 - pe); W["pecho"] = pe; W["cintura"] = ci; b = 1 - pe - ci; k = .95 * (1 - _sm(z, .79, .97)) * piernas; W["pelvis"] = b * (1 - k); l = _sm(x, -ancho, ancho); g = .78 * (1 - _sm(z, .38, .53))
    for q, w in (("L", l), ("R", 1 - l)): W["muslo" + q] = b * k * w * (1 - g); W["pierna" + q] = b * k * w * g
    return W
def peso_manga(co): x = np.abs(co[:, 0]); s = _sm(x, .044, .100); c = _sm(x, .29, .37); return {"pecho": 1 - s, "brazo": s * (1 - c), "ante": s * c}
def peso_pierna(co): z = co[:, 2]; k = 1 - _sm(z, .84, .95); g = 1 - _sm(z, .45, .55); return {"pelvis": 1 - k, "muslo": k * (1 - g), "pierna": k * g}
def sentada(co, mas):
    """dónde va cada punto de la falda cuando la persona se sienta: la tela se ciñe a los muslos y cae desde la rodilla"""
    x, y, z = co.T; r = np.hypot(x, y) + 1e-6; a = np.arctan2(y, x * .92); c, s = np.cos(a), np.sin(a); b = _sm(z, .46, .56); u = np.clip((.95 - z) / .45, 0, 1); wx = .098 + .022 * u + mas; wy = np.where(s < 0, .050 + .004 * np.cos(9 * a) + .088 * np.exp(-((z - .885) / .052) ** 2) * np.abs(s) ** .5, .036 * b + .085 * (1 - b)) + mas
    q = np.c_[wx * np.sign(c) * np.abs(c) ** .75, wy * np.sign(s) * np.abs(s) ** .85, z - .045 * u]; k = (1 - _sm(z, .90, 1.03))[:, None]; return co + (q - co) * k
def hincada(co):
    """con una rodilla muy doblada (de rodillas, en cuclillas) la tela no sigue a la pantorrilla: se recoge hasta la rodilla"""
    q = co.copy(); z = co[:, 2]; b = z < .74; q[b, 2] = .74 - (.74 - z[b]) * .36; k = 1 - .34 * _sm(-z, -.74, -.52); q[:, 0] *= k; q[:, 1] *= k; return q
def cose(o, W, lado="", mas=None):
    """asigna los pesos y deja la pieza lista para copiarse, como pesos() del motor"""
    import palito3d as P3
    co = np.array([v.co[:] for v in o.data.vertices]); hs = [(h if h in ("pelvis", "cintura", "pecho") or h[-1] in "LR" else h + lado, w) for h, w in W(co).items()]; o["huesos"] = [h for h, _ in hs]
    for h, w in hs:
        g = o.vertex_groups.new(name=h); q = np.round(np.broadcast_to(w, len(co)), 2)
        for v in np.unique(q):
            if v > .01: g.add(np.nonzero(q == v)[0].tolist(), float(v), "REPLACE")
    if mas is not None: o.shape_key_add(name="base"); o.shape_key_add(name="sienta").data.foreach_set("co", sentada(co, np.asarray(mas, float)).astype(np.float32).ravel()); o.shape_key_add(name="hinca").data.foreach_set("co", hincada(co).astype(np.float32).ravel())
    P3.COL.objects.unlink(o); return o
def cuanto_sentada(P):
    """0 de pie, 1 con los dos muslos horizontales. Se mira también contra el suelo: agachada hacia adelante no es sentada"""
    e = P["pelvis"].col[1].to_3d().normalized(); m = [P["muslo" + l].col[1].to_3d().normalized() for l in "LR"]; return float(min((1 - _sm(-q.dot(e), .22, .86)) * (1 - _sm(abs(q.z), .50, .82)) for q in m))
def cuanto_hincada(P):
    """1 cuando alguna rodilla está muy doblada y la persona no está sentada (al caminar vale 0)"""
    return float(max(1 - _sm(P["muslo" + l].col[1].to_3d().normalized().dot(P["pierna" + l].col[1].to_3d().normalized()), .08, .46) for l in "LR")) * (1 - cuanto_sentada(P))
def _mezcla(c, d, k): return tuple(a + (b - a) * k for a, b in zip(c, d))
def claro(c, k=.45): return _mezcla(c, (.68, .64, .56), k)
CREMA = (.62, .56, .46)
MANGA = {"corta": ((.036, .046, .075, .110, .175), (.004, .031, .042, .044, .043)), "larga": ((.036, .046, .075, .11, .33, .47, .535), (.004, .030, .040, .041, .035, .030, .0245)), "campana": ((.036, .046, .075, .11, .33, .50, .555), (.004, .030, .040, .040, .034, .042, .056)), "abrigo": ((.030, .042, .075, .11, .33, .48, .545), (.004, .038, .050, .050, .044, .039, .036))}
def viste(ropa, nom, base, pon, mat, obj, MT):
    """agrega al personaje las prendas de `ropa` hechas aquí. Claves: vestido, blusa, falda, pantalon, abrigo, delantal (todas con su color); y opcionales largo=True, manga="sin"|"corta"|"larga"|"campana", estampado="flores"|"lunares"|"rayas", cinto=(r,g,b)"""
    t = dict(bump=.35, esc=170); ella = (ropa.get("pelo") or ("",))[0] in ("largo", "mono") or any(ropa.get(k) for k in ("falda", "vestido", "blusa")); frio = bool(ropa.get("bufanda") or ropa.get("gorro")); est = ropa.get("estampado"); R_ = dict(ropa)
    mueve = []
    def pieza(clave, f, col, papel="tela", W=peso_cuerpo, lado="", rug=.86, mas=None, **k):
        """mas = grosor de la capa sobre la tela base cuando la pieza es una falda que se dobla al sentarse; "doble" = derecho y revés"""
        def hace(): o = obj(clave, *f(), MT(0), True); n = len(o.data.vertices); return cose(o, W, lado, None if mas is None else np.r_[np.full(n // 2, mas[0]), np.full(n - n // 2, mas[1])] if isinstance(mas, tuple) else np.full(n, mas))
        q = pon(base("pr_" + clave, hace), mat("%s_%s" % (papel, nom), col, rug, **dict(t, **k)), "prenda")
        if mas is not None: q.data = q.data.copy(); mueve.append(q)
    def mangas(tipo, col, papel, cl="m"):
        if tipo in MANGA:
            for l, s in (("L", 1), ("R", -1)): pieza("%s_%s%s" % (cl, tipo, l), lambda s=s: tubo_x(*MANGA[tipo], s=s, na=26 if tipo != "campana" else 34), col, papel, peso_manga, l)
    def dibujo(cl, f, col):
        if est == "rayas": pieza(cl + "_ray", lambda: rayas(f), claro(col, .75), "raya", mas=.0020)
        elif est: c2 = claro(col, .85); pieza(cl + est, lambda: estampa(f, est)[0], c2, "estampa", mas=.0025); est == "flores" and pieza(cl + est + "c", lambda: estampa(f, est)[1], (.62, .36, .06), "centro", mas=.0045)
    def cinto(col, z=1.17, al=.014, fuera=.006): f = forma(z - al, arriba=z + al, escote=0, espalda=0, fuera=fuera); pieza("cinto%d" % int(z * 100), lambda: tela(f, 54, 5), col, "cinto", rug=.5)
    if R_.get("delantal") and ella and not any(R_.get(k) for k in ("vestido", "falda", "abrigo")):      # antes era una lámina plana: ahora es un vestido sin mangas sobre una blusa
        R_.setdefault("blusa", CREMA); f = forma(.52, arriba=1.462, escote=.115, espalda=.075, ancho=33, cuadrado=True, fuera=.007, vuelo=(.168, .166), pliegues=8, hondo=.055); pieza("pichi", lambda: tela(f), R_["delantal"], mas=(0, -.005)); cinto(tuple(x * .62 for x in R_["delantal"]), fuera=.012); dibujo("pichi", f, R_["delantal"])
    elif R_.get("delantal"):
        n, m = 21, 26; w_ = lambda z: np.interp(z, (.66, 1.05, 1.12, 1.36), (.105, .094, .062, .052)); P = [(w_(z) * u, -.074 - .012 * (1 - u * u) * (z < 1.1) + .055 * abs(u) ** 2.4 + .010 * math.cos(u * 9) * max(0, 1 - z) , z) for z in np.linspace(.60, 1.36, m) for u in np.linspace(-1, 1, n)]; F = [(n * j + i, n * j + i + 1, n * (j + 1) + i + 1, n * (j + 1) + i) for j in range(m - 1) for i in range(n - 1)]; P2 = [(x, y + .005, z) for x, y, z in P]; k = len(P); pieza("mandil", lambda: (P + P2, F + [tuple(q + k for q in c[::-1]) for c in F]), R_["delantal"])
        if not (R_.get("saco") or R_.get("blusa")): R_["blusa"] = CREMA
    if R_.get("falda") and not any(R_.get(k) for k in ("blusa", "saco", "abrigo", "vestido")): R_["blusa"] = CREMA if sum(R_["falda"]) < 1.1 else (.30, .24, .22)      # nadie sale con solo la falda
    if R_.get("vestido"):
        c = R_["vestido"]; la = R_.get("largo"); f = forma(.13 if la else .50, escote=.052 if la else .040, vuelo=(.215, .240) if la else (.190, .182), pliegues=11 if la else 9, hondo=.060 if la else .080); pieza("vestido%d" % bool(la), lambda: tela(f, 60, 52 if la else 38), c, W=(lambda co: peso_cuerpo(co, ancho=.120)) if la else peso_cuerpo, mas=(0, -.005)); cinto(R_.get("cinto") or tuple(x * .55 for x in c)); dibujo("vestido%d" % bool(la), f, c); mangas(R_.get("manga", "larga" if frio else "sin" if la else "corta"), c, "tela")
    elif R_.get("blusa"):
        c = R_["blusa"]; f = forma(1.03 if R_.get("falda") else .95, talle=0); pieza("blusa%d" % bool(R_.get("falda")), lambda: tela(f, 54, 26), c, "blusa"); mangas(R_.get("manga", "larga"), c, "blusa"); R_.get("delantal") or R_.get("falda") and est and None or (est and not R_.get("falda") and dibujo("blusa", f, c)); g = forma(1.02, escote=.030, fuera=.0012)
        pieza("botones", lambda: _botones(g, (.20, .36, .52, .68, .84)), tuple(x * .45 for x in c), "boton", rug=.4)
    if R_.get("falda"):
        c = R_["falda"]; la = R_.get("largo"); f = forma(.30 if la else .52, arriba=1.155, escote=0, espalda=0, fuera=.006, vuelo=(.200, .185) if la else (.180, .160), pliegues=10, hondo=.075, talle=1.02); pieza("falda%d" % bool(la), lambda: tela(f, 60, 36), c, "falda", mas=(0, -.005)); cinto(R_.get("cinto") or tuple(x * .55 for x in c), 1.145, .013, .011); dibujo("falda%d" % bool(la), f, c)
    if R_.get("pantalon"):
        c = R_["pantalon"]; f = forma(.835, arriba=1.13, escote=0, espalda=0, fuera=.003, vuelo=(.072, .046), hondo=0, talle=.93); pieza("cadera", lambda: tela(f, 48, 16), c, "pantalon"); cinto(R_.get("cinto") or (.05, .03, .02), 1.12, .010, .006)
        for l, s in (("L", 1), ("R", -1)): pieza("pernera" + l, lambda s=s: _pernera(s), c, "pantalon", peso_pierna, l)
    if R_.get("abrigo"):
        c = R_["abrigo"]; f = forma(.46, escote=.020, fuera=.016, vuelo=(.172, .170), pliegues=6, hondo=.040); pieza("abrigo", lambda: tela(f, 56, 42, grueso=.010), c, "abrigo", rug=.95, bump=.6, mas=(.008, -.002)); mangas("abrigo", c, "abrigo", "ma"); cinto(tuple(x * .6 for x in c), 1.17, .017, .024); g = forma(1.395, arriba=1.505, escote=.030, espalda=0, fuera=.026, talle=0); pieza("cuello_a", lambda: tela(g, 48, 8, grueso=.012), tuple(x * .72 for x in c), "cuello"); pieza("botones_a", lambda: _botones(f, (.16, .27, .38, .49, .60), .030, .0095), tuple(x * .30 for x in c), "boton", rug=.35)
    return mueve
def _botones(f, vs, x=0., r=.0062):
    V_, F_ = [], []
    for v in vs:
        for s in ((-1, 1) if x else (0,)): P = _ficha(f, -math.pi / 2 + s * x / .07, v, _circ(r, 12), .0045); F_.append(tuple(range(len(V_), len(V_) + 12))); V_ += P
    return V_, F_
def _pernera(s, x=.040, z0=.075, z1=.955):
    na, n = 24, 40; z = np.linspace(z1, z0, n); r = np.interp(z, (.075, .30, .50, .80, .955), (.046, .042, .044, .055, .050)); a = np.linspace(0, PI2, na, False); A, Z = np.meshgrid(a, z); Rr = r[:, None] * (1 + .03 * np.sin(Z * 70 + 2 * A) * (np.exp(-((Z - .50) / .07) ** 2) + np.exp(-((Z - .12) / .06) ** 2))); f = lambda q: np.stack([s * x + (Rr - q) * np.cos(A), .002 + (Rr - q) * np.sin(A) * 1.06, Z], -1).reshape(-1, 3); m = na * n; F = _rejilla(None, na, n); j = n - 1
    return np.r_[f(0), f(.005)], F + [tuple(e + m for e in c[::-1]) for c in F] + [(j * na + i, m + j * na + i, m + j * na + (i + 1) % na, j * na + (i + 1) % na) for i in range(na)]
