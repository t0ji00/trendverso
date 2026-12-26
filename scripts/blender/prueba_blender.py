"""Prueba Trendverso en Blender: la mascota en 3D low-poly, en un cuarto con luz de neón, diciendo una frase.
Uso: blender -b -P scripts/blender/prueba_blender.py -- <audio.wav> <salida.mp4>
"""
import math
import struct
import sys
import wave

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
AUDIO = argv[0] if argv else ""
OUT = argv[1] if len(argv) > 1 else "/tmp/prueba_blender.mp4"
FPS = 24

# ───────────────────────── escena limpia ─────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        continue
try:
    sc.eevee.taa_render_samples = 32
except Exception:
    pass
for attr, val in (("use_gtao", True), ("use_shadows", True), ("use_raytracing", False)):
    try:
        setattr(sc.eevee, attr, val)
    except Exception:
        pass
sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
sc.view_settings.look = "None"

world = bpy.data.worlds.new("Mundo")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.012, 0.010, 0.035, 1)
bg.inputs[1].default_value = 1.0


def mat(name, color, rough=0.6, emit=None, strength=0.0, metal=0.0):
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


def obj(kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), material=None, parent=None, **kw):
    ops = {"cube": bpy.ops.mesh.primitive_cube_add, "ico": bpy.ops.mesh.primitive_ico_sphere_add,
           "cyl": bpy.ops.mesh.primitive_cylinder_add, "cone": bpy.ops.mesh.primitive_cone_add,
           "torus": bpy.ops.mesh.primitive_torus_add, "plane": bpy.ops.mesh.primitive_plane_add,
           "uv": bpy.ops.mesh.primitive_uv_sphere_add}
    ops[kind](location=loc, rotation=rot, **kw)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def bevel(o, w=0.03, seg=2):
    m = o.modifiers.new("bisel", "BEVEL")
    m.width, m.segments = w, seg
    return o


# ───────────────────────── colores ─────────────────────────
SKIN = (0.36, 0.18, 0.09)
SKIN_D = (0.26, 0.12, 0.06)
HAIR = (0.035, 0.022, 0.015)
SHIRT = (0.03, 0.03, 0.035)
PURPLE = (0.42, 0.12, 0.95)
ORANGE = (1.0, 0.36, 0.05)
m_skin, m_skin_d = mat("piel", SKIN, 0.55), mat("piel_sombra", SKIN_D, 0.6)
m_hair = mat("pelo", HAIR, 0.8)
m_shirt = mat("camisa", SHIRT, 0.7)
m_eye = mat("ojo", (0.02, 0.012, 0.01), 0.15)
m_white = mat("brillo", (1, 1, 1), 0.2, emit=(1, 1, 1), strength=2)
m_pin = mat("planeta", PURPLE, 0.35, emit=PURPLE, strength=0.6)
m_ring = mat("anillo", ORANGE, 0.35, emit=ORANGE, strength=0.8)
m_wall = mat("pared", (0.05, 0.05, 0.09), 0.9)
m_floor = mat("piso", (0.04, 0.035, 0.06), 0.5)
m_desk = mat("escritorio", (0.09, 0.07, 0.07), 0.6)
m_screen = mat("pantalla", (0.2, 0.5, 1), 0.3, emit=(0.25, 0.55, 1.0), strength=6)
m_neon_p = mat("neon_violeta", PURPLE, 0.3, emit=PURPLE, strength=12)
m_neon_o = mat("neon_naranja", ORANGE, 0.3, emit=ORANGE, strength=10)
m_city = mat("ciudad", (0.9, 0.7, 0.4), 0.3, emit=(1.0, 0.75, 0.45), strength=4)

# ───────────────────────── cuarto ─────────────────────────
obj("plane", "piso", (0, 0, 0), (8, 8, 1), material=m_floor)
obj("plane", "pared", (0, 3, 3), (8, 1, 4), rot=(math.radians(90), 0, 0), material=m_wall)
obj("plane", "pared_izq", (-4, 0, 3), (1, 6, 4), rot=(0, math.radians(90), 0), material=m_wall)
# ventana con ciudad de noche
obj("plane", "ventana", (1.6, 2.97, 2.6), (1.4, 1, 1.0), rot=(math.radians(90), 0, 0), material=mat("cielo", (0.02, 0.03, 0.12), 0.9, emit=(0.05, 0.08, 0.3), strength=1.5))
import random
random.seed(7)
for i in range(38):
    x = 0.35 + random.random() * 2.5
    z = 1.75 + random.random() * 1.6
    obj("plane", f"luz{i}", (x, 2.95, z), (0.04, 1, 0.05), rot=(math.radians(90), 0, 0), material=m_city)
# neones
obj("cube", "neon_techo", (-1.2, 2.9, 4.6), (2.6, 0.03, 0.03), material=m_neon_p)
obj("cube", "neon_lateral", (-3.95, 1.2, 2.4), (0.03, 0.03, 1.6), material=m_neon_o)
# escritorio, monitor, lámpara
desk = bevel(obj("cube", "escritorio", (0.6, 0.9, 0.78), (1.3, 0.55, 0.05), material=m_desk))
for dx in (-1.15, 2.35):
    obj("cube", "pata", (dx, 0.9, 0.38), (0.05, 0.45, 0.38), material=m_desk)
bevel(obj("cube", "monitor", (1.05, 1.2, 1.35), (0.55, 0.04, 0.34), material=mat("marco", (0.02, 0.02, 0.03), 0.4)))
obj("plane", "pantalla", (1.05, 1.155, 1.35), (0.5, 1, 0.3), rot=(math.radians(90), 0, 0), material=m_screen)
obj("cyl", "lampara", (2.15, 1.0, 1.05), (0.08, 0.08, 0.25), material=m_desk, vertices=8)
obj("cone", "pantalla_lampara", (2.15, 1.0, 1.35), (0.18, 0.18, 0.12), material=mat("lampara", (1, 0.6, 0.3), 0.5, emit=(1, 0.6, 0.3), strength=8), vertices=8)

# ───────────────────────── la mascota en 3D ─────────────────────────
root = obj("cube", "mascota", (-0.55, 0.35, 0), (0.01, 0.01, 0.01))
root.hide_render = True
torso = bevel(obj("cyl", "torso", (-0.55, 0.35, 1.05), (0.42, 0.28, 0.5), material=m_shirt, parent=root, vertices=8), 0.08, 2)
obj("cyl", "cuello", (-0.55, 0.35, 1.6), (0.1, 0.1, 0.12), material=m_skin_d, parent=root, vertices=8)
head = obj("ico", "cabeza", (-0.55, 0.33, 1.98), (0.33, 0.3, 0.38), material=m_skin, parent=root, subdivisions=2)
hair = obj("ico", "pelo", (-0.55, 0.36, 2.15), (0.35, 0.32, 0.25), material=m_hair, parent=head, subdivisions=2)
disp = hair.modifiers.new("rizos", "DISPLACE")
tex = bpy.data.textures.new("rizos", "VORONOI")
tex.noise_scale = 0.08
disp.texture, disp.strength = tex, 0.06
for side in (-1, 1):
    obj("ico", "oreja", (-0.55 + side * 0.33, 0.35, 1.97), (0.06, 0.05, 0.09), material=m_skin_d, parent=head, subdivisions=1)
eyes, brows = [], []
for side in (-1, 1):
    e = obj("uv", "ojo", (-0.55 + side * 0.12, 0.05, 2.02), (0.045, 0.03, 0.05), material=m_eye, parent=head, segments=10, ring_count=6)
    obj("uv", "brillo", (-0.55 + side * 0.12 + 0.015, 0.02, 2.04), (0.012, 0.01, 0.012), material=m_white, parent=e, segments=6, ring_count=4)
    eyes.append(e)
    b = bevel(obj("cube", "ceja", (-0.55 + side * 0.13, 0.05, 2.12), (0.07, 0.015, 0.014), rot=(0, side * math.radians(-8), 0), material=m_hair, parent=head), 0.008, 1)
    brows.append(b)
obj("ico", "nariz", (-0.55, 0.03, 1.94), (0.04, 0.03, 0.035), material=m_skin_d, parent=head, subdivisions=1)
mouth = bevel(obj("cube", "boca", (-0.55, 0.05, 1.84), (0.085, 0.015, 0.012), material=mat("boca", (0.12, 0.03, 0.03), 0.5), parent=head), 0.008, 1)
# brazos con codo
arms = []
for side in (-1, 1):
    up = obj("cyl", "brazo", (-0.55 + side * 0.5, 0.35, 1.2), (0.09, 0.09, 0.28), material=m_shirt, parent=torso, vertices=8)
    obj("ico", "mano", (-0.55 + side * 0.5, 0.35, 0.88), (0.08, 0.07, 0.09), material=m_skin, parent=up, subdivisions=1)
    arms.append(up)
# pin del planeta
pin = obj("uv", "pin", (-0.38, 0.06, 1.35), (0.06, 0.03, 0.06), material=m_pin, parent=torso, segments=10, ring_count=6)
obj("torus", "anillo", (-0.38, 0.06, 1.35), (0.09, 0.09, 0.09), rot=(math.radians(70), 0, math.radians(-15)), material=m_ring, parent=torso, major_radius=1, minor_radius=0.12, major_segments=16, minor_segments=6)

# ───────────────────────── luces ─────────────────────────
def light(name, kind, loc, energy, color, size=1.0, rot=(0, 0, 0)):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    o = bpy.data.objects.new(name, d)
    o.location, o.rotation_euler = loc, rot
    sc.collection.objects.link(o)
    return o

light("principal", "AREA", (1.6, -1.2, 2.6), 160, (1.0, 0.75, 0.55), 2.0, (math.radians(60), 0, math.radians(35)))
light("borde_violeta", "AREA", (-2.2, 1.8, 2.8), 260, (0.55, 0.25, 1.0), 1.5, (math.radians(-60), 0, math.radians(-140)))
light("relleno_azul", "POINT", (1.0, 0.6, 1.5), 40, (0.3, 0.5, 1.0))
light("lampara_calida", "POINT", (2.15, 0.9, 1.25), 25, (1.0, 0.6, 0.3))

# ───────────────────────── cámaras (plano general → primer plano) ─────────────────────────
def camera(name, loc, target, lens, fstop):
    c = bpy.data.cameras.new(name)
    c.lens = lens
    c.dof.use_dof = True
    c.dof.aperture_fstop = fstop
    o = bpy.data.objects.new(name, c)
    sc.collection.objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    tgt = bpy.data.objects.new(name + "_foco", None)
    sc.collection.objects.link(tgt)
    tgt.location = target
    c.dof.focus_object = tgt
    return o

cam_wide = camera("general", (0.4, -4.2, 1.9), (0.2, 0.8, 1.5), 35, 2.8)
cam_close = camera("primer_plano", (-0.45, -1.25, 2.0), (-0.55, 0.33, 1.95), 75, 1.6)

# ───────────────────────── audio y duración ─────────────────────────
env = []
dur = 10.0
if AUDIO:
    w = wave.open(AUDIO, "rb")
    sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
    raw = w.readframes(n)
    w.close()
    fmt = {2: "h", 4: "i"}[sw]
    vals = struct.unpack("<%d%s" % (len(raw) // sw, fmt), raw)[::ch]
    peak = float(2 ** (8 * sw - 1))
    hop = sr // FPS
    for i in range(0, len(vals), hop):
        seg = vals[i:i + hop]
        env.append((sum(v * v for v in seg) / max(1, len(seg))) ** 0.5 / peak)
    dur = len(vals) / sr + 1.2
LEAD = int(0.6 * FPS)                       # la voz entra a los 0,6 s
frames = int(dur * FPS) + LEAD
sc.frame_start, sc.frame_end = 1, frames
mx = max(env) if env else 1

# boca: abre con la voz (con suavizado)
prev = 0
for f in range(1, frames + 1):
    i = f - LEAD
    a = env[i] / mx if 0 <= i < len(env) else 0
    a = 0.6 * a + 0.4 * prev
    prev = a
    mouth.scale = (0.085 * (1 - 0.25 * a), 0.015, 0.012 + 0.05 * a)
    mouth.keyframe_insert("scale", frame=f)
# parpadeo cada ~3 s
for f0 in range(30, frames, 70):
    for e in eyes:
        for df, sz in ((0, 0.05), (2, 0.006), (4, 0.05)):
            e.scale.z = sz
            e.keyframe_insert("scale", index=2, frame=f0 + df)
# cabeza y cejas actúan; brazo hace un gesto; respiración
for f, rz, rx in ((1, 0, 0), (40, math.radians(-12), math.radians(4)), (110, math.radians(6), math.radians(-3)),
                  (170, math.radians(-4), math.radians(2)), (frames, 0, 0)):
    head.rotation_euler = (rx, 0, rz)
    head.keyframe_insert("rotation_euler", frame=f)
for f, up in ((1, 0), (60, 0.025), (75, 0), (140, 0.03), (160, 0)):
    for b in brows:
        b.location.z = 2.12 + up
        b.keyframe_insert("location", index=2, frame=f)
arm = arms[1]
for f, r in ((1, 0), (50, math.radians(-55)), (80, math.radians(-45)), (120, math.radians(-60)), (160, 0)):
    arm.rotation_euler = (r * 0.4, r, 0)
    arm.keyframe_insert("rotation_euler", frame=f)
for f in range(1, frames + 1, 24):
    torso.scale.z = 0.5 * (1 + 0.012 * math.sin(f / 24 * math.pi))
    torso.keyframe_insert("scale", index=2, frame=f)

# movimiento de cámara y corte
cut = int(frames * 0.45)
cam_wide.location.x = 0.6
cam_wide.keyframe_insert("location", frame=1)
cam_wide.location.x = 0.1
cam_wide.keyframe_insert("location", frame=cut)
cam_close.location.y = -1.35
cam_close.keyframe_insert("location", frame=cut)
cam_close.location.y = -1.1
cam_close.keyframe_insert("location", frame=frames)
sc.camera = cam_wide
mk = sc.timeline_markers.new("general", frame=1)
mk.camera = cam_wide
mk = sc.timeline_markers.new("primer_plano", frame=cut)
mk.camera = cam_close

# ───────────────────────── salida ─────────────────────────
sc.render.filepath = OUT.replace(".mp4", "_frames/f_")
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(animation=True)
print("PRUEBA_OK", frames, "cuadros")
