"""Baja la biblioteca fija de Poly Haven (licencia CC0) y escribe catalogo.json.

Seguridad: solo https a api.polyhaven.com y dl.polyhaven.org, solo imágenes .jpg/.hdr (nunca .blend), y cada archivo se
compara con el tamaño y el MD5 publicados. Los agentes NO ejecutan esto: solo usan lo que ya está bajado.
Uso (en el Mac): python3 herramientas/blender/polyhaven/descargar.py
"""
import hashlib, json, os, time, urllib.request
from pathlib import Path
from urllib.parse import urlparse

AQUI = Path(__file__).resolve().parent
DEST = AQUI / "archivos"
UA = {"User-Agent": "Trendverso/1.0 (biblioteca local de cielos y texturas para Blender)"}
OK = {"api.polyhaven.com", "dl.polyhaven.org"}
# Cielos en los que además se enciende una luz SUN alineada
CON_SOL = {"dia_nubes", "dia_despejado", "atardecer_calido", "atardecer_nubes", "amanecer"}
# nombre: (candidatos en orden, brillo del cielo, descripción)
CIELOS = {
    "dia_nubes": (["kloofendal_48d_partly_cloudy_puresky", "kloofendal_43d_clear_puresky"], 0.80, "día claro con nubes"),
    "dia_despejado": (["kloofendal_43d_clear_puresky", "qwantani_noon_puresky"], 0.80, "día despejado"),
    "nublado": (["kloofendal_overcast_puresky", "overcast_soil_puresky"], 0.60, "cielo gris, luz suave, melancolía"),
    "atardecer_calido": (["qwantani_sunset_puresky", "industrial_sunset_puresky", "sunflowers_puresky"], 0.42, "atardecer cálido"),
    "atardecer_nubes": (["belfast_sunset_puresky"], 0.42, "atardecer con nubes grises y rosadas"),
    "amanecer": (["qwantani_dawn_puresky", "kloppenheim_06_puresky", "spruit_sunrise"], 0.40, "amanecer"),
    "noche": (["qwantani_night_puresky", "rogland_clear_night", "kloppenheim_02_puresky"], 0.05, "noche; añade luces propias"),
    "ciudad_noche": (["shanghai_bund", "potsdamer_platz", "cobblestone_street_night"], 0.08, "reflejos de ciudad de noche (solo luz: camara=False)"),
    "estudio": (["studio_small_09", "studio_small_03", "brown_photostudio_02"], 0.50, "estudio, para objetos y miniaturas (solo luz: camara=False)"),
    "interior": (["lebombo", "comfy_cafe", "anniversary_lounge"], 0.50, "interior con ventanas (solo luz: camara=False)"),
}
# nombre: (candidatos, metros que cubre la imagen, descripción)
TEXTURAS = {
    "asfalto": (["asphalt_02", "asphalt_04"], 3.0, "calle con grietas"),
    "acera": (["concrete_pavement", "concrete_floor_02"], 2.5, "acera"),
    "adoquin": (["cobblestone_floor_08", "cobblestone_05", "cobblestone_01"], 2.0, "adoquines"),
    "concreto": (["concrete_wall_008", "concrete_wall_006", "concrete_floor"], 3.0, "muro de concreto"),
    "pared_pintada": (["beige_wall_001", "painted_plaster_wall"], 3.0, "pared lisa; teñir con tinte"),
    "ladrillo": (["red_brick_03", "brick_wall_001", "red_brick"], 2.0, "ladrillo"),
    "techo_tejas": (["clay_roof_tiles_02", "roof_09"], 2.5, "tejas"),
    "piso_madera": (["wood_floor_deck", "laminate_floor_02", "wood_floor"], 2.0, "piso de madera"),
    "madera": (["wood_table_001", "oak_veneer_01", "wood_table"], 1.2, "muebles y mesas"),
    "baldosa": (["marble_mosaic_tiles", "large_floor_tiles_02", "floor_tiles_06"], 1.5, "piso de baldosas"),
    "marmol": (["marble_01"], 1.5, "mármol, bancos y lujo"),
    "metal": (["metal_plate", "blue_metal_plate"], 1.5, "chapa de metal"),
    "metal_oxidado": (["rusty_metal_02", "rust_coarse_01"], 1.5, "óxido"),
    "tela": (["denim_fabric", "fabric_pattern_05", "rough_linen"], 0.5, "tela"),
    "cuero": (["brown_leather", "fabric_leather_02", "leather_white"], 0.5, "cuero, carteras y sofás"),
    "cesped": (["leafy_grass", "aerial_grass_rock"], 4.0, "césped"),
    "tierra": (["brown_mud_02", "brown_mud", "forrest_ground_01"], 3.0, "tierra"),
    "arena": (["sand_01", "aerial_beach_01", "coast_sand_01"], 4.0, "arena"),
    "roca": (["rock_face", "rock_wall_08", "aerial_rocks_02"], 4.0, "roca"),
    "nieve": (["snow_02", "snow_01"], 3.0, "nieve"),
}


def abrir(u):
    p = urlparse(u)
    if p.scheme != "https" or p.hostname not in OK:
        raise RuntimeError("dominio no permitido: " + u)
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        f = urlparse(r.geturl())
        if f.scheme != "https" or f.hostname not in OK:
            raise RuntimeError("redirección no permitida")
        return r.read()


def bajar(info, dest):
    ext = os.path.splitext(urlparse(info["url"]).path)[1].lower()
    if ext not in (".jpg", ".hdr") or dest.suffix != ext:
        raise RuntimeError("tipo de archivo no permitido: " + ext)
    if not (dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest() == info["md5"]):
        d = abrir(info["url"])
        if len(d) != info["size"] or hashlib.md5(d).hexdigest() != info["md5"]:
            raise RuntimeError("tamaño o MD5 distinto: " + dest.name)
        if (ext == ".jpg" and d[:3] != b"\xff\xd8\xff") or (ext == ".hdr" and d[:2] != b"#?"):
            raise RuntimeError("no es la imagen que dice ser: " + dest.name)
        dest.write_bytes(d)
        time.sleep(0.2)
    return {"archivo": dest.name, "md5": info["md5"], "bytes": info["size"]}


def main():
    DEST.mkdir(exist_ok=True)
    cat = {"licencia": "CC0 · polyhaven.com", "cielos": {}, "texturas": {}}
    MAPAS = (("color", ("diffuse", "diff", "col_1", "col_01", "col_02")), ("rough", ("rough",)), ("alto", ("displacement", "disp")))
    for tipo, lista in (("cielos", CIELOS), ("texturas", TEXTURAS)):
        for nombre, (ids, valor, desc) in lista.items():
            for i in ids:
                try:
                    fs = json.loads(abrir("https://api.polyhaven.com/files/" + i))
                    if tipo == "cielos":
                        d = bajar(fs["hdri"]["2k"]["hdr"], DEST / f"cielo_{nombre}.hdr")
                        cat[tipo][nombre] = {"origen": i, "brillo": valor, "sol": nombre in CON_SOL, "desc": desc, **d}
                    else:
                        low = {k.lower(): v for k, v in fs.items()}
                        maps = {}
                        for m, claves in MAPAS:
                            k = next((k for k in claves if k in low), None)
                            if k:
                                maps[m] = bajar(low[k]["1k"]["jpg"], DEST / f"{nombre}_{m}.jpg")
                        if "color" not in maps:
                            raise RuntimeError("sin mapa de color")
                        cat[tipo][nombre] = {"origen": i, "metros": valor, "desc": desc, "mapas": maps}
                    print("OK", nombre, "←", i)
                    break
                except Exception as e:
                    print("  no:", nombre, i, str(e)[:120])
            else:
                print("FALTA", nombre)
    (AQUI / "catalogo.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOTAL", len(cat["cielos"]), "cielos,", len(cat["texturas"]), "texturas,", round(sum(f.stat().st_size for f in DEST.iterdir()) / 1e6), "MB")


if __name__ == "__main__":
    main()
