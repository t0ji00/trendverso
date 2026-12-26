"""VIDEO DE PRUEBA con todo: 65.5 s, 21 tomas. Cada toma: lugar, actores, cámara y caras que la cámara no debe cortar"""
from actuacion import *
from escenarios import *
from paisajes import *
from camaras import *
from ambiente import *
from gestos import *
from paseo import *
ELLA = dict(pelo=("largo", (.10, .05, .03)), delantal=(.12, .28, .25)); EL = dict(pelo=("corto", (.04, .025, .02)), corbata=(.12, .28, .25)); JEFE = dict(saco=(.16, .15, .17), pelo=("corto", (.30, .28, .26)), corbata=(.50, .10, .08)); JEFA = dict(pelo=("mono", (.42, .26, .10)), falda=(.55, .40, .10), bufanda=(.62, .56, .44))
ELLA_G = dict(pelo=("largo", (.10, .05, .03)), vestido=(.05, .16, .13), largo=True, cinto=(.46, .34, .12)); JEFA_G = dict(pelo=("mono", (.42, .26, .10)), vestido=(.40, .06, .07), manga="larga", cinto=(.08, .03, .03))      # cada lugar pide su ropa: gala, playa…
ELLA_P = dict(pelo=("largo", (.10, .05, .03)), vestido=(.62, .42, .12), estampado="flores", manga="sin", cinto=(.40, .20, .08))
Z = 1.68
def cara(x, y, piso=0.): return V((x, y, Z + piso))
def pie(x, y, yaw, gesto_, *capas, piso=0.):
    def f(s):
        e = dict(de_pie((x, y, piso), yaw, s, piso), cara=gesto_)
        for c in capas: e = c(e, s)
        return e
    return f
def anda(p0, yaw, t0, vel=1.05, gesto_="neutra"):
    d = V((math.sin(R(yaw)), -math.cos(R(yaw)), 0)); return (lambda s: dict(camina(s, t0, (*p0[:2], 0.), yaw, vel), cara=gesto_)), (lambda s: V((p0[0], p0[1], Z - .03)) + d * vel * (s - t0))
esc = lambda h=0, f=0: (lambda e, s: escucha(e, s, h, f)); hab = lambda f=0: (lambda e, s: habla(e, s, f)); vol = lambda t, a: (lambda e, s: voltea(e, s, t, a)); sus = lambda t, k=1.: (lambda e, s: sobresalto(e, s, t, k)); suspi = lambda t: (lambda e, s: suspira(e, s, t))
T = {}
def pon(n, dur, lugar, quien, cam, caras, extra=None, fx=None):
    """extra(t0) se llama con el lugar ya armado"""
    a = max((q["t"][1] for q in T.values()), default=0.); T[n] = dict(t=(round(a, 2), round(a + dur, 2)), lugar=lugar, quien=quien(a), cam=cam(a, a + dur), caras=caras(a), extra=extra, fx=fx or {})
NIE = dict(dens=.035, luz=1.)
C0 = lambda **k: (lambda a: {n: cara(*p) for n, p in k.items()})
PLAYA = escena(playa, "atardecer"); CLUB = escena(club, "dia", False); DESPACHO = escena(despacho, "noche"); MIRADOR = escena(mirador, "atardecer"); GALA = escena(salon_gala, "noche", 1.2)      # un lugar, una hora: el cielo no cambia entre tomas
pon("T01", 3.4, PLAYA, lambda a: dict(ella=(ELLA_P, pie(0, 0, 12, "feliz", vol(a + 1.2, 30)))), lambda a, b: aleja(a, b, cara(0, 0), (-.2, -1, .06), 1.5, 5.6, 28, abre=.25), C0(ella=(0, 0)), lambda a: a_la_vez(viento(), pajaros(5, (2, 60, 17), 5, a + 1.8)))
pon("T02", 2.8, PLAYA, lambda a: dict(ella=(ELLA_P, pie(-.36, 0, 60, "feliz", hab())), el=(EL, pie(.36, .1, -60, "feliz", esc(0, 1)))), lambda a, b: orbita(a, b, V((0, .05, 1.52)), 4.8, -22, 20), C0(ella=(-.36, 0), el=(.36, .1)), lambda a: viento())
def _t3(a): p, q = anda((-1.6, .3), 90, a, 1.05); return dict(el=(EL, p))
pon("T03", 3.2, CLUB, _t3, lambda a, b: sigue(anda((-1.6, .3), 90, a)[1], (.45, -1, .02), aire=(.18, 0, -.35)), lambda a: dict(el=anda((-1.6, .3), 90, a)[1]), lambda a: a_la_vez(viento(), multitud(24, a, (-9, 9), (11, 15.5)), pajaros(4, (0, 50, 20), 5, a + 1.5)))
CE, CL = (-.62, .25), (.62, -.15)
_dos = lambda a: dict(el=(EL, pie(*CL, -70, "preocupado", hab())), ella=(ELLA, pie(*CE, 108, "duda", esc(0, 1.6))))
pon("T04", 2.6, CLUB, _dos, lambda a, b: sobre_hombro(cara(*CE), cara(*CL), -1, avanza=.12, t0=a, t1=b), C0(el=CL), lambda a: viento())
pon("T05", 2.6, CLUB, lambda a: dict(el=(EL, pie(*CL, -70, "neutra", esc())), ella=(ELLA, pie(*CE, 108, "sorpresa", sus(a + .7, .7)))), lambda a, b: sobre_hombro(cara(*CL), cara(*CE), 1, avanza=.12, t0=a, t1=b), C0(ella=CE), lambda a: viento())
def _auto(a): t = taxi(); return a_la_vez(cruza(t["g"], 12.7, 7., -11, a, ruedas=[(r, .34) for r in t["ruedas"]]), viento(.7))
pon("T06", 3.0, lambda: entrada_club("atardecer"), lambda a: dict(el=(EL, pie(0, 0, 160, "neutra", vol(a + 1.3, 40)))), lambda a, b: grua(a, b, V((0, 0, 1.3)), V((.1, 1.5, 1.9)), (.5, -4.4, 1.0), (-.3, -5.2, 2.9), 26), C0(el=(0, 0)), _auto)
pon("T07", 2.8, DESPACHO, lambda a: dict(jefe=(JEFE, pie(.2, .1, 6, "enojado", hab()))), lambda a, b: contrapicado(cara(.2, .1), 3.4, .5, -.45, 26, t0=a, t1=b, avanza=.30), C0(jefe=(.2, .1)), lambda a: polvo((0, .3, 1.6)), dict(niebla=NIE))
pon("T08", 2.6, DESPACHO, lambda a: dict(el=(EL, pie(-.2, -.1, 0, "triste", suspi(a + .6)))), lambda a, b: picado(cara(-.2, -.1), 3.0, .85, .4, 28, t0=a, t1=b, avanza=.12), C0(el=(-.2, -.1)), lambda a: polvo((0, .3, 1.6)), dict(niebla=NIE))
JF, JA = (-.45, 7.5), (.45, 7.5)
def _espia(a): espia(T["T09"]["cam"], a + 1.5, .74)
pon("T09", 3.4, casa_ventanal, lambda a: dict(jefe=(JEFE, pie(*JF, 80, "enojado", hab(), piso=.15)), jefa=(JEFA, pie(*JA, -80, "enojado", hab(2.), piso=.15))), lambda a, b: fija(V((0, 7.5, 1.55)), (.06, -1, .02), 8.6, 62, 5.6), lambda a: dict(jefe=cara(*JF, .15), jefa=cara(*JA, .15)), _espia)
pon("T10", 3.0, casa_ventanal, lambda a: dict(ella=(ELLA, pie(.05, 1.0, 4, "susto", sus(a + .5)))), lambda a, b: vertigo(a, b, cara(.05, 1.0), d0=3.3, d1=1.5), C0(ella=(.05, 1.0)), lambda a: luz_area((-1.6, -2.6, 2.6), (0, 1, 1.6), 38, 1.6, (1, .84, .66)) and None)
pon("T11", 3.6, escena(mercado, "dia", 0), lambda a: dict(ella=(ELLA, anda((.0, 4.2), 0, a)[0])), lambda a, b: sigue(anda((.0, 4.2), 0, a)[1], (.10, -1, .02), 4.6, aire=(0, 0, -.35)), lambda a: dict(ella=anda((.0, 4.2), 0, a)[1]), lambda a: multitud(34, a, (-1.9, 1.9), (6.5, 27), .7, eje="y", libre=lambda x, y: y < 12 and abs(x) < .8))
pon("T12", 3.0, escena(mercado, "noche", 0, cambio="cae la noche"), lambda a: dict(el=(EL, pie(0, 0, 0, "piensa", vol(a + 1.1, -34)))), lambda a, b: acerca(a, b, cara(0, 0), d0=5.4, d1=3.8), C0(el=(0, 0)), lambda a: multitud(24, a, (-1.9, 1.9), (5, 26), .7, eje="y"), dict(niebla=NIE))
G1, G2 = (-.05, -.4), (.52, 1.9)
pon("T13", 3.4, GALA, lambda a: dict(ella=(ELLA_G, pie(*G1, -10, "preocupado", vol(a + .7, 26))), jefa=(JEFA_G, pie(*G2, 4, "enojado"))), lambda a, b: cambia_foco(fija(V((.05, .2, 1.6)), (.05, -1, .02), 4.4, 30), cara(*G1), cara(*G2), a + 1.3), C0(ella=G1, jefa=G2))
pon("T14", 3.2, GALA, lambda a: dict(jefe=(JEFE, pie(0, 0, 4, "feliz", hab()))), lambda a, b: recorrido(a, b, [(2.9, -5.6, 1.4), (1.9, -4.7, 1.5), (.2, -4.5, 1.65)], [V((1.2, 3., 1.6)), V((0, 0, 1.35))], 26), C0(jefe=(0, 0)), lambda a: multitud(40, a, (-6, 6), (1.8, 9), .35), dict(niebla=NIE))
def _t15(a): return dict(ella=(ELLA, anda((-.32, 2.4), 0, a, 1., "feliz")[0]), el=(EL, anda((.36, 2.5), 0, a + .27, 1.)[0]))
pon("T15", 3.4, parque, _t15, lambda a, b: sigue(anda((.02, 2.45), 0, a, 1.)[1], (-.22, -1, .06), 4.8, aire=(0, 0, -.35)), lambda a: dict(ella=anda((-.32, 2.4), 0, a, 1.)[1], el=anda((.36, 2.5), 0, a + .27, 1.)[1]), lambda a: a_la_vez(pajaros(5, (0, 50, 20), 5, a + 1.6), multitud(10, a, (-1.3, 1.3), (12, 34), .8, eje="y")))
pon("T16", 3.4, montana, lambda a: dict(el=(EL, pie(0, .2, 165, "neutra", suspi(a + .5)))), lambda a, b: aleja(a, b, cara(0, .2), (.22, -1, .10), 3.0, 6.4, 26, sube=.7, abre=-.2), C0(el=(0, .2)), lambda a: pajaros(6, (10, 90, 22), 6, a + 1.6))
pon("T17", 2.8, vestidor, lambda a: dict(ella=(ELLA, pie(-.36, .2, 55, "enojado", hab())), el=(EL, pie(.38, .35, -50, "duda", (lambda e, s: niega(e, s, a + 1.2))))), lambda a, b: en_mano(acerca(a, b, V((0, .25, 1.52)), (-.15, -1, 0), 4.8, 4.3), .02), C0(ella=(-.36, .2), el=(.38, .35)))
pon("T18", 3.0, apartamento, lambda a: dict(ella=(ELLA, pie(0, 0, 10, "triste", suspi(a + .5)))), lambda a, b: inclina(acerca(a, b, cara(0, 0), d0=2.9, d1=1.5), 0, 5, a, b), C0(ella=(0, 0)), lambda a: polvo((0, .3, 1.5)))
pon("T19", 3.4, MIRADOR, lambda a: dict(ella=(ELLA, pie(-.34, .4, 40, "neutra", esc())), el=(EL, pie(.36, .5, -40, "piensa", hab()))), lambda a, b: orbita(a, b, V((0, .45, 1.55)), 4.8, 24, -16), C0(ella=(-.34, .4), el=(.36, .5)))
pon("T20", 3.2, MIRADOR, lambda a: dict(ella=(ELLA, pie(0, .6, 12, "feliz", vol(a + .9, -30)))), lambda a, b: acerca(a, b, cara(0, .6), (-.3, -1, .02), 5.4, 3.6), C0(ella=(0, .6)), lambda a: pajaros(5, (0, 80, 10), 6, a + 1.5))
pon("T21", 3.5, escena(club, "noche", False, cambio="esa noche"), lambda a: dict(ella=(ELLA, pie(-.34, 0, 20, "feliz")), el=(EL, pie(.36, .1, -20, "feliz", (lambda e, s: asiente(e, s, a + 1.))))), lambda a, b: aleja(a, b, V((0, .05, 1.62)), (.1, -1, .05), 3.0, 6.0, 28, sube=.8), C0(ella=(-.34, 0), el=(.36, .1)), lambda a: a_la_vez(viento(), multitud(40, a, (-9, 9), (10.9, 15.6))), dict(niebla=NIE))
def _arma(n):
    d = T[n]
    def fn():
        g = d["lugar"](); g = g if callable(g) else None; A = {q: Actor(q, r) for q, (r, _) in d["quien"].items()}; x = d["extra"](d["t"][0]) if d["extra"] else None; junta_luces(); efectos(**d["fx"]); return A, lambda s: {q: p(s) for q, (_, p) in d["quien"].items()}, d["cam"], a_la_vez(g, x)
    fn.__name__ = n; toma(*d["t"])(fn)
for n in T: _arma(n)
