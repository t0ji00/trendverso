"""Lo que Three.js hace en lugar de Blender. exporta.py llama conecta() antes de armar la toma: cada árbol, arbusto o arboleda que pida un lugar
queda también anotado como pedido para naturaleza.ts, y su malla sencilla se marca para que no salga en el video (sigue sirviendo en la vista previa)."""
import json, math, sys, numpy as np, bpy, motor as _M
def _anota(clase, lista, col, **datos):
    sc = bpy.context.scene; L = json.loads(sc.get("naturaleza", "[]")); col = [round(float(q), 4) for q in col]; lista = [[round(float(q), 3) for q in f] for f in lista]; datos = dict(datos, clase=clase, col=col)
    for q in L:
        if q["tipo"] == "plantas" and {k: v for k, v in q["datos"].items() if k != "lista"} == datos: q["datos"]["lista"] += lista; break
    else: L.append(dict(tipo="plantas", semilla=len(L) + 1, pos=[0, 0, 0], giro=0, escala=1, datos=dict(datos, lista=lista)))
    sc["naturaleza"] = json.dumps(L)
_DENTRO = [0]
def _con(orig, pedido):
    def f(*a, **k):
        if _DENTRO[0] or (pedido is _copa and a[0] not in _MATAS): return orig(*a, **k)      # un árbol ya pide su propia copa
        antes = set(_M.COL.objects); _DENTRO[0] = 1
        try: q = orig(*a, **k)
        finally: _DENTRO[0] = 0
        for o in _M.COL.objects:
            if o not in antes: o["nat"] = 1
        pedido(*a, **k); return q
    f._nat = True; return f
def _varios(tipo, x, y, z, e, b):
    r = np.random.default_rng(len(x)); _anota(tipo, [(a, d, c, q, float(r.uniform(0, 360))) for a, d, c, q in zip(x, y, z, e)], b)
def _uno(x, y, e=1.0, b=(.10, .21, .045), piso=0): _anota("arbol", [(x, y, piso - .05, e, (x * 71 + y * 37) % 360)], b)
def _arboleda(n, P, R_, col, aire, k, sub=2, zf=(1.1, 1.7)):
    r = np.random.default_rng(len(P) + 5); al = sub > 1 and zf[0] > .9
    _anota("arbol" if al else "arbusto", [(p[0], p[1], p[2] if al else p[2] + e * (zf[0] - .25), e * (.47 if al else .95), float(r.uniform(0, 360))) for p, e in zip(P, R_)], np.array(col), aire=[round(float(q), 4) for q in aire], k=round(float(k), 3))
_MATAS = ("matorral", "seto", "copita", "copa1", "maceta_p", "boj")
def _copa(n, blobs, dens, tam, b=(.10, .21, .045), relleno=True):
    _anota("mata", [(*c, 1, (c[0] * 71 + c[1] * 37 + c[2] * 53) % 360, *((float(r),) * 3 if not hasattr(r, "__len__") else (r[0], r[2], r[1]))) for c, r in blobs], b)
def _seto(x0, x1, y, alto=.9, fondo=.6, col=(.075, .165, .035)):
    n = max(1, round((x1 - x0) / max(.9, alto))); w = (x1 - x0) / n; _anota("seto", [(x0 + w * (i + .5), y, 0, 1, 0, w, alto, fondo) for i in range(n)], col)
def conecta():
    for m in list(sys.modules.values()):
        for n, p in (("_planta_varios", _varios), ("arbol", _uno), ("arboleda", _arboleda), ("copa", _copa), ("seto", _seto)):
            g = getattr(m, "__dict__", {}).get(n)
            if callable(g) and getattr(g, "__module__", "") in ("motor", "fondos", "mundos", "escenarios") and not getattr(g, "_nat", False): setattr(m, n, _con(g, p))
