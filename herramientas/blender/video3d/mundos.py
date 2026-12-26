"""MUNDOS Y ATMÓSFERA (el autor, 25 dic 2026: «los fondos, los escenarios son importantes»). Código propio.
Lugares:  paisaje("campo"|"bosque"|"desierto")   calle_lluvia()
Piezas:   casa_campo cerca mesa_roca surcos puesto neon guirnalda siluetas
Aire:     bruma (lo lejano se pierde)  haz (luz que se ve)  mojado (charcos que reflejan)  lluvia
bruma() y mojado() cambian los materiales que YA existen: se llaman al final, cuando todo el lugar está puesto."""
from sitios import *
from fondos import arboleda
from sitios import _g
import motor as _M
# ───────── aire y luz
def bruma(col=(.55, .66, .80), desde=25, hasta=320, fuerza=.75):
    """distancia real: cada material se acerca al color del aire según lo lejos que está de la cámara. Las personas (cerca) no cambian"""
    for m in bpy.data.materials:
        nt = m.node_tree
        if not nt or m.get("bruma") or m.name.startswith(("haz", "lluvia")): continue
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None or not out.inputs[0].links: continue
        orig = out.inputs[0].links[0].from_socket; N = nt.nodes.new; cd_ = N("ShaderNodeCameraData"); mr = N("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
        for k, v in (("From Min", desde), ("From Max", hasta), ("To Min", 0), ("To Max", fuerza)): mr.inputs[k].default_value = v
        em = N("ShaderNodeEmission"); em.inputs[0].default_value = (*col, 1); mx = N("ShaderNodeMixShader")
        nt.links.new(cd_.outputs["View Distance"], mr.inputs["Value"]); nt.links.new(mr.outputs[0], mx.inputs[0]); nt.links.new(orig, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0]); m["bruma"] = 1
def mojado(nombres=("asfalto", "acera", "adoquin"), charcos=.5, escala=.55):
    """piso mojado: charcos lisos que reflejan los letreros y zonas ásperas entre ellos. charcos de 0 (húmedo) a 1 (inundado)"""
    for n in nombres:
        m = bpy.data.materials.get(n)
        if not m or m.get("mojado"): continue
        nt = m.node_tree; b = nt.nodes["Principled BSDF"]; N = nt.nodes.new; L = nt.links; tc = N("ShaderNodeNewGeometry"); z = N("ShaderNodeTexNoise"); z.inputs["Scale"].default_value = escala; z.inputs["Detail"].default_value = 4; z.inputs["Roughness"].default_value = .55; L.new(tc.outputs["Position"], z.inputs["Vector"])
        mk = N("ShaderNodeMapRange"); c = .62 - .30 * charcos; mk.interpolation_type = "SMOOTHSTEP"; mk.inputs["From Min"].default_value = c - .05; mk.inputs["From Max"].default_value = c + .05; L.new(z.outputs[0], mk.inputs["Value"])
        def cambia(ent, a, v):      # a = valor seco; en el charco vale v
            s = b.inputs[ent]; q = N("ShaderNodeMix"); q.data_type = "FLOAT"; L.new(mk.outputs[0], q.inputs[0])
            if s.links:
                f = N("ShaderNodeMath"); f.operation = "MULTIPLY"; f.inputs[1].default_value = a; L.new(s.links[0].from_socket, f.inputs[0]); L.new(f.outputs[0], q.inputs[2])
            else: q.inputs[2].default_value = s.default_value * a
            q.inputs[3].default_value = v; L.new(q.outputs[0], s)
        cambia("Roughness", .62, .035); bc = b.inputs["Base Color"]
        if bc.links:
            o = N("ShaderNodeMix"); o.data_type = "RGBA"; o.blend_type = "MULTIPLY"; o.inputs[0].default_value = 1; f = N("ShaderNodeMapRange"); f.inputs["To Min"].default_value = .62; f.inputs["To Max"].default_value = .30; L.new(mk.outputs[0], f.inputs["Value"]); L.new(bc.links[0].from_socket, o.inputs[6]); L.new(f.outputs[0], o.inputs[7]); L.new(o.outputs[2], bc)
        for bp in [q for q in nt.nodes if q.type == "BUMP"]: f = N("ShaderNodeMapRange"); f.inputs["To Min"].default_value = bp.inputs["Strength"].default_value; f.inputs["To Max"].default_value = .015; L.new(mk.outputs[0], f.inputs["Value"]); L.new(f.outputs[0], bp.inputs["Strength"])
        m["mojado"] = 1
def haz(p, hacia, r0=.10, r1=1.1, col=(1, .76, .45), fuerza=.5):
    """luz que se ve en el aire: cono suave desde p (la lámpara) hasta hacia (el piso). fuerza .2 discreto, 1 muy marcado"""
    p, q = V(p), V(hacia); L = (q - p).length; n = 40; k = 14; vv, cc, ff = [], [], []
    for j in range(k + 1):
        u = j / k; r = r0 + (r1 - r0) * u
        for i in range(n): a = 2 * math.pi * i / n; vv.append((r * math.cos(a), r * math.sin(a), -L * u)); cc.append([(1 - u) ** 1.7 * min(1, u * 14 + .25)] * 3)
    ff = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(k) for i in range(n)]
    nm = "haz_%d_%d_%d_%d" % (*[int(x * 99) for x in col], int(fuerza * 100)); m = bpy.data.materials.get(nm)
    if not m:
        m = bpy.data.materials.new(nm); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; ln = nt.links.new; out = N("ShaderNodeOutputMaterial"); em = N("ShaderNodeEmission"); em.inputs[0].default_value = (*col, 1); em.inputs[1].default_value = 1; tr = N("ShaderNodeBsdfTransparent"); mx = N("ShaderNodeMixShader"); vc = N("ShaderNodeVertexColor"); vc.layer_name = "Col"; lw = N("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5
        inv = N("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1; ln(lw.outputs["Facing"], inv.inputs[1]); po = N("ShaderNodeMath"); po.operation = "POWER"; po.inputs[1].default_value = 2.2; ln(inv.outputs[0], po.inputs[0]); a = N("ShaderNodeMath"); a.operation = "MULTIPLY"; ln(po.outputs[0], a.inputs[0]); ln(vc.outputs[0], a.inputs[1]); f = N("ShaderNodeMath"); f.operation = "MULTIPLY"; f.inputs[1].default_value = fuerza * .55; ln(a.outputs[0], f.inputs[0]); ln(f.outputs[0], mx.inputs[0]); ln(tr.outputs[0], mx.inputs[1]); ln(em.outputs[0], mx.inputs[2]); ln(mx.outputs[0], out.inputs[0])
        try: m.surface_render_method = "BLENDED"; m.use_transparency_overlap = True
        except Exception: pass
    o = _M.masa("haz", np.array(vv), np.array(ff), np.array(cc), m); o.data.polygons.foreach_set("use_smooth", [True] * len(ff)); o.location = p; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (p - q).to_track_quat("Z", "Y"); o.visible_shadow = False; return o
def lluvia(centro=(0, 0), ancho=9, fondo=9, dur=10., vel=9., n=70, viento=.6):
    """lluvia fina. Devuelve fn(s, fr, clave): llámala en `extra`. centro = cerca de lo que mira la cámara; dur = lo que dura la toma"""
    r = np.random.default_rng(3); H = 6 + vel * dur; q = int(n * H); x, y, z = centro[0] + r.uniform(-ancho / 2, ancho / 2, q), centro[1] + r.uniform(-fondo / 2, fondo / 2, q), r.uniform(0, H, q); l = r.uniform(.22, .42, q); w = .0024; d = viento / vel
    P = np.stack([np.c_[x - w, y, z], np.c_[x + w, y, z], np.c_[x + w + l * d, y, z + l], np.c_[x - w + l * d, y, z + l]], 1).reshape(-1, 3)
    m = mat("lluvia", (.62, .74, 1.0), .3, emi=.8, alfa=.34)
    try: m.surface_render_method = "BLENDED"
    except Exception: pass
    o = _M.masa("lluvia", P, np.arange(q * 4).reshape(q, 4), np.ones((q * 4, 3)), m); o.visible_shadow = False; t = [None]
    def fn(s, fr, clave):
        if t[0] is None or s < t[0]: t[0] = s
        poner_l(o, fr, clave, (-viento * (s - t[0]), 0, -vel * (s - t[0])))
    return fn
def poner_l(o, fr, clave, loc): o.location = loc; clave and o.keyframe_insert("location", frame=fr)
# ───────── noche de ciudad
def neon(t, loc, col=(1, .12, .10), tam=.42, vertical=False, luz=60, tablero=True, borde=True):
    """letrero encendido (mira a −Y) que además pinta de color lo que tiene cerca. vertical=True: una letra debajo de otra"""
    me = mat("neon%d_%d_%d" % tuple(int(c * 99) for c in col), col, .4, emi=2.4); x, y, z = loc; L = list(t) if vertical else [t]; al = tam * 1.12; W = tam * 1.25 if vertical else tam * .74 * len(t) + tam * .6; Hh = al * len(L) + tam * .35; q = []
    if tablero: q.append(caja((x, y, z), (W, .10, Hh), mat("neon_tabla", (.035, .03, .045), .5), bisel=.03))
    if borde:
        for s in (-1, 1): q += [caja((x + s * (W / 2 - .05), y - .065, z), (.022, .022, Hh - .08), me, bisel=.008), caja((x, y - .065, z + s * (Hh / 2 - .05)), (W - .08, .022, .022), me, bisel=.008)]
    for i, c in enumerate(L): q.append(texto(c, tam, (x, y - .075, z + (len(L) - 1) * al / 2 - i * al), me, 0, None, extr=.012))
    if luz: luz_punto((x, y - .75, z), luz, .30, col)
    return q
def guirnalda(a, b, n=9, cae_=.5, cols=((1, .30, .10), (1, .66, .20)), r=.075, luz=16):
    """cable con farolillos encendidos entre dos puntos"""
    a, b = V(a), V(b); c = bpy.data.curves.new("guir", "CURVE"); c.dimensions = "3D"; c.bevel_depth = .007; s = c.splines.new("POLY"); s.points.add(24); f = lambda u: a.lerp(b, u) + V((0, 0, -cae_ * 4 * u * (1 - u)))
    for i in range(25): s.points[i].co = (*f(i / 24), 1)
    c.materials.append(NEG); _M.COL.objects.link(bpy.data.objects.new("guir", c))
    for i in range(n): p = f((i + .5) / n); k = cols[i % len(cols)]; o = cil(p - V((0, 0, r * 1.1)), r, r * 1.7, mat("faroli%d" % (i % len(cols)), k, .5, emi=2.6), n=16); o.modifiers[0].width = r * .5; o.modifiers[0].segments = 4
    for u in (.25, .75): luz_punto(f(u) - V((0, .1, .35)), luz, .2, cols[0])
def siluetas(x, y, z=0., n=3, ancho=1.6, alto=1.2):
    """gente oscura dentro de un local iluminado: el fondo tiene vida sin animar personas"""
    r = np.random.default_rng(int(abs(x) * 10) + n); m = mat("silueta", (.018, .012, .012), .9); bm = _M.Masa()
    for i in range(n):
        c = x - ancho / 2 + ancho * (i + .5) / n + float(r.uniform(-.12, .12)); h = z + alto * float(r.uniform(.84, 1.04)); g = float(r.uniform(-.03, .03)); esfera(bm, (c + g, y, h), (.115, .04, .13), 3); tubo(bm, (c, y, h - .10), (c, y, h - .24), .04); esfera(bm, (c, y, h - .30), (.215, .045, .085), 3); [esfera(bm, (c, y, h - .34 - .028 * j), (.185 - .0025 * j, .045, .09), 3) for j in range(30)]; k = 1 if r.random() < .5 else -1; tubo(bm, (c + k * .20, y, h - .32), (c + k * .27, y, h - .58), .038); tubo(bm, (c + k * .27, y, h - .58), (c + k * .12, y, h - (.42 if r.random() < .5 else .80)), .032)
    me = bm.malla("silu"); me.materials.append(m); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("silu", me); _M.COL.objects.link(o); return o
def puesto(x, y, col=(.90, .52, .05), g=0., cajas=((0, 0), (.58, 0), (.29, .02), (-.62, 0))):
    """cajas de madera llenas de fruta, apiladas en la acera"""
    ma = mtex("madera", "madera", (1.5, 1.05, .75)); fr = mat("fruta%d" % int(col[1] * 99), col, .45, bump=.2, esc=160); r = np.random.default_rng(int(abs(x) * 10)); q = []
    for i, (dx, dy) in enumerate(cajas):
        zb = .30 if i == 2 else 0
        for zz in (.05, .14, .23): q += [caja((dx, dy + s * .19, zb + zz), (.52, .014, .068), ma, bisel=.004) for s in (-1, 1)] + [caja((dx + s * .255, dy, zb + zz), (.014, .38, .068), ma, bisel=.004) for s in (-1, 1)]
        q += [caja((dx + a * .245, dy + b * .18, zb + .14), (.03, .03, .28), ma, bisel=.004) for a in (-1, 1) for b in (-1, 1)] + [caja((dx, dy, zb + .02), (.5, .37, .015), ma, bisel=0)]
        if not (i == 0 or i == 1) or len(cajas) < 3 or zb:
            bm = _M.Masa(); [esfera(bm, (dx + a * .088 + float(r.uniform(-.01, .01)), dy + b * .086 + float(r.uniform(-.01, .01)), zb + .25 + float(r.uniform(0, .035)) - .018 * (a * a + b * b) * .3), .048, 2) for a in np.arange(-2.4, 2.5, .97) for b in (-1.6, -.55, .55, 1.6)]; me = bm.malla("fruta"); me.materials.append(fr); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("fruta", me); _M.COL.objects.link(o); q.append(o)
    return _g(q, (x, y, 0), g, "puesto")
def _noche():
    """ventanas que se prenden al azar y vitrinas cálidas (se crean antes que centro() para que use estas)"""
    mat("vitrina", (1, .50, .17), .10, emi=.80)
    for i, c in enumerate(((.34, .13, .08), (.46, .36, .26), (.22, .24, .27), (.40, .22, .14), (.52, .47, .40))):
        for nom, w, h, mo in (("cfach%d", 1.5, 3.1, .47), ("ctorre%dn", 2.2, 3.2, .62)):
            m = ventanas(nom % i, tuple(x * .30 for x in c), (.012, .018, .035), w, h, .6, 0, mo); nt = m.node_tree; br = next(q for q in nt.nodes if q.type == "TEX_BRICK"); br.inputs["Color2"].default_value = (1, .40, .10, 1); br.inputs["Bias"].default_value = -.25; b = nt.nodes["Principled BSDF"]; f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY_ADD"; f.inputs[1].default_value = -.50; f.inputs[2].default_value = .50; nt.links.new(br.outputs["Fac"], f.inputs[0]); nt.links.new(br.outputs["Color"], b.inputs["Emission Color"]); nt.links.new(f.outputs[0], b.inputs["Emission Strength"])
def escaparate(x, y, w, k=0, z0=.50, z1=2.78):
    """interior de una vitrina encendida: repisas con cosas de colores, lámparas y a veces gente (la fachada mira a −Y)"""
    r = np.random.default_rng(90 + k); ma = mat("repisa", (.10, .045, .02), .7); Q = []; P_ = [mat("cosa%d" % i, c, .4) for i, c in enumerate(((.45, .05, .03), (.03, .22, .20), (.55, .30, .04), (.05, .09, .25), (.30, .22, .12), (.16, .03, .14)))]; tipo = k % 3
    for zz in ((1.62, 2.10) if tipo else (1.15, 1.62, 2.10)):
        Q.append(caja((x, y + .035, zz), (w - .08, .05, .035), ma, bisel=0)); u = x - w / 2 + .10
        while u < x + w / 2 - .12:
            a = float(r.uniform(.045, .13)); h = float(r.uniform(.12, .36)); p = P_[r.integers(6)]
            if r.random() < .86: Q.append(caja((u + a / 2, y + .03, zz + .018 + h / 2), (a * .92, .04, h), p, bisel=.004) if tipo != 1 else cil((u + a / 2, y + .03, zz + .018 + h / 2), a * .40, h, p, r2=a * .22, n=14, bisel=False))
            u += a + (0 if tipo != 1 else .03)
    for q in (-.3, .3): Q += [cil((x + q * w, y + .02, z1 - .16), .10, .10, ma, r2=.03, n=18, bisel=False), cil((x + q * w, y + .02, z1 - .225), .085, .02, mat("bombi_e", (1, .80, .48), .4, emi=3.2), n=18, bisel=False)]
    Q.append(caja((x, y + .025, .78), (w - .3, .05, .56), ma, bisel=.01)); junta(Q, "escaparate")
    if tipo or r.random() < .4: siluetas(x, y - .02, .45, int(r.integers(1, 3)), w * .7, 1.32)
def calle_lluvia(letreros=("CAFÉ", "LIBROS", "HOTEL"), charcos=.55, xmin=-24, xmax=30, libre=((-5, 6),), dur=10., cae_lluvia=True):
    """calle de ciudad de noche después de llover: escaparates con gente, letreros encendidos, farolillos, haces de luz y piso que refleja.
    Actúas en la acera (y −1…2.4) o en la calle (y −1.5…−8). Devuelve fn(s, fr, clave) de la lluvia: llámala en `extra`"""
    _noche(); c = centro("ciudad_noche", noche=True, xmin=xmin, xmax=xmax, libre=libre, brillo=.9); C = ((1, .10, .10), (.10, .75, .80), (1, .42, .08), (.75, .14, .85))
    for i, t in enumerate(letreros): neon(t, (-6.6 + i * 6.4, 2.35 if i % 2 else 2.62, 4.9 + .5 * (i % 2)), C[i % 4], .46, vertical=bool(i % 2), luz=95)
    r = np.random.default_rng(11); x = xmin - 4; j = 0      # los mismos anchos que usa centro(): cada vitrina recibe su interior
    while x < xmax + 4:
        w = float(r.uniform(6.5, 9.5)); r.uniform(13, 26); m = max(1, int(w / 3.6)); dx = w / m
        for i in range(m): cx = x + dx * (i + .5); abs(cx) < 22 and escaparate(cx, 3.0, dx - .7, j + i)
        j += 1; x += w
    guirnalda((-10, 2.3, 4.6), (1.5, -7.2, 5.4), 13, .8); guirnalda((1.5, 2.3, 4.7), (13, -7.2, 5.4), 13, .8)
    for a, b in libre: puesto(b + .9, 2.25); puesto(a - 1.0, 2.2, (.60, .07, .04))
    for x in range(int(xmin) + 4, int(xmax), 13): haz((x + 6, -8.75, 4.95), (x + 6, -8.4, -.1), .12, 1.9, (1, .70, .40), .55); (not any(a - .6 < x < b + .6 for a, b in libre)) and haz((x, -2.0, 4.95), (x, -1.8, 0), .12, 1.9, (1, .70, .40), .55)
    luz_area((-4, -7, 5.5), (0, -1, 1), 95, 3, (.45, .58, 1)); [luz_area((x, 1.9, 2.3), (x, -1.5, 0), 26, 2.4, (1, .62, .28)) for x in (-6, 0, 6)]; mojado(charcos=charcos); bruma((.018, .028, .085), 14, 120, .85)
    P_ = sorted((o for o in _M.COL.objects if o.type == "LIGHT" and o.data.type == "POINT"), key=lambda o: (o.data.energy < 300, abs(o.location.x) + abs(o.location.y)))      # solo las 2 farolas más cercanas hacen sombra: con más se llena la memoria de sombras y se dibuja lento
    for i, o in enumerate(P_): o.data.use_shadow = i < 2
    return lluvia((0, -2), 11, 9, dur) if cae_lluvia else (lambda s, fr, clave: None)
# ───────── campo abierto
PAL = {"campo": dict(suelo=((.105, .195, .030), (.16, .27, .035), (.075, .165, .028), (.24, .26, .045), (.36, .26, .07), (.12, .22, .03), (.20, .12, .055)), seto=(.055, .125, .028), aire=(.55, .68, .86), hierba=(.17, .30, .05), monte=26),
       "bosque": dict(suelo=((.085, .155, .028), (.11, .18, .035), (.07, .135, .026)), seto=(.045, .105, .025), aire=(.50, .62, .66), hierba=(.13, .23, .045), monte=40),
       "desierto": dict(suelo=((.50, .23, .10), (.55, .27, .12), (.46, .20, .085)), seto=(.20, .19, .09), aire=(.86, .52, .36), hierba=(.40, .30, .12), monte=10)}
def _alto(x, y, monte, sem=0):
    d = np.hypot(x, y); s = lambda a, b: np.clip((d - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((d - a) / (b - a), 0, 1)); q = np.sin(x * .021 + 1.3 + sem) * np.cos(y * .026 - .7) + .5 * np.sin(x * .047 - y * .039 + 2.1 + sem); g = .55 + .30 * np.sin(np.arctan2(y, x) * 3 + 1.1 + sem) + .18 * np.sin(np.arctan2(y, x) * 7 + sem)
    return s(16, 90) * 2.2 * q + s(95, 330) * monte * np.maximum(.12, g) + s(300, 620) * monte * 1.1 * np.maximum(.2, 1 - g)
_TPL = {}
def _plantilla(tipo, k, b):
    """árbol o arbusto con hojas de verdad, dibujado una vez y repetido muchas (casi no pesa)"""
    c = (tipo, k, tuple(round(float(q), 3) for q in b))
    if c not in _TPL:
        r = np.random.default_rng(k * 7 + 3); antes = set(_M.COL.objects)
        if tipo == "arbol":
            B = [((float(r.uniform(-1.15, 1.15)), float(r.uniform(-1.15, 1.15)), 2.9 + float(r.uniform(-.55, 1.75))), float(r.uniform(.60, .98))) for _ in range(15)]; tronco("t", [((0, 0, -.3), .24), ((.05, 0, 1.2), .16), ((-.05, 0, 2.7), .12)], vox=.05); [tronco("t", [((0, 0, 1.7), .08), ((a, d, 3.1), .035)], vox=.05) for a, d in ((.8, .3), (-.75, -.2), (.1, -.8))]
        else: B = [((float(r.uniform(-.6, .6)), float(r.uniform(-.45, .45)), .42 + float(r.uniform(-.1, .35))), float(r.uniform(.34, .55))) for _ in range(7)]
        copa("h", B, 430 if tipo == "arbol" else 1000, .20 if tipo == "arbol" else .13, b, False); bm = _M.Masa(); [bm.bola(q, np.full(3, e * .82), 2) for q, e in B]; me = bm.malla("rell"); me.materials.append(mat("rell_%s" % str(c[2]), tuple(float(q) * .42 for q in b), 1)); _M.COL.objects.link(bpy.data.objects.new("rell", me)); nue = [o for o in _M.COL.objects if o not in antes]; _TPL[c] = [o.data for o in nue]; [bpy.data.objects.remove(o) for o in nue]
    return _TPL[c]
def _planta_varios(tipo, x, y, z, e, b):
    r = np.random.default_rng(len(x))
    for a, d, c, q in zip(x, y, z, e):
        g = float(r.uniform(0, 6.28)); t = float(r.uniform(.88, 1.18))
        for me in _plantilla(tipo, int(r.integers(4)), b): o = bpy.data.objects.new(tipo, me); _M.COL.objects.link(o); o.location = (a, d, c); o.rotation_euler.z = g; o.scale = (q, q, q * t)
def hierba(radio=17, n=150000, alto=.11, col=(.13, .235, .045), libre=()):
    """pasto de verdad alrededor de (0,0) que se va perdiendo hacia afuera (sin borde visible desde el aire). libre=((x, y, r),): claros"""
    a = rng.uniform(0, 6.283, n); d = radio * np.abs(rng.normal(0, .46, n)) ** .8; x, y = d * np.cos(a), d * np.sin(a); s = np.ones(n, bool)
    for cx, cy, q in libre: s &= np.hypot(x - cx, y - cy) > q
    x, y = x[s], y[s]; m = len(x); P = np.c_[x, y, np.full(m, -.03)]; t = rng.uniform(0, 6.283, m); h = alto * rng.uniform(.4, 1.25, m) * np.clip(1.25 - d[s] / radio * .5, .35, 1); w = .006 + h * .035; inc = rng.normal(0, .35, (m, 2)) * h[:, None]; u = np.c_[np.cos(t), np.sin(t), np.zeros(m)] * w[:, None]; k = P + np.c_[inc, h]; me = P + np.c_[inc * .35, h * .55]; vv = np.stack([P - u, P + u, me + u * .75, k, me - u * .75], 1); C = verdes(m, col, .35)
    return _M.masa("pasto", vv.reshape(-1, 3), np.arange(m * 5).reshape(m, 5), np.stack([C * .55, C * .55, C * .95, C * 1.3, C * .95], 1).reshape(-1, 3), mat("pasto", (.1, .2, .05), .7, vcol=True))
def paisaje(tipo="campo", ciel=None, hacia=(-.75, -.66), sol=4.4, casa=True, bosque=None, flores_=True, libre=11, sem=0, niebla=True):
    """mundo abierto hasta el horizonte: parcelas con setos, colinas, arboledas, casa de piedra, cerca, flores. Plano a `libre` metros de (0,0).
    Aguanta la cámara a ras del suelo y también desde el aire (z 20 a 60): úsalo para pasar de la persona al paisaje entero.
    bosque=(y0, y1): franja de árboles altos detrás (persona pequeña delante = escala). Devuelve el cielo"""
    P = PAL[tipo]; r = np.random.default_rng(31 + sem); des = tipo == "desierto"; bosque = bosque if bosque is not None else ((13, 46) if tipo == "bosque" else None)
    ej = np.r_[-np.geomspace(700, 14, 120), np.linspace(-13, 13, 45), np.geomspace(14, 700, 120)]; X, Y = np.meshgrid(ej, ej); X, Y = X.ravel(), Y.ravel(); Z = _alto(X, Y, P["monte"], sem) - .02; n = len(ej); I = np.arange(n * (n - 1)).reshape(n - 1, n)[:, :-1].ravel(); F = np.c_[I, I + 1, I + n + 1, I + n]
    g = np.stack(np.meshgrid(np.arange(-9, 10), np.arange(-9, 10)), -1).reshape(-1, 2) * 46. + r.uniform(-15, 15, (361, 2)); g = g[np.hypot(g[:, 0], g[:, 1]) > 24]; g = np.r_[[(0., 0.)], g]; col = np.array(P["suelo"])[r.integers(0, len(P["suelo"]), len(g))]; col[0] = P["suelo"][0]
    def celda(x, y): d = np.hypot(x[:, None] - g[:, 0], y[:, None] - g[:, 1]); o = np.argpartition(d, 1, 1)[:, :2]; a = np.take_along_axis(d, o, 1); k = a.argmin(1); return o[np.arange(len(x)), k], np.abs(a[:, 0] - a[:, 1])
    ce, bo = celda(X, Y); ma = 1 + .10 * np.sin(X * .9 + Y * .31) * np.sin(Y * .7 - X * .2) + r.uniform(-.06, .06, len(X)); C = (col[ce] if not des else np.array(P["suelo"])[0] * (1 + .12 * np.sin(X * .05 + Y * .03))[:, None]) * ma[:, None]
    mt = mat("terreno_" + tipo, P["suelo"][0], .95, bump=.5, esc=9, vcol=True); o = _M.masa("terreno", np.c_[X, Y, Z], F, C, mt); an = r.uniform(0, math.pi, len(g)); an[0] = .3; fr = np.where(np.arange(len(g)) == 0, 0, r.choice((0, 1, 1), len(g)))[ce]; at = o.data.attributes.new("surco", "FLOAT", "POINT"); at.data.foreach_set("value", (X * np.cos(an[ce]) + Y * np.sin(an[ce])).astype(np.float32)); at = o.data.attributes.new("arado", "FLOAT", "POINT"); at.data.foreach_set("value", fr.astype(np.float32))
    if not des and not mt.get("surcos"):      # cada parcela, sembrada en su propia dirección
        nt = mt.node_tree; N = nt.nodes.new; ln = nt.links.new; b_ = nt.nodes["Principled BSDF"]; a1, a2 = N("ShaderNodeAttribute"), N("ShaderNodeAttribute"); a1.attribute_name = "surco"; a2.attribute_name = "arado"; sn = N("ShaderNodeMath"); sn.operation = "SINE"; mu = N("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 2.6; ln(a1.outputs["Fac"], mu.inputs[0]); ln(mu.outputs[0], sn.inputs[0]); m2 = N("ShaderNodeMath"); m2.operation = "MULTIPLY"; ln(sn.outputs[0], m2.inputs[0]); ln(a2.outputs["Fac"], m2.inputs[1]); mr = N("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -1; mr.inputs["To Min"].default_value = .62; mr.inputs["To Max"].default_value = 1.38; ln(m2.outputs[0], mr.inputs["Value"]); vm = N("ShaderNodeVectorMath"); vm.operation = "SCALE"; ln(b_.inputs["Base Color"].links[0].from_socket, vm.inputs[0]); ln(mr.outputs[0], vm.inputs["Scale"]); ln(vm.outputs[0], b_.inputs["Base Color"]); mt["surcos"] = 1
    o.data.polygons.foreach_set("use_smooth", [True] * len(F)); alt = lambda x, y: _alto(np.asarray(x, float), np.asarray(y, float), P["monte"], sem); aire = np.array(P["aire"]) * .6
    if not des:      # setos en los bordes de las parcelas y árboles sueltos
        x, y = r.uniform(-1, 1, (2, 150000)); x, y = 380 * np.sign(x) * np.abs(x) ** 1.35, 380 * np.sign(y) * np.abs(y) ** 1.35; _c, b = celda(x, y); d = np.hypot(x, y); s = (b < .95) & (d > 15) & (np.hypot(x + 7.5, y - 13.5) > 8); x, y, d = x[s][:9000], y[s][:9000], d[s][:9000]
        for a, b_, sb in ((0, 70, 2), (70, 999, 1)):
            q = (d >= a) & (d < b_)
            if q.any() and sb > 1: _planta_varios("arbusto", x[q][:420], y[q][:420], alt(x[q], y[q])[:420] - .1, r.uniform(1.1, 1.7, q.sum())[:420], tuple(np.array(P["seto"]) * 1.7))
            elif q.any(): arboleda("setos", np.c_[x[q], y[q], alt(x[q], y[q]) - .35], r.uniform(.75, 1.35, q.sum()) * (1 if sb > 1 else 1.7), P["seto"], aire, 0, sb, (.25, .8))
        x, y = r.uniform(-300, 300, (2, 420)); d = np.hypot(x, y); s = d > 34; x, y, d = x[s], y[s], d[s]
        for a, b_, sb in ((0, 110, 2), (110, 999, 1)): q = (d >= a) & (d < b_); q.any() and (_planta_varios("arbol", x[q], y[q], alt(x[q], y[q]), r.uniform(1.1, 2.1, q.sum()), tuple(np.array(P["seto"]) * 1.7)) if sb > 1 else arboleda("sueltos", np.c_[x[q], y[q], alt(x[q], y[q]) - .2], r.uniform(2., 3.6, q.sum()), np.array(P["seto"]) * 1.35, aire, 0, sb))
        hierba(col=tuple(np.array(P["suelo"][0]) * 1.25))
    if bosque:
        y0, y1 = bosque; m = 190; x, y = r.uniform(-60, 60, m), y0 + (y1 - y0) * r.random(m) ** 1.4; _planta_varios("arbol", x, y, alt(x, y), r.uniform(1.7, 2.6, m), tuple(np.array(P["seto"]) * 1.7)); copa("matorral", [((a, y0 - 1.2 + float(r.uniform(-.5, .5)), .45), (1.0, .7, .7)) for a in np.arange(-24, 24, 1.3) if abs(a) > 1.2], 300, .15, (.10, .20, .045))
    if des:
        for i, (a, d, R_, H) in enumerate(((62, 150, 34, 34), (84, 210, 60, 46), (104, 170, 30, 40), (126, 190, 52, 36), (40, 230, 60, 50), (148, 240, 70, 44), (-70, 200, 60, 40), (-115, 220, 60, 44), (10, 260, 70, 46), (180, 270, 80, 50))): mesa_roca(d * math.cos(R(a)), d * math.sin(R(a)), R_, H, i)
        x, y = r.uniform(-120, 120, (2, 700)); d = np.hypot(x, y); s = (d > 9) & ((np.abs(y) > 3.6)); x, y = x[s], y[s]; bm = _M.Masa(); [bm.bola((a, b, c), np.array((e, e * .8, e * .55)) * 1., 1) for a, b, c, e in zip(x, y, alt(x, y), r.uniform(.08, .42, len(x)) * (1 + .010 * np.hypot(x, y)))]; me = bm.malla("piedras"); me.materials.append(mtex("roca_d", "roca", (1.9, .95, .55))); _M.COL.objects.link(bpy.data.objects.new("piedras", me))
        x, y = r.uniform(-90, 90, (2, 260)); s = (np.hypot(x, y) > 10) & (np.abs(y) > 3.6); x, y = x[s], y[s]; m = 26; Q = np.repeat(np.c_[x, y, alt(x, y) + .06], m, 0); u = r.normal(0, 1, (len(Q), 3)); u[:, 2] = np.abs(u[:, 2]) + .5; u /= np.linalg.norm(u, axis=1, keepdims=True); nube("matas", Q + u * r.uniform(.05, .34, (len(Q), 1)), u, r.uniform(.10, .22, len(Q)), verdes(len(Q), (.26, .23, .10)), mat("hoja", (.1, .2, .05), .55, vcol=True), _M.HOJA)
    elif casa: casa_campo(-7.5, 13.5 if not bosque else 11, 9.5); cerca(4.2, 15, 7.4); [flores(a, b, y, 90) for a, b, y in ((-11.5, -8.6, 9.0), (-6.2, -3.2, 9.0), (4.6, 9.4, 6.7))] if flores_ else None
    ciel = ciel or ("atardecer_nubes" if des else "dia_nubes"); c = cielo(ciel, hacia, 1.05, sol, 24 if "atardecer" in ciel else 40)
    if niebla: bruma(tuple(float(q) for q in np.array(P["aire"]) * (.62 if not des else .58)), 40, 520, .72)
    return c
def casa_campo(x, y, w=8., d=5.5, h=3.3, puerta_=(.05, .16, .09)):
    """casa de piedra con tejado, chimenea, ventanas de cuadritos y puerta de color (la fachada mira a −Y)"""
    mu = mtex("piedra_casa", "ladrillo", (1.5, 1.55, 1.25), (.5, .42, .3)); te = mtex("tejas_c", "techo_tejas", (.80, .66, .58), (.2, .15, .12)); vi = mat("vidrio_c", (.05, .08, .12), .08, .1); Q = [caja((0, 0, h / 2), (w, d, h), mu, bisel=.02), caja((w * .33, .3, h + 2.1), (.75, .75, 2.4), mu, bisel=.03), caja((w * .33, .3, h + 3.32), (.9, .9, .12), BOR), cil((w * .33, .3, h + 3.55), .15, .42, mat("maceta", (.52, .22, .12), .8))]; yf = -d / 2
    t = obj("frontis", [(s * w / 2, b, z) for s in (-1, 1) for b, z in ((-d / 2, h), (d / 2, h), (0, h + 2.2))], [(0, 1, 2), (3, 5, 4)], mu); Q.append(t)
    for s in (-1, 1): q = obj("tejado", [(-w / 2 - .35, s * (d / 2 + .4), h - .32), (w / 2 + .35, s * (d / 2 + .4), h - .32), (w / 2 + .35, 0, h + 2.28), (-w / 2 - .35, 0, h + 2.28)], [(0, 1, 2, 3)], te); m = q.modifiers.new("s", "SOLIDIFY"); m.thickness = .16; m.offset = 0; Q.append(q)
    for vx in (-w * .34, w * .13, w * .36):
        Q += [caja((vx, yf - .01, 1.65), (1.16, .06, 1.36), vi, bisel=0), caja((vx, yf - .08, .92), (1.44, .26, .10), BOR), caja((vx, yf - .03, 2.44), (1.5, .14, .24), BOR)] + [caja((vx + a, yf - .05, 1.65), (.055, .05, 1.36), BLA, bisel=0) for a in (-.56, -.19, .19, .56)] + [caja((vx, yf - .05, 1.65 + a), (1.16, .05, .055), BLA, bisel=0) for a in (-.66, -.22, .22, .66)]
    Q += [caja((-w * .10, yf - .03, 1.06), (1.0, .10, 2.12), mat("puerta_c", puerta_, .45), bisel=.01), caja((-w * .10, yf - .03, 2.24), (1.4, .16, .24), BOR), caja((-w * .10, yf - .45, .06), (1.5, .9, .14), BOR)] + [caja((-w * .10 + a, yf - .09, 1.06), (.012, .02, 2.0), NEG, bisel=0) for a in (-.25, 0, .25)]
    return _g(Q, (x, y, 0), 0, "casa_campo")
def cerca(x0, x1, y, alto=1.05):
    """cerca de madera de campo"""
    ma = mtex("cerca_m", "madera", (.95, .82, .70)); r = np.random.default_rng(int(abs(x0) * 7)); return junta([caja((x, y, alto / 2), (.13, .13, alto), ma, rot=float(r.uniform(-.1, .1)), bisel=.02) for x in np.arange(x0, x1, 1.9)] + [caja(((a + 1.9 / 2), y - .08, z), (1.96, .045, .13), ma, bisel=.012) for a in np.arange(x0, x1 - 1.9, 1.9) for z in (.38, .68, .96)], "cerca")
def mesa_roca(cx, cy, R_, H, sem=0):
    """montaña plana del desierto con capas de color"""
    r = np.random.default_rng(50 + sem); n = 96; an = np.linspace(0, 2 * math.pi, n, False); f = r.uniform(0, 6.28, 6); w = 1 + .16 * np.sin(an * 2 + f[0]) + .10 * np.sin(an * 5 + f[1]) + .06 * np.sin(an * 11 + f[2]) + .035 * np.sin(an * 23 + f[3]); lv = [(0, 1.75), (.10, 1.45), (.24, 1.22), (.34, 1.10), (.36, 1.02), (.50, 1.0), (.52, 1.05), (.60, 1.03), (.62, .96), (.78, .94), (.80, .99), (.90, .97), (.93, .90), (1, .84), (1.0, .4), (1.02, .02)]; V_, C_ = [], []; pa = np.array([(.44, .17, .08), (.60, .28, .14), (.36, .13, .07), (.66, .36, .20), (.48, .20, .10)])
    for j, (z, k) in enumerate(lv): gr = 1 + .03 * np.sin(an * 41 + f[4] + j); V_.append(np.c_[cx + R_ * k * w * gr * np.cos(an), cy + R_ * k * w * gr * np.sin(an), np.full(n, z * H - 1.5) + .012 * H * np.sin(an * 7 + f[5] + j)]); C_.append(pa[(j + sem) % 5] * r.uniform(.86, 1.12, (n, 1)))
    F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(lv) - 1) for i in range(n)]; return _M.masa("mesa_roca", np.concatenate(V_), np.array(F), np.concatenate(C_), mat("roca_mesa", (.5, .2, .1), .95, bump=.9, esc=1.6, vcol=True))
def surcos(x0=-8, x1=8, y0=3, y1=11, paso=1.6, libre=lambda x, y: False):
    """arbolitos en filas que CRECEN: fn(k, fr, clave) con k de 0 (recién plantados) a 1 (árboles). El mismo lugar cuenta el paso del tiempo"""
    r = np.random.default_rng(8); tr = tronco("palo", [((0, 0, -.05), .035), ((.02, 0, .55), .022), ((0, .02, 1.0), .014)], vox=.014); ho = copa("copita_s", [((.0, 0, .95), .26), ((.16, .05, .75), .18), ((-.15, -.04, .82), .19), ((.02, .02, 1.2), .17)], 900, .105, (.12, .25, .05), False); ti = mtex("tierra_s", "tierra", (.75, .58, .45)); mo = cil((0, 0, .015), .30, .07, ti, r2=.16, n=20); L = []; mt, mh, mm = tr.data, ho.data, mo.data
    for o in (tr, ho, mo): _M.COL.objects.unlink(o)
    for x in np.arange(x0, x1, paso):
        for y in np.arange(y0, y1, paso):
            if libre(x, y): continue
            g = grupo("arbolito", (x + float(r.uniform(-.12, .12)), y + float(r.uniform(-.12, .12)), 0)); g.rotation_euler.z = float(r.uniform(0, 6)); L.append((g, float(r.uniform(.82, 1.2)))); m = bpy.data.objects.new("monton", mm); _M.COL.objects.link(m); m.location = g.location + V((0, 0, .015))
            for q in (mt, mh): o = bpy.data.objects.new("a", q); _M.COL.objects.link(o); o.parent = g
    def fn(k, fr, clave):
        for g, e in L:
            z = e * (.42 + 2.6 * lim(k)); g.scale = (z,) * 3
            if clave: g.keyframe_insert("scale", frame=fr)
    fn(0, 1, False); return fn
