"""Ejemplo de los MUNDOS (25 dic 2026). Resultado en mundos_muestra.jpg. Mira cómo se llama cada lugar y dónde va la cámara; no copies las escenas."""
from actuacion import *
A = dict(boina=(.20, .15, .10), bigote=(.42, .42, .43), saco=(.12, .17, .09)); B = dict(gorro=(.50, .30, .06), bufanda="marca", saco=(.10, .17, .30))
@toma(0, 4)
def T01():
    paisaje("campo"); cre = surcos(-9, 10, 2.2, 9, 1.7, lambda x, y: -1.4 < x < 1.4 and y < 3.5); a = Actor("a", A)
    return {"a": a}, lambda s: {"a": dict(de_pie((0, 0, 0), 14, s), cara="feliz", mira=(6, 0))}, lambda s: lente(V((.5, -4.3, 1.30)) + vivo(s), V((.25, 0, 1.22)), 26, None, 3.5), lambda s, fr, c: cre(.05, fr, c)
@toma(4, 8)
def T02():
    paisaje("campo"); cre = surcos(-9, 10, 2.2, 9, 1.7, lambda x, y: -1.4 < x < 1.4 and y < 3.5); a = Actor("a", A)
    def cam(s): u = su((s - 4) / 3.6); return lente(V((2 + 16 * u, -8 - 34 * u, 3 + 34 * u)), V((0, 8 + 30 * u, 1)), 26, None, 11)
    return {"a": a}, lambda s: {"a": dict(de_pie((0, 0, 0), 14, s), cara="feliz")}, cam, lambda s, fr, c: cre(su((s - 4) / 3.6), fr, c)
@toma(8, 12)
def T03():
    paisaje("bosque", casa=False); a = Actor("a", A)
    return {"a": a}, lambda s: {"a": dict(camina(s, 8, (-1, 4, 0), 200), cara="alivio")}, lambda s: lente(V((0, -9, 1.5)) + vivo(s), V((0, 6, 4.2)), 24, None, 5), None
@toma(12, 16)
def T04():
    ll = calle_lluvia(dur=4.2); a = Actor("a", B)
    return {"a": a}, lambda s: {"a": dict(de_pie((.3, -4.0, -.14), -28, s, -.14), cara="cansado", mira=(-8, 4))}, lambda s: lente(V((2.2, -8.6, 1.1)) + vivo(s), V((5.2, -1, 2.5)), 21, 5, 3.2), ll
@toma(16, 20)
def T05():
    ll = calle_lluvia(dur=4.2, charcos=.7, libre=((-5, 4),)); a = Actor("a", B)
    return {"a": a}, lambda s: {"a": dict(camina(s, 16, (-3, -.2, 0), 90), cara="triste")}, lambda s: lente(V((-3.6, -4.4, 1.0)) + vivo(s), V((1.6, .2, 2.0)), 22, None, 2.8), ll
@toma(20, 24)
def T06():
    paisaje("desierto"); a = Actor("a", B)
    return {"a": a}, lambda s: {"a": dict(de_pie((.3, 0, 0), 25, s), cara="cansado")}, lambda s: lente(V((1.4, -6.4, .8)) + vivo(s), V((.5, 0, 1.9)), 22, None, 4), None
