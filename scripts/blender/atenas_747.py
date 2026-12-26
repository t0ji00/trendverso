"""Toma 3D de prueba para Trendverso: un jumbo de 4 motores rozando los tejados de una ciudad
mediterránea al atardecer (inspirado en el vuelo 411 de Atenas, 1978). Todo se construye con código:
cero modelos descargados, sin logos ni marcas.

Uso:
  blender -b -P scripts/blender/atenas_747.py -- <carpeta_salida> [--preview] [--frames 1,60,120]
Sale <carpeta_salida>/f_0001.png … (luego ffmpeg los une).
"""
import math
import random
import sys

import bpy  # noqa: E402  (bpy antes que bmesh)
import bmesh
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/atenas"
PREVIEW = "--preview" in argv
FRAMES = None
if "--frames" in argv:
    FRAMES = [int(x) for x in argv[argv.index("--frames") + 1].split(",")]
FPS = 24
SECONDS = 6
N = FPS * SECONDS
random.seed(411)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, N
sc.render.resolution_x, sc.render.resolution_y = (1080, 1920)
sc.render.resolution_percentage = 25 if PREVIEW else 100

if PREVIEW:
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.cycles.use_denoising = True
    sc.cycles.device = "CPU"
else:
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    for attr, val in (("taa_render_samples", 48), ("use_shadows", True), ("use_raytracing", True),
                      ("volumetric_tile_size", "4"), ("volumetric_samples", 48), ("volumetric_end", 900.0),
                      ("use_volumetric_shadows", True), ("shadow_ray_count", 2)):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
sc.render.use_motion_blur = True
try:
    sc.render.motion_blur_shutter = 0.5
except Exception:
    pass
vt = [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items]
sc.view_settings.view_transform = "AgX" if "AgX" in vt else "Filmic"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass


# ───────────────────────── materiales ─────────────────────────
def mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


M_FACHADAS = [mat(f"fachada{i}", c, 0.85) for i, c in enumerate(
    [(0.80, 0.76, 0.68), (0.86, 0.82, 0.74), (0.74, 0.68, 0.58), (0.90, 0.88, 0.83), (0.70, 0.62, 0.52)])]
M_BALCON = mat("balcon", (0.18, 0.16, 0.15), 0.7)
M_VENTANA = mat("ventana", (0.05, 0.05, 0.06), 0.15, emit=(1.0, 0.62, 0.28), strength=1.6)
M_SUELO = mat("suelo", (0.10, 0.09, 0.085), 0.95)
M_METAL = mat("antena", (0.08, 0.08, 0.08), 0.4, metal=0.9)
M_TANQUE = mat("tanque", (0.55, 0.55, 0.57), 0.35, metal=0.6)
M_AVION = mat("fuselaje", (0.88, 0.89, 0.91), 0.28, metal=0.15)
M_FRANJA = mat("franja", (0.04, 0.16, 0.45), 0.35)
M_PANZA = mat("panza", (0.55, 0.57, 0.60), 0.4, metal=0.3)
M_MOTOR = mat("motor", (0.62, 0.63, 0.66), 0.25, metal=0.8)
M_TOBERA = mat("tobera", (0.05, 0.05, 0.05), 0.5, emit=(1.0, 0.35, 0.10), strength=0.6)
M_LUZ_ROJA = mat("luz_roja", (0.2, 0, 0), 0.3, emit=(1, 0.05, 0.02), strength=40)
M_LUZ_BLANCA = mat("luz_blanca", (1, 1, 1), 0.3, emit=(1, 0.95, 0.9), strength=60)


def link(obj):
    sc.collection.objects.link(obj)
    return obj


def mesh_obj(name, bm, material=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    if material:
        o.data.materials.append(material)
    return o


def add_box(bm, cx, cy, z0, sx, sy, sz):
    """Caja con base en z0 (centro x,y)."""
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = z0 + (v.co.z + 0.5) * sz


# ───────────────────────── cielo y atmósfera ─────────────────────────
world = bpy.data.worlds.new("Atardecer")
sc.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
bg = wn.get("Background")
# Cielo de atardecer con degradado propio (horizonte naranja → violeta → azul profundo)
tc = wn.new("ShaderNodeTexCoord")
sep = wn.new("ShaderNodeSeparateXYZ")
ramp = wn.new("ShaderNodeValToRGB")
wl.new(tc.outputs["Generated"], sep.inputs[0])
wl.new(sep.outputs["Z"], ramp.inputs[0])
cr = ramp.color_ramp
cr.elements[0].position = 0.0
cr.elements[0].color = (1.0, 0.42, 0.12, 1)
cr.elements[1].position = 0.55
cr.elements[1].color = (0.05, 0.07, 0.22, 1)
e = cr.elements.new(0.12)
e.color = (0.98, 0.55, 0.30, 1)
e = cr.elements.new(0.25)
e.color = (0.55, 0.28, 0.45, 1)
wl.new(ramp.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 1.6
# Bruma cálida: un volumen grande sobre la ciudad (no en el mundo, para que el cielo siga viéndose)
M_BRUMA = bpy.data.materials.new("bruma")
M_BRUMA.use_nodes = True
mn = M_BRUMA.node_tree.nodes
for n in list(mn):
    if n.type != "OUTPUT_MATERIAL":
        mn.remove(n)
vol = mn.new("ShaderNodeVolumePrincipled")
vol.inputs["Color"].default_value = (1.0, 0.70, 0.48, 1)
vol.inputs["Density"].default_value = 0.0012
try:
    vol.inputs["Anisotropy"].default_value = 0.6
except Exception:
    pass
M_BRUMA.node_tree.links.new(vol.outputs[0], mn.get("Material Output").inputs["Volume"])
_bb = bmesh.new()
add_box(_bb, 0, 450, -1, 1400, 1100, 160)
_bo = mesh_obj("bruma", _bb, M_BRUMA)
_bo.visible_shadow = False

sun = bpy.data.lights.new("Sol", "SUN")
sun.energy = 6.0
sun.color = (1.0, 0.55, 0.28)
sun.angle = math.radians(1.2)
so = link(bpy.data.objects.new("Sol", sun))
so.rotation_euler = Euler((math.radians(80), 0, math.radians(200)), "XYZ")
fill = bpy.data.lights.new("Cielo", "SUN")
fill.energy = 0.35
fill.color = (0.45, 0.55, 1.0)
fo = link(bpy.data.objects.new("Cielo", fill))
fo.rotation_euler = Euler((math.radians(20), 0, math.radians(40)), "XYZ")

# ───────────────────────── ciudad ─────────────────────────
bm_suelo = bmesh.new()
add_box(bm_suelo, 0, 600, -1, 3000, 3000, 1)
mesh_obj("suelo", bm_suelo, M_SUELO)

bms = [bmesh.new() for _ in M_FACHADAS]
bm_balc = bmesh.new()
bm_win = bmesh.new()
bm_ant = bmesh.new()
bm_tank = bmesh.new()

CALLE_X = 9.0  # el avión sigue más o menos el eje de esta avenida
block = 24.0
for gx in range(-14, 15):
    for gy in range(-3, 60):
        bx, by = gx * block, gy * block
        if abs(bx - 0) < block * 0.6:  # avenida bajo la ruta
            continue
        for sub in range(2):
            w = random.uniform(9, 11)
            d = random.uniform(9, 11)
            cx = bx + (sub - 0.5) * 11.5
            cy = by + random.uniform(-1.5, 1.5)
            floors = random.choice([4, 5, 5, 6, 6, 7, 8])
            h = floors * 3.1
            k = random.randrange(len(bms))
            add_box(bms[k], cx, cy, 0, w, d, h)
            near = (by < 220 and abs(cx) < 120)
            # balcones corridos (franjas oscuras) en edificios cercanos
            if near:
                for f in range(1, floors):
                    add_box(bm_balc, cx, cy, f * 3.1 - 0.15, w + 1.2, d + 1.2, 0.18)
                # ventanas encendidas al azar
                for f in range(floors):
                    for side in (-1, 1):
                        if random.random() < 0.18:
                            add_box(bm_win, cx + random.uniform(-w / 3, w / 3), cy + side * (d / 2 + 0.02),
                                    f * 3.1 + 0.8, 1.4, 0.05, 1.5)
            # azotea: antenas de TV y calentadores solares
            if near or random.random() < 0.3:
                for _ in range(random.randint(1, 3)):
                    ax, ay = cx + random.uniform(-w / 2.5, w / 2.5), cy + random.uniform(-d / 2.5, d / 2.5)
                    ah = random.uniform(2.5, 5.0)
                    add_box(bm_ant, ax, ay, h, 0.07, 0.07, ah)
                    for j in range(random.randint(2, 4)):
                        add_box(bm_ant, ax, ay, h + ah - 0.3 - j * 0.45, random.uniform(1.0, 1.8), 0.05, 0.05)
                if random.random() < 0.6:
                    add_box(bm_tank, cx + random.uniform(-2, 2), cy + random.uniform(-2, 2), h, 1.8, 1.0, 1.2)

for i, b in enumerate(bms):
    mesh_obj(f"edificios{i}", b, M_FACHADAS[i])
mesh_obj("balcones", bm_balc, M_BALCON)
mesh_obj("ventanas", bm_win, M_VENTANA)
mesh_obj("antenas", bm_ant, M_METAL)
mesh_obj("tanques", bm_tank, M_TANQUE)


# ───────────────────────── el jumbo (genérico, sin marcas) ─────────────────────────
def cyl(name, r, length, loc, rot=(0, 0, 0), m=None, verts=40, r2=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r if r2 is None else r2,
                                    depth=length, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    if m:
        o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def sphere(name, r, loc, scale, m=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=r, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if m:
        o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def wing(name, root_y, span, root_chord, tip_chord, sweep, thick, z, dihedral, side, m):
    """Ala/estabilizador trapezoidal en el plano XY (eje del avión = +Y hacia la nariz)."""
    bm = bmesh.new()
    tip_x = side * span
    tip_y = root_y - sweep
    tz = z + span * math.tan(math.radians(dihedral))
    pts = [(0, root_y, z), (0, root_y - root_chord, z), (tip_x, tip_y - tip_chord, tz), (tip_x, tip_y, tz)]
    top = [bm.verts.new((x, y, zz + thick / 2)) for x, y, zz in pts]
    bot = [bm.verts.new((x, y, zz - thick / 2 * (0.35 if i >= 2 else 1))) for i, (x, y, zz) in enumerate(pts)]
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((top[i], top[j], bot[j], bot[i]))
    return mesh_obj(name, bm, m)


parts = []
L = 68.0
parts.append(cyl("fuselaje", 3.25, L - 14, (0, 2, 0), (math.radians(90), 0, 0), M_AVION))
parts.append(sphere("nariz", 3.25, (0, 2 + (L - 14) / 2, 0), (1, 2.3, 1), M_AVION))
parts.append(cyl("cola", 3.25, 14, (0, 2 - (L - 14) / 2 - 7, 0.9), (math.radians(90), 0, 0), M_AVION, r2=0.6))
parts.append(sphere("joroba", 2.4, (0, 22, 2.6), (0.95, 5.2, 0.9), M_AVION))
for side in (-1, 1):  # franja azul a lo largo del costado (sin logos ni nombres)
    _fb = bmesh.new()
    add_box(_fb, side * 3.2, 2, -0.75, 0.16, L - 18, 0.75)
    parts.append(mesh_obj(f"franja{side}", _fb, M_FRANJA))
    _wb = bmesh.new()  # fila de ventanillas
    for k in range(34):
        add_box(_wb, side * 3.22, 24 - k * 1.25, 0.55, 0.12, 0.45, 0.55)
    parts.append(mesh_obj(f"ventanillas{side}", _wb, M_VENTANA))
parts.append(sphere("panza", 3.1, (0, 0, -1.4), (0.92, 7.0, 0.55), M_PANZA))
for side in (-1, 1):
    parts.append(wing(f"ala{side}", 10, 32, 15, 4, 24, 1.3, -1.5, 6, side, M_AVION))
    parts.append(wing(f"estab{side}", -27, 11, 7, 2.5, 7, 0.5, 1.2, 4, side, M_AVION))
    for k, (ex, ey) in enumerate(((12.5, 6.5), (21.5, -1.0))):
        ez = -1.5 + ex * math.tan(math.radians(6)) - 2.3
        parts.append(cyl(f"motor{side}{k}", 1.35, 5.0, (side * ex, ey, ez), (math.radians(90), 0, 0), M_MOTOR, r2=1.05))
        parts.append(cyl(f"tobera{side}{k}", 0.75, 0.6, (side * ex, ey - 2.8, ez), (math.radians(90), 0, 0), M_TOBERA))
        parts.append(cyl(f"pilon{side}{k}", 0.25, 3.5, (side * ex, ey + 0.5, ez + 1.3), (math.radians(90), 0, 0), M_AVION, verts=8))
    parts.append(sphere(f"luz_ala{side}", 0.25, (side * 32, -14, -1.5 + 32 * math.tan(math.radians(6))), (1, 1, 1),
                        M_LUZ_ROJA if side < 0 else M_LUZ_BLANCA))
# deriva (cola vertical)
bm = bmesh.new()
pts = [(0, -22, 3.0), (0, -35, 3.0), (0, -38.5, 15.5), (0, -32.5, 15.5)]
a = [bm.verts.new((x - 0.35, y, z)) for x, y, z in pts]
b_ = [bm.verts.new((x + 0.35, y, z)) for x, y, z in pts]
bm.faces.new(a)
bm.faces.new(list(reversed(b_)))
for i in range(4):
    j = (i + 1) % 4
    bm.faces.new((a[i], a[j], b_[j], b_[i]))
parts.append(mesh_obj("deriva", bm, M_AVION))
parts.append(sphere("baliza", 0.3, (0, 6, -3.3), (1, 1, 1), M_LUZ_ROJA))

avion = link(bpy.data.objects.new("Avion", None))
for p in parts:
    p.parent = avion

# Trayectoria: viene de lejos por la avenida, rozando azoteas, y pasa sobre la cámara
for f in range(1, N + 1):
    t = (f - 1) / (N - 1)
    y = 330 - 420 * t                      # ~60 m/s
    z = 34 + 9 * t ** 1.6                  # trepa con esfuerzo
    x = 4 * math.sin(t * 2.4)
    avion.location = (x, y, z)
    # nariz hacia la cámara (-Y): giro de 180°, morro arriba y alabeo leve
    avion.rotation_euler = Euler((math.radians(9 + 2 * math.sin(t * 6)), math.radians(4 * math.sin(t * 3.1)),
                                  math.radians(180)), "XYZ")
    avion.keyframe_insert("location", frame=f)
    avion.keyframe_insert("rotation_euler", frame=f)

# ───────────────────────── cámara ─────────────────────────
cam_d = bpy.data.cameras.new("Cam")
cam_d.lens = 24
cam_d.clip_end = 3000
cam = link(bpy.data.objects.new("Cam", cam_d))
sc.camera = cam
try:
    cam_d.dof.use_dof = False
except Exception:
    pass
for f in range(1, N + 1):
    t = (f - 1) / (N - 1)
    # en una azotea a la derecha de la avenida, a la altura de los tejados
    base = Vector((15, -30, 31.0))
    shake = Vector((math.sin(f * 1.7) * 0.04, math.cos(f * 2.3) * 0.04, math.sin(f * 3.1) * 0.03)) * (0.3 + 2.5 * max(0, t - 0.55))
    cam.location = base + shake
    # sigue al avión: empieza mirando a lo lejos y termina mirando casi encima
    target = avion.matrix_world.translation if False else Vector((4 * math.sin(t * 2.4), 330 - 420 * t, 34 + 9 * t ** 1.6))
    look = target - cam.location
    look = look.lerp(Vector((0, 200, 6)), 0.25 * (1 - t))
    rot = look.to_track_quat("-Z", "Y").to_euler()
    cam.rotation_euler = rot
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)

# ───────────────────────── render ─────────────────────────
import os

os.makedirs(OUT, exist_ok=True)
sc.render.image_settings.file_format = "PNG"
frames = FRAMES or list(range(1, N + 1))
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(OUT, f"f_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
print("ATENAS_OK", len(frames), "cuadros")
