"""QUE NADA ATRAVIESE NADA. Mapa del suelo ocupado (celdas de 10 cm) y revisión de recorridos, sin dibujar.
libre_en(x, y, r) · carril(y, largo, ancho, x0, x1) · revisa_toma(fn, t0, t1) → lista de choques"""
from actuacion import *
import motor as _M
_P = .10; _LADO = 48.; _N = int(2 * _LADO / _P); _AGUA = ("agua", "mar", "agua_f", "agua_e"); _NO = ("pajaro", "motas", "multi", "jamba", "espuma", "pasto", "hojas_piso", "cocos", "guirnalda", "humo", "chorro")
def _raiz(n): return n.split(".")[0]
def _arriba(o):
    while o.parent: o = o.parent
    return o
def mapa(sin=(), piso=0.):
    """celdas donde hay algo entre la rodilla y la cabeza, o agua. sin = objetos raíz que no cuentan (los que se mueven)"""
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); G = np.zeros((_N, _N), bool); sin = set(sin)
    for o in list(_M.COL.objects):
        a = _arriba(o)
        if o.type != "MESH" or o.hide_render or a in sin or a.type == "ARMATURE" or _raiz(a.name).startswith(_NO) or _raiz(o.name).startswith(_NO): continue
        agua = any(s.material and _raiz(s.material.name) in _AGUA for s in o.material_slots); e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.loop_triangles)
        if n:
            v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); M = np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get("vertices", t); T = v[t.reshape(-1, 3)]
            if not agua: z = T[..., 2]; T = T[(z.max(1) > piso + .20) & (z.min(1) < piso + 1.65)]
            c = T.mean(1); T = T[(np.abs(c[:, 0]) < 60) & (np.abs(c[:, 1]) < 60)]
            if len(T):      # puntos repartidos en cada triángulo; los grandes llevan más
                L = np.maximum(np.linalg.norm(T[:, 1] - T[:, 0], axis=1), np.maximum(np.linalg.norm(T[:, 2] - T[:, 0], axis=1), np.linalg.norm(T[:, 2] - T[:, 1], axis=1))); K = np.clip(np.ceil(L / (_P * .8)).astype(int), 1, 900)
                for k in np.unique(np.minimum(2 ** np.ceil(np.log2(K)).astype(int), 900)):
                    S = T[np.minimum(2 ** np.ceil(np.log2(K)).astype(int), 900) == k]; i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1)); s = i + j <= k; a_, b_ = (i[s] / k)[:, None], (j[s] / k)[:, None]
                    m_ = max(1, 400000 // len(a_))
                    for u in range(0, len(S), m_):
                        q = S[u:u + m_]; p = (q[:, None, 0] + a_[None] * (q[:, None, 1] - q[:, None, 0]) + b_[None] * (q[:, None, 2] - q[:, None, 0])).reshape(-1, 3)
                        if not agua: p = p[(p[:, 2] > piso + .20) & (p[:, 2] < piso + 1.65)]
                        x, y = ((p[:, 0] + _LADO) / _P).astype(int), ((p[:, 1] + _LADO) / _P).astype(int); m = (x >= 0) & (x < _N) & (y >= 0) & (y < _N); G[y[m], x[m]] = True
        e.to_mesh_clear()
    return G
def caja_libre(G, x0, x1, y0, y1):
    """None si no hay nada en el rectángulo; si no, el punto ocupado más cercano al centro"""
    a, b, c, d = (int(np.clip((q + _LADO) / _P, 0, _N - 1)) for q in (x0, x1, y0, y1)); q = np.argwhere(G[c:d + 1, a:b + 1])
    if not len(q): return None
    m = q[np.argmin(((q - np.array((d - c, b - a)) / 2) ** 2).sum(1))]; return (round(float((m[1] + a) * _P - _LADO), 1), round(float((m[0] + c) * _P - _LADO), 1))
def persona_libre(G, x, y, r=.27): return caja_libre(G, x - r, x + r, y - r, y + r)
def carril(G, y, x0, x1, ancho=1.9, aire=.25, ymin=3., tope=5.):
    """la y libre más cercana a la pedida (a `tope` metros como mucho) para algo que cruza de x0 a x1; None si no hay. No pasa al otro lado de una pared larga: busca hacia afuera y se detiene en ella"""
    x0, x1 = min(x0, x1), max(x0, x1); muro = lambda q: G[int((q + _LADO) / _P), int((x0 + _LADO) / _P):int((x1 + _LADO) / _P)].mean() > .55      # una fachada tapa más de la mitad del recorrido
    vivo_ = {1: True, -1: True}
    for d in np.arange(0, tope, .1):
        for sg in ((1, -1) if d else (1,)):
            q = y + sg * d; vivo_[sg] = vivo_[sg] and not muro(q)
            if vivo_[sg] and q >= ymin and caja_libre(G, x0, x1, q - ancho / 2 - aire, q + ancho / 2 + aire) is None: return round(float(q), 2)
    return None
def _huella(r):
    """puntos (en el mundo) de un objeto que se mueve, entre la rodilla y la cabeza"""
    P = []
    for o in [r, *r.children_recursive]:
        if o.type == "MESH": P += [o.matrix_world @ V(b) for b in o.bound_box]
    return np.array([p[:] for p in P]) if P else None
def revisa_camara(cam, t0, t1, r=.20, sin=()):
    """dónde la cámara toca o atraviesa algo del lugar (a menos de r metros)"""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); T = np.arange(t0, t1 + 1e-6, .08); Q = np.array([cam(s)[0][:] for s in T]); a, b = Q.min(0) - r, Q.max(0) + r; mal = {}
    for o in list(_M.COL.objects):
        if o.type != "MESH" or o.hide_render or o in sin or _raiz(o.name).startswith(("motas", "jamba", "pajaro", "chorro", "humo")) or _arriba(o).type == "ARMATURE": continue
        B = np.array([(o.matrix_world @ V(c))[:] for c in o.bound_box])
        if (B.min(0) > b).any() or (B.max(0) < a).any(): continue
        A = BVHTree.FromObject(o, dg); Mi = o.matrix_world.inverted(); e = max(1e-6, sum(o.matrix_world.to_scale()) / 3); ant = None
        for s, q in zip(T, Q):
            p = Mi @ V(q); toca = A.find_nearest(p, r / e)[0] is not None
            if not toca and ant is not None and (p - ant).length > 1e-5: toca = A.ray_cast(ant, (p - ant).normalized(), (p - ant).length)[0] is not None
            if toca: mal.setdefault(_raiz(o.name), (round(float(s - t0), 1), tuple(round(float(x), 1) for x in q))); break
            ant = p
    return [f"la cámara choca con {n} a los {s} s en {q}" for n, (s, q) in mal.items()]
def revisa_toma(fn, t0, t1, paso=.1):
    """arma la toma, la recorre y devuelve los choques: algo que se mueve contra algo fijo, contra otra cosa que se mueve o contra un actor. No dibuja"""
    from voz_cam import con_voz
    actores, actua, cam, extra = fn(); cam = con_voz(cam, actores, actua, extra, t0, t1); T = list(np.arange(t0, t1 + 1e-6, paso)); piso = getattr(fn, "piso", 0.); R_ = [o for o in _M.COL.objects if o.parent is None and o.type in ("MESH", "EMPTY")]; H = {}
    for s in T:
        if extra: extra(s, 1, False)
        bpy.context.view_layer.update()
        for o in R_: H.setdefault(o, []).append(tuple(o.matrix_world.translation))
    mov = [o for o in R_ if np.ptp(np.array(H[o])[:, :2], axis=0).max() > .15 and not _raiz(o.name).startswith(("pajaro", "motas", "espuma", "mar"))]; gente_ = [o for o in R_ if _raiz(o.name) == "multi"]; G = mapa({*mov, *gente_}, piso); D = {}
    def anota(k, s, donde): D.setdefault(k, (round(float(s - t0), 1), donde))
    for s in T:
        if extra: extra(s, 1, False)
        bpy.context.view_layer.update(); C = []
        for o in {*mov, *gente_}:
            if _raiz(o.name) == "multi": x, y = o.matrix_world.translation[:2]; C.append((o.name, x - .27, x + .27, y - .27, y + .27)); 
            else:
                P = _huella(o)
                if P is None or P[:, 2].min() > piso + 1.7: continue
                a, b = P.min(0), P.max(0); C.append((o.name, a[0] + .08, b[0] - .08, a[1] + .08, b[1] - .08))
        A = []
        for n in actores:
            x, y = V(actua(s)[n]["pos"])[:2]; A.append((n, x - .22, x + .22, y - .22, y + .22))
            q = caja_libre(G, *A[-1][1:]); q and anota((n, "algo fijo"), s, q)
        for c in C: q = caja_libre(G, *c[1:]); q and anota((c[0], "algo fijo"), s, q)
        for i, c in enumerate(C + A):
            for d in (C + A)[i + 1:]:
                if c[1] < d[2] and d[1] < c[2] and c[3] < d[4] and d[3] < c[4]: anota((c[0], d[0]), s, (round((c[1] + c[2]) / 2, 1), round((c[3] + c[4]) / 2, 1)))
    return [f"{a} choca con {b} a los {s} s en {p}" for (a, b), (s, p) in D.items()] + revisa_camara(cam, t0, t1)
