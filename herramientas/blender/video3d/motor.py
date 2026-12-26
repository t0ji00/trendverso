"""Motor full 3D de Trendverso: materiales, piezas, actores (maniquí) y dibujo de cada toma."""
import json, math, os, random, sys
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
os.environ.setdefault("TV_POLYHAVEN", os.path.join(AQUI, "ph_lib"))
import ph
from movimiento import *
import movimiento as MV
A_ = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
def arg(n, d=None): return A_[A_.index(n) + 1] if n in A_ else d
random.seed(7); rng = np.random.default_rng(7)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; COL = sc.collection
def mat(n, c, rough=.6, metal=0, bump=0, esc=60, sss=0, emi=0, vcol=False, alfa=1, var=.13):
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    if not emi: c = tuple(min(.70, float(x)) for x in c[:3])      # nada refleja más del 70 %: el blanco no se quema
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (.05, .03, .02)
    if emi: b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = emi
    if alfa < 1: b.inputs["Alpha"].default_value = alfa
    if vcol: a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; nt.links.new(a.outputs[0], b.inputs["Base Color"])
    if var and not emi and alfa == 1 and not vcol:      # ningún material es de un solo color: manchas suaves y brillo desigual
        tc = nt.nodes.new("ShaderNodeTexCoord"); z = nt.nodes.new("ShaderNodeTexNoise"); z.inputs["Scale"].default_value = 3.1; z.inputs["Detail"].default_value = 5; z.inputs["Roughness"].default_value = .62; nt.links.new(tc.outputs["Object"], z.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = .33; mr.inputs["From Max"].default_value = .67; mr.inputs["To Min"].default_value = 1 - var; mr.inputs["To Max"].default_value = 1 + var * .55; nt.links.new(z.outputs[0], mr.inputs["Value"])
        mu = nt.nodes.new("ShaderNodeVectorMath"); mu.operation = "SCALE"; mu.inputs[0].default_value = c; nt.links.new(mr.outputs[0], mu.inputs["Scale"]); nt.links.new(mu.outputs[0], b.inputs["Base Color"])
        m2 = nt.nodes.new("ShaderNodeMapRange"); m2.inputs["From Min"].default_value = .3; m2.inputs["From Max"].default_value = .7; m2.inputs["To Min"].default_value = max(.03, rough * .84); m2.inputs["To Max"].default_value = min(1, rough * 1.14); nt.links.new(z.outputs[0], m2.inputs["Value"]); nt.links.new(m2.outputs[0], b.inputs["Roughness"])
    if bump:
        t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = esc; t.inputs["Detail"].default_value = 3; tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .01; nt.links.new(t.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m
def mat_foto(n, ruta, emi=0):
    m = mat(n, (1, 1, 1), .5); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; i = nt.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(ruta, check_existing=True); nt.links.new(i.outputs[0], b.inputs["Base Color"])
    return m
def obj(n, verts, faces, m, suave=False):
    me = bpy.data.meshes.new(n); me.from_pydata([tuple(v) for v in verts], [], faces); me.materials.append(m)
    if suave: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update(); o = bpy.data.objects.new(n, me); COL.objects.link(o); return o
def caja(c, t, m, n="caja", rot=0, bisel=.012, seg=2):
    x, y, z = [k / 2 for k in t]
    o = obj(n, [(a * x, b * y, d * z) for a in (-1, 1) for b in (-1, 1) for d in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m)
    o.location = c; o.rotation_euler.z = rot
    if bisel:
        b = o.modifiers.new("b", "BEVEL"); b.width = min(bisel, .49 * min(t)); b.segments = seg
        if seg > 2: o.data.polygons.foreach_set("use_smooth", [True] * 6)
    return o
def foto(c, w, h, m, rotz=0, n="foto", incl=0):
    o = obj(n, [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], m); u = o.data.uv_layers.new(name="UV"); u.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); o.location = c; o.rotation_euler = (R(incl), 0, R(rotz)); return o
def cil(c, r, L, m, eje="Z", n=36, r2=None, bisel=True, nom="cil"):
    bm = bmesh.new(); Mx = {"Z": Matrix(), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "X": Matrix.Rotation(math.pi / 2, 4, "Y")}[eje]
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=L, matrix=Mx); me = bpy.data.meshes.new(nom); bm.to_mesh(me); bm.free(); me.materials.append(m)
    for p in me.polygons: p.use_smooth = len(p.vertices) == 4
    o = bpy.data.objects.new(nom, me); COL.objects.link(o); o.location = c
    if bisel: b = o.modifiers.new("b", "BEVEL"); b.width = min(r, L) * .12; b.segments = 2; b.limit_method = "ANGLE"; b.angle_limit = R(50)
    return o
def texto(s, t, loc, m, rotz=0, ancho=None, incl=90, alinea="CENTER", extr=.0015):
    c = bpy.data.curves.new("t", "FONT"); c.body = s; c.size = t; c.align_x = alinea; c.align_y = "CENTER"; c.extrude = extr; c.materials.append(m)
    for f in (os.path.join(AQUI, "Poppins-Bold.ttf"),):
        if os.path.exists(f): c.font = bpy.data.fonts.load(f, check_existing=True)
    o = bpy.data.objects.new("texto", c); COL.objects.link(o); o.location = loc; o.rotation_euler = (R(incl), 0, R(rotz))
    if ancho: bpy.context.view_layer.update(); o.scale = (ancho / max(.01, o.dimensions.x),) * 3
    return o
def masa(n, vv, ff, cc, m):
    me = bpy.data.meshes.new(n); q, k = ff.shape; me.vertices.add(len(vv)); me.vertices.foreach_set("co", np.asarray(vv, np.float32).ravel()); me.loops.add(q * k); me.loops.foreach_set("vertex_index", ff.astype(np.int32).ravel())
    me.polygons.add(q); me.polygons.foreach_set("loop_start", np.arange(0, q * k, k, dtype=np.int32)); me.update(calc_edges=True)
    a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[cc, np.ones(len(cc))].astype(np.float32).ravel()); me.materials.append(m); o = bpy.data.objects.new(n, me); COL.objects.link(o); return o
def nube(n, pos, nor, tam, cols, m, forma):
    k = len(forma); P = np.asarray(pos, float); q = len(P); nor = np.asarray(nor, float); nor = nor / (np.linalg.norm(nor, axis=1, keepdims=True) + 1e-9)
    u = np.cross(nor, rng.normal(size=(q, 3))); u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-9; w = np.cross(nor, u); F = np.asarray(forma, float); T = np.asarray(tam, float).reshape(-1, 1, 1)
    vv = P[:, None] + T * (F[None, :, 0:1] * u[:, None] + F[None, :, 1:2] * w[:, None] + F[None, :, 2:3] * nor[:, None]); return masa(n, vv.reshape(-1, 3), np.arange(q * k).reshape(q, k), np.repeat(cols, k, axis=0), m)
_ICO = {}
def _ico(sub):
    if sub not in _ICO: b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1); _ICO[sub] = (np.array([v.co[:] for v in b.verts]), np.array([[v.index for v in f.verts] for f in b.faces])); b.free()
    return _ICO[sub]
class Masa:
    """montón de bolas que luego se funden (mucho más rápido que bmesh)"""
    def __init__(s): s.v, s.f, s.n = [], [], 0
    def bola(s, c, r, sub): v, f = _ico(sub); s.v.append(v * r + np.array(c, float)); s.f.append(f + s.n); s.n += len(v)
    def malla(s, n):
        V_, F_ = np.concatenate(s.v).astype(np.float32), np.concatenate(s.f).astype(np.int32); me = bpy.data.meshes.new(n); q = len(F_); me.vertices.add(len(V_)); me.vertices.foreach_set("co", V_.ravel()); me.loops.add(q * 3); me.loops.foreach_set("vertex_index", F_.ravel()); me.polygons.add(q); me.polygons.foreach_set("loop_start", np.arange(0, q * 3, 3, dtype=np.int32)); me.update(calc_edges=True); return me
def esfera(bm, c, r, sub=3):
    if isinstance(bm, Masa): return bm.bola(c, np.array(r if hasattr(r, "__len__") else (r,) * 3, float), min(sub, 3))
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1, matrix=Matrix.Translation(V(c)) @ Matrix.Diagonal((*(r if hasattr(r, "__len__") else (r,) * 3), 1)))
def tubo(bm, a, b, ra, rb=None):
    rb = ra if rb is None else rb; a, b = V(a), V(b); n = max(2, int((b - a).length / (min(ra, rb) * .35)) + 1)
    for i in range(n + 1): esfera(bm, a.lerp(b, i / n), ra + (rb - ra) * i / n, 2)
def pz(f): bm = Masa(); f(bm); return bm
def fundir(n, bm, m, vox=.012, suav=6):
    if isinstance(bm, Masa): me = bm.malla(n)
    else: me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(n, me); COL.objects.link(o)
    r = o.modifiers.new("r", "REMESH"); r.mode = "VOXEL"; r.voxel_size = vox; s = o.modifiers.new("s", "SMOOTH"); s.iterations = suav; s.factor = .5
    me2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = me2; me2.materials.clear(); me2.materials.append(m); me2.polygons.foreach_set("use_smooth", [True] * len(me2.polygons)); return o
def hijo(o, padre): o.parent = padre; return o
def grupo(n, loc=(0, 0, 0)): e = bpy.data.objects.new(n, None); COL.objects.link(e); e.location = loc; return e
def junta(objs, n):
    """une piezas quietas en una sola malla (más rápido)"""
    dg = bpy.context.evaluated_depsgraph_get(); bm = bmesh.new(); mats = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); base = len(bm.faces); mp = []
        for q in me.materials:
            if q not in mats: mats.append(q)
            mp.append(mats.index(q))
        bm.from_mesh(me); bm.faces.ensure_lookup_table()
        for f in bm.faces[base:]: f.material_index = mp[f.material_index] if mp else 0
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    for q in mats: me.materials.append(q)
    o = bpy.data.objects.new(n, me); COL.objects.link(o); return o
# ───────── esqueleto y piezas base del maniquí
H_ = {}; z = S["hip"]
for n, k in (("pelvis", "a"), ("cintura", "b"), ("pecho", "c"), ("cuello", "n"), ("cabeza", "h")): H_[n] = (V((0, 0, z)), V((0, 0, z + S[k])), V((0, -1, 0))); z += S[k]
for l, s in (("L", 1), ("R", -1)):
    a = V((s * S["sx"], 0, ZC + S["sz"])); X = V((s, 0, 0))
    for n, k in (("brazo", "ua"), ("ante", "fa"), ("mano", "ha")): H_[n + l] = (a, a + X * S[k], V((0, 1, 0))); a = a + X * S[k]
    h = V((s * S["hx"], 0, S["hip"])); D = V((0, 0, -1))
    for n, k in (("muslo", "th"), ("pierna", "sh")): H_[n + l] = (h, h + D * S[k], V((0, -1, 0))); h = h + D * S[k]
    H_["pie" + l] = (h, h + V((0, -S["ft"], 0)), V((0, 0, 1)))
ZCAM = ZC - .02; H_["camara"] = (V((0, YCAM, ZCAM + .1)), V((0, YCAM, ZCAM)), V((0, -1, 0)))
REP = {n: mundo(a, b, r) for n, (a, b, r) in H_.items()}
arm = bpy.data.armatures.new("arm"); _a0 = bpy.data.objects.new("arm0", arm); COL.objects.link(_a0); bpy.context.view_layer.objects.active = _a0; bpy.ops.object.mode_set(mode="EDIT")
for n, (a, b, r) in H_.items(): e = arm.edit_bones.new(n); e.head, e.tail = a, b; e.matrix = REP[n]; e.length = (b - a).length
bpy.ops.object.mode_set(mode="OBJECT"); INV = {n: arm.bones[n].matrix_local.inverted() for n in H_}
def pesos(o, hs, p=6):
    dg = bpy.context.evaluated_depsgraph_get()
    if o.modifiers: o.data = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear()
    me = o.data; me.transform(o.matrix_basis); o.matrix_basis = Matrix(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); W = []
    for h in hs:
        a, b, _ = H_[h]; a = np.array(a); d = np.array(b) - a; t = np.clip(((co - a) @ d) / (d @ d), 0, 1); W.append(1 / (np.linalg.norm(co - (a + t[:, None] * d), axis=1) + .01) ** p)
    W = np.array(W); W /= W.sum(0); o["huesos"] = list(hs)
    for h, w in zip(hs, W):
        g = o.vertex_groups.new(name=h); q = np.round(w, 2)
        for v in np.unique(q):
            if v > .01: g.add(np.nonzero(q == v)[0].tolist(), float(v), "REPLACE")
    COL.objects.unlink(o); return o
TORSO = ["pelvis", "cintura", "pecho"]; BASE = {}
def h_(n, k=0): return H_[n][k]
def base(clave, fn):
    if clave not in BASE: BASE[clave] = fn()
    return BASE[clave]
MT = lambda c: mat("tmp", (.5, .5, .5))
PERF = ((.93, .148, .112), (1.05, .146, .110), (1.18, .152, .112), (1.30, .166, .116), (1.38, .166, .110), (1.44, .130, .092), (1.475, .085, .078))
def perfil(bm, z0, z1, ex=0., n=34):
    for i in range(n):
        zz = z0 + (z1 - z0) * i / (n - 1); k = next(q for q in range(6) if zz <= PERF[q + 1][0] + 1e-6); a, b = PERF[k], PERF[k + 1]; u = su((zz - a[0]) / (b[0] - a[0])); esfera(bm, (0, .004, zz), (a[1] + (b[1] - a[1]) * u + ex, a[2] + (b[2] - a[2]) * u + ex, .035))
def _mano(l, tipo):
    s = 1 if l == "L" else -1; a = h_("mano" + l); bm = Masa(); esfera(bm, a + V((s * .05, 0, 0)), (.055, .042, .02)); tubo(bm, a - V((s * .03, 0, 0)), a + V((s * .02, 0, 0)), .026); puno = tipo == "puno"
    for i, (y, L) in enumerate(((-.032, .068), (-.011, .078), (.011, .072), (.031, .056))):
        p = a + V((s * .088, y, 0)); an = 0; cerr = puno or tipo == "pulgar" or (tipo == "indice" and i > 0)
        for j, seg in enumerate((L * .45, L * .32, L * .23)):
            an += (1.25 if cerr else (.02 if tipo in ("palma", "indice") else .16)) if j or cerr else .04; q = p + V((s * math.cos(an), 0, -math.sin(an))) * seg; tubo(bm, p, q, .0105 - .0008 * j, .0098 - .0008 * j); p = q
    if tipo == "pulgar": pts = [(.02, -.030, 0), (.045, -.070, .004), (.050, -.112, .006)]
    elif cerr: pts = [(.02, -.032, -.006), (.06, -.052, -.040), (.09, -.040, -.052)]
    elif tipo == "palma": pts = [(.02, -.032, -.002), (.052, -.075, -.004), (.075, -.100, -.004)]
    else: pts = [(.02, -.032, -.006), (.06, -.066, -.018), (.09, -.078, -.030)]
    pts = [a + V((s * x, y, zz)) for x, y, zz in pts]; tubo(bm, pts[0], pts[1], .014, .012); tubo(bm, pts[1], pts[2], .012, .0105); return pesos(fundir("mano" + l, bm, MT(0), .0052, 3), ["ante" + l, "mano" + l], 8)
def _ribete():
    def f(bm):
        for i in range(48): t = i / 48 * 2 * math.pi; esfera(bm, (.150 * math.cos(t), .112 * math.sin(t), .925), (.014, .014, .032), 1)
        for l in "LR": s = 1 if l == "L" else -1; c = h_("mano" + l); tubo(bm, c - V((s * .035, 0, 0)), c - V((s * .005, 0, 0)), .038)
    return pesos(fundir("ribete", pz(f), MT(0), .008, 4), TORSO + ["anteL", "anteR"])
def _cordon(): return pesos(fundir("cordon", pz(lambda bm: [(tubo(bm, (s * .035, -.072, 1.49), (s * .042, -.128, 1.40), .0045), tubo(bm, (s * .042, -.128, 1.40), (s * .044, -.132, 1.34), .0045, .0055)) for s in (1, -1)]), MT(0), .004, 1), ["pecho"])
YM, RM, ZM = .115, (.125, .070, .185), 1.27
def _moch():
    def f(bm):
        for dz in (-.6, -.2, .2, .6): esfera(bm, (0, YM, ZM + dz * RM[2]), (RM[0], RM[1], RM[2] * .62))
        esfera(bm, (0, YM + RM[1] * .75, ZM - RM[2] * .35), (RM[0] * .72, RM[1] * .55, RM[2] * .48))
    return pesos(fundir("mochila", pz(f), MT(0), .012, 5), ["pecho"])
def _correa():
    def f(bm):
        for s in (1, -1):
            r, yf = .115, -.128; pts = [(s * r, YM - .04, ZM + .13), (s * r, .02, ZM + .205), (s * r, yf * .75, ZM + .155), (s * r * 1.08, yf, ZM + .02), (s * r * 1.35, yf * .55, ZM - .13), (s * r * 1.2, YM - .05, ZM - .17)]
            for p, q in zip(pts, pts[1:]): tubo(bm, p, q, .017)
    return pesos(fundir("correa", pz(f), MT(0), .008, 4), ["pecho", "cintura"])
def _tira():
    c = V((0, YCAM, ZCAM + .02))
    def f(bm):
        for s in (1, -1):
            q = [c + V((s * .068, 0, .03)), V((s * .075, -.135, ZC + .12)), V((s * .066, -.075, ZC + .205)), V((s * .05, .03, ZC + .245)), V((0, .075, ZC + .235))]
            for p, r in zip(q, q[1:]): tubo(bm, p, r, .0075)
    return pesos(fundir("tira", pz(f), MT(0), .0055, 2), ["camara", "pecho"], 3)
def piezas_camara(m_flash):
    neg, pla, len_ = mat("negro", (.02, .02, .023), .45), mat("plata", (.62, .62, .64), .28, .9), mat("lente", (.03, .05, .10), .05, .3); c = V((0, YCAM, ZCAM + .02))
    L = [caja(c, (.135, .05, .082), neg, "cam", bisel=.01), caja(c + V((0, 0, .05)), (.137, .051, .026), pla, "cam", bisel=.006), caja(c + V((0, 0, .072)), (.045, .04, .024), pla, "cam", bisel=.005), cil(c + V((0, -.045, 0)), .036, .05, neg, "Y"), cil(c + V((0, -.068, 0)), .033, .012, pla, "Y"), cil(c + V((0, -.0725, 0)), .026, .006, len_, "Y"),
         cil(c + V((.045, 0, .066)), .009, .012, pla), caja(c + V((-.043, -.024, .05)), (.03, .012, .018), m_flash, "cam", bisel=.003)]
    return [pesos(o, ["camara"]) for o in L]
def _gorra():
    c = h_("cabeza"); return pesos(fundir("gorra", pz(lambda bm: (esfera(bm, c + V((0, .008, .185)), (.088, .104, .072), 4), [esfera(bm, c + V((.058 * math.sin(a), -.075 - .075 * math.cos(a) * 1, .172)), (.03, .03, .007), 2) for a in np.linspace(-1.45, 1.45, 15)], esfera(bm, c + V((0, -.10, .172)), (.062, .055, .008), 3))), MT(0), .006, 4), ["cabeza"])
def _gorro():
    c = h_("cabeza"); return pesos(fundir("gorro", pz(lambda bm: (esfera(bm, c + V((0, .01, .185)), (.090, .108, .088), 4), [esfera(bm, c + V((.088 * math.cos(a), .008 + .105 * math.sin(a), .165)), (.012, .012, .022), 1) for a in np.linspace(0, 6.28, 40)])), MT(0), .007, 4), ["cabeza"])
def _chaleco(franja):
    def f(bm):
        if franja: [perfil(bm, a, a + .018, .013, 3) for a in (1.06, 1.20)]
        else: perfil(bm, .97, 1.44, .009)
    return pesos(fundir("chaleco", pz(f), MT(0), .010, 4 if not franja else 2), TORSO)
# ───────── detalle de la ropa y de la cara (el autor, 24 dic 2026: «se ve muy simple… podemos agregar facciones»)
def _lee(me, q="co"):
    a = np.empty(len(me.vertices) * 3, np.float32)
    if q == "co": me.vertices.foreach_get("co", a)
    else: me.vertex_normals.foreach_get("vector", a)
    return a.reshape(-1, 3).astype(float)
def deforma(o, fn):
    """empuja cada punto de la malla hacia afuera fn(co) metros: arrugas, costuras, bolsillos"""
    me = o.data; co = _lee(me); no = _lee(me, "n"); me.vertices.foreach_set("co", (co + no * np.asarray(fn(co))[:, None]).astype(np.float32).ravel()); me.update(); return o
def _tubo(co, a, b):
    a = np.array(a, float); d = np.array(b, float) - a; L = np.linalg.norm(d); u = d / L; q = co - a; t = q @ u; r = q - np.outer(t, u); e1 = np.cross(u, (0, 1, 0) if abs(u[1]) < .9 else (1, 0, 0)); e1 /= np.linalg.norm(e1); e2 = np.cross(u, e1); return t, np.arctan2(r @ e2, r @ e1), np.linalg.norm(r, axis=1), L
def arrugas(co, a, b, r, zonas, s=0.):
    """pliegues alrededor de una manga o pierna. zonas = (dónde 0-1, ancho m, alto m, separación m)"""
    t, f, d, L = _tubo(co, a, b); m = np.clip(1 - (d - r) / .045, 0, 1) * np.clip((t + .05) / .04, 0, 1) * np.clip((L + .06 - t) / .04, 0, 1); z = np.zeros(len(co))
    for k, w, h, lam in zonas:
        fa = 2 * math.pi * t / lam + 2.1 * np.sin(f + s) + 1.1 * np.sin(2 * f - 1.7 * s + 9 * t); z += h * np.exp(-((t - k * L) / w) ** 2) * (np.abs(np.sin(fa / 2)) ** .75 - .62) * (.62 + .38 * np.sin(f * 1.0 + 2.3 * s + t * 14))
    return z * m
def _elipse(z):
    k = np.clip(np.searchsorted([p[0] for p in PERF], z) - 1, 0, 5); A = np.array(PERF); u = np.clip((z - A[k, 0]) / (A[k + 1, 0] - A[k, 0]), 0, 1); u = u * u * (3 - 2 * u); return A[k, 1] * (1 - u) + A[k + 1, 1] * u, A[k, 2] * (1 - u) + A[k + 1, 2] * u
def frente(x, z, fuera=.0):
    """punto sobre el pecho (rest): x lateral, z altura, fuera = separación"""
    a, b = _elipse(np.array([z])); a, b = float(a[0]) + .034, float(b[0]) + .034; return V((x, .004 - b * math.sqrt(max(.05, 1 - (x / a) ** 2)) - fuera, z))
def _torso(co, alto=.0085):
    f = np.arctan2(co[:, 1] - .004, co[:, 0]); z = co[:, 2]; m = np.clip((.21 - np.abs(co[:, 0])) / .04, 0, 1); ba = np.exp(-((z - .965) / .045) ** 2); me_ = np.exp(-((z - 1.09) / .07) ** 2); ax = np.exp(-((z - 1.30) / .07) ** 2) * np.clip(np.abs(co[:, 0]) / .13, 0, 1)
    q = lambda fa: np.abs(np.sin(fa / 2)) ** .75 - .62
    return m * (alto * ba * q(z * 190 + 2.6 * np.sin(f * 1.5 + .7) + 1.3 * np.sin(4 * f)) + alto * .85 * me_ * q(z * 130 + 3.2 * np.sin(f + 1.1) + 1.4 * np.sin(3 * f + z * 9)) + alto * 1.0 * ax * q(z * 105 + 5 * np.abs(co[:, 0]) * 14 + np.sin(3 * f)))
def _mangas(co, r, s=0.):
    z = np.zeros(len(co))
    for i, l in enumerate("LR"): a, b, c = h_("brazo" + l), h_("ante" + l), h_("mano" + l); z += arrugas(co, a, b, r, ((.20, .06, .0080, .042), (.90, .07, .0105, .032)), 1.3 * i + s) + arrugas(co, b, c, r - .008, ((.08, .06, .0100, .032), (.78, .060, .0085, .025)), 2.1 * i + s)
    return z
def _sud():
    def f(bm):
        perfil(bm, .93, 1.475)
        for l in "LR": a, b, c = h_("brazo" + l), h_("ante" + l), h_("mano" + l); tubo(bm, a, a.lerp(b, .5), .064, .060); tubo(bm, a.lerp(b, .5), b, .060, .052); tubo(bm, b, b.lerp(c, .35), .053, .053); tubo(bm, b.lerp(c, .35), b.lerp(c, .93), .053, .044)
        esfera(bm, (0, .085, 1.475), (.105, .055, .075))
        for i in range(30): t = math.pi * (.08 + .84 * i / 29); esfera(bm, (.092 * math.cos(t), .012 + .078 * math.sin(t), 1.486), (.020, .020, .026), 1)      # borde de la capucha
    def d(co):
        x, y, z = co.T; bol = (y < -.05) * np.clip((.118 - np.abs(x)) / .006, 0, 1) * np.clip((z - .985) / .006, 0, 1) * np.clip((1.112 - z - np.clip(np.abs(x) - .06, 0, 1) * 1.3) / .006, 0, 1); cos_ = (y < 0) * np.exp(-((np.abs(np.abs(x) - .112) / .003) ** 2)) * (z > .985) * (z < 1.09)
        return _torso(co) * (1 - .5 * bol) + _mangas(co, .060) + .0065 * bol - .003 * cos_
    return pesos(deforma(fundir("sudadera", pz(f), MT(0), .0088, 5), d), TORSO + ["brazoL", "anteL", "brazoR", "anteR"])
def _camisa():
    def f(bm):
        perfil(bm, .93, 1.475)
        for l in "LR":
            a, b, c = h_("brazo" + l), h_("ante" + l), h_("mano" + l); tubo(bm, a, b, .059, .049); tubo(bm, b, b.lerp(c, .35), .049, .048); tubo(bm, b.lerp(c, .35), b.lerp(c, .80), .048, .041); tubo(bm, b.lerp(c, .80), b.lerp(c, .955), .042, .041)
    def d(co):
        z = _torso(co, .0095) + _mangas(co, .055, .6)
        for l in "LR": t, _f, r, L = _tubo(co, h_("ante" + l), h_("mano" + l)); z += .0030 * np.clip((t / L - .80) / .015, 0, 1) * (r < .07) * (t < L * 1.05)      # puño
        return z - .0026 * (np.exp(-((np.abs(co[:, 0]) - .148) / .003) ** 2) * (co[:, 2] > 1.30))
    return pesos(deforma(fundir("camisa", pz(f), MT(0), .0088, 5), d), TORSO + ["brazoL", "anteL", "brazoR", "anteR"])
def _cuello_camisa():
    n = 46; an = np.linspace(-math.pi / 2 + .16, 1.5 * math.pi - .16, n); P = []
    for (r, z, k) in ((.0, 1.474, 0), (-.003, 1.516, 0), (.004, 1.519, 0), (.022, 1.494, 1), (.030, 1.476, 2)):
        for t in an: fr = max(0, -math.sin(t)); P.append(((.074 + r) * math.cos(t) * (1 + .10 * fr * (k == 2)), .006 + (.070 + r) * math.sin(t) - .012 * fr * (k > 0), z - .030 * fr ** 5 * (k == 2) - .012 * fr ** 2))
    o = obj("cuello_c", P, [(i + n * j, i + 1 + n * j, i + 1 + n * (j + 1), i + n * (j + 1)) for j in range(4) for i in range(n - 1)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .0045; q.offset = 1; q = o.modifiers.new("u", "SUBSURF"); q.levels = q.render_levels = 1; return pesos(o, ["pecho", "cuello"], 8)
def _tira_botones():
    zs = np.linspace(.945, 1.462, 40); P = [tuple(frente(s * .016, z, .0105)) for z in zs for s in (-1, -.8, .8, 1)]; o = obj("tapeta", P, [(4 * i + j, 4 * i + j + 1, 4 * i + j + 5, 4 * i + j + 4) for i in range(39) for j in range(3)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .004; q.offset = 0; return pesos(o, TORSO)
def _botones(): bm = bmesh.new(); [bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=.0060, radius2=.0052, depth=.004, matrix=Matrix.Translation(frente(0, z, .0150)) @ Matrix.Rotation(math.pi / 2, 4, "X")) for z in np.linspace(.985, 1.445, 7)]; me = bpy.data.meshes.new("botones"); bm.to_mesh(me); bm.free(); me.materials.append(MT(0)); o = bpy.data.objects.new("botones", me); COL.objects.link(o); return pesos(o, TORSO)
def _bolsillo():
    n, m = 12, 14; P = []
    for j in range(m):
        z = 1.325 - .105 * j / (m - 1)
        for i in range(n): x = .040 + .088 * i / (n - 1); P.append(tuple(frente(x, z + (.016 * (1 - abs(2 * i / (n - 1) - 1)) if j == m - 1 else 0) * -1, .0105)))
    o = obj("bolsillo", P, [(n * j + i, n * j + i + 1, n * j + i + n + 1, n * j + i + n) for j in range(m - 1) for i in range(n - 1)], MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .004; q.offset = 0; return pesos(o, TORSO)
def _pantalon():
    def f(bm):
        esfera(bm, (0, .008, .93), (.145, .110, .10)); esfera(bm, (0, .055, .90), (.120, .075, .085))
        for l in "LR": a, b, c = h_("muslo" + l), h_("pierna" + l), h_("pie" + l); s = 1 if l == "L" else -1; tubo(bm, a, a.lerp(b, .45), .086, .078); tubo(bm, a.lerp(b, .45), b, .078, .065); tubo(bm, b, b.lerp(c, .35) + V((0, .010, 0)), .065, .067); tubo(bm, b.lerp(c, .35) + V((0, .010, 0)), b.lerp(c, .97), .067, .061)
    def d(co):
        x, y, z = co.T; q = np.zeros(len(co))
        for i, l in enumerate("LR"):
            a, b, c = h_("muslo" + l), h_("pierna" + l), h_("pie" + l); q += arrugas(co, a, b, .080, ((.10, .07, .0095, .046), (.93, .07, .0100, .036)), 1.1 * i) + arrugas(co, b, c, .066, ((.07, .06, .0100, .036), (.80, .085, .0125, .038)), 1.9 * i + .5); t, _f, r, L = _tubo(co, b, c); q += .0036 * np.clip((t / L - .945) / .01, 0, 1) * (r < .09)
            q -= .0028 * np.exp(-((y - .004) / .003) ** 2) * (np.abs(x) > .06) * (z < .86) * (np.sign(x) == (1 if l == "L" else -1)); q += .0022 * np.exp(-((np.abs(x) - S["hx"]) / .005) ** 2) * (y < 0) * (z < .82) * (z > .14) * .5
        return q - .004 * np.exp(-(((np.abs(x) - .118) * .8 + (z - .90) * .55) / .004) ** 2) * (z > .86) * (z < .945) * (y < .03)
    return pesos(deforma(fundir("pantalon", pz(f), MT(0), .0090, 5), d), ["pelvis", "musloL", "piernaL", "musloR", "piernaR"])
def _zap(suela):
    def f(bm):
        for l in "LR":
            x = h_("pie" + l).x
            if suela:
                for i in range(22): t = i / 21; an = .044 + .012 * math.sin(math.pi * min(1, t * 1.15)) ; [esfera(bm, (x, .062 - .262 * t, z), (an, .026, .012), 2) for z in (.013, .024)]
            else:
                tubo(bm, (x, .036, .064), (x, -.09, .054), .046, .041); esfera(bm, (x, -.145, .046), (.050, .062, .034)); esfera(bm, (x, -.115, .052), (.049, .060, .036)); tubo(bm, (x, .022, .07), (x, .014, .125), .044, .043); esfera(bm, (x, -.045, .098), (.026, .055, .030)); esfera(bm, (x, .062, .085), (.022, .014, .040))
    def d(co): return np.zeros(len(co)) if suela else -.0024 * np.exp(-((co[:, 1] + .118 + .5 * np.abs(np.abs(co[:, 0]) - S["hx"])) / .0025) ** 2) - .0020 * np.exp(-((co[:, 1] - .028) / .0025) ** 2) * (co[:, 2] < .10)
    return pesos(deforma(fundir("suela" if suela else "zapato", pz(f), MT(0), .0062, 3), d), ["pieL", "pieR"], 20)
def _cordones():
    def f(bm):
        for l in "LR":
            x = h_("pie" + l).x
            for i in range(5): y = -.018 - .021 * i; z = .127 - .0125 * i; tubo(bm, (x - .026, y + .004, z - .013), (x, y, z), .0034); tubo(bm, (x, y, z), (x + .026, y - .004, z - .013), .0034)
            for s in (1, -1): tubo(bm, (x, -.012, .131), (x + s * .024, -.022, .124), .0030); tubo(bm, (x + s * .024, -.022, .124), (x + s * .030, -.002, .118), .0030)
    return pesos(fundir("cordones", pz(f), MT(0), .0030, 1), ["pieL", "pieR"], 20)
# ── cabeza con facciones. Centro de la base: hueso «cabeza». Medidas en metros respecto de él.
CK, CR = np.array((0, .006, .137)), np.array((.079, .097, .110)); KCAB = 1.13; OX, OZ, OR = .0315, .127, .0205
def suaviza(q):
    """hombros, codos y rodillas doblan redondo, sin hundirse, y conservan las arrugas"""
    c = q.modifiers.new("liso", "CORRECTIVE_SMOOTH"); c.factor = .5; c.iterations = 10; c.rest_source = "ORCO"; c.smooth_type = "LENGTH_WEIGHTED"
class _Rayo:
    def __init__(s, t): s.t = t
    def ray_cast(s, o, d): p, n, i, _d = s.t.ray_cast(o, d); return p is not None, p, n, i
def _cara_y(x, z):
    """y de la piel en (x, z) por delante, medida sobre la malla de la cabeza"""
    M_ = BASE["_cara"]; h, p, _n, _i = M_.ray_cast(V((x, -.4, z)) + h_("cabeza"), V((0, 1, 0))) if hasattr(M_, "ray_cast") else (None,) * 4
    return (p.y - h_("cabeza").y) if h else -.085
def _cabeza():
    c = h_("cabeza"); q = lambda x, y, z: c + V((x, y, z))
    def f(bm):
        esfera(bm, q(*CK), tuple(CR), 4); esfera(bm, q(0, -.018, .072), (.061, .070, .060), 4); esfera(bm, q(0, -.046, .030), (.034, .036, .024), 3); esfera(bm, q(0, .022, .095), (.070, .078, .075), 3)
        for s in (1, -1):
            esfera(bm, q(s * .033, -.050, .086), (.029, .030, .026), 3); esfera(bm, q(s * .036, -.020, .050), (.026, .044, .026), 3); esfera(bm, q(s * .030, -.078, .152), (.026, .012, .009), 2)
            esfera(bm, q(s * .079, .014, .118), (.009, .017, .029), 3); esfera(bm, q(s * .080, .020, .134), (.010, .013, .014), 2); esfera(bm, q(s * .078, .008, .094), (.009, .010, .012), 2); esfera(bm, q(s * .0105, -.099, .084), (.0085, .0100, .0075), 2)
        tubo(bm, q(0, -.086, .134), q(0, -.107, .094), .0085, .0110); esfera(bm, q(0, -.108, .089), (.0135, .0125, .0115), 3); esfera(bm, q(0, -.080, .066), (.024, .013, .010), 2); esfera(bm, q(0, -.077, .050), (.021, .012, .009), 2)
        tubo(bm, h_("cuello") - V((0, 0, .07)), q(0, .010, .05), .052, .047)
        for s in (1, -1): tubo(bm, h_("cuello") + V((s * .018, -.036, -.045)), q(s * .052, .018, .060), .012, .012)
    def d(co):
        x, y, z = (co - np.array(c)).T; k = np.zeros(len(co))
        for s in (1, -1): k -= .0075 * np.exp(-((x - s * OX) / .020) ** 2 - ((z - OZ) / .016) ** 2) * (y < -.03); k -= .0035 * np.exp(-((x - s * .083) / .006) ** 2 - ((y - .012) / .008) ** 2 - ((z - .118) / .014) ** 2) * 2; k -= .0045 * np.exp(-((x - s * .0095) / .0045) ** 2 - ((z - .0805) / .0040) ** 2) * (y < -.09)
        k -= .0018 * np.exp(-(x / .004) ** 2 - ((z - .074) / .006) ** 2) * (y < -.06); return k
    o = deforma(fundir("cabeza", pz(f), MT(0), .0046, 7), d); me = o.data; co = _lee(me) - np.array(c); x, y, z = co.T; g = lambda a, b, r, k: k * np.exp(-((np.abs(x) - a) ** 2 + (z - b) ** 2) / r ** 2) * (y < -.02); roj = g(.040, .088, .020, .75) + g(0, .090, .012, .7) + g(.0, .058, .016, .30) + .8 * (np.abs(x) > .074) * (y > -.01); osc = g(.030, .126, .022, .22)
    C = np.ones((len(co), 4), np.float32); C[:, 0] = 1 - .10 * osc; C[:, 1] = 1 - .27 * roj - .20 * osc; C[:, 2] = 1 - .30 * roj - .18 * osc; a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", C.ravel()); o.data.update(); from mathutils.bvhtree import BVHTree; BASE["_cara"] = _Rayo(BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons])); BASE["_cy"] = _cara_y(OX, OZ); BASE["_cyc"] = _cara_y(.0325, .1575); return pesos(o, ["cuello", "cabeza"], 5)
def _ojo():
    """ojo mirando a -Y con iris y pupila por color de vértice (el iris toma el color del actor)"""
    P, C, F = [], [], []; n = 40; rg = [0, 6, 11, 12, 16, 20, 25, 26, 29, 32, 45, 60, 80, 105, 130, 155, 180]
    for k in rg:
        a = R(k)
        for i in range(n): t = 2 * math.pi * i / n; P.append((OR * math.sin(a) * math.cos(t), -OR * math.cos(a) * (1.02 if k < 27 else 1), OR * math.sin(a) * math.sin(t))); st = .82 + .30 * math.sin(t * 13) * (12 < k < 25); C.append((0, 0, 0, 1) if k <= 11 else ((.55 * st, 0, 0, 1) if k <= 16 else ((.85 * st, 0, 0, 1) if k <= 25 else ((.25, 0, 0, 1) if k <= 26 else (0, 1, 0, 1)))))
    for j in range(len(rg) - 1): F += [(n * j + i, n * j + (i + 1) % n, n * (j + 1) + (i + 1) % n, n * (j + 1) + i) for i in range(n)]
    o = obj("ojo", P, F, MT(0), True); a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.array(C, np.float32).ravel()); COL.objects.unlink(o); return o
def _parpado(r=OR * 1.10):
    """media cáscara: el borde queda en z=0 mirando a -Y; se gira en X para abrir o cerrar"""
    n, m = 34, 14; P = [(r * math.sin(b) * math.cos(a) * (1 + .0 * a), -r * math.sin(b) * math.sin(a), r * math.cos(b)) for b in np.linspace(.02, math.pi / 2, m) for a in np.linspace(0, 2 * math.pi, n, False)]; F = [(n * j + i, n * j + (i + 1) % n, n * (j + 1) + (i + 1) % n, n * (j + 1) + i) for j in range(m - 1) for i in range(n)]
    o = obj("parpado", P, F, MT(0), True); q = o.modifiers.new("s", "SOLIDIFY"); q.thickness = .0016; q.offset = -1; dg = bpy.context.evaluated_depsgraph_get(); o.data = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); COL.objects.unlink(o); return o
def _pestana(r=OR * 1.125): bm = Masa(); [esfera(bm, (r * math.cos(a), -r * math.sin(a), 0), (.0016, .0020, .0013), 1) for a in np.linspace(.42, math.pi - .42, 46)]; o = fundir("pestana", bm, MT(0), .0010, 1); COL.objects.unlink(o); return o
def _ceja():
    bm = Masa(); L = np.linspace(-1, 1, 26); [esfera(bm, (.0205 * u, .0045 * u * u, .0050 * (1 - (u - .15) ** 2) - .002), (.0042, .0030, .0046 * (1 - .45 * max(0, u)) * (1 - .25 * max(0, -u)))) for u in L]; o = fundir("ceja", bm, MT(0), .0015, 2); deforma(o, lambda co: .0010 * np.sin(co[:, 0] * 1700 + co[:, 2] * 900)); COL.objects.unlink(o); return o
BOCAS = dict(cierra=(.0235, 0, 0, 0), sonrie=(.0310, .0105, .0, .0), triste=(.0230, -.0085, 0, 0), abre=(.0165, .0, .0165, 1), rie=(.0310, .0100, .0170, 1), aprieta=(.0190, -.0015, 0, 0), lado=(.0225, .0015, 0, 0))
def _boca():
    nu, nv = 33, 13; z0 = .0585
    def P(w, cu, ab, _t, lado=0.):
        q = []
        for j in range(nv):
            v = j / (nv - 1); 
            for i in range(nu):
                u = 2 * i / (nu - 1) - 1; x = w * u; zc = z0 + cu * (u * u - .35) + lado * u; h = .0013 * (1 - u ** 4) + .0006; arr = zc + h + .10 * ab * (1 - u * u); aba = zc - h - .92 * ab * (1 - u * u) ** .7
                vv = v if ab else v; z = arr + (aba - arr) * vv; q.append((x, _cara_y(x, z) - .0016 - .0012 * (j in (0, nv - 1)), z))
        return q
    base_ = P(*BOCAS["cierra"]); F = [(nu * j + i, nu * j + i + 1, nu * (j + 1) + i + 1, nu * (j + 1) + i) for j in range(nv - 1) for i in range(nu - 1)]; o = obj("boca", base_, F, MT(0), True); o.shape_key_add(name="base")
    for n, k in BOCAS.items():
        if n == "cierra": continue
        s = o.shape_key_add(name=n); s.data.foreach_set("co", np.array(P(*k, lado=.10 if n == "lado" else 0.), np.float32).ravel())
    C = np.zeros((nu * nv, 4), np.float32); C[:, 3] = 1
    for j in range(nv):
        for i in range(nu): v = j / (nv - 1); u = abs(2 * i / (nu - 1) - 1); C[nu * j + i, :3] = (.13, .012, .014) if not (.08 < v < .34 and u < .80) else (.78, .76, .70); 
    for j in range(nv):
        for i in range(nu):
            v = j / (nv - 1); u = 2 * i / (nu - 1) - 1
            if v > .62 and abs(u) < .62: C[nu * j + i, :3] = (.50, .10, .10)
            if j in (0, nv - 1) or abs(u) > .97: C[nu * j + i, :3] = (.30, .075, .065)
    a = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", C.ravel()); COL.objects.unlink(o); return o
# gesto = números: cejas alto (m) y giro (grados, + enojo, − pena), párpado 0-1 (cuánto baja), abajo 0-1, y cuánto de cada boca
GESTOS = {"neutra": dict(ca=0, cg=0, pa=.10, pb=0), "feliz": dict(ca=.0025, cg=-3, pa=.10, pb=.38, sonrie=1), "rie": dict(ca=.004, cg=-4, pa=.18, pb=.55, rie=1), "preocupado": dict(ca=.0030, cg=-15, pa=.04, pb=.05, triste=.55), "triste": dict(ca=.0010, cg=-19, pa=.34, pb=.06, triste=1), "enojado": dict(ca=-.0055, cg=17, pa=.24, pb=.25, aprieta=1, triste=.35),
          "sorpresa": dict(ca=.0085, cg=-3, pa=-.16, pb=-.05, abre=1), "duda": dict(ca=.0015, cg=5, pa=.16, pb=.12, lado=1, ceja_sola=.0065), "cansado": dict(ca=-.0008, cg=-8, pa=.46, pb=.10, triste=.35), "piensa": dict(ca=.0025, cg=4, pa=.12, pb=.10, aprieta=1, ceja_sola=.0035), "alivio": dict(ca=.0030, cg=-9, pa=.40, pb=.30, sonrie=.8), "susto": dict(ca=.0095, cg=-13, pa=-.20, pb=-.08, abre=.75, triste=.3)}
def gesto(s, *ks):
    """expresión con llaves: gesto(s, (0, "neutra"), (1.2, "sorpresa"), (2.4, "preocupado")). Cada una llega en unos 5 cuadros."""
    a = b = ks[0][1]; k = 1.
    for t, n in ks:
        if s >= t: a, b, k = b, n, su((s - t) / .17)
    A, B = GESTOS[a], GESTOS[b]; return {q: A.get(q, 0) * (1 - k) + B.get(q, 0) * k for q in set(A) | set(B)}
def _dirs(n=520): i = np.arange(n) + .5; z = 1 - 2 * i / n; r = np.sqrt(1 - z * z); t = 2.399963 * i; return np.c_[r * np.cos(t), r * np.sin(t), z]
def _pelo(tipo):
    c = np.array(h_("cabeza")); D = _dirs(760); fr = -D[:, 1]; lin = np.interp(fr, (-1, -.35, .10, .45, .75, 1), (-.95, -.75, -.10, .16, .50, .56)) if tipo != "calvo" else np.interp(fr, (-1, 0, .2, 1), (-.9, -.35, 1.2, 1.2)); D = D[D[:, 2] > lin + .05 * np.sin(np.arctan2(D[:, 1], D[:, 0]) * 9)]
    def f(bm):
        for i, d in enumerate(D):
            p = c + CK + d * (CR + .003); up = d[2]; esfera(bm, p, .0145 + .0035 * max(0, up) + .003 * math.sin(i * 2.7), 1)
            if i % 2 == 0 and tipo in ("corto", "mono"):      # mechones que siguen la raya de lado
                g = np.array((-.55 - .3 * d[0], .35, -.35 - .5 * abs(d[0]))) if d[1] < .3 else np.array((.15 * d[0], .1, -1.)); t = g - d * (g @ d); t /= np.linalg.norm(t) + 1e-6; L = .034 if tipo == "corto" else .026; q = p + d * .012; tubo(bm, q, q + t * L * .55 + d * .004, .0095, .0075); tubo(bm, q + t * L * .55 + d * .004, q + t * L - d * .004, .0075, .0035)
        if tipo == "mono": esfera(bm, c + (0, .122, .195), .040, 3); [tubo(bm, c + (.040 * math.cos(a), .122 + .012 * math.sin(3 * a), .195 + .040 * math.sin(a)), c + (.040 * math.cos(a + .5), .130, .195 + .040 * math.sin(a + .5)), .013) for a in np.linspace(0, 5.8, 12)]
        if tipo == "largo":
            for a in np.linspace(-.52, math.pi + .52, 26):
                x, y = math.cos(a), math.sin(a); p = c + CK + np.array((x * .082, y * .098, -.005)); w = .008 * math.sin(a * 7); tubo(bm, p, p + (x * .012, y * .012, -.09), .020, .019); tubo(bm, p + (x * .012, y * .012, -.09), p + (x * .018 + w, y * .014, -.175 + .02 * math.sin(a * 5)), .019, .009)
    def d(co): q = co - c - CK; a = np.arctan2(q[:, 1], q[:, 0] + .03); return .0022 * (np.abs(np.sin(a * 21 + 3.0 * np.sin(q[:, 2] * 34) + 40 * q[:, 0])) - .6) + .0010 * np.sin(a * 63 + q[:, 2] * 60)
    return pesos(deforma(fundir("pelo", pz(f), MT(0), .0050, 2), d), ["cabeza"])
def _barba(corta):
    c = np.array(h_("cabeza")); D = _dirs(900); q = D * (.066, .092, .066) + (0, -.002, .062); ok = (q[:, 2] < .085 - .0 * q[:, 1]) & (q[:, 1] < .012) & ~((np.abs(q[:, 0]) < .027) & (q[:, 2] > .050) & (q[:, 2] < .067) & (q[:, 1] < -.05)) & ~((q[:, 2] > .074) & (np.abs(q[:, 0]) < .046) & (np.abs(q[:, 0]) > .0)) & (q[:, 2] > -.004)
    def f(bm):
        for i, p in enumerate(q[ok]): y = _cara_y(p[0], p[2]) if abs(p[0]) < .062 else p[1]; esfera(bm, c + (p[0], y - (.001 if corta else .005), p[2]), .0085 if corta else .0125, 1)
        for s in (1, -1): tubo(bm, c + (s * .003, _cara_y(0, .0715) - .002, .0720), c + (s * .027, _cara_y(.027, .062) - .001, .0600), .0062, .0040)
    return pesos(deforma(fundir("barba", pz(f), MT(0), .0042, 2), lambda co: .0016 * np.sin(co[:, 0] * 420 + 3 * np.sin(co[:, 2] * 150)) + .0011 * np.sin(co[:, 2] * 520 + co[:, 0] * 260)), ["cabeza"])
def _lentes():
    c = h_("cabeza")
    def f(bm):
        for s in (1, -1):
            P = [c + V((s * OX + .0245 * math.cos(a), -.106 + .10 * abs(s * OX + .0245 * math.cos(a)) ** 1.35, OZ - .001 + .0195 * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 29)]; [tubo(bm, p, q, .0021) for p, q in zip(P, P[1:])]; tubo(bm, c + V((s * .056, -.098, OZ + .004)), c + V((s * .0835, .012, OZ + .006)), .0020)
        tubo(bm, c + V((-.008, -.1055, OZ + .002)), c + V((.008, -.1055, OZ + .002)), .0021)
    return pesos(fundir("lentes", pz(f), MT(0), .0018, 1), ["cabeza"])
def _mat_piel(n, c):
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = mat(n, c, .46, sss=.16, var=0, bump=.10, esc=420); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; u = nt.nodes.new("ShaderNodeVectorMath"); u.operation = "MULTIPLY"; u.inputs[1].default_value = c; nt.links.new(a.outputs[0], u.inputs[0]); nt.links.new(u.outputs[0], b.inputs["Base Color"]); return m
def _mat_ojo(n, iris):
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = mat(n, iris, .06, var=0); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(a.outputs[0], sp.inputs[0]); k = nt.nodes.new("ShaderNodeVectorMath"); k.operation = "SCALE"; k.inputs[0].default_value = iris; nt.links.new(sp.outputs[0], k.inputs["Scale"])
    w = nt.nodes.new("ShaderNodeVectorMath"); w.operation = "SCALE"; w.inputs[0].default_value = (.66, .65, .62); nt.links.new(sp.outputs[1], w.inputs["Scale"]); q = nt.nodes.new("ShaderNodeVectorMath"); q.operation = "ADD"; nt.links.new(k.outputs[0], q.inputs[0]); nt.links.new(w.outputs[0], q.inputs[1]); nt.links.new(q.outputs[0], b.inputs["Base Color"]); return m
class Actor:
    """ropa: dict(arriba, abajo, zapato, piel, tipo='sudadera'|'camisa', gorra, gorro, pelo=("corto"|"mono"|"largo"|"calvo",color), barba=("corta"|"larga",color), lentes=(color), iris=(color), chaleco); foto=True: cámara y mochila"""
    def __init__(s, nom, ropa, foto=False, mochila=False):
        s.nom, s.foto = nom, foto; s.arm = bpy.data.objects.new("A_" + nom, arm); COL.objects.link(s.arm); s.p = {}; s.objs = []; s.col = Colgante(); s.tabla = {}; tela = dict(bump=.35, esc=170)
        def pon(o, m, clave=None):
            q = o.copy(); q.modifiers.new("arm", "ARMATURE").object = s.arm; (o.name.split(".")[0] in ("sudadera", "camisa", "pantalon", "chaleco")) and suaviza(q); q.parent = s.arm; COL.objects.link(q)
            if m: q.material_slots[0].link = "OBJECT"; q.material_slots[0].material = m
            q.name = nom + "_" + o.name; s.objs.append(q); s.p.setdefault(clave or o.name.split(".")[0], []).append(q); return q
        piel = mat("piel_" + nom, ropa.get("piel", (.62, .42, .31)), .44, sss=.14, var=.05); arr = mat("arriba_" + nom, ropa["arriba"], .92, **tela); osc = mat("ribete_" + nom, tuple(x * .7 for x in ropa["arriba"]), .95, bump=.5, esc=260); aba = mat("abajo_" + nom, ropa["abajo"], .9, bump=.35, esc=240)
        zap = mat("zapato_" + nom, ropa.get("zapato", (.72, .68, .60)), .6); pon(base("cabeza", _cabeza), _mat_piel("cara_" + nom, ropa.get("piel", (.62, .42, .31)))); s.cara = {} if ropa.get("cara", True) else None; s.cierre_ojos = (sum(map(ord, nom)) % 29) / 10
        if ropa.get("tipo", "sudadera") == "sudadera": pon(base("sud", _sud), arr); pon(base("rib", _ribete), osc); pon(base("cor", _cordon), mat("cordon", (.72, .68, .60), .7))
        else: pon(base("camisa", _camisa), arr); pon(base("cuello_c", _cuello_camisa), osc); pon(base("tapeta", _tira_botones), osc); pon(base("botones", _botones), mat("boton_" + nom, tuple(min(.6, x * 1.6 + .10) for x in ropa["arriba"]), .3)); pon(base("bolsillo", _bolsillo), osc)
        pon(base("pan", _pantalon), aba); pon(base("zap", lambda: _zap(False)), zap); pon(base("suela", lambda: _zap(True)), mat("suela_" + nom, ropa.get("suela", (.50, .47, .41)), .7)); pon(base("cordones", _cordones), mat("cordones_" + nom, ropa.get("cordones", (.55, .52, .46)), .85))
        for l in "LR":
            for t in ropa.get("manos", ("rel", "puno")): pon(base("mano" + l + t, lambda: _mano(l, t)), piel, "mano" + l + t)
        if foto or mochila: pon(base("moc", _moch), mat("mochila_" + nom, ropa.get("mochila", (.30, .155, .065)), .8, bump=.3, esc=120)); pon(base("corr", _correa), mat("correa", (.12, .065, .035), .7))
        s.flash = None
        if foto:
            s.flash = mat("flash_" + nom, (1, 1, 1), .4, emi=1)
            for o in piezas_camara(s.flash): pon(o, None, "camara")
            pon(base("tira", _tira), mat("negro", (.02, .02, .023), .45), "tira")
        if ropa.get("gorra"): pon(base("gorra", _gorra), mat("gorra_" + nom, ropa["gorra"], .8, bump=.2, esc=200))
        if ropa.get("gorro"): pon(base("gorro", _gorro), mat("gorro_" + nom, ropa["gorro"], .95, bump=.6, esc=220))
        if ropa.get("pelo"): pon(base("pelo" + ropa["pelo"][0], lambda: _pelo(ropa["pelo"][0])), mat("pelo_" + nom, ropa["pelo"][1], .55, bump=.3, esc=90))
        cpelo = (ropa.get("pelo") or (0, (.05, .03, .02)))[1]
        if ropa.get("barba"): pon(base("barba" + ropa["barba"][0], lambda: _barba(ropa["barba"][0] == "corta")), mat("barba_" + nom, ropa["barba"][1], .6, bump=.3, esc=120))
        if ropa.get("lentes"): pon(base("lentes", _lentes), mat("lentes_" + nom, ropa["lentes"], .25))
        if s.cara is not None:
            def cop(clave, fn, m, propia=False):
                q = base(clave, fn).copy()
                if propia: q.data = q.data.copy()
                COL.objects.link(q); q.material_slots[0].link = "OBJECT"; q.material_slots[0].material = m; q.name = nom + "_" + clave; q.rotation_mode = "QUATERNION"; s.objs.append(q); return q
            mo_, mp_, mc_, mn_ = _mat_ojo("ojo_" + nom, ropa.get("iris", (.10, .045, .018))), _mat_piel("cara_" + nom, (0, 0, 0)), mat("ceja_" + nom, tuple(x * .8 for x in cpelo), .7), mat("pestana", (.015, .010, .008), .6); mp2 = mat("parp_" + nom, tuple(x * k for x, k in zip(ropa.get("piel", (.62, .42, .31)), (.95, .83, .80))), .5, sss=.1, var=.04)
            for l in "LR": s.cara["ojo" + l] = cop("ojo", _ojo, mo_); s.cara["sup" + l] = cop("parpado", _parpado, mp2); s.cara["inf" + l] = cop("parpado", _parpado, mp2); s.cara["pes" + l] = cop("pestana", _pestana, mn_); s.cara["cej" + l] = cop("ceja", _ceja, mc_)
            s.cara["boca"] = cop("boca", _boca, mat("boca", (.2, .02, .02), .42, vcol=True), True)
        if ropa.get("chaleco"): pon(base("cha", lambda: _chaleco(False)), mat("chaleco_" + nom, ropa["chaleco"], .7)); pon(base("chf", lambda: _chaleco(True)), mat("franja", (.80, .80, .78), .35))
    def visible(s, clave, si, f=None):
        for o in s.p.get(clave, []):
            o.hide_render = not si
            if f is not None: o.keyframe_insert("hide_render", frame=f)
    def gesticula(s, P, e, f, clave):
        """pone la cara: e["cara"] = gesto(...) o el nombre de una expresión; e["mira"] = (derecha, arriba) en grados. Parpadea solo."""
        if not s.cara: return
        g = e.get("cara") or GESTOS["neutra"]; g = GESTOS[g] if isinstance(g, str) else g; t = (f - 1) / FPS; mx, mz = e.get("mira", (0, 0)); mx += 1.5 * math.sin(t * 1.1 + s.cierre_ojos); q = (t + s.cierre_ojos) % 3.4; pa = max(g.get("pa", .1), 1 - abs(q - .09) / .09 if q < .18 else -1)
        K_ = P["cabeza"] @ Matrix.Scale(KCAB, 4) @ INV["cabeza"] @ Matrix.Translation(h_("cabeza"))
        def pon(o, M):
            o.matrix_world = K_ @ M
            if clave: o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f); o.keyframe_insert("scale", frame=f)
        Rx, Ry, Rz_ = (lambda a: Matrix.Rotation(R(a), 4, "X")), (lambda a: Matrix.Rotation(R(a), 4, "Y")), (lambda a: Matrix.Rotation(R(a), 4, "Z")); yo = BASE["_cy"]
        for l, sg in (("L", 1), ("R", -1)):
            O = Matrix.Translation((sg * OX, yo + OR * .50, OZ)); pon(s.cara["ojo" + l], O @ Rz_(mx) @ Rx(-mz)); ab = -34 + 50 * pa + .35 * -mz; su_ = O @ Rz_(sg * 7) @ Rx(ab); pon(s.cara["sup" + l], su_); pon(s.cara["pes" + l], su_); pon(s.cara["inf" + l], O @ Rz_(sg * 7) @ Rx(180 + 33 - 24 * g.get("pb", 0) - 8 * max(0, pa - .3)))
            zc = .1575 + g.get("ca", 0) + (g.get("ceja_sola", 0) if sg > 0 else 0); pon(s.cara["cej" + l], Matrix.Translation((sg * .0325, BASE["_cyc"] - .0015, zc)) @ Rz_(sg * 17) @ Ry(sg * (4 - g.get("cg", 0))) @ Matrix.Diagonal((sg, 1, 1, 1)))
        b = s.cara["boca"]; pon(b, Matrix())
        for kb in b.data.shape_keys.key_blocks[1:]:
            kb.value = lim(g.get(kb.name, 0))
            if clave: kb.keyframe_insert("value", frame=f)
    def aplica(s, P, e, f, clave):
        for n in H_:
            if n not in P: continue
            b = s.arm.pose.bones[n]; b.rotation_mode = "QUATERNION"; b.matrix_basis = INV[n] @ P[n] @ Matrix.Scale(KCAB, 4) if n == "cabeza" else INV[n] @ P[n]
            if clave: b.keyframe_insert("location", frame=f); b.keyframe_insert("rotation_quaternion", frame=f)
        s.arm.pose.bones["cabeza"].scale = (KCAB,) * 3
        m = e.get("mano", {}); k = f if clave else None; s.gesticula(P, e, f, clave)
        for l in "LR":
            for c in list(s.p):
                if c.startswith("mano" + l): s.visible(c, c[5:] == m.get(l, "rel"), k)
        if s.foto: s.visible("tira", e.get("tira", True), k); s.visible("camara", e.get("camara", True), k)
# ───────── pastos y árboles
HOJA = [(-.5, 0, 0), (0, -.24, .05), (.5, 0, -.03), (0, .24, .05)]
def verdes(n, b=(.10, .21, .045), v=.5): c = np.array(b) * (1 + rng.uniform(-v, v, (n, 1))); c[:, 0] *= 1 + rng.uniform(-.15, .5, n); return c
_bm = bmesh.new(); bmesh.ops.create_icosphere(_bm, subdivisions=2, radius=1); MESF = bpy.data.meshes.new("rel"); _bm.to_mesh(MESF); _bm.free(); MESF.materials.append(mat("relleno", (.035, .075, .018), 1))
def copa(n, blobs, dens, tam, b=(.10, .21, .045), relleno=True):
    P, Q = [], []
    for (c, r) in blobs:
        r = np.array(r if hasattr(r, "__len__") else (r,) * 3); q = int(dens * r[0] * r[2] * 4); d = rng.normal(size=(q, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); P.append(np.array(c) + d * rng.uniform(.72, 1.05, (q, 1)) * r); Q.append(d + rng.normal(size=(q, 3)) * .45)
        if relleno: o = bpy.data.objects.new("relleno", MESF); o.location = c; o.scale = tuple(r * .80); COL.objects.link(o)
    P = np.concatenate(P); Q = np.concatenate(Q); lo, hi = P[:, 2].min(), P[:, 2].max(); C = verdes(len(P), b) * (.62 + .6 * ((P[:, 2] - lo) / (hi - lo)))[:, None]
    return nube(n, P, Q, tam * rng.uniform(.7, 1.3, len(P)), C, mat("hoja", (.1, .2, .05), .55, vcol=True), HOJA)
def tronco(n, pts, vox=.03):
    bm = Masa()
    for (p, r), (q, s) in zip(pts, pts[1:]): tubo(bm, p, q, r, s)
    return fundir(n, bm, mat("corteza", (.115, .075, .048), .95, bump=1, esc=14), vox, 2)
def arbol(x, y, e=1.0, b=(.10, .21, .045), piso=0):
    tronco("tronco", [((x, y, piso - .1), .22 * e), ((x + .05, y, piso + 1.2 * e), .16 * e), ((x - .06, y, piso + 2.6 * e), .13 * e)], vox=.05)
    copa("copa", [((x + rng.uniform(-1.25, 1.25) * e, y + rng.uniform(-1.1, 1.1) * e, piso + (3.3 + rng.uniform(-.5, 1.5)) * e), rng.uniform(.55, .95) * e) for _ in range(17)], 330, .17, b)
    tronco("rama", [((x, y, piso + 2.0 * e), .08 * e), ((x + .7 * e, y + .3 * e, piso + 3.3 * e), .04 * e)], vox=.05); tronco("rama", [((x, y, piso + 2.2 * e), .08 * e), ((x - .7 * e, y - .2 * e, piso + 3.4 * e), .04 * e)], vox=.05)
def pasto(x0, x1, y0, y1, n, alto, z=-.02):
    P = np.c_[rng.uniform(x0, x1, n), rng.uniform(y0, y1, n), np.full(n, z)]; a = rng.uniform(0, 2 * math.pi, n); h = alto * rng.uniform(.45, 1.25, n); w = .006 + h * .035; inc = rng.normal(0, .35, (n, 2)) * h[:, None]
    u = np.c_[np.cos(a), np.sin(a), np.zeros(n)] * w[:, None]; t = P + np.c_[inc, h]; me_ = P + np.c_[inc * .35, h * .55]; vv = np.stack([P - u, P + u, me_ + u * .75, t, me_ - u * .75], 1); C = verdes(n, (.13, .235, .045), .35)
    return masa("pasto", vv.reshape(-1, 3), np.arange(n * 5).reshape(n, 5), np.stack([C * .45, C * .45, C * .9, C * 1.3, C * .9], 1).reshape(-1, 3), mat("pasto", (.1, .2, .05), .7, vcol=True))
def mtex(n, tex, tinte, base_=(.3, .3, .3), rough=.9): 
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = mat(n, base_, rough); ph.textura(m, tex, tinte=tinte); return m
def ventanas(n, muro, vidrio, w=1.6, h=1.7, rough=.6, luz=0., mort=.34):
    """fachada con ventanas por código (coordenadas del objeto)"""
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = mat(n, muro, rough); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; N = nt.nodes.new; tc = N("ShaderNodeTexCoord"); sp = N("ShaderNodeSeparateXYZ"); ad = N("ShaderNodeMath"); cb = N("ShaderNodeCombineXYZ"); br = N("ShaderNodeTexBrick"); br.offset = 0; br.squash = 1
    br.inputs["Color1"].default_value = (*vidrio, 1); br.inputs["Color2"].default_value = (*[min(1, x * 1.9 + luz) for x in vidrio], 1); br.inputs["Mortar"].default_value = (*muro, 1); br.inputs["Scale"].default_value = 1; br.inputs["Mortar Size"].default_value = mort; br.inputs["Mortar Smooth"].default_value = .02; br.inputs["Brick Width"].default_value = w; br.inputs["Row Height"].default_value = h
    nt.links.new(tc.outputs["Object"], sp.inputs[0]); nt.links.new(sp.outputs[0], ad.inputs[0]); nt.links.new(sp.outputs[1], ad.inputs[1]); nt.links.new(ad.outputs[0], cb.inputs[0]); nt.links.new(sp.outputs[2], cb.inputs[1]); nt.links.new(cb.outputs[0], br.inputs["Vector"]); nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    mr = N("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = .12; mr.inputs["To Max"].default_value = rough; nt.links.new(br.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs[0], b.inputs["Roughness"]); return m
def luz_area(loc, mira, e, t, c=(1, 1, 1)):
    l = bpy.data.lights.new("a", "AREA"); l.energy = e; l.size = t; l.color = c; o = bpy.data.objects.new("a", l); COL.objects.link(o); o.location = loc; o.rotation_euler = (V(loc) - V(mira)).to_track_quat("Z", "Y").to_euler(); return o
def luz_punto(loc, e, r=.05, c=(1, 1, 1)): l = bpy.data.lights.new("p", "POINT"); l.energy = e; l.shadow_soft_size = r; l.color = c; o = bpy.data.objects.new("p", l); COL.objects.link(o); o.location = loc; return o
def cielo(nombre, hacia, brillo=1., sol=4.6, elev=None, **k):
    c = ph.cielo(nombre, sol_hacia=hacia, brillo=brillo, energia_sol=sol, **k)
    if c and c["sol"]:
        c["sol"].data.angle = R(1.2)
        if elev: a = math.atan2(hacia[1], hacia[0]); c["sol"].rotation_euler = V((math.cos(a) * math.cos(R(elev)), math.sin(a) * math.cos(R(elev)), math.sin(R(elev)))).to_track_quat("Z", "Y").to_euler()
    return c
# ───────── cámara y dibujo
cd = bpy.data.cameras.new("cam"); CAM = bpy.data.objects.new("cam", cd); COL.objects.link(CAM); sc.camera = CAM; cd.dof.use_dof = True; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 24; cd.clip_end = 900; cd.clip_start = .03
def pon_camara(c, f, clave):
    """c = (posición, mira, lente, foco, f/, [giro])"""
    q, m, L, foc, fs = c[:5]; gi = c[5] if len(c) > 5 else 0; CAM.location = q; CAM.rotation_mode = "QUATERNION"; r = (V(q) - V(m)).to_track_quat("Z", "Y") @ Matrix.Rotation(R(gi), 3, "Z").to_quaternion()
    if CAM.get("u") is not None and Vector(CAM["u"]).dot(Vector(r)) < 0: r = -r
    CAM["u"] = list(r); CAM.rotation_quaternion = r; cd.lens = L; cd.dof.focus_distance = foc; cd.dof.aperture_fstop = fs
    if clave:
        CAM.keyframe_insert("location", frame=f); CAM.keyframe_insert("rotation_quaternion", frame=f); cd.keyframe_insert("lens", frame=f); cd.dof.keyframe_insert("focus_distance", frame=f); cd.dof.keyframe_insert("aperture_fstop", frame=f)
def lineal():
    for ac in bpy.data.actions:
        try: cs = [c for l in ac.layers for st in l.strips for b in st.channelbags for c in b.fcurves]
        except Exception: cs = getattr(ac, "fcurves", [])
        for c in cs:
            for kp in c.keyframe_points: kp.interpolation = "CONSTANT" if "hide" in c.data_path else "LINEAR"
def prepara(previa, pct, muestras, exposicion=-.12):
    sc.render.fps = FPS; sc.render.resolution_x, sc.render.resolution_y = 1080, 1920; sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = exposicion
    for lk in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try: sc.view_settings.look = lk; break
        except TypeError: pass
    if previa: sc.render.engine = "CYCLES"; sc.cycles.samples = muestras; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.render.use_persistent_data = True; sc.render.image_settings.file_format = "PNG"
    else:
        for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try: sc.render.engine = e; break
            except TypeError: pass
        for a, v in (("taa_render_samples", 28), ("use_shadows", True), ("use_raytracing", True), ("shadow_ray_count", 2), ("shadow_step_count", 6)):
            try: setattr(sc.eevee, a, v)
            except Exception: pass
        sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .35; sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 96
    sc.render.resolution_percentage = pct
# ───────── personajes: palitos en 3D (24 dic 2026). El maniquí anterior queda como ActorHumano.
import palito3d as _P3
ActorHumano = Actor; _P3.arranca(globals()); Actor = _P3.Palito; contraluz, chico, MORADO, NARANJA = _P3.contraluz, _P3.chico, _P3.MORADO, _P3.NARANJA
