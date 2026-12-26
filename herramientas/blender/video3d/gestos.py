"""ACTUACIÓN: se ponen encima de cualquier pose y la devuelven.  e = de_pie(...); e = voltea(e, s, 1.2, 35); e = escucha(e, s)
ángulos: positivo = hacia la izquierda del personaje (+X si mira a la cámara)"""
from movimiento import *
def _suma(e, k, d): b = e.get(k, (0, 0, 0)); e[k] = tuple(b[i] + d[i] for i in range(3))
def con_impulso(s, t, dur=.42, k=.12):
    """0→1 con un pequeño retroceso antes (0.16 s) y un poco de más al llegar: para brazos, saltos, golpes en la mesa"""
    if s <= t: return 0.
    return -k * math.sin(math.pi * .5 * lim((s - t) / .16)) if s < t + .16 else -k + (1 + k) * pasa((s - t - .16) / dur)
def voltea(e, s, t, a, dur=.45, vuelve=None):
    """primero los ojos, luego la cabeza y al final el pecho. vuelve = segundo en que regresa"""
    e = dict(e); f = lambda d, w: su((s - t - d) / w) - (su((s - vuelve - d) / w) if vuelve is not None else 0); o, c, p = f(0, .10), f(.10, dur), f(.22, dur * 1.35); mx, mz = e.get("mira", (0, 0))
    e["mira"] = (mx + lim(a, -28, 28) * lim(o - c * .85, -1, 1), mz); _suma(e, "cab", (5 * math.sin(math.pi * lim(c)), 0, a * .72 * c)); _suma(e, "spin", (0, 0, a * .28 * p)); return e
def sobresalto(e, s, t, k=1.):
    """susto: se encoge en 3 cuadros, se queda un instante y se recompone"""
    e = dict(e); u = K(s, (t, 0), (t + .10, 1, "o"), (t + .38, .85), (t + 1.1, .18), (t + 1.8, 0)) * k; e["hombros"] = e.get("hombros", 0) + .035 * u; e["pitch"] = e.get("pitch", 0) - 7 * u; _suma(e, "cab", (-5 * u + golpe(s, t + .06, 5), 0, 0)); return e
def suspira(e, s, t, k=1.):
    e = dict(e); u = K(s, (t, 0), (t + .55, 1), (t + 1.3, -.55), (t + 2.3, 0)) * k; e["hombros"] = e.get("hombros", 0) + .020 * u; _suma(e, "spin", (-5 * u, 0, 0)); _suma(e, "cab", (-7 * u, 0, 0)); return e
def asiente(e, s, t, n=2, a=9.):
    e = dict(e); u = (s - t) / .36; _suma(e, "cab", (a * math.sin(math.pi * (u % 1)) * .75 ** int(u) if 0 <= u < n else 0, 0, 0)); return e
def niega(e, s, t, n=2, a=13.):
    e = dict(e); u = (s - t) / .46; _suma(e, "cab", (0, 0, a * math.sin(2 * math.pi * u) * (1 - .6 * u / n) if 0 <= u < n else 0)); return e
def escucha(e, s, hacia=0., fase=0.):
    """quien no habla también vive: ladea la cabeza, asiente a destiempo, aparta la vista un instante y cambia el peso"""
    e = dict(e); c = (s + fase) % 4.6; ido = su((c - 2.9) / .10) - su((c - 3.6) / .12); mx, mz = e.get("mira", (0, 0)); e["mira"] = (mx + hacia * (1 - ido) - 16 * ido, mz - 10 * ido); _suma(e, "cab", (6 * math.sin(math.pi * lim((c - 1.1) / .38)) + 4 * math.sin(math.pi * lim((c - 1.5) / .38)), 4 + 2 * math.sin(s * .5 + fase), hacia * .4)); e["roll"] = e.get("roll", 0) + 1.8 * math.sin(s * .42 + fase); return e
def habla(e, s, fase=0., k=1.):
    """cabeceo con acentos irregulares mientras habla"""
    e = dict(e); a = max(0, math.sin(s * 6.1 + fase) * math.sin(s * 1.7 + 2 * fase)); _suma(e, "cab", (k * (6 * a - 1), k * 2.5 * math.sin(s * 1.1 + fase), k * 5 * math.sin(s * .9 + fase * 2))); _suma(e, "spin", (k * 2 * a, 0, k * 2.5 * math.sin(s * .9 + fase * 2 - .4))); return e
