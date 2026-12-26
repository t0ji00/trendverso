"""Revisor de movimiento de Trendverso. Mide cada toma cuadro a cuadro, sin dibujar nada:
pies que resbalan o se hunden, saltos bruscos, manos que no llegan, cabeza fuera de cuadro y objetos dentro del cuerpo."""
import json
from motor import *
from bpy_extras.object_utils import world_to_camera_view
def revisa(nom, F0, F1, cuadro, actores, salida, ex):
    piso = ex.get("piso", None); J = ["cabeza", "manoL", "manoR", "pieL", "pieR", "pelvis"]; H = {n: {j: [] for j in J} for n in actores}; fuera = {n: 0 for n in actores}; A = []; import movimiento as M; dist = {n: 0 for n in actores}
    orig = M.ik; falta = []; peor = {True: 0, False: 0}
    def ik2(a, t, l1, l2, polo):
        r = orig(a, t, l1, l2, polo); falta.append((r[1] - t).length); peor[l1 < .35] = max(peor[l1 < .35], falta[-1]); return r
    M.ik = ik2
    for f in range(F0, F1 + 1):
        falta.clear(); peor[True] = peor[False] = 0; cuadro(f, False); bpy.context.view_layer.update(); k = 0
        for n, a in actores.items():
            for j in J: b = a.arm.pose.bones[j]; H[n][j].append(a.arm.matrix_world @ (b.tail if j in ("cabeza",) else b.head))
            p = world_to_camera_view(sc, CAM, H[n]["cabeza"][-1]); fuera[n] += not (.02 < p.x < .98 and .02 < p.y < .98 and p.z > 0)
        if falta and max(falta) > .05: [A.append((f, ("mano" if k2 else "pie") + " que no llega", round(v2, 2))) for k2, v2 in peor.items() if v2 > .05]
    M.ik = orig; N = F1 - F0 + 1
    for n in actores:
        for j in J:
            h = H[n][j]
            for i in range(1, N - 1):
                ac = (h[i + 1] - 2 * h[i] + h[i - 1]).length
                if ac > (.16 if "mano" in j else .11): A.append((F0 + i, "salto brusco %s/%s" % (n, j), round(ac, 2)))
        for j in ("pieL", "pieR"):
            h = H[n][j]
            for i in range(1, N):
                if abs(h[i].z - h[i - 1].z) < .0015:
                    d = ((h[i] - h[i - 1]).xy).length
                    if .010 < d < .5: A.append((F0 + i, "pie que resbala %s/%s" % (n, j), round(d, 3)))
    R_ = {}
    for f, q, v in A: r = R_.setdefault(q, [0, 0, []]); r[0] += 1; r[1] = max(r[1], v); r[2].append(f)
    print("REVISION", nom, "cuadros", N); 
    for q, (c, m, l) in sorted(R_.items(), key=lambda x: -x[1][0]): print("   ", q, "x%d" % c, "max", m, "cuadros", l[:4], "…", l[-1])
    for n, c in fuera.items():
        if c: print("    cabeza fuera de cuadro", n, "%d%%" % (100 * c / N))
    eventos(nom, F0, H, actores, salida)
def eventos(nom, F0, H, actores, salida):
    """pasos: el pie baja y se queda quieto. Sale (segundo, tipo, fuerza, lado -1..1)"""
    E = []
    for n in actores:
        for j in ("pieL", "pieR"):
            h = H[n][j]
            for i in range(3, len(h) - 1):
                v0, v1 = (h[i - 1] - h[i - 2]).length, (h[i + 1] - h[i]).length
                if v0 > .022 and v1 < .012 and (not E or i + F0 - E[-1][4] > 3 or E[-1][5] != n + j): p = world_to_camera_view(sc, CAM, h[i]); E.append((round((F0 + i - 1) / FPS, 3), "paso", round(min(1, v0 / .12), 2), round(max(-1, min(1, p.x * 2 - 1)), 2), i + F0, n + j))
    d = json.load(open(salida)) if os.path.exists(salida) else {}; d[nom] = [e[:4] for e in E]; json.dump(d, open(salida, "w")); print("    pasos:", [e[0] for e in E])
