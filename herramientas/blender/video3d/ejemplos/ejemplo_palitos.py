"""Ejemplo del estilo PALITOS EN 3D (muestra que aprobó el camino, 24 dic 2026). Mira cómo se arma cada toma; no copies las escenas: haz las de tu guion."""
from actuacion import *
PA = dict(corbata="marca", lentes=(.03, .03, .035), pelo=("corto", (.05, .03, .02)))
@toma(0, 4)
def T01():
    cocina(noche=True); mesa(.45, -.35, 1.35, .8); silla(-.42, -.35, 90, (.20, .10, .06)); lam = lampara_techo(.35, -.35, 1.98); cuentas_papel(.78, -.32, .742); calculadora(.20, -.48, .742, -80); taza(.62, -.08, .742)
    a = Actor("padre", PA)
    def actua(s):
        e = sentado((-.42, -.35, 0), 90, .47, s, cara=gesto(s, (0, "cansado"), (1.7, "preocupado")), mira=(K(s, (1.4, 4), (1.8, -14)), K(s, (1.4, -14), (1.8, 2)))); e["spin"] = (K(s, (0, 16), (1.4, 16), (2, 6)), 0, 0); e["cab"] = (K(s, (0, 12), (1.4, 12), (2, 0)), 0, K(s, (1.4, 0), (2, -38)))
        e["manos"] = {"R": ("mundo", V((.10, -.52, .79))), "L": ("mundo", V((.02, -.18, .78)))}
        return {"padre": al_menton(e, "L") if s > 2.1 else e}
    def cam(s): u = s / 4; return lente(V((.95 - .15 * u, -3.0 + .35 * u, 1.42)) + vivo(s), V((-.10, -.2, 1.16)), 30, None, 3.2)
    return {"padre": a}, actua, cam, lambda s, fr, c: lam(s, fr, c)
@toma(4, 8)
def T02():
    escenario(); A, B = torre(-.62, 0, 30), torre(.62, 0, 10); a = Actor("padre", PA); b = Actor("otro", dict(gorra=(.12, .20, .28), bufanda=(.30, .32, .34))); i_ = .08 / 12; sal = lambda m: 1000 * ((1 + i_) ** max(0, m) - 1) / i_; k = lambda s: su((s - 4) / 2.8)
    n1 = contador(cifra("0", .22, (-.62, -.80, .20)), lambda s: sal(216 * k(s))); n2 = contador(cifra("0", .17, (.62, -.80, .18), (.72, .70, .80), .5), lambda s: sal(216 * k(s) - 108))
    texto("DESDE QUE NACE", .062, (-.62, -.80, .05), BLA); texto("DESDE LOS NUEVE", .062, (.62, -.80, .05), BLA)
    al = lambda s: (30 * .052 * sal(216 * k(s)) / sal(216), 30 * .052 * sal(216 * k(s) - 108) / sal(216))
    def actua(s): h1, h2 = al(s); return {"padre": dict(de_pie((-.62, 0, h1), 12, s, h1), cara=gesto(s, (4, "neutra"), (6.4, "alivio")), mira=(14, -6)), "otro": dict(de_pie((.62, 0, h2), -14, s, h2), cara=gesto(s, (4, "neutra"), (5.9, "sorpresa"), (6.9, "duda")), mira=(-20, 16))}
    def extra(s, fr, c): h1, h2 = al(s); A(h1 / 1.56, fr, c); B(h2 / .52, fr, c)
    def cam(s): u = su((s - 4) / 3.4); return lente(V((-.5 + .5 * u, -5.0 - 1.5 * u, 1.1 + .5 * u)) + vivo(s), V((0, 0, 1.05 + .52 * u)), 32, 5.6 + u, 5)
    return {"padre": a, "otro": b}, actua, cam, extra
@toma(8, 12)
def T03():
    centro( xmin=-20, xmax=26, libre=((-6, 8),)); a = Actor("padre", PA); n = Actor("hijo", dict(nino=True, pelo=("corto", (.05, .03, .02)), bufanda=(.10, .28, .32))); g = gente(3)
    def actua(s):
        e = camina(s, 8, (-1.9, .15, 0), 90, 1.0, .52, .6); h = camina(s + .1, 8, (-1.75, -.30, 0), 90, 1.0 / .62, .40, .6); e.update(cara="alivio", mira=(10, -12)); e["cab"] = (6, 0, 16); h.update(cara=gesto(s, (8, "neutra"), (9.6, "feliz")), mira=(-14, 14))
        J = V((-1.84 + s - 8, -.10, .86 + .012 * math.sin(s * 6))); e["manos"]["R"] = ("mundo", J); h["manos"]["L"] = ("mundo", J); h = chico(h, .62, (-1.75, -.30, 0))
        r = {"padre": e, "hijo": h}
        for i, q in enumerate(g): r[q.nom] = dict(camina(s, 8, (3.4 - 2.3 * i, 1.75 + .3 * i, 0), -90 if i % 2 else 90, 1.1), cara="serio" if False else "neutra")
        return r
    def cam(s): x = -1.5 + (s - 8); return lente(V((x + .7, -4.3, 1.25)) + vivo(s), V((x, .1, 1.08)), 30, None, 3.2)
    return dict({"padre": a, "hijo": n}, **{q.nom: q for q in g}), actua, cam, None
@toma(12, 14.5)
def T04():
    escenario((.05, .13, .20)); g, f = reloj_arena(); c, h = calendario(1.05, .4, .85, .9)
    def extra(s, fr, k): f((s - 12) / 3, fr, k); h((s - 12) / 3, fr, k)
    return {}, lambda s: {}, lambda s: lente(V((.2, -4.2, 1.15)), V((.45, 0, .85)), 34, None, 4), extra
@toma(14.5, 18)
def T05():
    barrio(xmin=-26, xmax=24, panel=False, ciudad=False, valla=False, libre=((-4, 4),)); f = fotografo(); c = tarjeta("SPIDER-MAN", "SIN EDIFICIOS"); c.location = (.95, -.3, 1.25); v = Actor("don", dict(boina=(.10, .16, .12), bigote=(.42, .42, .43), saco=(.30, .22, .13)))
    def actua(s): return {"foto": al_menton(dict(de_pie((-.35, 0, 0), 20, s), cara="duda", mira=(14, 0)), "R"), "don": dict(de_pie((1.9, .7, 0), -30, s), cara="serio" if 0 else "cansado")}
    return {"foto": f, "don": v}, actua, lambda s: lente(V((.4, -4.4, 1.35)) + vivo(s), V((.4, 0, 1.12)), 30, None, 3.5), None
