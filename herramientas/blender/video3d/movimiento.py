"""Movimiento de Trendverso (30 cuadros/s). Funciones puras: reciben segundos y devuelven poses. Reglas en GUIA.md."""
import math
from mathutils import Matrix, Vector
V = Vector; R = math.radians; FPS = 30
S = dict(hip=.93, a=.15, b=.20, c=.21, n=.035, h=.33, sx=.050, sz=.165, hx=.040, ua=.28, fa=.26, ha=.17, th=.43, sh=.42, ft=.16)
PIE = .09; LARGO = S["ua"] + S["fa"]; PIERNA = S["th"] + S["sh"]
def lim(x, a=0., b=1.): return max(a, min(b, x))
def su(t): t = lim(t); return t * t * (3 - 2 * t)          # sale y llega suave
def cae(t): t = lim(t); return t * t                        # caída: acelera, sin freno
def sale(t): t = lim(t); return 1 - (1 - t) ** 3            # golpe rápido que se asienta
def pasa(t): t = lim(t); c = 1.6; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2   # se pasa un poco y vuelve
CURVAS = {"s": su, "c": cae, "o": sale, "p": pasa, "l": lim}
def K(s, *ks):
    """llaves (segundo, valor[, curva de llegada]); valor número o Vector"""
    if s <= ks[0][0]: return ks[0][1]
    for k0, k1 in zip(ks, ks[1:]):
        if s <= k1[0]:
            t = CURVAS[k1[2] if len(k1) > 2 else "s"]((s - k0[0]) / max(1e-6, k1[0] - k0[0])); x, y = k0[1], k1[1]
            return x.lerp(y, t) if isinstance(x, Vector) else x + (y - x) * t
    return ks[-1][1]
def rot(p=0, r=0, y=0): return Matrix.Rotation(R(y), 3, "Z") @ Matrix.Rotation(R(p), 3, "X") @ Matrix.Rotation(R(r), 3, "Y")
def golpe(s, s0, a=.05):
    """sacudida de 6-7 cuadros que cambia de signo en cada cuadro"""
    n = round((s - s0) * FPS); return a * (.62 ** n) * (1 if n % 2 == 0 else -1) if 0 <= n < 8 else 0
def aplasta(t, a, k=6.):
    """compresión al aterrizar: entra en 2-3 cuadros y se recupera"""
    return a * (math.exp(-k * t) - math.exp(-28 * t)) * 1.4 if t > 0 else 0.
def vivo(s, k=0, a=.006): return V((math.sin(s * 1.7 + k) * a, math.sin(s * 1.3 + 2 * k) * a, math.sin(s * 2.1 + k * 3) * a * .8))
def pie_en(ancla, yaw, pitch):
    """ancla = punto del suelo bajo el tobillo (z = piso, sin sumar PIE); devuelve el tobillo cuando el pie gira sobre el talón (pitch<0) o la punta (pitch>0): la suela nunca atraviesa el suelo"""
    piv = V((0, -.125 if pitch > 0 else .05, -PIE)); r0 = rot(0, 0, yaw); return V(ancla) + r0 @ piv + V((0, 0, PIE)) - rot(pitch, 0, yaw) @ piv
def quieto(p, yaw, ancho=.035, abre=11, piso=0.):
    out = {}
    for l, s in (("L", 1), ("R", -1)): q = V(p) + rot(0, 0, yaw) @ V((s * (S["hx"] + ancho + .02), .015 * s, 0)); q.z = piso + PIE; out[l] = (q, 0, yaw + s * abre)
    return out
def camina(s, s0, p0, yaw, vel=1.15, tp=.5, brazos=1., piso=0., inclina=3):
    """tp = segundos por paso (0.5 natural, 0.40 con prisa). Apoyo clavado al suelo; cadera baja tras el contacto y alta al cruzar."""
    t = s - s0; d = rot(0, 0, yaw) @ V((0, -1, 0)); lado = rot(0, 0, yaw) @ V((1, 0, 0)); ciclo = 2 * tp; u = (t / tp) % 1; ap = .62
    base = V(p0) + d * vel * t; z = S["hip"] - .045 + .026 * math.cos(2 * math.pi * (u - .62)); fase = 2 * math.pi * t / ciclo
    pies = {}
    for l, sg, des in (("L", 1, 0.), ("R", -1, .5)):
        ph = t / ciclo + des; c = math.floor(ph); k = ph - c; x0 = vel * ciclo * (c + ap / 2 - des)
        an = V(p0) + d * x0 + lado * sg * S["hx"] * .78; an.z = piso
        if k < ap: pi_ = K(k, (0, -19), (.09, 0), (ap - .24, 0), (ap, 38, "c")); pies[l] = (pie_en(an, yaw, pi_), pi_, yaw + sg * 5)
        else:
            q = (k - ap) / (1 - ap); a = pie_en(an, yaw, 38); b = pie_en(an + d * vel * ciclo, yaw, -19); m = a.lerp(b, su(q)); m.z += .055 * math.sin(math.pi * q); pies[l] = (m, K(q, (0, 38), (.45, 18), (1, -19)), yaw + sg * 5)
    cad = V((0, 0, z)) + lado * .018 * math.sin(fase + .3); P = base + cad; P.z = piso + z; manos = {}
    for l, sg in (("L", 1), ("R", -1)):
        am = -sg * math.cos(fase - .28) * .23 * brazos; manos[l] = ("pecho", V((sg * (S["sx"] + .07), -.03 - am, S["sz"] - LARGO * (.94 - .10 * max(0, am / .23)))))
    return dict(pos=P, yaw=yaw + 5 * math.sin(fase - 1.2), pitch=inclina + 1.6 * math.sin(2 * fase + .8), roll=2.6 * math.sin(fase + .2), spin=(-1, 0, -11 * math.sin(fase - 1.2)), cab=(-2 - 1.5 * math.sin(2 * fase + .1), 0, 5 * math.sin(fase - 1.0)),
                manos=manos, pies=pies, rodilla=d)
def de_pie(p, yaw, s=0., piso=0., **k):
    P = V(p); P.z = piso + S["hip"] - .012 + .004 * math.sin(s * 2.4); r = dict(pos=P + rot(0, 0, yaw) @ V((.010 * math.sin(s * .9), 0, 0)), yaw=yaw, pitch=0, roll=.8 * math.sin(s * .9), spin=(-1.2 * math.sin(s * 2.4), 0, 0), cab=(0, 0, 0), pies=quieto(p, yaw, piso=piso),
        manos={l: ("pecho", V((sg * (S["sx"] + .06), -.05, S["sz"] - LARGO * .94))) for l, sg in (("L", 1), ("R", -1))}, rodilla=rot(0, 0, yaw) @ V((0, -1, 0))); r.update(k); return r
def sentado(p, yaw, alto=.46, s=0., piso=0., sep=.05, **k):
    """p = centro del asiento; alto = altura del asiento"""
    P = V(p); P.z = piso + alto + .040; r0 = rot(0, 0, yaw); pies = {}
    for l, sg in (("L", 1), ("R", -1)): q = P + r0 @ V((sg * (S["hx"] + sep), -S["th"] - .04 - .03 * sg, 0)); q.z = piso + PIE; pies[l] = (q, 0, yaw + sg * 9)
    r = dict(pos=P, yaw=yaw, pitch=-3, roll=0, spin=(5 - 1.2 * math.sin(s * 2.3), 0, 0), cab=(0, 0, 0), pies=pies, rodilla=r0 @ V((0, -.6, 1)), manos={l: ("pecho", V((sg * .11, -.30, -.27))) for l, sg in (("L", 1), ("R", -1))}); r.update(k); return r
def ik(a, t, l1, l2, polo):
    d = t - a; L = min(max(d.length, abs(l1 - l2) + .01), (l1 + l2) * .998); u = d.normalized(); q = polo - u * polo.dot(u)
    q = q.normalized() if q.length > 1e-4 else V((0, 1, 0)); x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); hh = math.sqrt(max(0, l1 * l1 - x * x)); return a + u * x + q * hh, a + u * L, q
def marco(d, ref):
    y = d.normalized(); z = ref - y * ref.dot(y)
    if z.length < 1e-4: z = V((1, 0, 0)) - y * y.x
    z.normalize(); return Matrix((y.cross(z), y, z)).transposed().to_4x4()
def mundo(a, b, ref): M = marco(b - a, ref); M.translation = a; return M
YCAM, ZC = -.11, S["hip"] + S["a"] + S["b"]
def huesos(e):
    """convierte una pose (dict) en matrices de huesos en el mundo"""
    P = {}; Rp = rot(e.get("pitch", 0), e.get("roll", 0), e["yaw"]); sp = rot(*e.get("spin", (0, 0, 0))); Rc = Rp @ sp; Rm = Rp @ Matrix.Identity(3).to_quaternion().slerp(sp.to_quaternion(), .5).to_matrix()
    cp, cr, cy = e.get("cab", (0, 0, 0)); Rh = Rc @ rot(cp, cr, cy); Rn = Rc @ rot(cp * .45, cr * .5, cy * .45); up = V((0, 0, 1)); fr = V((0, -1, 0))
    a = V(e["pos"]); b = a + Rp @ up * S["a"]; c = b + Rm @ up * S["b"]; d = c + Rc @ up * S["c"]; n = d + Rn @ up * S["n"]; g = n + Rh @ up * S["h"]
    for k, p, q, r in (("pelvis", a, b, Rp), ("cintura", b, c, Rm), ("pecho", c, d, Rc), ("cuello", d, n, Rn), ("cabeza", n, g, Rh)): P[k] = mundo(p, q, r @ fr)
    polo = e.get("polo", {}); mdir = e.get("mdir", {}); homb = e.get("hombros", 0)
    for l, s in (("L", 1), ("R", -1)):
        hb = c + Rc @ V((s * S["sx"], 0, S["sz"] + homb)); esp, tg = e["manos"][l]; tg = c + Rc @ V(tg) if esp == "pecho" else (n + Rh @ V(tg) if esp == "cabeza" else V(tg))
        j, w, q = ik(hb, tg, S["ua"], S["fa"], Rc @ V(polo.get(l, (s * .35, 1, -.1)))); P["brazo" + l] = mundo(hb, j, q); P["ante" + l] = mundo(j, w, q)
        if l in mdir:
            dd, rr, esp2 = mdir[l]; M = Rc if esp2 == "pecho" else Matrix.Identity(3); dd = M @ V(dd); rr = M @ V(rr)
        else: dd, rr = w - j, q
        P["mano" + l] = mundo(w, w + dd.normalized() * S["ha"], rr); P["_w" + l] = w
        h = a + Rp @ V((s * S["hx"], 0, 0)); pw, pi_, yw = e["pies"][l]; rod = e.get("rodilla", V((0, -1, 0))); rod = rod[l] if isinstance(rod, dict) else rod
        j, w, q = ik(h, V(pw), S["th"], S["sh"], V(rod)); P["muslo" + l] = mundo(h, j, q); P["pierna" + l] = mundo(j, w, q); Rf = rot(pi_, 0, yw); P["pie" + l] = mundo(w, w + Rf @ (fr * S["ft"]), Rf @ up)
    P["_Rc"], P["_Rh"], P["_c"], P["_n"] = Rc, Rh, c, n
    return P
class Colgante:
    """cámara de fotos que cuelga del cuello: péndulo con gravedad que choca con el pecho"""
    def __init__(s, largo=.20): s.L = largo; s.p = None
    def paso(s, P, piso=None):
        Rc, c = P["_Rc"], P["_c"]; A = c + Rc @ V((0, -.035, .17)); fr = Rc @ V((0, -1, 0))
        if s.p is None: s.p = A + V((0, 0, -s.L)) + fr * .06; s.q = s.p.copy(); s.A = A.copy()
        dt = 1 / FPS / 6; A0 = s.A
        for i in range(6):
            Ai = A0.lerp(A, (i + 1) / 6); n = s.p + (s.p - s.q) * .985 + V((0, 0, -9.8)) * dt * dt; s.q = s.p; d = n - Ai; n = Ai + d.normalized() * s.L
            m = (n - (c + Rc @ V((0, 0, 0)))).dot(fr) - .062
            if m < 0: n = n - fr * m; s.q = s.q.lerp(n, .5)
            if piso is not None and n.z < piso + .05: n.z = piso + .05
            s.p = n
        s.A = A; d = (s.p - A).normalized(); return mundo(s.p - d * .08, s.p + d * .02, fr)
