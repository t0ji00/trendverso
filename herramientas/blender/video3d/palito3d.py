"""PALITOS EN 3D para adultos (el autor, 24 dic 2026: «todas las escenas serán 3D y con los nuevos personajes»).
Mismo esqueleto, poses y movimiento de siempre; cambia el cuerpo: líneas negras con volumen, cabeza de bola marfil y una cara de pocos trazos.
ropa = dict de accesorios; cada personaje lleva los suyos y no todos llevan lo mismo:
  corbata=(r,g,b)|"marca"  lazo=(r,g,b)  bufanda=(r,g,b)|"marca"  saco=(r,g,b)  delantal=(r,g,b)  falda=(r,g,b)
  lentes=(r,g,b)  boina=(r,g,b)  gorra=(r,g,b)  gorro=(r,g,b)  pelo=("corto"|"mono"|"largo"|"calvo", (r,g,b))  bigote=(r,g,b)  barba=(r,g,b)  nino=True"""
import math, numpy as np, bpy
from mathutils import Matrix, Vector
from movimiento import *
import movimiento as MV
MORADO, NARANJA, TINTA = (.150, .028, .62), (.78, .17, .02), (.007, .006, .010)
RC = .165; CZ = .160; RL = .0215                 # radio de la cabeza, altura de su centro sobre el hueso, radio de las líneas
OX, OZ = .054, .012                               # ojos: separación y altura respecto del centro de la cabeza
def arranca(g):
    for k in ("mat", "fundir", "pz", "tubo", "esfera", "pesos", "base", "h_", "obj", "COL", "sc", "Masa", "masa", "arm", "INV", "H_", "deforma", "piezas_camara", "_moch", "GESTOS", "gesto", "MT", "texto", "caja", "cil", "luz_area", "_dirs", "_lee"): globals()[k] = g[k]
    globals()["ZCAM"], globals()["YCAM"], globals()["YM"], globals()["ZM"] = g["ZCAM"], g["YCAM"], g["YM"], g["ZM"]
def _oculta(o): COL.objects.unlink(o); return o
def _barrido(n, pts, radios, lados=16, paso=.012):
    """tubo liso que sigue una lista de puntos (extremos redondos)"""
    P = [np.array(p, float) for p in pts]; D = [np.linalg.norm(b - a) for a, b in zip(P, P[1:])]; L = np.r_[0, np.cumsum(D)]; m = max(6, int(L[-1] / paso)); t = np.linspace(0, L[-1], m + 1); C = np.stack([np.interp(t, L, [p[k] for p in P]) for k in range(3)], 1); rr = np.interp(t, L, radios)
    for _ in range(3): C[1:-1] = (C[:-2] + 2 * C[1:-1] + C[2:]) / 4
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; ref = np.array((0, 1., 0)) if abs(T[0][1]) < .8 else np.array((1., 0, 0)); V_, F_ = [], []
    pre = [(C[0] - T[0] * rr[0] * math.sin(a), rr[0] * math.cos(a), T[0]) for a in np.linspace(math.pi / 2 * .96, .25, 5)]; pos = [(C[-1] + T[-1] * rr[-1] * math.sin(a), rr[-1] * math.cos(a), T[-1]) for a in np.linspace(.25, math.pi / 2 * .96, 5)]
    A = pre + [(c, r, q) for c, r, q in zip(C, rr, T)] + pos
    for c, r, q in A:
        u = np.cross(q, ref); u /= np.linalg.norm(u); w = np.cross(q, u)
        for i in range(lados): a = 2 * math.pi * i / lados; V_.append(c + r * (math.cos(a) * u + math.sin(a) * w))
    k = len(A)
    for j in range(k - 1): F_ += [(lados * j + i, lados * j + (i + 1) % lados, lados * (j + 1) + (i + 1) % lados, lados * (j + 1) + i) for i in range(lados)]
    F_ += [tuple(range(lados))[::-1], tuple(lados * (k - 1) + i for i in range(lados))]; return obj(n, V_, F_, MT(0), True)
def _cuerpo():
    zh = MV.ZC + S["sz"]; return pesos(_barrido("cuerpo", [(0, 0, S["hip"] - .01), (0, .004, 1.10), (0, .004, 1.30), (0, 0, zh), (0, 0, h_("cabeza").z + .03)], [RL * 1.08] * 5), ["pelvis", "cintura", "pecho", "cuello"], 5)
def _brazo(l):
    s = 1 if l == "L" else -1; a, b, c = h_("brazo" + l), h_("ante" + l), h_("mano" + l); return pesos(_barrido("brazo" + l, [(0, 0, a.z), a, b, c + V((s * .012, 0, 0))], [RL, RL, RL * .98, RL * .92]), ["pecho", "brazo" + l, "ante" + l], 6)
def _pierna(l):
    a, b, c = h_("muslo" + l), h_("pierna" + l), h_("pie" + l); return pesos(_barrido("pierna" + l, [(0, 0, a.z + .020), (a.x * .75, 0, a.z - .055), (a.x * .97, 0, a.z - .14), b, c - V((0, 0, .02))], [RL * 1.04, RL * 1.04, RL * 1.04, RL, RL]), ["pelvis", "muslo" + l, "pierna" + l], 6)
def _pies():
    def f(bm):
        for l in "LR": x = h_("pie" + l).x; tubo(bm, (x, .004, .085), (x, .002, .036), RL * 1.02, .030); tubo(bm, (x, .010, .031), (x, -.118, .028), .031, .029)
    return pesos(deforma(fundir("pies", pz(f), MT(0), .0060, 4), lambda co: np.where(co[:, 2] < .004, .0, 0)), ["pieL", "pieR"], 20)
def _mano3(l, tipo):
    s = 1 if l == "L" else -1; a = h_("mano" + l); q = lambda x, y, z: a + V((s * x, y, z)); cerr = tipo in ("puno", "pulgar", "indice")
    def f(bm):
        tubo(bm, q(-.02, 0, 0), q(.02, 0, 0), RL * .95, .024); esfera(bm, q(.042, 0, 0), (.036, .034, .025 if not cerr else .030))
        for i, y in enumerate((-.026, 0, .026)):
            if cerr and not (tipo == "indice" and i == 0): tubo(bm, q(.066, y, .004), q(.070, y * .95, -.018), .0145, .0140); tubo(bm, q(.070, y * .95, -.018), q(.046, y * .9, -.026), .0140, .0130)
            else: L = .066 if i == 1 else .058; c = 0 if tipo in ("palma", "indice") else .35; k = 1.55 if tipo == "palma" else 1.; tubo(bm, q(.062, y, 0), q(.062 + L * .5, y * k, -.010 * c), .0140, .0132); tubo(bm, q(.062 + L * .5, y * k, -.010 * c), q(.062 + L, y * k * (1.18 if tipo == "palma" else 1), -.05 * c), .0132, .0118)
        if tipo == "pulgar": tubo(bm, q(.030, -.026, .004), q(.044, -.066, .010), .0155, .0148); tubo(bm, q(.044, -.066, .010), q(.050, -.102, .012), .0148, .0132)
        elif cerr: tubo(bm, q(.030, -.030, -.004), q(.066, -.040, -.026), .0145, .0130)
        else: tubo(bm, q(.026, -.024, -.002), q(.050, -.058, -.008), .0145, .0138); tubo(bm, q(.050, -.058, -.008), q(.076, -.074 if tipo != "palma" else -.088, -.014), .0138, .0118)
    return pesos(fundir("mano" + l, pz(f), MT(0), .0056, 4), ["ante" + l, "mano" + l], 8)
cC = lambda: np.array(h_("cabeza")) + (0, 0, CZ)
def _cabeza():
    import bmesh; bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=RC, matrix=Matrix.Translation(cC())); me = bpy.data.meshes.new("cabeza"); bm.to_mesh(me); bm.free(); me.materials.append(MT(0)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("cabeza", me); COL.objects.link(o); return pesos(o, ["cabeza"])
def piel(x, z, fuera=0.):
    """punto sobre la bola (relativo al centro) visto de frente"""
    r = RC + fuera; return (x, -math.sqrt(max(1e-5, r * r - x * x - z * z)), z)
def _elip(n, r, sub=3): return _oculta(_suave(n, lambda bm: esfera(bm, (0, 0, 0), r, sub)))
def _suave(n, f): bm = Masa(); f(bm); me = bm.malla(n); me.materials.append(MT(0)); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new(n, me); COL.objects.link(o); return o
def _parpado():
    """tapa del color de la cabeza con su línea oscura en el borde de abajo (z=0)"""
    n, m = 22, 9; P = []
    for j in range(m):
        z = .034 * j / (m - 1); w = .0255 * math.sqrt(max(.02, 1 - (max(0, z - .008) / .030) ** 2))
        for i in range(n): u = 2 * i / (n - 1) - 1; P.append((w * u, -.0112 * math.sqrt(max(0, 1 - abs(u) ** 3)) * (1 if j < m - 2 else .35 if j == m - 2 else 0), z))
    return _oculta(obj("parpado", P, [(n * j + i, n * j + i + 1, n * (j + 1) + i + 1, n * (j + 1) + i) for j in range(m - 1) for i in range(n - 1)], MT(0), True))
def _linea_ojo(): return _oculta(_barrido("lineaojo", [(.0250 * u, -.0125 * math.sqrt(max(0, 1 - abs(u) ** 3)), 0) for u in np.linspace(-1, 1, 13)], [.0036] * 13, 10, .003))
def _ceja(): return _oculta(_barrido("ceja", [(.0300 * u, .0038 * u * u, -.0060 * u * u) for u in np.linspace(-1, 1, 11)], [.0050 + .0022 * (1 - abs(u + .25)) for u in np.linspace(-1, 1, 11)], 12, .003))
BOCAS = dict(cierra=(.040, 0, 0), sonrie=(.050, .018, 0), triste=(.037, -.016, 0), abre=(.021, 0, .040), rie=(.048, .015, .034), aprieta=(.030, -.002, 0), lado=(.036, .003, 0))
def _boca():
    nu, nv, z0 = 37, 9, -.068
    def P(w, cu, ab, lado=0.):
        q = []
        for j in range(nv):
            v = j / (nv - 1)
            for i in range(nu):
                u = 2 * i / (nu - 1) - 1; x = w * u; zc = z0 + cu * (u * u - .35) + lado * u; g = .0050 * max(0, 1 - u ** 6) ** .5; z = zc + g + .10 * ab * (1 - u * u) - (2 * g + ab * max(0, 1 - u * u) ** .6) * v; e = 4 * v * (1 - v); q.append(piel(x, z, .0010 + .0034 * e * (1 - u ** 8) * (1 if not ab else .4)))
        return q
    o = obj("boca", P(*BOCAS["cierra"]), [(nu * j + i, nu * j + i + 1, nu * (j + 1) + i + 1, nu * (j + 1) + i) for j in range(nv - 1) for i in range(nu - 1)], MT(0), True); o.shape_key_add(name="base")
    for n, k in BOCAS.items():
        if n != "cierra": o.shape_key_add(name=n).data.foreach_set("co", np.array(P(*k, lado=.012 if n == "lado" else 0.), np.float32).ravel())
    return _oculta(o)
# ───────── accesorios
def _corbata(marca):
    def hoja(z0, z1, ex, n):
        P, zs = [], np.linspace(z0, z1, 26); A = np.interp(zs, (1.06, 1.105, 1.13, 1.42), (.002, .030, .036, .015))
        for z, a in zip(zs, A):
            for u in (-1, -.5, 0, .5, 1): P.append((a * u, -RL * 1.35 - .010 - ex + .006 * u * u, z))
        o = obj(n, P, [(5 * i + j, 5 * i + j + 1, 5 * i + j + 6, 5 * i + j + 5) for i in range(25) for j in range(4)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .008; q.offset = 1; return o
    if marca:
        P = [(x, -RL * 1.35 - .0185 - .0 , z + .35 * x) for z in (1.150, 1.180) for x in (-.034, 0, .034)]; o = obj("franja_c", [(x * (.034 - .0008) / .034, y, z) for x, y, z in P], [(0, 1, 4, 3), (1, 2, 5, 4)], MT(0)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .004; q.offset = 0; return pesos(o, ["cintura", "pecho"], 6)
    return pesos(hoja(1.06, 1.42, 0, "corbata"), ["cintura", "pecho"], 6)
def _nudo():
    def f(bm): [esfera(bm, (0, -RL - .008, 1.445 - .032 * u), (.022 - .007 * u, .017, .012), 2) for u in np.linspace(0, 1, 6)]; [esfera(bm, (.033 * math.cos(a), .002 + .033 * math.sin(a), 1.462), .0105, 1) for a in np.linspace(0, 6.28, 34)]
    return pesos(fundir("nudo", pz(f), MT(0), .0050, 3), ["pecho"])
def _lazo():
    def f(bm):
        esfera(bm, (0, -RL - .014, 1.452), (.013, .012, .013), 2)
        for s in (1, -1): [esfera(bm, (s * (.012 + .040 * u), -RL - .012, 1.452), (.008, .010, .010 + .018 * u), 2) for u in np.linspace(0, 1, 7)]
        [esfera(bm, (.030 * math.cos(a), .030 * math.sin(a), 1.455), .0075, 1) for a in np.linspace(0, 6.28, 34)]
    return pesos(fundir("lazo", pz(f), MT(0), .0045, 2), ["pecho"])
def _bufanda(parte):
    def f(bm):
        if parte == 0:
            for v, r in ((1.448, .050), (1.482, .047)): [esfera(bm, (r * math.cos(a), .002 + r * math.sin(a), v + .007 * math.sin(2 * a + v * 40)), (.023, .023, .021), 2) for a in np.linspace(0, 6.28, 40)]
            for (x, dz, y0) in ((.030, .235, -.052), (.004, .165, -.064)): [esfera(bm, (x + .010 * math.sin(u * 3), y0 + .012 * u, 1.440 - dz * u), (.030, .0095, .016), 2) for u in np.linspace(0, 1, 26)]
        else: [esfera(bm, (.030 + .010 * math.sin(u * 3) + d, -.052 + .012 * u - .0035, 1.440 - .235 * u), (.012, .0095, .012), 1) for u in (.74, .80) for d in np.linspace(-.0195, .0195, 9)]
    return pesos(deforma(fundir("bufanda", pz(f), MT(0), .0050, 2), lambda co: .0014 * np.sin(co[:, 0] * 520) * (parte == 0)), ["pecho", "cintura"], 6)
def _lentes():
    c = V(cC())
    def f(bm):
        for s in (1, -1):
            P = [c + V((s * OX + .037 * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), 0, OZ + .031 * math.copysign(abs(math.sin(a)) ** .75, math.sin(a)))) for a in np.linspace(0, 2 * math.pi, 41)]; P = [V((p.x, c.y - .182 + .85 * (abs(p.x) ** 2.0) * 3.2, p.z)) for p in P]; [tubo(bm, p, q, .0042) for p, q in zip(P, P[1:])]; tubo(bm, V((s * (OX + .037), c.y - .160, c.z + OZ + .006)), V((s * .160, c.y - .045, c.z + OZ + .010)), .0038)
        tubo(bm, c + V((-.018, -.1815, OZ + .006)), c + V((.018, -.1815, OZ + .006)), .0040)
    return pesos(fundir("lentes", pz(f), MT(0), .0032, 1), ["cabeza"])
def _boina():
    c = cC()
    def f(bm):
        T = Matrix.Rotation(R(-14), 3, "Y") @ Matrix.Rotation(R(8), 3, "X")
        for a in np.linspace(0, 2 * math.pi, 40, False): r = .118; p = T @ V((r * math.cos(a), r * math.sin(a), .122)); esfera(bm, V(c) + p, (.018, .018, .015), 2)
        for k in range(5): z = .138 + .010 * k; r = (.150, .160, .152, .125, .075)[k]; [esfera(bm, V(c) + T @ V((r * math.cos(a) + .022, r * math.sin(a), z)), (.030, .030, .016), 2) for a in np.linspace(0, 2 * math.pi, max(10, int(36 * r / .15)), False)]
        esfera(bm, V(c) + T @ V((.022, 0, .166)), (.12, .12, .022), 3); tubo(bm, V(c) + T @ V((.022, 0, .18)), V(c) + T @ V((.026, 0, .205)), .006, .005)
    return pesos(deforma(fundir("boina", pz(f), MT(0), .0075, 5), lambda co: .0022 * np.sin(np.arctan2(co[:, 1], co[:, 0]) * 11)), ["cabeza"])
def _gorra():
    c = V(cC())
    def f(bm):
        [esfera(bm, c + V(d) * (RC + .006), .0125, 1) for d in _dirs(900) if d[2] > .46 + .16 * d[1]]
        for r in np.linspace(.0, 1, 7): [esfera(bm, c + V((.105 * math.sin(a) * (1 - .10 * r), -.135 * math.cos(a) * .55 - .062 - .085 * r * math.cos(a) ** .6, .092 - .010 * r - .014 * math.sin(a) ** 2)), (.013, .013, .0065), 1) for a in np.linspace(-1.35, 1.35, 30)]
        esfera(bm, c + V((0, 0, RC + .014)), (.012, .012, .007), 2)
    return pesos(fundir("gorra", pz(f), MT(0), .0062, 4), ["cabeza"])
def _gorro():
    c = V(cC())
    def f(bm):
        [esfera(bm, c + V((d[0], d[1], d[2] * 1.10)) * (RC + .008), .0140, 1) for d in _dirs(900) if d[2] > .33]; [esfera(bm, c + V((.160 * math.cos(a), .160 * math.sin(a), .058 + dz)), (.020, .020, .017), 1) for a in np.linspace(0, 6.28, 60) for dz in (0, .022)]; esfera(bm, c + V((0, 0, .215)), .034, 3)
    return pesos(deforma(fundir("gorro", pz(f), MT(0), .0070, 3), lambda co: .0026 * np.sin(np.arctan2(co[:, 1], co[:, 0]) * 34)), ["cabeza"])
def _pelo(tipo):
    c = cC(); D = _dirs(1300); fr = -D[:, 1]; lin = np.interp(fr, (-1, -.35, .10, .45, .75, 1), (-.80, -.62, -.10, .30, .55, .60)) if tipo != "calvo" else np.interp(fr, (-1, 0, .25, 1), (-.75, -.25, 1.2, 1.2)); up = .62 if tipo == "calvo" else 9; D = D[(D[:, 2] > lin + .06 * np.sin(np.arctan2(D[:, 1], D[:, 0]) * 7)) & (D[:, 2] < up)]
    def f(bm):
        for i, d in enumerate(D):
            p = c + d * (RC + .004); esfera(bm, p, .0125 + .006 * max(0, d[2]) + .003 * math.sin(i * 2.7), 1)
            if i % 3 == 0 and tipo in ("corto", "mono", "largo"):
                g = np.array((-.55 - .3 * d[0], .30, -.35 - .5 * abs(d[0]))) if d[1] < .3 else np.array((.15 * d[0], .1, -1.)); t = g - d * (g @ d); t /= np.linalg.norm(t) + 1e-6; L = .052; q = p + d * .012; tubo(bm, q, q + t * L * .55 + d * .006, .0125, .0100); tubo(bm, q + t * L * .55 + d * .006, q + t * L - d * .004, .0100, .0045)
        if tipo == "corto": [tubo(bm, c + (-.05 + .045 * k, -.125, .115 - .004 * k), c + (.005 + .036 * k, -.150 + .006 * k, .150 - .012 * k), .022, .012) for k in range(3)]
        if tipo == "mono": esfera(bm, c + (0, .100, .165), .060, 3)
        if tipo == "largo":
            for a in np.linspace(-.42, math.pi + .42, 30): x, y = math.cos(a), math.sin(a); p = c + (x * RC, y * RC, -.02); w = .010 * math.sin(a * 7); tubo(bm, p, p + (x * .020, y * .016, -.11), .026, .025); tubo(bm, p + (x * .020, y * .016, -.11), p + (x * .026 + w, y * .016, -.235 + .025 * math.sin(a * 5)), .025, .011)
    def d(co): q = co - c; a = np.arctan2(q[:, 1], q[:, 0] + .05); return .0030 * (np.abs(np.sin(a * 17 + 3 * np.sin(q[:, 2] * 24) + 28 * q[:, 0])) - .6) + .0012 * np.sin(a * 51 + q[:, 2] * 46)
    return pesos(deforma(fundir("pelo", pz(f), MT(0), .0066, 2), d), ["cabeza"])
def _bigote():
    c = cC(); P = [(s * x, -.034 - 5.2 * (abs(x) - .016) ** 2) for s in (1,) for x in np.linspace(0, .048, 14)]
    return pesos(deforma(fundir("bigote", pz(lambda bm: [esfera(bm, c + np.array(piel(s * x, z, .003)), (.0085, .0085, .0125 * (1 - .75 * (x / .048) ** 2)), 2) for x, z in P for s in (1, -1)]), MT(0), .0040, 2), lambda co: .0012 * np.sin(co[:, 0] * 500)), ["cabeza"])
def _barba():
    c = cC(); D = _dirs(1500); x, y, z = D.T; ok = (y < .12) & (z < -.10 - .30 * np.clip(-y - .55, 0, 1)) & (z > -.93) & ~((np.abs(x) < .34) & (z > -.66) & (z < -.26) & (y < 0)); return pesos(deforma(fundir("barba", pz(lambda bm: [esfera(bm, c + d * (RC + .004), .0125 + .004 * math.sin(i * 1.9), 1) for i, d in enumerate(D[ok])]), MT(0), .0060, 2), lambda co: .0024 * np.sin(co[:, 0] * 260 + 3 * np.sin(co[:, 2] * 90))), ["cabeza"])
def _falda():
    n, m = 60, 12; P = [((.050 + .150 * v ** .8) * math.cos(a) * (1 + .05 * v * math.sin(9 * a)), (.040 + .115 * v ** .8) * math.sin(a) * (1 + .05 * v * math.sin(9 * a)), 1.01 - .44 * v) for v in np.linspace(0, 1, m) for a in np.linspace(0, 2 * math.pi, n, False)]
    o = obj("falda", P, [(n * j + i, n * (j + 1) + i, n * (j + 1) + (i + 1) % n, n * j + (i + 1) % n) for j in range(m - 1) for i in range(n)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .006; return pesos(o, ["pelvis", "musloL", "musloR"], 2)
def _saco(parte):
    z0, z1 = .93, 1.468
    def f(bm):
        for z in np.linspace(z0, z1, 40): u = (z - z0) / (z1 - z0); a = np.interp(u, (0, .35, .78, .93, 1), (.092, .076, .098, .078, .040)); b = np.interp(u, (0, .35, .8, 1), (.056, .048, .056, .034)); esfera(bm, (0, .004, z), (a, b, .022), 3)
        for l in "LR": s = 1 if l == "L" else -1; a, b, c = h_("brazo" + l), h_("ante" + l), h_("mano" + l); tubo(bm, a + V((s * .02, 0, -.004)), b, .042, .036); tubo(bm, b, b.lerp(c, .88), .036, .034)
    if parte == 0: return pesos(deforma(fundir("saco", pz(f), MT(0), .0075, 5), lambda co: .0013 * np.sin(co[:, 0] * 120 + 2 * np.sin(co[:, 2] * 18)) * (np.abs(co[:, 0]) > .12) - .006 * np.exp(-(np.abs(co[:, 0]) / .004) ** 2) * (co[:, 1] < 0) * (co[:, 2] < 1.27)), ["pelvis", "cintura", "pecho", "brazoL", "anteL", "brazoR", "anteR"], 6)
    P = [(0, -.0610, 1.262), (.038, -.0600, 1.40), (.020, -.050, 1.468), (-.020, -.050, 1.468), (-.038, -.0600, 1.40)] if parte == 1 else None
    if parte == 1: o = obj("camisa_v", P, [(0, 1, 2, 3, 4)], MT(0)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .008; return pesos(o, ["pecho", "cintura"], 6)
    o = obj("solapas", [(s * x, y, z) for s in (1, -1) for x, y, z in ((.002, -.066, 1.255), (.052, -.062, 1.385), (.072, -.055, 1.405), (.044, -.056, 1.425), (.024, -.046, 1.474), (.030, -.066, 1.395))], [(0, 1, 5), (1, 2, 3, 5), (5, 3, 4), (6, 11, 7), (7, 11, 9, 8), (11, 10, 9)], MT(0)); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .009; q.offset = 0; return pesos(o, ["pecho", "cintura"], 6)
def _delantal():
    n, m = 15, 26; P = []
    for z in np.linspace(.66, 1.36, m): w = np.interp(z, (.66, 1.05, 1.10, 1.36), (.125, .110, .066, .056)); P += [(w * u, -.040 - .010 * (1 - u * u) + .030 * abs(u) ** 2.2, z) for u in np.linspace(-1, 1, n)]
    o = obj("delantal", P, [(n * j + i, n * j + i + 1, n * (j + 1) + i + 1, n * (j + 1) + i) for j in range(m - 1) for i in range(n - 1)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .006; return pesos(o, ["pelvis", "cintura", "pecho"], 4)
def _correas():
    def f(bm):
        for s in (1, -1): p = [(s * .062, YM - .05, ZM + .13), (s * .058, .010, ZM + .195), (s * .052, -.044, ZM + .15), (s * .058, -.046, ZM + .02), (s * .085, -.010, ZM - .12), (s * .10, YM - .05, ZM - .15)]; [tubo(bm, a, b, .0125) for a, b in zip(p, p[1:])]
    return pesos(fundir("correa", pz(f), MT(0), .0065, 3), ["pecho", "cintura"])
def _tira():
    c = V((0, YCAM, ZCAM + .02))
    def f(bm):
        for s in (1, -1): q = [c + V((s * .068, 0, .03)), V((s * .048, -.070, MV.ZC + .10)), V((s * .034, -.035, MV.ZC + .19)), V((s * .022, .020, MV.ZC + .215)), V((0, .034, MV.ZC + .210))]; [tubo(bm, a, b, .0065) for a, b in zip(q, q[1:])]
    return pesos(fundir("tira", pz(f), MT(0), .0050, 2), ["camara", "pecho"], 3)
class Palito:
    def __init__(s, nom, ropa=None, foto=False, mochila=False):
        ropa = ropa or {}; s.nom, s.foto = nom, foto; s.arm = bpy.data.objects.new("A_" + nom, arm); COL.objects.link(s.arm); s.p, s.objs, s.col, s.tabla, s.flash, s.cara = {}, [], Colgante(), {}, None, {}; s.fase = (sum(map(ord, nom)) % 29) / 10; s.kc = 1.22 if ropa.get("nino") else 1.
        neg = mat("tinta", TINTA, .46, var=0); neg.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = .10; cab = mat("marfil_" + nom, ropa.get("cabeza", (.66, .63, .57)), .50, sss=.06, var=.03); tela = dict(bump=.35, esc=170); col = lambda c: MORADO if c == "marca" else c
        def pon(o, m, clave=None):
            q = o.copy(); q.modifiers.new("arm", "ARMATURE").object = s.arm; q.parent = s.arm; COL.objects.link(q)
            if o.name.split(".")[0] in ("cuerpo", "saco") or o.name.startswith(("brazo", "pierna")): c = q.modifiers.new("liso", "CORRECTIVE_SMOOTH"); c.factor = .5; c.iterations = 12; c.rest_source = "ORCO"; c.smooth_type = "LENGTH_WEIGHTED"
            if m: q.material_slots[0].link = "OBJECT"; q.material_slots[0].material = m
            q.name = nom + "_" + o.name; s.objs.append(q); s.p.setdefault(clave or o.name.split(".")[0], []).append(q); return q
        pon(base("p_cuerpo", _cuerpo), neg); pon(base("p_pies", _pies), neg if not ropa.get("zapato") else mat("zapato_" + nom, ropa["zapato"], .5)); pon(base("p_cabeza", _cabeza), cab)
        for l in "LR":
            pon(base("p_brazo" + l, lambda: _brazo(l)), neg); pon(base("p_pierna" + l, lambda: _pierna(l)), neg)
            for t in ropa.get("manos", ("rel", "puno", "palma", "pulgar", "indice")): pon(base("p_mano" + l + t, lambda: _mano3(l, t)), neg, "mano" + l + t)
        if ropa.get("saco"): pon(base("p_saco", lambda: _saco(0)), mat("saco_" + nom, ropa["saco"], .85, **tela)); pon(base("p_camv", lambda: _saco(1)), mat("camisa_v", (.62, .60, .55), .8)); pon(base("p_sol", lambda: _saco(2)), mat("solapa_" + nom, tuple(x * .72 for x in ropa["saco"]), .8, **tela))
        if ropa.get("corbata"):
            q = [pon(base("p_corb", lambda: _corbata(False)), mat("corbata_" + nom, col(ropa["corbata"]), .42, bump=.2, esc=300)), pon(base("p_nudo", _nudo), mat("nudo_" + nom, tuple(x * .75 for x in col(ropa["corbata"])), .45, bump=.2, esc=300))]
            if ropa["corbata"] == "marca": q.append(pon(base("p_franja", lambda: _corbata(True)), mat("franja_n", NARANJA, .45)))
            if ropa.get("saco"): [setattr(o, "delta_location", (0, -.030, 0)) for o in q]
        if ropa.get("lazo"): pon(base("p_lazo", _lazo), mat("lazo_" + nom, ropa["lazo"], .5, bump=.2, esc=300))
        if ropa.get("bufanda"):
            pon(base("p_buf", lambda: _bufanda(0)), mat("bufanda_" + nom, col(ropa["bufanda"]), .92, bump=.8, esc=240))
            if ropa["bufanda"] == "marca": pon(base("p_buf2", lambda: _bufanda(1)), mat("franja_b", NARANJA, .9, bump=.8, esc=240))
        if ropa.get("falda"): pon(base("p_falda", _falda), mat("falda_" + nom, ropa["falda"], .88, **tela))
        if ropa.get("delantal"): pon(base("p_delantal", _delantal), mat("delantal_" + nom, ropa["delantal"], .9, **tela))
        for k, fn, rg, bp in (("lentes", _lentes, .22, 0), ("boina", _boina, .95, .7), ("gorra", _gorra, .8, .3), ("gorro", _gorro, .95, .7), ("bigote", _bigote, .7, .3)):
            if ropa.get(k): pon(base("p_" + k, fn), mat(k + "_" + nom, ropa[k], rg, bump=bp, esc=230))
        if ropa.get("barba"): b = ropa["barba"]; pon(base("p_barba", _barba), mat("barba_" + nom, b[1] if isinstance(b[0], str) else b, .7, bump=.3, esc=120))
        if ropa.get("pelo") and not ropa.get("gorro"): pon(base("p_pelo" + ropa["pelo"][0], lambda: _pelo(ropa["pelo"][0])), mat("pelo_" + nom, ropa["pelo"][1], .5, bump=.25, esc=90)) if not (ropa.get("gorra") or ropa.get("boina")) or ropa["pelo"][0] in ("largo", "calvo") else None
        if foto or mochila: pon(base("p_moc", _moch), mat("mochila_" + nom, ropa.get("mochila", (.30, .155, .065)), .8, bump=.3, esc=120)); pon(base("p_corr", _correas), mat("correa", (.12, .065, .035), .7))
        if foto:
            s.flash = mat("flash_" + nom, (1, 1, 1), .4, emi=1)
            for o in piezas_camara(s.flash): pon(o, None, "camara")
            pon(base("p_tira", _tira), mat("correa_cam", (.10, .055, .03), .5), "tira")
        def cop(clave, fn, m, propia=False):
            q = base(clave, fn).copy()
            if propia: q.data = q.data.copy()
            COL.objects.link(q); q.material_slots[0].link = "OBJECT"; q.material_slots[0].material = m; q.name = nom + "_" + clave; q.rotation_mode = "QUATERNION"; s.objs.append(q); return q
        ojo = mat("ojo_t", (.008, .007, .010), .10, var=0); cej = neg if not ropa.get("pelo") or sum(ropa["pelo"][1]) < .7 else mat("ceja_" + nom, tuple(x * .55 for x in ropa["pelo"][1]), .6)
        for l in "LR": s.cara["ojo" + l] = cop("p_ojo", lambda: _elip("ojo", (.0170, .0080, .0255)), ojo); s.cara["par" + l] = cop("p_parp", _parpado, cab); s.cara["lin" + l] = cop("p_lin", _linea_ojo, neg); s.cara["cej" + l] = cop("p_ceja", _ceja, cej); s.cara["bri" + l] = cop("p_bri", lambda: _elip("bri", (.0042, .0030, .0050), 2), mat("brillo_ojo", (1, 1, 1), .3, emi=1.6))
        s.cara["boca"] = cop("p_boca", _boca, mat("boca_t", (.010, .008, .011), .45, var=0), True)
    def visible(s, clave, si, f=None):
        for o in s.p.get(clave, []):
            o.hide_render = not si
            if f is not None: o.keyframe_insert("hide_render", frame=f)
    def gesticula(s, P, e, f, clave):
        g = e.get("cara") or GESTOS["neutra"]; g = GESTOS[g] if isinstance(g, str) else g; t = (f - 1) / FPS; mx, mz = e.get("mira", (0, 0)); mx += 1.2 * math.sin(t * 1.1 + s.fase); q = (t + s.fase) % 3.4; cierra = max(0, 1 - abs(q - .09) / .09) if q < .18 else 0; pa = max(g.get("pa", .1), .1) + .10 if g.get("pa", .1) > 0 else g.get("pa", .1)
        K_ = s.esc @ P["cabeza"] @ Matrix.Scale(s.kc, 4) @ INV["cabeza"] @ Matrix.Translation(V(cC())); dx, dz = lim(mx / 30, -1, 1) * .030, lim(mz / 30, -1, 1) * .024
        def pon(o, M):
            o.matrix_world = K_ @ M
            if clave: o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f); o.keyframe_insert("scale", frame=f)
        def sobre(x, z, fuera=0.):
            """marco apoyado en la bola: -Y hacia afuera"""
            p = V(piel(x, z, fuera)); n = p.normalized(); y = -n; xx = V((1, 0, 0)); xx = (xx - y * xx.dot(y)).normalized(); zz = xx.cross(y); M = Matrix((xx, y, zz)).transposed().to_4x4(); M.translation = p; return M
        Ry = lambda a: Matrix.Rotation(R(a), 4, "Y"); ap = lim(1.0 - .9 * max(0, -.0) + (-.9 * pa if pa < 0 else 0), .1, 1.25)
        for l, sg in (("L", 1), ("R", -1)):
            x, z = sg * OX + dx, OZ + dz; M = sobre(x, z, -.001); esc = max(.10, ap * (1 - cierra)); pon(s.cara["ojo" + l], M @ Matrix.Diagonal((1, 1, esc, 1))); pon(s.cara["bri" + l], M @ Matrix.Translation((.0055, -.0072, .0115 * esc)) @ Matrix.Diagonal((1, 1, max(.02, 1 - 1.6 * cierra), 1)))
            baja = lim((pa - .13) / .55) ; zz = .0275 - .050 * baja * .72; ver = 1. if baja > .02 and cierra < .3 else .001; L_ = M @ Matrix.Translation((0, 0, zz)) @ Ry(sg * lim(g.get("cg", 0), -14, 14) * .5); pon(s.cara["par" + l], L_ @ Matrix.Scale(ver, 4)); pon(s.cara["lin" + l], L_ @ Matrix.Scale(ver, 4))
            zc = OZ + dz * .5 + .058 + 2.1 * g.get("ca", 0) + (2.2 * g.get("ceja_sola", 0) if sg > 0 else 0) - .006 * baja; pon(s.cara["cej" + l], sobre(sg * (OX + .001) + dx * .6, zc, .003) @ Ry(sg * (3 - 1.15 * g.get("cg", 0))) @ Matrix.Diagonal((sg, 1, 1, 1)))
        b = s.cara["boca"]; pon(b, Matrix.Rotation(R(lim(mx, -30, 30) * .30), 4, "Z"))
        for kb in b.data.shape_keys.key_blocks[1:]:
            kb.value = lim(g.get(kb.name, 0))
            if clave: kb.keyframe_insert("value", frame=f)
    def aplica(s, P, e, f, clave):
        k_, A_ = e.get("esc", 1.), V(e.get("ancla", (0, 0, 0))); s.esc = Matrix.Translation(A_) @ Matrix.Scale(k_, 4) @ Matrix.Translation(-A_); s.arm.matrix_world = s.esc
        for n in H_:
            if n not in P: continue
            b = s.arm.pose.bones[n]; b.rotation_mode = "QUATERNION"; b.matrix_basis = INV[n] @ P[n] @ Matrix.Scale(s.kc, 4) if n == "cabeza" else INV[n] @ P[n]
            if clave: b.keyframe_insert("location", frame=f); b.keyframe_insert("rotation_quaternion", frame=f)
        s.arm.pose.bones["cabeza"].scale = (s.kc,) * 3; m = e.get("mano", {}); k = f if clave else None; s.gesticula(P, e, f, clave)
        for l in "LR":
            hay = [c[5:] for c in s.p if c.startswith("mano" + l)]; q = m.get(l, "rel"); q = q if q in hay else hay[0]
            for c in hay: s.visible("mano" + l + c, c == q, k)
        if s.foto: s.visible("tira", e.get("tira", True), k); s.visible("camara", e.get("camara", True), k)
_RIB = {}
def chico(e, k, ancla):
    """persona más baja (niño .60-.85): encoge TODA la pose hacia el punto del suelo `ancla`. Al caminar, ancla = p0 y vel = velocidad real / k"""
    A = V(ancla); e = dict(e, esc=k, ancla=A); e["manos"] = {l: (("mundo", A + (V(q) - A) / k) if m == "mundo" else (m, q)) for l, (m, q) in e["manos"].items()}; return e
def contraluz(E, c, f, clave, fuerza=45, max_=2):
    """luz de borde detrás de cada personaje, del lado contrario a la cámara: separa las líneas negras del fondo"""
    q = V(c[0])
    for n in list(E)[:max_]:
        p = V(E[n]["pos"]); k_ = E[n].get("esc", 1.); p = V(E[n].get("ancla", p)).lerp(p, k_) if k_ != 1 else p; d = p - q; d.z = 0; L = d.length
        if d.length < 1e-3: continue
        d.normalize(); lado = V((-d.y, d.x, 0))
        for k, sg in enumerate((1, -1)):
            if (n, k) not in _RIB: _RIB[(n, k)] = luz_area((0, 0, 3), (0, 0, 0), fuerza * (1 if k == 0 else .55), .55, ((1, .74, .46), (.55, .70, 1))[k]); _RIB[(n, k)].data.use_shadow = False
            o = _RIB[(n, k)]; o.location = p + d * .95 + lado * sg * 1.05 + V((0, 0, .75)); o.rotation_euler = (V(o.location) - (p + V((0, 0, .25)))).to_track_quat("Z", "Y").to_euler()
            if clave: o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
