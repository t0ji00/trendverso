"""LA CÁMARA SIGUE LA VOZ (el autor, 27 dic 2026). Se pone sola encima de la cámara de cada toma; en guion.py no hay que hacer nada.
Susurro: se acerca a quien está en cuadro. Grito o subida de voz: se aleja un poco y da una sacudida corta. Los tiempos vienen en tiempos.json → "voz".
La cámara solo se desplaza si el camino está libre; si no, el mismo encuadre se consigue con el lente, que no choca con nada."""
import json, os
from camaras import *
from camaras import _cam
CERCA, LEJOS = 1.30, .84                # cuánto cambia el tamaño de la persona en el momento más fuerte
SIN_CARA = .4                           # parte de ese cambio cuando no hay nadie en cuadro (un cartel, un objeto)
TEMBLOR = .0085                         # sacudida en radianes (medio grado) al empezar a gritar
AIRE = .30                              # metros libres alrededor de la cámara
def _tramos(t0, t1):
    try: v = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tiempos.json"), encoding="utf-8")).get("voz") or []
    except (OSError, ValueError): return []
    return [x for x in v if x["t0"] < t1 and x["t1"] > t0]
def fuerza(x, s, t0=-9.):
    """0 a 1: entra y sale suave. En cada toma nueva el movimiento se vuelve a ver, sin empezar de cero"""
    sube, baja = (.9, .7) if x["tipo"] == "susurro" else (.45, .8)
    return x.get("fuerza", 1) * su((s - x["t0"] + .2) / sube) * (1 - su((s - x["t1"] + .1) / baja)) * (.45 + .55 * su((s - t0) / 1.1))
def sacudida(x, s):
    """(lado, alto, giro) de −1 a 1. Dura medio segundo al subir la voz y se repite, más leve, en las palabras fuertes"""
    k = 0
    for i, g in enumerate([x["t0"], *[g for g in x.get("golpes", []) if g > x["t0"] + .6]]):
        u = s - g
        if 0 <= u < 1: k = max(k, (1 if not i else .55) * su(u / .07) * math.exp(-u / .20))
    k *= x.get("fuerza", 1); return (k * math.sin(s * 47), k * math.sin(s * 39 + 1.3), k * math.sin(s * 33 + 2.1))
def _ejes(c): r = (c[0] - c[1]).to_track_quat("Z", "Y").to_matrix(); return r.col[0].copy(), r.col[1].copy()
def _libre(q, q2):
    """nada en el camino de q a q2, con aire a los lados"""
    import bpy
    d = q2 - q
    if d.length < 1e-4: return True
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); u = d.normalized(); a = u.orthogonal().normalized(); b = u.cross(a)
    return not any(sc.ray_cast(dg, q + (a * x + b * y) * AIRE, u, distance=d.length + AIRE)[0] for x, y in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)))
def _mira(x, X, Y, k, w):
    """dónde queda la cara: con "gira" se acerca al centro; sin él, solo crece el encuadre de siempre"""
    g = x["gira"] / .4; a, b = X * k, Y * k; return (a + (X * (1 - .4 * w) - a) * g, b + (Y + (.24 - Y) * .4 * w - b) * g)
def _letreros():
    """esquinas de los textos del lugar"""
    import bpy
    return [[o.matrix_world @ V(e) for e in o.bound_box] for o in bpy.context.scene.objects if o.type in ("FONT", "MESH") and not o.hide_render and o.name.split(".")[0] in ("txt", "texto") and max(o.matrix_world.to_scale()) > .05]
def _cabe(c, E, borde):
    P = [en_cuadro(c, e) for e in E]; alto = max(p[1] for p in P) - min(p[1] for p in P)
    return alto > .03 and all(abs(p[0]) < borde and abs(p[1]) < borde and p[2] < 90 for p in P)
def con_voz(cam, actores, actua, extra, t0, t1):
    T = _tramos(t0, t1)
    if not T: return cam
    def cara(n, s): M = huesos(actua(s)[n])["cabeza"]; return M @ V((0, .16, 0))
    def elige(s):
        """a quién se acerca: la cara más grande y centrada que mira a la cámara"""
        c = _cam(*cam(s)); mejor = (0, None)
        for n in actores:
            p = cara(n, s); x, y, d = en_cuadro(c, p); de_frente = (huesos(actua(s)[n])["_Rh"] @ V((0, -1, 0))).dot((c[0] - p).normalized())
            if abs(x) < .95 and abs(y) < .95 and .35 < d < 12: mejor = max(mejor, ((1.2 - abs(x)) * c[2] / d * (1.4 + de_frente), n), key=lambda q: q[0])
        return mejor[1]
    for x in T:
        a, b = max(t0, x["t0"]), min(t1, x["t1"]); x["quien"] = elige((a + b) / 2) if actores else None; x["anda"] = 0.; x["cuanto"], x["gira"] = 1., .4
    def encuadre(x, s, anda):
        """la cámara de siempre, con el cambio de este tramo"""
        c = _cam(*cam(s)); q, m, L, fo, fs, gi = c; w = fuerza(x, s, t0); cerca = x["tipo"] == "susurro"; p = cara(x["quien"], s) if x["quien"] is not None else V(m); d = (p - q).length
        k = 1 + ((CERCA if cerca else LEJOS) - 1) * w * x["cuanto"] * (1 if x["quien"] is not None else SIN_CARA)
        if cerca: k = min(k, max(1., .62 * ANCHO * d / (CABEZA * L)))      # la cabeza siempre cabe entera
        kd = k ** anda; q2 = q + (p - q) * (1 - 1 / kd); L2 = L * k / kd; m2 = q2 + (m - q); lado, alto = _ejes(c)
        if x["quien"] is not None:
            X, Y, _ = en_cuadro(c, p); n = (q2, m2, L2, fo, fs, gi); x2, y2, d2 = en_cuadro(n, p)
            if d2 < 9: xt, yt = _mira(x, X, Y, k, w) if cerca else (X * k, Y * k); r = (m2 - q2).length / d2; m2 = m2 + (lado * (x2 - xt) * ANCHO + alto * (y2 - yt) * ALTO) * d2 / L2 * r
        if not cerca:
            h, v, g = sacudida(x, s); r = (m2 - q2).length; m2 = m2 + (lado * h * .7 + alto * v) * TEMBLOR * r; gi = gi + .35 * g
        return (q2, m2, L2, max(.2, fo - (q2 - q).dot((m - q).normalized())), fs, gi)
    import bpy
    for x in T:                         # ¿puede moverse la cámara, o solo el lente? Se mira todo el tramo con las cosas en su sitio
        a, b = max(t0, x["t0"] - .2), min(t1, x["t1"] + .7); n = max(2, int((b - a) / .3)); libre = True; L_ = []
        for i in range(n + 1):
            s = a + (b - a) * i / n
            if extra: extra(s, 1, False)
            bpy.context.view_layer.update()
            libre = libre and _libre(V(cam(s)[0]), encuadre(x, s, .75)[0]); L_ += [(s, E) for E in _letreros() if _cabe(_cam(*cam(s)), E, .85)]
        x["anda"] = .75 if libre else 0.
        if x["tipo"] == "susurro":      # un letrero que se leía entero se sigue leyendo entero
            for x["cuanto"], x["gira"] in ((1., .4), (1., .2), (1., 0.), (.7, 0.), (.4, 0.), (0., 0.)):
                if all(_cabe(encuadre(x, s, x["anda"]), E, 1.) for s, E in L_): break
        print("VOZ", x["tipo"], "%.2f-%.2f" % (a, b), "hacia", x["quien"], "camina" if libre else "solo lente", "x%.1f" % x["cuanto"], len(L_), flush=True)
    def c2(s):      # la cámara de siempre más el cambio de cada tramo: donde un susurro acaba y empieza un grito no hay salto
        c = _cam(*cam(s)); q, m, L, fo, fs, gi = c
        for x in T:
            if fuerza(x, s, t0) > 0: e = encuadre(x, s, x["anda"]); q = q + e[0] - c[0]; m = m + e[1] - c[1]; L += e[2] - c[2]; fo += e[3] - c[3]; gi += e[5] - c[5]
        return (q, m, L, max(.2, fo), fs, gi)
    return c2
