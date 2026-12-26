"""Caja de herramientas de las tomas: gestos, cámara, muebles y registro @toma. Todo guion empieza con: from actuacion import *"""
from lugares import *
import sitios as _S
FO = dict(bufanda="marca", pelo=("corto", (.09, .045, .022)))
def fotografo(n="foto"): return Actor(n, FO, foto=True)
def palma(l, d, p, esp="pecho"): d, p = V(d).normalized(), V(p).normalized(); return (d, d.cross(p) if l == "L" else p.cross(d), esp)
REPO = lambda sg: V((sg * (S["sx"] + .06), -.05, S["sz"] - LARGO * .94)); OJO = lambda sg: V((sg * .098, -.262, .302))
SG = {"L": 1, "R": -1}
def cam_manos(P):
    Rc = P["_Rc"]; m = (P["_wL"] + P["_wR"]) / 2 + Rc @ V((0, -.035, .055)); return mundo(m + Rc @ V((0, 0, .08)), m + Rc @ V((0, 0, -.02)), Rc @ V((0, -1, 0)))
def apunta(e, k, desde=None):
    """sube la cámara a la cara (k de 0 a 1)"""
    if k <= 0: return e
    md, po, mn = dict(e.get("mdir", {})), dict(e.get("polo", {})), {}
    for l, g in SG.items():
        a = (desde or {}).get(l) or (e["manos"][l][1] if e["manos"][l][0] == "pecho" else REPO(g)); mn[l] = ("pecho", V(a).lerp(OJO(g), su(k)) + V((0, -.07 * math.sin(math.pi * lim(k)), 0)))
        if k > .45: md[l] = (V((-g * .55, -.45, .55)), V((g * .6, .5, .2)), "pecho"); po[l] = V((g * 1, .15, -.6))
    return dict(e, manos=mn, mdir=md, polo=po, cam=(cam_manos, su((k - .35) / .4)))
def flash(s, t): return 1. if t <= s < t + .066 else (.35 if t + .066 <= s < t + .1 else 0)
def foco_flash(loc, e=260):
    l = luz_punto(loc, 0); 
    def f(s, t, fr, clave): l.data.energy = e * flash(s, t); clave and l.data.keyframe_insert("energy", frame=fr)
    return l, f
def poner(o, fr, clave, loc=None, eul=None):
    if loc is not None: o.location = loc; clave and o.keyframe_insert("location", frame=fr)
    if eul is not None: o.rotation_euler = eul; clave and o.keyframe_insert("rotation_euler", frame=fr)
def lente(q, m, L, f=None, fs=4., gi=0): return (V(q), V(m), L, f or (V(q) - V(m)).length, fs, gi)
def latigo(s, t0, t1, dx, m, q):
    """barrido de cámara al entrar (t0) o salir (t1) de la toma: une dos tomas con el mismo giro"""
    k = 0
    if t0 is not None and s < t0 + .16: k = -(1 - sale((s - t0) / .16))
    if t1 is not None and s > t1 - .13: k = cae((s - t1 + .13) / .13)
    d = (V(m) - V(q)); r = Matrix.Rotation(-k * dx, 3, "Z") @ d; return V(q) + r
TOMAS = {}
def toma(t0, t1, piso=0., **rv):
    def w(fn): fn.piso = piso; fn.revisa = rv; TOMAS[fn.__name__] = (t0, t1, fn); return fn
    return w
COLE = dict(saco=(.24, .10, .12), pelo=("mono", (.05, .03, .02)), manos=("rel", "puno", "indice", "palma"))
def portada(g, w=.30):
    """portada nuestra: título, número y casas bajas (sin copiar la original)"""
    h = w * 1.5; e = w / .30; q = [caja((0, 0, 0), (w, .006, h), mat("portada", (.78, .42, .06), .35), bisel=.002), caja((0, .001, 0), (w * .995, .004, h * .99), PAP, bisel=0)]; Y = -.0036
    q += [texto("THE AMAZING", .1, (0, Y, h * .43), TIN, 0, w * .52, extr=0), texto("SPIDER-MAN", .1, (0, Y, h * .335), mat("portada_noche", (.03, .09, .16), .5), 0, w * .92, extr=0), caja((w * .33, Y + .0008, h * .20), (w * .24, .002, w * .15), TIN, bisel=0), texto("267", .1, (w * .33, Y - .0006, h * .20), mat("portada", (.78, .42, .06), .35), 0, w * .17, extr=0)]
    q.append(caja((0, Y + .001, -h * .16), (w * .92, .0015, h * .56), mat("portada_noche", (.03, .09, .16), .5), bisel=0)); 
    for i in range(4):
        x = (-.345 + i * .23) * w; q.append(caja((x, Y, -h * .36), (w * .16, .002, h * .11), PAR[i], bisel=0)); t = obj("tt", [(x - w * .10, Y - .0006, -h * .305), (x + w * .10, Y - .0006, -h * .305), (x, Y - .0006, -h * .235)], [(0, 1, 2)], ROJ); q += [t, caja((x, Y - .001, -h * .375), (w * .03, .001, h * .05), mat("luz", (.95, .70, .25), .5), bisel=0)]
    q.append(cil((w * .22, Y, h * .03), w * .085, .002, mat("luna", (.92, .88, .70), .5), "Y", bisel=False)); q.append(caja((0, Y, -h * .425), (w * .92, .002, h * .03), mat("maq_verde", (.16, .30, .09), .9), bisel=0))
    for o in q: o.parent = g
    return g
def escritorio(x=0, y=0, w=1.7, d=.8, alto=.74):
    mad = mtex("madera", "madera", (2.3, 1.9, 1.5)); caja((x, y, alto - .025), (w, d, .05), mad, bisel=.012); [caja((x + a * (w / 2 - .07), y + b * (d / 2 - .07), alto / 2 - .025), (.06, .06, alto - .05), NEG) for a in (-1, 1) for b in (-1, 1)]
def silla(x, y, yaw=0, col=(.12, .13, .15)):
    g = grupo("silla", (x, y, 0)); g.rotation_euler.z = R(yaw); m = mat("silla", col, .8, bump=.3, esc=90); q = [caja((0, 0, .43), (.46, .46, .07), m, bisel=.03), caja((0, .24, .76), (.44, .06, .5), m, bisel=.03), cil((0, 0, .22), .03, .36, MET)] + [caja((.13 * math.cos(a), .13 * math.sin(a), .05), (.28, .05, .04), NEG, rot=a) for a in np.linspace(0, 5.02, 5)]; [setattr(o, "parent", g) for o in q]; return g
def lampara(x, y, z): cil((x, y, z + .015), .09, .03, NEG); cil((x, y, z + .22), .012, .42, NEG); cil((x, y, z + .46), .13, .17, mat("pantalla_l", (.80, .55, .25), .6, emi=.7), r2=.07); luz_punto((x, y, z + .34), 9, .05, (1, .72, .42))
def planta(x, y, z, e=1.): cil((x, y, z + .07 * e), .07 * e, .14 * e, mat("maceta", (.52, .22, .12), .8), r2=.09 * e); copa("planta", [((x, y, z + .26 * e), .13 * e), ((x + .04 * e, y, z + .36 * e), .10 * e)], 3500 / e, .06 * e, (.08, .24, .07), False)
def taza(x, y, z): cil((x, y, z + .045), .036, .09, ROJ); cil((x, y, z + .092), .031, .004, mat("cafe", (.05, .02, .01), .3), bisel=False)
def mezcla_(a, b, t): q = a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix().to_4x4(); q.translation = a.translation.lerp(b.translation, t); return q
def gente(n=5): return [Actor("p%d" % i, r) for i, r in list(enumerate((dict(pelo=("largo", (.10, .05, .03)), falda=(.40, .12, .10)), dict(gorro=(.50, .30, .06), bufanda=(.16, .22, .40)), dict(saco=(.30, .26, .20), pelo=("corto", (.45, .44, .42)), lentes=(.03, .03, .03)), dict(pelo=("mono", (.03, .025, .02)), bufanda=(.40, .10, .14)), dict(gorra=(.35, .06, .05), bigote=(.05, .03, .02)))))[:n]]
def cascara():
    g = grupo("cascara"); q = fundir("cas", pz(lambda bm: [[esfera(bm, (r * math.cos(a), r * math.sin(a), .034 - 3.4 * r * r), (.027 - .06 * r, .027 - .06 * r, .009), 2) for r in np.linspace(0, .16, 14)] for a in (.3, 1.9, 3.4, 5.0)] + [tubo(bm, (0, 0, .03), (.012, 0, .085), .015, .010)]), mat("platano", (.86, .62, .06), .5), .005, 2); q.parent = g; return g
def puertas(b, k, fr, c):
    for h, x, sg in b["puertas"]: poner(h, fr, c, (x + sg * .30 * k, -b["W"] / 2 + .03 - .035 * k, 0))
def monitor(x, y, z, rz=0, col=(.10, .32, .42)):
    g = grupo("mon", (x, y, z)); g.rotation_euler.z = R(rz); q = [caja((0, 0, .30), (.54, .03, .33), NEG, bisel=.012), caja((0, -.017, .30), (.50, .004, .29), mat("pant%s" % str(col), col, .3, emi=.8), bisel=0), caja((0, .03, .08), (.05, .03, .16), NEG), caja((0, .02, .008), (.22, .16, .016), NEG)] + [caja((-.12, -.020, .38 - i * .035), (.18 - .03 * (i % 3), .002, .012), BLA, bisel=0) for i in range(5)] + [caja((.13, -.020, .30), (.15, .002, .15), AMA, bisel=0)]; [setattr(o, "parent", g) for o in q]; return g
def luces_of(): interior(b=.75); luz_area((-.4, 2.8, 2.4), (0, .2, .8), 110, 2.4, (.80, .90, 1)); luz_area((2.2, -2.4, 2.8), (0, 0, 1), 90, 1.8, (1, .92, .82))
# los lugares nuevos usan estos muebles
for _k in ("escritorio", "silla", "lampara", "planta", "taza", "monitor"): setattr(_S, _k, globals()[_k])
from sitios import *
from ideas import *
from mundos import *

def al_menton(e, l="R", k=1.):
    """lleva una mano a la barbilla (pensar, dudar)"""
    g = SG[l]; e["manos"] = dict(e["manos"], **{l: ("cabeza", V((g * .055, -.140, -.060)))}); e["mdir"] = dict(e.get("mdir", {}), **{l: palma(l, (-g * .15, -.12, 1), (0, 1, .1))}); e["polo"] = dict(e.get("polo", {}), **{l: V((g * .5, .1, -1))}); e["mano"] = dict(e.get("mano", {}), **{l: "puno"}); return e
def a_la_cabeza(e, lados="LR"):
    """manos a los lados de la cabeza (agobio, susto)"""
    for l in lados: g = SG[l]; e["manos"] = dict(e["manos"], **{l: ("cabeza", V((g * .185, -.03, .10)))}); e["mdir"] = dict(e.get("mdir", {}), **{l: palma(l, (-g * .10, 0, 1), (-g, 0, 0))}); e["polo"] = dict(e.get("polo", {}), **{l: V((g, .1, -.2))})
    return e
