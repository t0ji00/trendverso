"""Muestras de los escenarios nuevos (una toma por lugar)"""
from actuacion import *
from escenarios import *
from paseo import *
ELLA = dict(pelo=("largo", (.10, .05, .03)), delantal=(.12, .28, .25)); EL = dict(pelo=("corto", (.04, .025, .02)), corbata=(.12, .28, .25)); JEFE = dict(saco=(.16, .15, .17), pelo=("corto", (.30, .28, .26)), corbata=(.50, .10, .08)); JEFA = dict(pelo=("mono", (.42, .26, .10)), falda=(.55, .40, .10), bufanda=(.62, .56, .44))
def pose(p, yaw, cara, mira=(0, 0), piso=0.): return lambda s: dict(de_pie((p[0], p[1], piso), yaw, s, piso), cara=cara, mira=mira)
def toma_(lugar, quien, q, m, L, foco=None, f=4., fondo=None, mueve=(.25, .1, 0)):
    gira = lugar(); A = {n: Actor(n, r) for n, (r, _) in quien.items()}; G, g = fondo() if fondo else ({}, lambda s: {})
    def cam(s): u = s % 3; return lente(V(q) + V(mueve) * u + vivo(s), V(m), L, foco, f)
    return {**A, **G}, lambda s: {**{n: p(s) for n, (_, p) in quien.items()}, **g(s)}, cam, gira if callable(gira) else None
D = {"C1": (lambda: club("dia"), dict(el=(EL, pose((-.55, 0), 18, "sorpresa", (14, 0))), ella=(ELLA, pose((.5, .15), -14, "duda", (-14, 0)))), (.3, -5.4, 1.65), (.1, 3, 1.75), 24, 5.3, 5, lambda: paseantes(6, 0, x=(-9, 9), carriles=(12.3, 14.6), parejas=((-3.3, 2.5),))),
     "C2": (lambda: club("noche"), dict(el=(EL, pose((-.55, 0), 18, "preocupado", (14, 0))), ella=(ELLA, pose((.5, .15), -14, "susto", (-14, 0)))), (.3, -5.4, 1.65), (.1, 3, 1.75), 24, 5.3, 4, lambda: paseantes(6, 0, x=(-9, 9), carriles=(12.3, 14.6), parejas=((3.3, 2.5),))),
     "E1": (lambda: entrada_club("atardecer"), dict(el=(EL, pose((-.35, 0), 20, "piensa"))), (.4, -5.4, 1.3), (.2, 3, 1.95), 24, None, 5, lambda: paseantes(5, 0, x=(-8, 8), carriles=(13.4, 12.2), parejas=((1.3, 5.2),))),
     "V1": (casa_ventanal, dict(el=(EL, pose((-.72, .9), 168, "susto")), ella=(ELLA, pose((1.0, .8), 150, "sorpresa")), jefe=(JEFE, pose((-.8, 7.5), 80, "enojado", piso=.15)), jefa=(JEFA, pose((.55, 7.5), -80, "enojado", piso=.15))), (.2, -4.6, 1.8), (.0, 6, 1.95), 30, 9., 5),
     "V2": (casa_ventanal, dict(el=(EL, pose((-.45, 1.2), 14, "susto", (10, 0))), ella=(ELLA, pose((.45, 1.1), -8, "sorpresa", (-8, 0)))), (.5, -3.2, 1.5), (0, 3, 1.75), 28, 4.3, 2.8),
     "G1": (salon_gala, dict(ella=(ELLA, pose((0, 0), 10, "neutra", (8, 0)))), (1.0, -5.0, 1.45), (0, 2, 2.05), 23, None, 4, lambda: paseantes(4, 0, x=(-6, 6), carriles=(2.5, 6.7), parejas=((-1.5, 2.1), (1.75, 1.6)))),
     "D1": (despacho, dict(jefe=(JEFE, pose((.95, .1), -35, "enojado", (-10, 0))), el=(EL, pose((-.75, -.1), 40, "preocupado", (10, 0)))), (-.5, -4.0, 1.6), (.1, 1, 1.38), 23, None, 4),
     "R1": (vestidor, dict(ella=(ELLA, pose((-.55, .2), 25, "piensa")), el=(EL, pose((.6, .45), -25, "duda", (-10, 0)))), (-.9, -3.9, 1.45), (.25, 1, 1.32), 23, None, 4),
     "A1": (apartamento, dict(ella=(ELLA, pose((-.5, .1), 30, "triste", (10, 0))), el=(EL, pose((.45, .1), -30, "piensa", (-10, 0)))), (.75, -3.7, 1.5), (-.12, 1, 1.25), 23, None, 3.5)}
for i, (n, a) in enumerate(D.items()): fn = (lambda a: lambda: toma_(*a))(a); fn.__name__ = n; toma(3 * i, 3 * i + 3)(fn)
# otras cámaras, para comprobar que cada lugar aguanta más de un ángulo
D2 = {"C3": (lambda: club("dia"), dict(el=(EL, pose((0, 0), 60, "piensa"))), (-3.2, -2.6, 1.7), (3.2, 6, 1.6), 24, None, 5, lambda: paseantes(5, 27, x=(-6, 9), carriles=(12.3, 14.6), parejas=((4.9, 2.2),))),
      "E2": (lambda: entrada_club("noche"), dict(ella=(ELLA, pose((.6, .2), 10, "preocupado"))), (2.6, -4.6, 1.5), (-1.0, 4, 1.8), 24, None, 4, lambda: paseantes(4, 30, x=(-6, 6), carriles=(12.6,), parejas=((-.9, 3.4),))),
      "G2": (lambda: salon_gala("dia"), dict(jefa=(JEFA, pose((-.3, 0), -20, "feliz"))), (-1.9, -3.7, 1.6), (1.7, 3, 1.75), 24, None, 4, lambda: paseantes(4, 33, x=(-6, 6), carriles=(2.4, 6.7), parejas=((1.3, 1.5),))),
      "D2": (lambda: despacho("noche"), dict(jefe=(JEFE, pose((.2, -.1), 20, "triste"))), (-1.7, -2.6, 1.6), (1.1, 1.8, 1.35), 24, None, 3.5),
      "R2": (vestidor, dict(el=(EL, pose((-.3, .2), -40, "cansado"))), (1.9, -2.9, 1.55), (-1.3, 1.4, 1.3), 23, None, 4),
      "A2": (lambda: apartamento(False), dict(ella=(ELLA, pose((.5, .1), 40, "feliz"))), (-1.7, -2.8, 1.5), (1.2, 1.4, 1.25), 23, None, 4)}
for i, (n, a) in enumerate(D2.items()): fn = (lambda a: lambda: toma_(*a))(a); fn.__name__ = n; toma(27 + 3 * i, 30 + 3 * i)(fn)
