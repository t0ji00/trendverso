"""Tomas de un video 3D completo. Lee guion.py (TOMAS) y dibuja.
blender -b -P tomas.py -- --lista tomas.json                                        tiempos y huecos (no dibuja)
blender -b -P tomas.py -- --toma T05 --salida prev --rapida --pct 40 --cuadros 5%,50%,95%   prueba con la misma luz del final
blender -b -P tomas.py -- --toma T05 --revisar eventos.json                         mide el movimiento (no dibuja)
blender -b -P tomas.py -- --toma T05 --choques                                      qué choca con qué (no dibuja)
blender -b -P tomas.py -- --toma T05 --salida cuadros                               dibujo final (se puede retomar)"""
import json, os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from actuacion import *
from voz_cam import con_voz
def salir(c): sys.stdout.flush(); os._exit(c)
try: from guion import TOMAS
except Exception: traceback.print_exc(); print("ERROR EN GUION", flush=True); salir(3)
NOM = arg("--toma"); PREVIA = "--previa" in A_; RAP = "--rapida" in A_; OUT = arg("--salida", "out"); seg = lambda f: (f - 1) / FPS      # cuadros globales, de 1 en adelante
if arg("--lista"):
    json.dump({n: [a, b] for n, (a, b, _f) in TOMAS.items()}, open(arg("--lista"), "w")); print("LISTA", len(TOMAS))
    if os.path.exists("tiempos.json"):
        Q = json.load(open("tiempos.json")); pa = Q.get("pausa") or None; esp = 0.; mal = []
        for n, (a, b, _f) in sorted(TOMAS.items(), key=lambda x: x[1][0]):
            if pa:
                if abs(esp - pa["t0"]) < .034: esp = pa["t1"]
                if a < pa["t0"] - .034 and b > pa["t0"] + .034: mal.append(f"{n} pasa por encima de la pausa: tiene que terminar en {pa['t0']}")
            if abs(a - esp) > .034: mal.append(f"{n} empieza en {a:.2f} y debía empezar en {esp:.2f}")
            esp = b
        if esp < Q["dur"] - .04: mal.append(f"la última toma termina en {esp:.2f} y el video dura {Q['dur']:.2f}")
        print("TIEMPOS MAL: " + "; ".join(mal) if mal else "TIEMPOS BIEN")
    salir(0)
t0, t1, fn = TOMAS[NOM]; F0, F1 = round(t0 * FPS) + 1, round(t1 * FPS)
prepara(PREVIA, int(arg("--pct", 25 if PREVIA else 40 if RAP else 100)), int(arg("--muestras", 8)))
if arg("--taa"): sc.eevee.taa_render_samples = int(arg("--taa"))
if RAP:
    sc.render.use_motion_blur = False
    for a, v in (("taa_render_samples", 10), ("shadow_ray_count", 1)):
        try: setattr(sc.eevee, a, v)
        except Exception: pass
def mezcla(a, b, t):
    if t >= 1: return b
    q = a.to_quaternion().slerp(b.to_quaternion(), t).to_matrix().to_4x4(); q.translation = a.translation.lerp(b.translation, t); return q
def cuadro(f, clave):
    s = seg(f); E = actua(s)
    for n, a in actores.items():
        e = E[n]; P = huesos(e)
        if a.foto:
            m = e.get("cam"); P["camara"] = a.tabla[f] if m is None else mezcla(a.tabla[f], m[0](P), m[1]); fl = e.get("flash", 0); b = a.flash.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; b.default_value = 1 + 90 * fl; clave and b.keyframe_insert("default_value", frame=f)
        a.aplica(P, e, f, clave)
    if extra: extra(s, f, clave)
    contraluz(E, cam(s), f, clave)
    pon_camara(cam(s), f, clave)
if "--choques" in A_:
    try:
        from choques import revisa_toma
        for c in revisa_toma(fn, t0, t1): print("CHOQUE", NOM, c)
        print("CHOQUES REVISADOS", NOM, flush=True); salir(0)
    except Exception: traceback.print_exc(); print("ERROR EN TOMA", NOM, flush=True); salir(4)
try:
    actores, actua, cam, extra = fn(); piso = getattr(fn, "piso", 0.); cam = con_voz(cam, actores, actua, extra, t0, t1)
    for a in actores.values():
        if a.foto:
            for f in range(F0 - 25, F1 + 3): a.tabla[f] = a.col.paso(huesos(actua(max(seg(f), t0 if f < F0 else 0))[a.nom]), piso)
    os.makedirs(OUT, exist_ok=True); cu = arg("--cuadros"); rv = arg("--revisar")
    if rv:
        import revisor; revisor.revisa(NOM, F0, F1, cuadro, actores, rv, getattr(fn, "revisa", {}))
    elif cu:
        for f in [F0 + round((F1 - F0) * float(x[:-1]) / 100) if x.endswith("%") else int(x) for x in cu.split(",")]:
            sc.frame_set(f); cuadro(f, False); pon_cuentas(seg(f)); sc.render.use_motion_blur = False; sc.render.image_settings.file_format = "JPEG"; sc.render.filepath = os.path.join(OUT, "%s_%05d.jpg" % (NOM, f)); bpy.ops.render.render(write_still=True); print("CUADRO", f, flush=True)
    else:
        for f in range(F0 - 1, F1 + 2): cuadro(f, True)
        lineal()
        for f in range(F0, F1 + 1):
            p = os.path.join(OUT, "f%05d.jpg" % f)
            if os.path.exists(p): continue
            sc.frame_set(f); sc.render.filepath = p + ".tmp.jpg"; bpy.ops.render.render(write_still=True); os.replace(p + ".tmp.jpg", p)
        print("TOMA LISTA", NOM, flush=True)
except Exception:
    traceback.print_exc(); print("ERROR EN TOMA", NOM, flush=True); salir(4)
