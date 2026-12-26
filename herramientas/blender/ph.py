"""Cielos y texturas de Poly Haven para las tomas 3D de Trendverso (Blender 5.x). No usa internet: lee la biblioteca local.

    import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ph
    info = ph.cielo("atardecer_calido", sol_hacia=(0, 1))   # el sol queda al fondo de +Y
    ph.textura(M_ASFALTO, "asfalto")                         # material ya creado con mat()
    FOG_COLOR = info["horizonte"]                            # niebla del mismo color que el cielo

Si algo falta en la biblioteca, avisa y deja la escena como estaba (la toma no se cae).
"""
import json
import math
import os

import bpy
from mathutils import Vector

BIBLIOTECA = os.environ.get("TV_POLYHAVEN") or "__BIBLIOTECA__"


def catalogo():
    try:
        with open(os.path.join(BIBLIOTECA, "catalogo.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("PH: sin biblioteca:", e)
        return {"cielos": {}, "texturas": {}}


def _ruta(archivo):
    return os.path.join(BIBLIOTECA, "archivos", archivo)


def datos_cielo(nombre):
    """Mide el HDRI: dirección y altura del sol, color del horizonte (junto al sol) y exposición."""
    import numpy as np
    c = catalogo()["cielos"].get(nombre)
    if not c or not os.path.exists(_ruta(c["archivo"])):
        print("PH: no está el cielo", nombre)
        return None
    img = bpy.data.images.load(_ruta(c["archivo"]), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[:, :, :3]
    lum = px.mean(axis=2)
    iy, ix = np.unravel_index(int(np.argmax(lum)), lum.shape)
    elev = ((iy + .5) / h - .5) * math.pi
    azim = -((ix + .5) / w - .5) * 2 * math.pi
    cols = [(int(ix) + k) % w for k in range(-w // 10, w // 10)]
    hor = np.median(px[int(h * .505):int(h * .535)][:, cols].reshape(-1, 3), axis=0)
    vista = float(np.median(px[int(h * .5):int(h * .70)][:, cols].mean(axis=2)))
    k = c["brillo"] / max(1e-5, vista)
    tope = max(1e-5, float(hor.max()))
    esc = min(0.95 / tope, k)          # nunca más brillante que 0.95; de noche queda oscuro
    return {"img": img, "elev": elev, "azim": azim, "fuerza": k, "hay_sol": bool(c.get("sol")),
            "horizonte": tuple(float(x) * esc for x in hor)}


def cielo(nombre, sol_hacia=(0, 1), brillo=1.0, camara=True, sol=None, energia_sol=4.0, color_fondo=(0.02, 0.02, 0.03)):
    """Ilumina la escena con un cielo real.

    sol_hacia: (x, y) hacia donde queda el sol visto desde el origen. Contraluz = hacia donde mira la cámara.
    brillo: 1 = exposición recomendada. camara=False: el HDRI solo ilumina y refleja; el fondo es color_fondo.
    sol: None = pone una luz SUN alineada solo si el cielo tiene sol; True/False lo fuerza.
    Devuelve {"horizonte": rgb, "elev": rad, "sol": objeto o None} (o None si no hay biblioteca).
    """
    d = datos_cielo(nombre)
    if not d:
        return None
    sc = bpy.context.scene
    world = bpy.data.worlds.new("PH_" + nombre)
    sc.world = world
    if world.node_tree is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    destino = math.atan2(sol_hacia[1], sol_hacia[0])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, d["azim"] - destino)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = d["img"]
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = d["fuerza"] * brillo
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], env.inputs[0])
    nt.links.new(env.outputs[0], bg.inputs["Color"])
    final = bg
    if not camara:
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg2 = nt.nodes.new("ShaderNodeBackground")
        bg2.inputs["Color"].default_value = (*color_fondo, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(bg.outputs[0], mix.inputs[1])
        nt.links.new(bg2.outputs[0], mix.inputs[2])
        final = mix
    nt.links.new(final.outputs[0], out.inputs["Surface"])
    poner = d["hay_sol"] if sol is None else sol
    so = None
    if poner:
        try:
            world.sun_threshold = 0.0      # la luz SUN ya hace de sol; no duplicarlo
        except Exception:
            pass
        el = max(math.radians(4), d["elev"])
        hacia = Vector((math.cos(destino) * math.cos(el), math.sin(destino) * math.cos(el), math.sin(el)))
        li = bpy.data.lights.new("PH_Sol", "SUN")
        li.energy = energia_sol * brillo
        t = max(0.0, min(1.0, el / math.radians(35)))
        li.color = (1.0, 0.58 + 0.36 * t, 0.30 + 0.58 * t)
        li.angle = math.radians(0.5)
        so = bpy.data.objects.new("PH_Sol", li)
        sc.collection.objects.link(so)
        so.rotation_euler = hacia.to_track_quat("Z", "Y").to_euler()
    hz = d["horizonte"]
    print("PH cielo", nombre, "elev", round(math.degrees(d["elev"]), 1), "sol", bool(so), "horizonte", tuple(round(x, 2) for x in hz))
    return {"horizonte": hz, "elev": d["elev"], "sol": so}


def textura(material, nombre, metros=None, tinte=(1, 1, 1), relieve=0.35, brillo=1.0):
    """Pone una textura real en un material Principled ya creado (respeta la niebla que tenga conectada).

    No necesita UV: se proyecta por cajas en coordenadas del objeto (aplica la escala del objeto antes si no es 1).
    metros: cuánto mide en la realidad un lado de la imagen. tinte: multiplica el color. brillo < 1 = más pulido o mojado.
    """
    c = catalogo()["texturas"].get(nombre)
    nt = material.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
    if not c or b is None:
        print("PH: no pude poner la textura", nombre)
        return material
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / (metros or c["metros"]),) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def imagen(mapa, es_color):
        info = c["mapas"].get(mapa)
        if not info or not os.path.exists(_ruta(info["archivo"])):
            return None
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(_ruta(info["archivo"]), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if es_color else "Non-Color"
        n.projection = "BOX"
        n.projection_blend = 0.15
        nt.links.new(mp.outputs[0], n.inputs[0])
        return n

    col, rug, alt = imagen("color", True), imagen("rough", False), imagen("alto", False)
    if col:
        mu = nt.nodes.new("ShaderNodeVectorMath")
        mu.operation = "MULTIPLY"
        mu.inputs[1].default_value = tinte
        nt.links.new(col.outputs[0], mu.inputs[0])
        nt.links.new(mu.outputs[0], b.inputs["Base Color"])
    if rug:
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = brillo
        nt.links.new(rug.outputs[0], m.inputs[0])
        nt.links.new(m.outputs[0], b.inputs["Roughness"])
    if alt and relieve > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = relieve
        bp.inputs["Distance"].default_value = 0.02 * (metros or c["metros"]) / 2
        nt.links.new(alt.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return material
