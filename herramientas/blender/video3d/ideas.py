"""IDEAS VISUALES: tomas sin personaje, o fuera del lugar, que explican la frase (el autor, 24 dic 2026). Todo tiene volumen, luz y reflejo.
Cada pieza devuelve algo que se mueve dentro de `extra`; las que terminan en «fn» son funciones fn(k, fr, clave) con k de 0 a 1."""
import math, numpy as np, bpy
from sitios import *
import motor as _M
def escenario(col=(.10, .045, .26), brillo=1., piso=.12):
    """fondo de idea: ciclorama oscuro de un color con brillo detrás, piso que refleja y motas de luz. Centro en (0,0,0), cámara en −Y"""
    m = mat("fondo_i", col, .8, var=0); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; N = nt.nodes.new; tc = N("ShaderNodeTexCoord"); g = N("ShaderNodeTexGradient"); g.gradient_type = "SPHERICAL"; mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.20, .20, .24); cr = N("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (*[x * .06 for x in col], 1); cr.color_ramp.elements[1].color = (*[x * 1.5 for x in col], 1); cr.color_ramp.elements[1].position = .85
    nt.links.new(tc.outputs["Object"], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0]); nt.links.new(g.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0 * brillo; b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    o = caja((0, 5.5, 2.2), (30, .1, 16), m, "ciclorama", bisel=0); o.data.materials[0] = m; pi_ = mat("piso_i", tuple(x * .10 + .004 for x in col), piso, var=0); caja((0, -2, -.05), (30, 15, .1), pi_, "piso_i", bisel=0)
    r = np.random.default_rng(4); mo = mat("mota", (1, .62, .28), .5, emi=1.6)
    bm = _M.Masa(); [_M.esfera(bm, (float(r.uniform(-3, 3)), float(r.uniform(.8, 5)), float(r.uniform(.2, 5))), float(r.uniform(.003, .010)), 1) for _ in range(60)]; me = bm.malla("motas"); me.materials.append(mo); _M.COL.objects.link(bpy.data.objects.new("motas", me))
    cielo("estudio", (0, -1), .16, 0, camara=False, color_fondo=(.02, .015, .03)); luz_area((-2.6, -2.6, 3.6), (0, 0, 1), 230, 1.0, (1, .84, .62)); luz_area((2.8, 1.8, 2.8), (0, 0, 1), 190, .8, tuple(min(1, .35 + x * 1.3) for x in col)); luz_area((0, -4, 1.4), (0, 0, 1), 26, 3, (1, .95, .9))
ORO = lambda: mat("oro_i", (.80, .47, .10), .24, .95, var=.08); ORO2 = lambda: mat("oro_i2", (.58, .30, .05), .34, .95, var=.08)
def _disco(r, h):
    k = "disco%.3f_%.3f" % (r, h)
    if k not in bpy.data.meshes:
        n = 48; P, F = [], []; pr = [(0, h * .40), (r * .74, h * .40), (r * .78, h * .5), (r * .95, h * .5), (r, h * .36), (r, -h * .36), (r * .95, -h * .5), (0, -h * .5)]
        for q, z in pr: P += [(q * math.cos(a), q * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, n, False)]
        for j in range(len(pr) - 1): F += [(n * j + i, n * (j + 1) + i, n * (j + 1) + (i + 1) % n, n * j + (i + 1) % n) for i in range(n)]
        o = _M.obj(k, P, F, ORO(), False); o.data.name = k; o.data.materials.append(ORO2()); o.data.polygons.foreach_set("material_index", [1 if p.index // n == 4 and p.index % 2 else 0 for p in o.data.polygons]); o.data.polygons.foreach_set("use_smooth", [p.index // n in (0, 4) for p in o.data.polygons]); _M.COL.objects.unlink(o)
    return bpy.data.meshes[k]
def torre(x, y, n, r=.20, h=.052, z=0.):
    """torre de n monedas que crece desde el piso. fn(k) devuelve la altura de la cima: pon ahí a una persona o una cifra"""
    rr = np.random.default_rng(int(abs(x * 100)) + n); me = _disco(r, h * .96); L = []
    for i in range(n): o = bpy.data.objects.new("moneda_t", me); _M.COL.objects.link(o); o.rotation_euler.z = float(rr.uniform(0, 6)); L.append((o, x + float(rr.normal(0, .010)), y + float(rr.normal(0, .010))))
    def fn(k, fr, clave):
        H = n * h * lim(k)
        for i, (o, a, b) in enumerate(L):
            o.location = (a, b, z + H - (i + .5) * h); o.hide_render = o.location.z < z - h * .55
            if clave: o.keyframe_insert("location", frame=fr); o.keyframe_insert("hide_render", frame=fr)
        return z + H
    return fn
def cifra(t0, tam=.42, loc=(0, 0, 1), col=(1, .66, .16), emi=.55, rotz=0., extr=None):
    """número o palabra con volumen. fn(texto, fr) cambia el texto: contador con cifra_en(valor)"""
    extr = tam * .05 if extr is None else extr; o = texto(t0, tam, loc, mat("cifra%d" % int(sum(col) * 99), col, .3, emi=emi), rotz, None, extr=extr); o.data.bevel_depth = tam * .008; o.data.space_character = 1.10; return o
CUENTAS = []
def contador(o, valor, pre="", suf=""):
    """texto que cuenta en el dibujo final: valor(segundo) → número. Se escribe con puntos de miles"""
    CUENTAS.append((o, valor, pre, suf)); return o
def _pon_cuentas(sc_, *_):
    for o, v, a, b in CUENTAS: o.data.body = a + format(int(round(v((sc_.frame_current - 1) / FPS))), ",").replace(",", ".") + b
bpy.app.handlers.frame_change_pre.append(_pon_cuentas)
def pon_cuentas(s):
    for o, v, a, b in CUENTAS: o.data.body = a + format(int(round(v(s))), ",").replace(",", ".") + b
def calendario(x=0, y=0, z=1.2, e=1., hojas=9, titulo="AÑO"):
    """calendario de pared grande. fn(k): las hojas se arrancan y vuelan una tras otra; debajo sale el número siguiente"""
    g = grupo("cal", (x, y, z)); g.scale = (e,) * 3; q = [caja((0, .03, .05), (.78, .03, .98), mat("cal_b", (.10, .045, .26), .5), bisel=.012), caja((0, .005, .42), (.74, .03, .16), mat("cal_r", (.55, .06, .05), .5), bisel=.008), texto(titulo, .095, (0, -.012, .42), BLA, 0, None, extr=.003)] + [cil((dx, -.005, .52), .014, .10, MET) for dx in (-.22, .22)]; [setattr(o, "parent", g) for o in q]; H = []
    for i in range(hojas):
        h = grupo("hoja%d" % i); p = [caja((0, 0, -.35), (.74, .004, .70), mat("papel_c", (.70, .67, .60), .9), bisel=0), texto(str(i + 1), .46, (0, -.0035, -.36), mat("tinta_c", (.03, .03, .05), .6), 0, None, extr=.001)]; [setattr(o, "parent", h) for o in p]; h.parent = g; H.append(h)
    def fn(k, fr, clave):
        for i, h in enumerate(H):
            u = lim((k * hojas - i) / 1.7) if i < hojas - 1 else 0; a = cae(lim(u * 2.2)); poner_(h, fr, clave, (.9 * u * (1 if i % 2 else -1) * u, -.004 * (hojas - i) * 0 - .003 - .0045 * (hojas - 1 - i) * 0 - .0045 * (hojas - 1 - i) - 1.5 * su(u), .34 + .35 * math.sin(math.pi * u) - 1.9 * u * u), (-1.9 * su(a), .9 * u * math.sin(i * 2 + 1), .8 * u * math.cos(i * 3)))
    return g, fn
def poner_(o, fr, clave, loc, eul):
    o.location = loc; o.rotation_euler = eul
    if clave: o.keyframe_insert("location", frame=fr); o.keyframe_insert("rotation_euler", frame=fr)
def reloj_arena(x=0, y=0, e=1.):
    """reloj de arena alto (1,5 m × e). fn(k): la arena baja de arriba a abajo"""
    g = grupo("rarena", (x, y, 0)); mad = mtex("madera", "madera", (1.6, 1.1, .8)); vid = mat("vidrio_i", (.80, .88, .92), .03, alfa=.16); are = mat("arena", (.85, .52, .16), .8, bump=.4, esc=200); n = 48
    q = [cil((0, 0, z_), .40, .07, mad) for z_ in (.035, 1.465)] + [cil((.33 * math.cos(a), .33 * math.sin(a), .75), .024, 1.36, mad) for a in (.6, 2.2, 3.8, 5.4)]
    perf = lambda t: .035 + .245 * abs(math.sin(t * math.pi)) ** .62; Z = np.linspace(0, 1, 41); P = [(perf(t) * math.cos(a), perf(t) * math.sin(a), .08 + 1.34 * t) for t in Z for a in np.linspace(0, 2 * math.pi, n, False)]; q.append(_M.obj("ampolla", P, [(n * j + i, n * j + (i + 1) % n, n * (j + 1) + (i + 1) % n, n * (j + 1) + i) for j in range(40) for i in range(n)], vid, True)); [setattr(o, "parent", g) for o in q]; g.scale = (e,) * 3
    def monton(t0, t1, pico): z = np.linspace(t0, t1, 14); P = [(.96 * perf(t) * math.cos(a), .96 * perf(t) * math.sin(a), .08 + 1.34 * t) for t in z for a in np.linspace(0, 2 * math.pi, 32, False)] + [(0, 0, .08 + 1.34 * t0), (0, 0, .08 + 1.34 * t1 + pico)]; return P
    F = [(32 * j + i, 32 * j + (i + 1) % 32, 32 * (j + 1) + (i + 1) % 32, 32 * (j + 1) + i) for j in range(13) for i in range(32)] + [(448, (i + 1) % 32, i) for i in range(32)] + [(449, 416 + i, 416 + (i + 1) % 32) for i in range(32)]; ob = []
    for nom, a, b in (("arr", monton(.505, .90, -.06), monton(.505, .515, 0)), ("aba", monton(.012, .02, 0), monton(.012, .40, .10))): o = _M.obj("arena_" + nom, a, F, are, True); o.shape_key_add(name="b"); o.shape_key_add(name="k").data.foreach_set("co", np.array(b, np.float32).ravel()); o.parent = g; ob.append(o)
    ch = cil((0, 0, .45), .008, .60, are, bisel=False); ch.parent = g
    def fn(k, fr, clave):
        for o in ob:
            b = o.data.shape_keys.key_blocks[1]; b.value = lim(k); clave and b.keyframe_insert("value", frame=fr)
    return g, fn
def balanza(x=0, y=0, e=1., l1="", l2=""):
    """balanza de dos platos. fn(k): k<0 baja la izquierda, k>0 la derecha. Devuelve también los dos platos (grupos) para colgar cosas"""
    g = grupo("bal", (x, y, 0)); g.scale = (e,) * 3; lat = mat("laton", (.62, .38, .12), .28, .9); q = [cil((0, 0, .03), .30, .06, lat), cil((0, 0, .80), .030, 1.5, lat), cil((0, 0, 1.58), .055, .10, lat)]; br = grupo("brazo", (0, 0, 1.52)); b = caja((0, 0, 0), (1.5, .04, .055), lat, bisel=.015); b.parent = br; br.parent = g; pl = []
    for sg in (-1, 1): p = grupo("plato", (sg * .72, 0, 1.50)); w = [cil((0, 0, -.72), .30, .03, lat)] + [_M.fundir("cad", _M.pz(lambda bm, a=a: _M.tubo(bm, (0, 0, 0), (.27 * math.cos(a), .27 * math.sin(a), -.71), .006)), lat, .005, 1) for a in (.5, 2.6, 4.7)]; [setattr(o, "parent", p) for o in w]; p.parent = g; pl.append(p)
    for p, t in zip(pl, (l1, l2)):
        if t: o = texto(t, .13, (0, -.31, -.72), BLA, 0, None, extr=.006); o.parent = p
    [setattr(o, "parent", g) for o in q]
    def fn(k, fr, clave):
        a = lim(k, -1, 1) * .26; poner_(br, fr, clave, (0, 0, 1.52), (0, a, 0))
        for sg, p in zip((-1, 1), pl): poner_(p, fr, clave, (sg * .72 * math.cos(a), 0, 1.50 - sg * .72 * math.sin(a)), (0, 0, 0))
    return g, pl, fn
def lampara_techo(x, y, z=1.95, e=60, col=(1, .70, .38)):
    """lámpara que cuelga: la luz de una mesa de noche. fn(s) la mece un poco"""
    g = grupo("lamp_t", (x, y, 3.2)); me = mat("lamp_m", (.05, .10, .11), .4, .3); L = 3.2 - z; q = [cil((0, 0, -L / 2), .007, L, NEG), cil((0, 0, -L - .02), .19, .19, me, r2=.05), cil((0, 0, -L - .10), .165, .02, mat("bombilla", (1, .80, .5), .4, emi=9), bisel=False)]; lu = bpy.data.lights.new("foco_t", "SPOT"); lu.energy = e * 7; lu.spot_size = R(108); lu.spot_blend = .55; lu.shadow_soft_size = .10; lu.color = col; o = bpy.data.objects.new("foco_t", lu); _M.COL.objects.link(o); o.location = (0, 0, -L - .13); q.append(o); [setattr(k, "parent", g) for k in q]
    luz_punto((x, y, z - .30), e * .22, .15, col)
    def fn(s, fr, clave): poner_(g, fr, clave, (x, y, 3.2), (.012 * math.sin(s * 1.3), .018 * math.sin(s * 1.05 + 1), 0))
    return fn
def mesa(x=0, y=0, w=1.3, d=.8, alto=.74): mad = mtex("madera", "madera", (1.9, 1.4, 1.0)); caja((x, y, alto - .022), (w, d, .044), mad, bisel=.012); [caja((x + a * (w / 2 - .06), y + b * (d / 2 - .06), alto / 2 - .02), (.05, .05, alto - .04), mad, bisel=.008) for a in (-1, 1) for b in (-1, 1)]
def cuentas_papel(x, y, z, n=9):
    """montón de recibos; el de arriba dice VENCIDO"""
    r = np.random.default_rng(3); [caja((x + float(r.normal(0, .010)), y + float(r.normal(0, .010)), z + .004 + i * .0065), (.15, .21, .005), PAP if i % 3 else mat("papel_v", (.62, .54, .36), .9), rot=float(r.normal(0, .12)), bisel=0) for i in range(n)]; t = texto("VENCIDO", .026, (x, y - .03, z + .012 + (n - 1) * .0065 + .001), mat("rojo_t", (.60, .03, .03), .5), 0, None, incl=0, extr=.0004); t.rotation_euler.z = .25
def calculadora(x, y, z, g=0.): h = grupo("calc", (x, y, z)); h.rotation_euler.z = R(g); q = [caja((0, 0, .012), (.10, .16, .024), NEG, bisel=.006), caja((0, .050, .0250), (.082, .038, .002), mat("lcd", (.42, .52, .36), .3, emi=.3), bisel=0)] + [caja((-.030 + .020 * i, .010 - .022 * j, .026), (.015, .015, .006), PAP if i < 3 else ROJ, bisel=.002) for i in range(4) for j in range(4)]; [setattr(o, "parent", h) for o in q]; return h
