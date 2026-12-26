"""Gente que pasa: personas del fondo que caminan, conversan o esperan. from paseo import *
G, gente_ = paseantes(8, t0, x=(-4, 4), carriles=(1.3, 2.2), parejas=[(3.2, 2.6)])
return {"mer": a, **G}, lambda s: {"mer": pose(s), **gente_(s)}, cam, extra"""
from actuacion import *
_ROPA = [dict(saco=(.10, .16, .28), pelo=("corto", (.05, .03, .02))), dict(pelo=("largo", (.16, .07, .03)), falda=(.42, .10, .12)), dict(gorro=(.08, .26, .24), bufanda=(.55, .33, .06)), dict(saco=(.34, .28, .20), pelo=("calvo", (.40, .38, .36)), lentes=(.03, .03, .03)),
         dict(gorra=(.40, .07, .05), pelo=("corto", (.03, .02, .02))), dict(pelo=("mono", (.03, .025, .02)), saco=(.26, .08, .16), bufanda=(.62, .58, .50)), dict(boina=(.12, .20, .10), bigote=(.12, .07, .04), saco=(.22, .15, .09)), dict(pelo=("largo", (.03, .025, .025)), saco=(.06, .24, .30)),
         dict(gorro=(.50, .20, .05), saco=(.15, .15, .17)), dict(pelo=("corto", (.30, .16, .05)), bufanda=(.10, .20, .42)), dict(pelo=("mono", (.45, .43, .40)), falda=(.14, .18, .34), lentes=(.05, .03, .02)), dict(saco=(.44, .36, .10), pelo=("corto", (.06, .04, .03)), corbata=(.30, .05, .05))]
# lo que camina() deja el pie apoyado por encima del suelo (0 si algún día se corrige allá)
_ALZA = max(0., camina(.25, 0, (0, 0, 0), 0, .8, .5)["pies"]["L"][0].z - PIE)
def paseantes(n, t0, x=(-4, 4), carriles=(1.4, 2.3), parejas=(), piso=0., ninos=0, sem=1, eje="x"):
    """n personas repartidas en carriles (y de cada carril; cada uno va en un sentido) + parejas quietas que conversan en (x, y). t0 = inicio de la toma.
    ninos = cuántos de los n son niños. eje="y": caminan hacia la cámara o alejándose (los carriles son x y el rango es y). Devuelve (actores, fn(s) → poses)"""
    r = np.random.default_rng(sem); G, F, orden = {}, {}, list(r.permutation(len(_ROPA))); k = 0
    def nuevo():
        nonlocal k; nom = "gente%d" % k; G[nom] = Actor(nom, dict(_ROPA[orden[k % len(_ROPA)]], manos=("rel",))); k += 1; return nom
    for c, y in enumerate(carriles):
        m = n // len(carriles) + (c < n % len(carriles)); sg = 1 if c % 2 == 0 else -1; vel = float(r.uniform(.66, .82)); tr = (x[1] - x[0]) / max(1, m)
        for i in range(m):
            nom = nuevo(); x0 = x[0] + tr * (i + .5 + float(r.uniform(-.22, .22))); fase = float(r.uniform(0, 1)); tp = float(r.uniform(.47, .54)); dy = float(r.uniform(-.12, .12)); nino = k <= ninos; br = float(r.uniform(.7, 1.1))
            pa = (x0 - sg * vel * fase, y + dy, piso) if eje == "x" else (y + dy, x0 - sg * vel * fase, piso); yaw = 90 * sg if eje == "x" else (180 if sg > 0 else 0)
            def f(s, pa=pa, yaw=yaw, fase=fase, tp=tp, br=br, nino=nino, vel=vel, kz=vel, i=i):
                e = camina(s, t0 - fase, pa, yaw, vel / (.62 if nino else 1), tp * (.85 if nino else 1), br, piso); e["pies"] = {l: (q - V((0, 0, _ALZA)), *z) for l, (q, *z) in e["pies"].items()}; e["cara"] = gesto(s, (0, "neutra")); e["mira"] = (6 * math.sin(s * .7 + i), 2)
                return chico(e, .62, V(pa)) if nino else e
            F[nom] = f
    for j, (px, py) in enumerate(parejas):
        for sg in (-1, 1):
            nom = nuevo(); fa = float(r.uniform(0, 6)); habla = sg
            def f(s, px=px, py=py, sg=sg, fa=fa, j=j):
                e = de_pie((px + sg * .42, py, piso), -90 * sg + 14 * sg, s + fa, piso); t = max(0., math.sin(s * 1.1 + j + (0 if sg > 0 else math.pi))); e["cara"] = gesto(s, (0, "feliz" if (j + (sg > 0)) % 2 else "neutra")); e["cab"] = (3 * math.sin(s * 3 + fa) * t, 0, 4 * math.sin(s * .8 + fa))
                a = V(REPO(-1)).lerp(V((-.20, -.30, S["sz"] - .22)), su(t)); e["manos"] = dict(e["manos"], R=("pecho", a + V((0, 0, .02 * math.sin(s * 5 + fa) * t)))); return e
            F[nom] = f
    bpy.context.view_layer.update(); return G, lambda s: {q: g(s) for q, g in F.items()}
