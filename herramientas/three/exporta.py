"""Saca una toma a glTF + JSON (cámara, luces, visibilidad) para Bevy y Three.js. blender -b -P exporta.py -- --toma A --salida ../escena"""
import json, os, sys, traceback
sys.path.insert(0, os.getcwd())      # la carpeta del video: guion.py y su motor
from actuacion import *
from guion import TOMAS
NOM = arg("--toma"); OUT = os.path.abspath(arg("--salida")); t0, t1, fn = TOMAS[NOM]; F0, F1 = round(t0 * FPS) + 1, round(t1 * FPS); seg = lambda f: (f - 1) / FPS
prepara(False, 100, 8)
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))      # Z arriba -> Y arriba
def mezcla(a, b, t):
    if t >= 1: return b
    q = a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix().to_4x4(); q.translation = a.translation.lerp(b.translation, t); return q
def cuadro(f):
    s = seg(f); E = actua(s)
    for n, a in actores.items():
        e = E[n]; P = huesos(e)
        if a.foto:
            m = e.get("cam"); P["camara"] = a.tabla[f] if m is None else mezcla(a.tabla[f], m[0](P), m[1]); b = a.flash.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; b.default_value = 1 + 90 * e.get("flash", 0); b.keyframe_insert("default_value", frame=f)
        a.aplica(P, e, f, True)
    if extra: extra(s, f, True)
    contraluz(E, cam(s), f, True); pon_camara(cam(s), f, True)
def guarda(px, ruta, noncolor=True):
    h, w = px.shape[:2]; im = bpy.data.images.new(os.path.basename(ruta), w, h, float_buffer=False); im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    q = np.ones((h, w, 4), np.float32); q[..., :3] = np.clip(px, 0, 1); im.pixels.foreach_set(q.ravel()); im.filepath_raw = ruta; im.file_format = "JPEG" if ruta.endswith("jpg") else "PNG"; im.save(); return im
def lee(img):
    w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); return a.reshape(h, w, 4)[..., :3]
def cubo(img, rotz, fuerza, tam=1024, visto=True):
    """cielo ya girado y con su fuerza: equirect y cubo en f16 (Y arriba)"""
    px = lee(img) * fuerza; h, w = px.shape[:2]
    def muestra(d):      # d en ejes de Blender
        c, s = math.cos(rotz), math.sin(rotz); x = c * d[..., 0] - s * d[..., 1]; y = s * d[..., 0] + c * d[..., 1]; z = d[..., 2]
        u = (-np.arctan2(y, x) / (2 * math.pi) + .5) * w - .5; v = (np.arctan2(z, np.hypot(x, y)) / math.pi + .5) * h - .5
        i, j = np.floor(u).astype(int), np.floor(v).astype(int); fu, fv = (u - i)[..., None], (v - j)[..., None]; J0, J1 = np.clip(j, 0, h - 1), np.clip(j + 1, 0, h - 1)
        return (px[J0, i % w] * (1 - fu) + px[J0, (i + 1) % w] * fu) * (1 - fv) + (px[J1, i % w] * (1 - fu) + px[J1, (i + 1) % w] * fu) * fv
    def f16(a): q = np.ones((*a.shape[:-1], 4), np.float16); q[..., :3] = np.minimum(a, 200); return q.tobytes()
    a = (np.arange(tam) + .5) / tam * 2 - 1; U, V_ = np.meshgrid(a, a); o = np.ones_like(U); caras = [(o, -V_, -U), (-o, -V_, U), (U, o, V_), (U, -o, -V_), (U, -V_, o), (-U, -V_, -o)]      # +X -X +Y -Y +Z -Z, Y arriba
    W, H = (4096, 2048) if visto else (1024, 512); ph_, th = np.meshgrid(((np.arange(W) + .5) / W - .5) * 2 * math.pi, ((np.arange(H) + .5) / H - .5) * math.pi)      # convenio de three: u = atan2(z, x)/2pi + .5
    open(f"{OUT}/{NOM}_cielo.bin", "wb").write(f16(muestra(np.stack([np.cos(th) * np.cos(ph_), -np.cos(th) * np.sin(ph_), np.sin(th)], -1))))
HECHO = {}; RARO = []
def borde(m):
    """humo, vapor y rayos de luz: emisión con transparencia según el ángulo; alfa = (1 - facing)^pot * a [* color de vértice]"""
    nt = m.node_tree; em = next((n for n in nt.nodes if n.type == "EMISSION"), None); po = next((n for n in nt.nodes if n.type == "MATH" and n.operation == "POWER"), None)
    N = bpy.data.materials.new("g_" + m.name); N.use_nodes = True; vc = any(n.type == "VERTEX_COLOR" for n in nt.nodes)
    if not em or not po: RARO.append((m.name, [n.type for n in nt.nodes])); X = {}
    else: a = next(n.inputs[1].default_value for n in nt.nodes if n.type == "MATH" and n.operation == "MULTIPLY" and not n.inputs[1].is_linked); X = {"borde": {"c": [x * em.inputs[1].default_value for x in list(em.inputs[0].default_value)[:3]], "pot": po.inputs[1].default_value, "a": a, "vc": int(vc)}}
    N["tv"] = json.dumps(X); HECHO[m.name] = (N, 0, vc); return HECHO[m.name]
def material(m):
    """material procedural -> material simple que entiende glTF"""
    if m.name in HECHO: return HECHO[m.name]
    nt = m.node_tree; X = {}
    if not any(n.type == "BSDF_PRINCIPLED" for n in nt.nodes): return borde(m)
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); I = b.inputs; val = lambda n: I[n].default_value
    tam = 1.; N = bpy.data.materials.new("g_" + m.name); N.use_nodes = True; q = N.node_tree; B = next(n for n in q.nodes if n.type == "BSDF_PRINCIPLED"); im = [n for n in nt.nodes if n.type == "TEX_IMAGE"]; es_vc = any(n.type in ("VERTEX_COLOR",) for n in nt.nodes)
    col = list(val("Base Color"))[:3]
    entra = lambda s: s.links[0].from_node if s.is_linked else None; moj = bool(m.get("mojado")); fuente = entra(I["Base Color"]); frug = entra(I["Roughness"])
    if moj:      # piso mojado: se quita la capa de charcos y queda como dato
        mr = next(n for n in nt.nodes if n.type == "MAP_RANGE" and n.interpolation_type == "SMOOTHSTEP" and entra(n.inputs["Value"]).type == "TEX_NOISE" and entra(entra(n.inputs["Value"]).inputs["Vector"]).type == "NEW_GEOMETRY"); X["mojado"] = [mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value, entra(mr.inputs["Value"]).inputs["Scale"].default_value]
        if fuente is not None and fuente.type == "MIX": fuente = entra(fuente.inputs[6])
        if frug is not None and frug.type == "MIX":
            q0 = entra(frug.inputs[2]); X["seco"] = frug.inputs[2].default_value if q0 is None else None; frug = entra(q0.inputs[0]) if q0 else None
    if m.get("bruma"):
        n = next(n for n in nt.nodes if n.type == "MAP_RANGE" and entra(n.inputs["Value"]) is not None and entra(n.inputs["Value"]).type == "CAMERA"); em = next(n for n in nt.nodes if n.type == "EMISSION"); X["bruma"] = [n.inputs[k].default_value for k in ("From Min", "From Max", "To Max")] + list(em.inputs[0].default_value)[:3]
    if frug is not None and frug.type == "MAP_RANGE" and not im: X["rug"] = [frug.inputs[k].default_value for k in ("To Min", "To Max")]
    bp = entra(I["Normal"])
    if bp is not None and bp.type == "BUMP" and not im:
        h = entra(bp.inputs["Height"])
        if h.type == "TEX_NOISE": f_ = entra(bp.inputs["Strength"]); X["bulto"] = [(f_.inputs["To Min"].default_value if f_ else bp.inputs["Strength"].default_value) * bp.inputs["Distance"].default_value, h.inputs["Scale"].default_value]
        else: RARO.append((m.name, "bump", h.type))
    e_ = entra(I["Emission Color"])
    if e_ is not None and e_.type == "VALTORGB":
        el = e_.color_ramp.elements; X["grad"] = {"c0": list(el[0].color)[:3], "c1": list(el[1].color)[:3], "p": el[1].position, "esc": list(next(n for n in nt.nodes if n.type == "MAPPING").inputs["Scale"].default_value), "k": val("Emission Strength")}
    elif e_ is not None and e_.type == "TEX_BRICK": fm = entra(I["Emission Strength"]); X["brilla"] = [fm.inputs[1].default_value, fm.inputs[2].default_value] if fm else [0, val("Emission Strength")]
    elif e_ is not None: RARO.append((m.name, "emision", e_.type))
    if fuente is not None:
        n = fuente
        if n.type == "VECT_MATH" and n.operation == "SCALE": col = [1, 1, 1] if n.inputs[0].is_linked else list(n.inputs[0].default_value); X["mancha"] = [entra(n.inputs["Scale"]).inputs[k].default_value for k in ("To Min", "To Max")]
        elif n.type == "TEX_BRICK": br = n.inputs; X["lad"] = {"c1": list(br["Color1"].default_value)[:3], "c2": list(br["Color2"].default_value)[:3], "m": list(br["Mortar"].default_value)[:3], "w": br["Brick Width"].default_value, "h": br["Row Height"].default_value, "g": br["Mortar Size"].default_value, "b": br["Bias"].default_value, "r": [frug.inputs["To Min"].default_value, frug.inputs["To Max"].default_value] if frug else None}; col = [1, 1, 1]; X.pop("rug", None)
        elif es_vc: col = [1, 1, 1]
        elif im: pass
        else: RARO.append((m.name, n.type))
    B.inputs["Base Color"].default_value = (*col, 1); B.inputs["Roughness"].default_value = val("Roughness"); B.inputs["Metallic"].default_value = val("Metallic"); B.inputs["Emission Color"].default_value = val("Emission Color"); B.inputs["Emission Strength"].default_value = val("Emission Strength")
    if moj and X.get("seco") is not None: B.inputs["Roughness"].default_value = X["seco"] / .62
    if val("Alpha") < 1: B.inputs["Alpha"].default_value = val("Alpha")
    if val("Transmission Weight") > 0: RARO.append((m.name, "transmision"))
    if im:
        mp_ = next((n for n in nt.nodes if n.type == "MAPPING"), None); tam = 1 if mp_ is None else 1 / mp_.inputs["Scale"].default_value[0]; mu = next((n for n in nt.nodes if n.type == "VECT_MATH" and n.operation == "MULTIPLY"), None); tinte = np.array(mu.inputs[1].default_value) if mu else np.ones(3)
        def tex(px, suf, nc): t = q.nodes.new("ShaderNodeTexImage"); t.image = guarda(px, f"{OUT}/tex/{m.name}_{suf}.{'png' if suf == 'n' else 'jpg'}", nc); return t
        for t in im:
            to = t.outputs[0].links[0].to_node; px = lee(t.image)
            if px.shape[0] > 2048: px = px[::2, ::2]
            if to.type == "BSDF_PRINCIPLED": q.links.new(tex(px, "c", False).outputs[0], B.inputs["Base Color"]); X["uv"] = 1
            elif to.type == "VECT_MATH":
                q.links.new(tex(px * tinte if t.image.colorspace_settings.name == "Non-Color" else np.where(px <= 1, px, 1) * 0 + srgb(lineal_(px, t.image) * tinte), "c", False).outputs[0], B.inputs["Base Color"])
            elif to.type == "MATH":
                g = np.zeros_like(px); g[..., 1] = px[..., 0] * to.inputs[1].default_value; r = tex(g, "r", True); s = q.nodes.new("ShaderNodeSeparateColor"); q.links.new(r.outputs[0], s.inputs[0]); q.links.new(s.outputs[1], B.inputs["Roughness"]); q.links.new(s.outputs[2], B.inputs["Metallic"])
            elif to.type == "BUMP":
                H = px[..., 0]; k = to.inputs["Distance"].default_value * to.inputs["Strength"].default_value * H.shape[0] / tam; dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 * k; dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2 * k; n = np.stack([-dx, -dy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); nm = q.nodes.new("ShaderNodeNormalMap"); q.links.new(tex(n * .5 + .5, "n", True).outputs[0], nm.inputs["Color"]); q.links.new(nm.outputs[0], B.inputs["Normal"])
    if m.get("luz_propia") and im: q.links.new(B.inputs["Base Color"].links[0].from_socket, B.inputs["Emission Color"]); q.links.remove(B.inputs["Base Color"].links[0]); B.inputs["Base Color"].default_value = (0, 0, 0, 1); B.inputs["Emission Strength"].default_value = float(m["luz_propia"])      # imagen que alumbra: vistas de ventana, pantallas y letreros
    if m.get("emian"): X["emian"] = m.name
    for k in ("olas", "ondea", "agua", "cae", "llama"):
        if k in m: X[k] = [float(q) for q in m[k]]
    N["tv"] = json.dumps(X); HECHO[m.name] = (N, (tam if not X.get("uv") else 0) if im else 0, es_vc); return HECHO[m.name]
def lineal_(px, img): return px if img.is_float else np.where(px <= .04045, px / 12.92, ((px + .055) / 1.055) ** 2.4)      # pixels de 8 bits vienen tal cual en su espacio
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
def lut(n=48):
    """la misma curva de color de Blender (AgX, contraste medio alto, exposición) en una tabla: entrada log2 de -12 a 6"""
    a = 2. ** (np.arange(n) / (n - 1) * 18 - 12); a[0] = 0; B_, G_, R_ = np.meshgrid(a, a, a, indexing="ij"); px = np.ones((n * n, n, 4), np.float32); px[..., 0] = R_.reshape(n * n, n); px[..., 1] = G_.reshape(n * n, n); px[..., 2] = B_.reshape(n * n, n)
    im = bpy.data.images.new("lut", n, n * n, float_buffer=True); im.colorspace_settings.name = "Linear Rec.709"; im.pixels.foreach_set(px.ravel()); im.update(); r = f"{OUT}/lut.png"; f = sc.render.image_settings; f.file_format = "PNG"; f.color_mode = "RGB"; f.color_depth = "16"; im.save_render(r, scene=sc)
    j = bpy.data.images.load(r); j.colorspace_settings.name = "Non-Color"; q = lee(j); u = np.ones((n ** 3, 4), np.uint8); u[:, :3] = np.round(np.clip(q.reshape(-1, 3), 0, 1) * 255); u[:, 3] = 255; open(f"{OUT}/lut.bin", "wb").write(u.tobytes()); print("LUT medio", q.mean())
try:
    try: import naturaleza; naturaleza.conecta()      # carpetas de video anteriores no lo traen: salen como antes
    except ImportError: pass
    os.makedirs(OUT + "/tex", exist_ok=True); actores, actua, cam, extra = fn(); piso = getattr(fn, "piso", 0.); bpy.context.view_layer.update()
    try: import voz_cam; cam = voz_cam.con_voz(cam, actores, actua, extra, *TOMAS[NOM][:2])      # carpetas de video anteriores no lo traen
    except ImportError: pass
    for a in actores.values():
        if a.foto:
            for f in range(F0 - 25, F1 + 3): a.tabla[f] = a.col.paso(huesos(actua(max(seg(f), t0 if f < F0 else 0))[a.nom]), piso)
    [cuadro(f) for f in range(F0 - 1, F1 + 2)]; lineal(); lut()
    # cielo: un lugar cerrado puede venir sin él o con un color liso (la oficina, 27 dic 2026); entra el de estudio con la misma luz, casi nada si no tenía
    if not (sc.world and sc.world.node_tree and any(n.type == "TEX_ENVIRONMENT" for n in sc.world.node_tree.nodes)):
        import ph; lisos = [n for n in (sc.world.node_tree.nodes if sc.world and sc.world.node_tree else []) if n.type == "BACKGROUND"]
        ph.cielo("estudio", (0, -1), 2 * float(lisos[0].inputs["Strength"].default_value) if lisos else .001, camara=False, sol=False, color_fondo=tuple(lisos[-1].inputs["Color"].default_value[:3]) if lisos else (.05, .05, .05)); print("SIN CIELO: entra el de estudio")
    nt = sc.world.node_tree; env = next(n for n in nt.nodes if n.type == "TEX_ENVIRONMENT"); bg = next(n for n in nt.nodes if n.type == "BACKGROUND" and n.inputs["Color"].is_linked); cubo(env.image, next(n for n in nt.nodes if n.type == "MAPPING").inputs["Rotation"].default_value[2], bg.inputs["Strength"].default_value, visto=not any(n.type == "LIGHT_PATH" for n in nt.nodes))
    # lo que hace Three.js (naturaleza.ts): los pedidos van tal cual; las mallas sencillas que reemplaza no salen
    NAT = json.loads(sc.get("naturaleza", "[]")); SOL = next((o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN" and not o.hide_render), None)
    for q in NAT:
        viejas = q["datos"].pop("reemplaza", []); [bpy.data.objects.remove(o) for o in list(sc.objects) if o.name.split(".")[0] in viejas]
        if SOL: q["datos"]["sol"] = [round(float(x), 5) for x in SOL.matrix_world.col[2][:3]]
    if NAT:
        [bpy.data.objects.remove(o) for o in list(sc.objects) if o.get("nat")]; BR = None
        for m in bpy.data.materials:
            if m.get("bruma") and m.node_tree:
                n = next((n for n in m.node_tree.nodes if n.type == "MAP_RANGE" and n.inputs["Value"].links and n.inputs["Value"].links[0].from_node.type == "CAMERA"), None); em = next((n for n in m.node_tree.nodes if n.type == "EMISSION"), None)
                if n and em: BR = [float(n.inputs[k].default_value) for k in ("From Min", "From Max", "To Max")] + [float(x) for x in em.inputs[0].default_value[:3]]; break
        for q in NAT: BR and q["datos"].setdefault("bruma", BR)
    # luces, cámara y visibilidad, cuadro a cuadro (con medio cuadro de más para el desenfoque de movimiento)
    LU = [o for o in sc.objects if o.type == "LIGHT" and not o.hide_render]; curvas = lambda o: [fc for ly in o.animation_data.action.layers for st in ly.strips for cb in st.channelbags for fc in cb.fcurves] if o.animation_data and o.animation_data.action else []
    VI = [o for o in sc.objects if o.type in ("MESH", "FONT", "CURVE") and any(fc.data_path == "hide_render" and len({k.co[1] for k in fc.keyframe_points}) > 1 for fc in curvas(o))]
    import ideas; CT = [c[0] for c in ideas.CUENTAS]; textos = {o.name: [] for o in CT}; movida = lambda o: any(len({round(k.co[1], 5) for k in fc.keyframe_points}) > 1 for fc in curvas(o.data)); TELA = [o for o in sc.objects if o.type == "MESH" and ((o.data.shape_keys and any(q.type in ("SOLIDIFY", "SUBSURF") for q in o.modifiers) and not o.name.endswith("boca")) or movida(o)) and not o.hide_render]
    for o in sc.objects:
        if o.type in ("CURVE", "FONT") and o.data and movida(o) and not o.hide_render: RARO.append((o.name, "curva que cambia de forma: queda quieta"))
    print("TELAS", [o.name for o in TELA], "CUENTAS", len(CT), "APARECEN", len(VI)); telas = {o.name: [] for o in TELA}
    anim_nt = lambda t: {fc.data_path for fc in curvas(t) if len({round(k.co[1], 6) for k in fc.keyframe_points}) > 1}; BR = []
    for m in bpy.data.materials:
        if m.node_tree and anim_nt(m.node_tree):
            b = next((n for n in m.node_tree.nodes if n.type in ("BSDF_PRINCIPLED",)), None); i = b.inputs["Emission Strength"] if b else None
            if b and i.path_from_id("default_value") in anim_nt(m.node_tree): BR.append((m, i)); m["emian"] = 1
            for q in anim_nt(m.node_tree) - ({i.path_from_id("default_value")} if i else set()): RARO.append((m.name, "anima", q))
    cielo_an = bool(anim_nt(nt)); brillo0 = bg.inputs["Strength"].default_value
    camfondo = next((list(n.inputs["Color"].default_value)[:3] for n in nt.nodes if n.type == "BACKGROUND" and not n.inputs["Color"].is_linked), None) if any(n.type == "LIGHT_PATH" for n in nt.nodes) else None
    J = {"fx": json.loads(sc.get("fx", "{}")), "brillo": {m.name: [] for m, _ in BR}, "cielo": [], "fondo": camfondo, "f0": F0, "fps": FPS, "cuadros": F1 - F0 + 1, "camara": [], "luces": [{"tipo": o.data.type, "energia": o.data.energy, "color": list(o.data.color), "radio": getattr(o.data, "shadow_soft_size", 0), "tam": getattr(o.data, "size", 0), "angulo": getattr(o.data, "angle", 0), "cono": getattr(o.data, "spot_size", 0), "suave": getattr(o.data, "spot_blend", 0), "sombra": o.data.use_shadow, "m": [], "e": [], "c": []} for o in LU], "vis": {o.name: [] for o in VI}}
    m16 = lambda M: [round(float(M[r][c]), 6) for c in range(4) for r in range(4)]
    for f in range(F0, F1 + 2):
        sc.frame_set(f); J["camara"].append({"m": m16(C @ CAM.matrix_world), "lente": cd.lens, "foco": cd.dof.focus_distance, "f": cd.dof.aperture_fstop})
        for o, l in zip(LU, J["luces"]): l["m"].append(m16(C @ o.matrix_world)); l["e"].append(o.data.energy); l["c"].append(list(o.data.color))
        for o in VI: J["vis"][o.name].append(0 if o.hide_render else 1)
        for m, i in BR: J["brillo"][m.name].append(i.default_value)
        if cielo_an: J["cielo"].append(bg.inputs["Strength"].default_value / (brillo0 or 1))
        for o in CT: textos[o.name].append(o.data.body)
        if TELA:
            dg = bpy.context.evaluated_depsgraph_get()
            for o in TELA:
                me = o.evaluated_get(dg).to_mesh(); q = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", q); q = q.reshape(-1, 3); M_ = np.array(C @ o.matrix_world); telas[o.name].append((q @ M_[:3, :3].T + M_[:3, 3]).astype(np.float32))
                if len(telas[o.name]) == 1: me.calc_loop_triangles(); t_ = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t_); J.setdefault("telas", []).append({"n": o.name, "v": len(q), "i": t_.tolist()})
                o.evaluated_get(dg).to_mesh_clear()
    for t_ in J.get("telas", []): np.stack(telas[t_["n"]]).tofile(f"{OUT}/{NOM}_{t_['n']}.bin")
    # contadores: una copia del texto por cada cifra distinta, visible solo en sus cuadros
    bpy.app.handlers.frame_change_pre.clear()
    for o in CT:
        T_ = textos[o.name]; L_ = list(dict.fromkeys(T_)); print("CIFRAS", o.name, len(L_))
        for i, t in enumerate(L_):
            n = o if i == 0 else o.copy()
            if i: n.data = o.data.copy(); COL.objects.link(n)
            n.data.body = t
            v0 = J["vis"].get(o.name) if i else None; J["vis"][n.name] = [int(x == t) for x in T_]
            if n not in VI: VI.append(n)
    if NAT: J["naturaleza"] = NAT
    json.dump(J, open(f"{OUT}/{NOM}.json", "w"))
    # propiedades que lee el dibujante
    for i, o in enumerate(VI): o["vis"] = o.name
    for o in sc.objects:
        if o.type in ("MESH", "FONT", "CURVE"):
            if not o.visible_shadow: o["sinsombra"] = 1
            if not o.visible_camera: o["sincam"] = 1
    for o in TELA:      # la tela se dibuja con sus puntos ya calculados; aquí queda un triángulo con su material
        me = bpy.data.meshes.new("tela_m"); me.from_pydata([(0, 0, 0), (0, 0, .001), (.001, 0, 0)], [], [(0, 1, 2)]); [me.materials.append(m) for m in o.data.materials]; o.modifiers.clear(); o.data = me; o["tela"] = o.name
    # mallas: aplicar lo que no sea esqueleto, UV de caja y materiales simples
    sc.frame_set(F0); dg = bpy.context.evaluated_depsgraph_get(); cache = {}
    for o in list(sc.objects):
        if o.type not in ("MESH", "FONT", "CURVE"): continue
        if o.hide_render and o not in VI:      # nunca se ve en la toma: fuera (si lleva algo encima, queda un punto vacío en su sitio)
            if o.children:
                n = bpy.data.objects.new(o.name + "_v", None); COL.objects.link(n); n.parent = o.parent; n.matrix_parent_inverse = o.matrix_parent_inverse.copy(); n.matrix_basis = o.matrix_basis.copy()
                if o.animation_data and o.animation_data.action: n.animation_data_create(); n.animation_data.action = o.animation_data.action; n.animation_data.action_slot = o.animation_data.action_slot
                for h_ in list(o.children): W_ = h_.matrix_parent_inverse.copy(); h_.parent = n; h_.matrix_parent_inverse = W_
            bpy.data.objects.remove(o); continue
        piel = any(q.type == "ARMATURE" for q in o.modifiers); mats = [s.material for s in o.material_slots]
        if piel:
            [o.modifiers.remove(q) for q in list(o.modifiers) if q.type != "ARMATURE"]; o.data = o.data.copy()
        elif o.type != "MESH":
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); n = bpy.data.objects.new(o.name + "_m", me); COL.objects.link(n); n.parent = o.parent; n.matrix_parent_inverse = o.matrix_parent_inverse.copy(); n.matrix_basis = o.matrix_basis.copy()
            if o.animation_data and o.animation_data.action: n.animation_data_create(); n.animation_data.action = o.animation_data.action; n.animation_data.action_slot = o.animation_data.action_slot
            for k in ("vis", "sinsombra", "sincam"):
                if k in o: n[k] = o[k]
            for h_ in list(o.children): W_ = h_.matrix_parent_inverse.copy(); h_.parent = n; h_.matrix_parent_inverse = W_
            if o in VI: VI[VI.index(o)] = n
            bpy.data.objects.remove(o); o = n
        elif not o.data.shape_keys: me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)) if o.modifiers else o.data.copy(); o.modifiers.clear(); o.data = me
        else: o.data = o.data.copy()
        me = o.data; r = [material(m) for m in mats if m]
        if len(me.materials) == 0 and r: me.materials.append(None)
        for i, (N, _, _) in enumerate(r): o.material_slots[i].link = "DATA"; me.materials[i] = N
        tams = np.array([t for _, t, _ in r] or [0.]); vc = any(v for _, _, v in r)
        if not vc: [me.color_attributes.remove(a) for a in list(me.color_attributes)]
        elif "Col" in me.color_attributes: me.color_attributes.active_color = me.color_attributes["Col"]
        if tams.max() > 0 or not any(json.loads(N.get("tv", "{}")).get("uv") for N, _, _ in r): [me.uv_layers.remove(u) for u in list(me.uv_layers)]
        if tams.max() > 0:
            nl = len(me.loops); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); li = np.empty(nl, np.int32); me.loops.foreach_get("vertex_index", li); np_ = len(me.polygons); no = np.empty(np_ * 3, np.float32); me.polygons.foreach_get("normal", no); no = no.reshape(-1, 3); lt = np.empty(np_, np.int32); me.polygons.foreach_get("loop_total", lt); mi = np.empty(np_, np.int32); me.polygons.foreach_get("material_index", mi)
            P = co[li]; N_ = np.repeat(no, lt, 0); T = np.repeat(tams[np.minimum(mi, len(tams) - 1)], lt); T = np.where(T > 0, T, 1)[:, None]; e = np.abs(N_).argmax(1); uv = np.where((e == 0)[:, None], P[:, [1, 2]], np.where((e == 1)[:, None], P[:, [0, 2]], P[:, [1, 0]])) / T; me.uv_layers.new(name="UV").data.foreach_set("uv", uv.astype(np.float32).ravel())
    for o in LU: bpy.data.objects.remove(o)
    bpy.data.objects.remove(CAM); bpy.data.objects.remove(bpy.data.objects["arm0"])
    [setattr(o, "hide_render", False) for o in sc.objects]
    for o in VI:
        if o.animation_data and o.animation_data.action:      # solo se quita la visibilidad: el movimiento se queda
            o.animation_data.action = o.animation_data.action.copy()
            for ly in o.animation_data.action.layers:
                for st in ly.strips:
                    for cb in st.channelbags: [cb.fcurves.remove(fc) for fc in list(cb.fcurves) if fc.data_path == "hide_render"]
    sc.frame_start, sc.frame_end = F0, F1 + 1; print("OBJETOS", len(sc.objects), "TRIANGULOS", sum(len(p.vertices) - 2 for o in sc.objects if o.type == "MESH" for p in o.data.polygons)); print("RAROS", RARO)
    sc.frame_set(F0)      # la pose de base sale de este cuadro; si no, Blender usa el 0 y un parpadeo antes de la toma deja los párpados escondidos
    bpy.ops.export_scene.gltf(filepath=f"{OUT}/{NOM}.glb", export_format="GLB", export_yup=True, export_apply=False, export_animations=True, export_animation_mode="SCENE", export_force_sampling=True, export_anim_slide_to_zero=True, export_frame_range=True, export_vertex_color="ACTIVE", export_tangents=False, export_lights=False, export_extras=True, export_cameras=False, export_image_format="AUTO", export_optimize_animation_size=True, export_current_frame=True, export_morph_normal=False)
    print("EXPORTADO", NOM)
except Exception: traceback.print_exc(); print("ERROR EXPORTAR")
sys.stdout.flush(); os._exit(0)
