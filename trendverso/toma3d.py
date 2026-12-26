"""Tomas 3D con Blender para el animador libre.

Un agente (Claude Code) elige los momentos (los que el video necesite, hasta TOMAS_3D_MAX) del video donde una toma 3D cinematográfica aporta más (vehículos, lugares,
objetos, paisajes, fenómenos), escribe un script de Blender por toma (modelos hechos con código; cielos y texturas de la biblioteca local de Poly Haven, sin logos
ni personas reales), lo prueba con cuadros de baja resolución y los revisa. Después aquí se renderiza cada toma con EEVEE a
1080x1920 y 30 fps y queda en public/runs/<slug>/toma3d_<k>.mp4 para que el animador libre la meta en su escena.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger("trendverso.toma3d")
ROOT = Path(__file__).resolve().parent.parent
BLENDER = os.getenv("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
EJEMPLO = ROOT / "scripts" / "blender" / "atenas_747.py"
AYUDAS = ROOT / "herramientas" / "blender"      # biblioteca de Poly Haven + guías de cámara y modelado (22 dic 2026)


def disponible() -> bool:
    return Path(BLENDER).exists() and EJEMPLO.exists()


def preparar_ayudas(d: Path) -> str:
    """Copia a la carpeta de trabajo ph.py, la hoja de Poly Haven y las guías. Devuelve el texto para el encargo ('' si faltan)."""
    try:
        txt = ""
        bib = AYUDAS / "polyhaven"
        cat = json.loads((bib / "catalogo.json").read_text(encoding="utf-8")) if (bib / "catalogo.json").exists() else {}
        if cat.get("cielos") and all((bib / "archivos" / c["archivo"]).exists() for c in cat["cielos"].values()):
            ph = (AYUDAS / "ph.py").read_text(encoding="utf-8").replace("__BIBLIOTECA__", str(bib))
            (d / "ph.py").write_text(ph, encoding="utf-8")
            if (bib / "hoja.jpg").exists():
                shutil.copy(bib / "hoja.jpg", d / "polyhaven_hoja.jpg")
            cielos = "; ".join(f"{n} ({c['desc']})" for n, c in cat["cielos"].items())
            texturas = ", ".join(cat["texturas"])
            txt += f"""
LUZ Y TEXTURAS REALES (Poly Haven, ya bajadas; el autor, 22 dic 2026). Úsalas en todas las escenas donde encajen: mira polyhaven_hoja.jpg y lee
las instrucciones de ph.py.
- Cielos: {cielos}.
- Texturas: {texturas}.
- `info = ph.cielo("atardecer_calido", sol_hacia=(0, 1))` sustituye al cielo en degradado y ya pone el sol: quita tu mundo, tu disco de sol y tu
  luz SUN principal. Usa info["horizonte"] como color de la niebla, y poca niebla, para que no tape las texturas.
- `ph.textura(material, "asfalto")` en las superficies GRANDES o cercanas (suelo, paredes, muebles). Los objetos con color propio siguen lisos.
- Mantén la paleta del video: elige el cielo por la emoción de la escena y usa `tinte`. Debe seguir viéndose de la misma familia que el 2D.
- En «estudio», «interior» y «ciudad_noche» usa camara=False (que no se vea la foto de un lugar real).
"""
        gui = AYUDAS / "guias"
        if (gui / "camara" / "SKILL.md").exists() and (gui / "modelado" / "SKILL.md").exists():
            shutil.copytree(gui, d / "guias", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
            txt += """
GUÍAS (léelas antes de escribir código; en inglés, tú trabajas en español):
- guias/camara/SKILL.md: lente, encuadre, movimiento de cámara, ritmo y PESO (que nada flote ni arranque y pare todo a la vez). Para el movimiento
  que elijas, su ficha en guias/camara/references/camera-moves.md; para objetos que caen, frenan o cargan, references/motion-principles.md.
- guias/modelado/SKILL.md: geometría que encaja y materiales. Si el protagonista de la toma se ve de cerca, lee references/detailing.md: nada de cajas
  sueltas, usa biseles y detalle en 3 escalas. Antes de usar API de Blender, references/gotchas.md (usamos Blender 5.3).
- Si una guía contradice este encargo, MANDA este encargo (EEVEE rápido, 30 fps, 9:16, tiempos de render, carpeta). No instales nada.
"""
        return txt
    except Exception as e:
        log.warning("Tomas 3D: no pude preparar las ayudas de Blender (%s); sigo sin ellas.", str(e)[:150])
        return ""


def _encargo(plan: dict, n_max: int, nicho: str, ayudas: str = "") -> str:
    escenas = "\n".join(f"  escena {e['indice']}: {e['t0']:.2f}-{e['t1']:.2f} s · {e.get('texto_en_pantalla', '')}"
                        for e in plan.get("escenas", []))
    lineas = "\n".join(f"  [{l['t0']:.2f}-{l['t1']:.2f}] (esc. {l['escena']}) {l['texto']}" for l in plan.get("lineas", []))
    try:
        from .agents.crew import ordenes
        _o = ordenes("Tomas 3D (Blender)")
    except Exception:
        _o = ""
    return _o + f"""Eres el director de fotografía 3D de Trendverso. Vas a crear las TOMAS 3D que el video necesite (de 1 a {n_max}) cinematográficas en Blender
para el video «{plan.get('titulo', '')}». El resto del video es animación 2D; tus tomas son los momentos "wow".
{('Estilo visual del nicho viral que imitamos: ' + nicho) if nicho else ''}

GUION CON TIEMPOS (segundos):
{lineas}
ESCENAS:
{escenas}
{ayudas}
1. Elige TODOS los momentos donde una toma 3D aporte de verdad (sin límite fijo: si el video mejora con 4, 5 o 6 tomas, hazlas; regla del autor, 7 dic 2026): un vehículo en acción, un lugar, un objeto clave, un paisaje,
   un fenómeno. Cada toma dura lo que dura ese tramo de voz (entre 3 y 8 s; usa t0/t1 de las líneas o escenas).
2. Lee el ejemplo ejemplo_atenas_747.py (un jumbo rozando tejados al atardecer): copia su esqueleto (argumentos, --preview,
   --frames, materiales con mat(), add_box/mesh_obj con bmesh, cielo con degradado, bruma en un cubo de volumen — NO en el
   mundo —, cámara con keyframes, guardado de PNG) y escribe toma1.py, toma2.py… en esta carpeta.
   Cambios obligatorios: FPS = 30, SECONDS = duración de tu toma, render final EEVEE a 720x1280 (el pipeline lo escala a
   1080x1920). VELOCIDAD (10 dic 2026: varias tomas pasaban de 1 hora y se perdían): scene.eevee.taa_render_samples = 16,
   sin volumétricos en el render final (la bruma del preview cámbiala por un degradado o niebla de mundo barata), sin
   desenfoque de movimiento, sombras suaves apagadas. Cada toma debe renderizarse en menos de 15 minutos.
3. Modelos hechos con código: no descargues nada (cielos y texturas, solo los de ph.py), sin texto dentro de la escena, sin marcas inventadas (aviones, autos, edificios genéricos; el logo de la herramienta o marca de la que habla el video sí puede ir),
   sin personas reales ni personajes con derechos. Si hace falta gente, siluetas simples y lejanas.
   Que se vea cinematográfico: cámara que se mueve, luz con dirección y color, bruma, escala real, algo que pasa.
   ACABADO (el autor, 22 dic 2026): que se vea mejor de lo mínimo que cumple: bordes biselados, materiales con textura, luz de
   relleno y de borde, y detalle creíble en el objeto principal, sin pasar del tiempo de render de arriba.
4. PRUEBA cada toma (obligatorio) con cuadros de baja resolución y MÍRALOS con Read:
   `{BLENDER} -b -P tomaK.py -- prevK --preview --frames 1,MITAD,FINAL`
   (el modo --preview usa Cycles al 25 %; tarda ~1 min). Corrige encuadre, exposición (que no quede oscuro),
   formas raras o piezas que atraviesan cosas. Máximo 4 rondas por toma.
5. MINIATURA 3D: escribe también miniatura3d.py (mismo esqueleto) que renderice UNA imagen fija 1080x1920 para la
   portada del video: el protagonista 3D grande y dramático en los 2/3 de abajo, ángulo heroico, luz contrastada, colores
   saturados, y deja limpia (cielo/fondo) la zona donde las portadas del nicho ponen el texto (si no se sabe, el tercio de arriba).
   Imita la composición de las portadas del nicho (encuadre, protagonista, colores) según la línea «Miniatura del nicho». Pruébala con
   `{BLENDER} -b -P miniatura3d.py -- prevM --preview --frames 1` y mírala.
6. Escribe tomas.json: [{{"archivo": "toma1.py", "t0": 12.3, "t1": 18.1, "escena": 3, "descripcion": "…"}}, …]
   (t0/t1 = dónde va en el video; la duración del script debe coincidir).
Solo puedes escribir en esta carpeta. Al final responde en 2 líneas qué tomas hiciste."""


def tomas(ctx, settings, slug: str, pub: Path, plan: dict, nicho: str = "", n_max: int = 2) -> list[dict]:
    """Crea y renderiza las tomas 3D. Devuelve [{src, t0, t1, escena, descripcion}] (vacío si algo falla)."""
    if not disponible():
        log.warning("Tomas 3D: no encuentro Blender o el ejemplo; sigo sin 3D.")
        return []
    d = (ctx.run_dir / "toma3d").resolve()   # absoluta: Blender corre con cwd=d y una ruta relativa se duplicaría
    d.mkdir(parents=True, exist_ok=True)
    pub = Path(pub).resolve()
    shutil.copy(EJEMPLO, d / "ejemplo_atenas_747.py")
    from .providers_router import find_agy, find_claude, run_agent_cli
    if not (find_claude() or find_agy()):
        return []
    permitidas = f"Read,Write,Edit,Glob,Grep,Bash({BLENDER}:*),Bash(ls:*),Bash(mkdir:*)"
    ya = d / "tomas.json"
    reusar = ya.exists() and all((d / str(t.get("archivo", ""))).exists() for t in json.loads(ya.read_text(encoding="utf-8")) or [{}])
    if reusar:
        log.info("Tomas 3D: ya están diseñadas (tomas.json); solo las renderizo.")
    else:
        log.info("Tomas 3D: el agente diseña y prueba las tomas en Blender (15-30 min)…")
    try:
        if reusar:
            raise StopIteration
        _, text_out, used_prov = run_agent_cli(
            "toma3d",
            settings,
            prompt=_encargo(plan, n_max, nicho, preparar_ayudas(d)),
            cwd=d,
            tools_claude="Read,Write,Edit,Glob,Grep,Bash",
            allowed_tools_claude=permitidas,
            timeout=int(os.getenv("TOMA3D_TIMEOUT", "5400")),
            model_override=os.getenv("TOMA3D_MODEL", "opus"),
        )
        log.info("Tomas 3D (%s): %s", used_prov, text_out[:300].replace("\n", " "))
    except subprocess.TimeoutExpired:
        log.warning("Tomas 3D: el agente tardó demasiado; uso lo que haya dejado.")
    except StopIteration:
        pass
    except Exception as e:
        log.warning("Tomas 3D: el agente falló (%s); uso lo que haya dejado.", str(e)[:150])
    try:
        lista = json.loads((d / "tomas.json").read_text(encoding="utf-8"))
    except Exception:
        log.warning("Tomas 3D: no hay tomas.json; sigo sin 3D.")
        return []
    hechas = []
    import time as _t
    t_ini = _t.monotonic()
    tope_toma = int(os.getenv("TOMA3D_RENDER_TIMEOUT", "1500"))      # 25 min por toma (antes 60)
    tope_total = int(os.getenv("TOMA3D_PRESUPUESTO", "2700"))        # 45 min para todas las tomas
    for k, t in enumerate(lista[:n_max], 1):
        script = d / str(t.get("archivo", ""))
        if not script.exists():
            continue
        if _t.monotonic() - t_ini > tope_total:
            log.warning("Tomas 3D: se acabó el tiempo de render 3D (%d min); sigo sin las tomas restantes.", tope_total // 60)
            break
        frames = d / f"frames{k}"
        if frames.exists():
            shutil.rmtree(frames, ignore_errors=True)
        log.info("Tomas 3D: renderizando %s (EEVEE 1080x1920)…", script.name)
        try:
            rb = subprocess.run([BLENDER, "-b", "-P", str(script), "--", str(frames)], cwd=d, capture_output=True,
                                text=True, timeout=tope_toma)
            if not any(frames.glob("f_*.png")):
                (d / f"blender_toma{k}.log").write_text((rb.stdout or "")[-4000:] + "\n" + (rb.stderr or "")[-4000:], encoding="utf-8")
                raise RuntimeError(f"Blender no generó cuadros (ver toma3d/blender_toma{k}.log)")
            dst = pub / f"toma3d_{k}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-i", str(frames / "f_%04d.png"),
                            "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", str(dst)], check=True)
            shutil.copy(dst, d / dst.name)
            shutil.rmtree(frames, ignore_errors=True)
            hechas.append({"src": f"runs/{slug}/{dst.name}", "t0": float(t["t0"]), "t1": float(t["t1"]),
                           "escena": t.get("escena"), "descripcion": t.get("descripcion", "")})
        except subprocess.TimeoutExpired:
            log.warning("Tomas 3D: %s pasó de %d min; no intento las demás (hoy Blender va lento).", script.name, tope_toma // 60)
            break
        except Exception as e:
            log.warning("Tomas 3D: %s falló (%s)", script.name, str(e)[:200])
    mini = d / "miniatura3d.py"
    if mini.exists():
        try:
            fr = d / "frames_mini"
            subprocess.run([BLENDER, "-b", "-P", str(mini), "--", str(fr), "--frames", "1"], cwd=d,
                           capture_output=True, text=True, timeout=900)
            png = sorted(fr.glob("*.png"))
            if png:
                shutil.copy(png[0], pub / "miniatura3d.png")
                shutil.copy(png[0], d / "miniatura3d.png")
                log.info("Tomas 3D: fondo de miniatura listo.")
            shutil.rmtree(fr, ignore_errors=True)
        except Exception as e:
            log.warning("Tomas 3D: la miniatura 3D falló (%s)", str(e)[:200])
    log.info("Tomas 3D listas: %d", len(hechas))
    return hechas


def instrucciones(hechas: list[dict]) -> str:
    """Texto para el encargo del animador libre."""
    if not hechas:
        return ""
    filas = "\n".join(f"- {h['src']} → de {h['t0']:.2f} s a {h['t1']:.2f} s (escena {h['escena']}): {h['descripcion']}"
                      for h in hechas)
    return f"""
TOMAS 3D YA RENDERIZADAS (obligatorio usarlas): son videos verticales 1080x1920, 30 fps, sin audio.
{filas}
Ponlas a pantalla completa en su tramo con <Sequence from={{Math.round(t0*30)}} durationInFrames={{…}}> y
<OffthreadVideo src={{staticFile(src)}} muted /> (de 'remotion'); entra y sal con tu transición del estilo, y encima van
los subtítulos y, si ayuda, un rótulo corto. No las tapes con otros dibujos. Revisa un cuadro de prueba dentro de cada toma.
"""
