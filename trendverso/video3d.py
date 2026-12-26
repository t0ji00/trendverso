"""Video 3D COMPLETO (el autor, 24 dic 2026): todo el video en Blender con el motor propio de herramientas/blender/video3d.

Entra por libre.render cuando TV_3D_COMPLETO=1 (tema con [3D] en la cola). Voz, música, efectos, revisión, miniaturas y agenda son los de siempre.
1. Un agente escribe guion.py (las tomas) y se corrige mirando pruebas.  2. Se comprueba que no haya huecos ni errores y se mide el movimiento.
3. El corrector mira cuadros; solo con nota de 4 o menos se rehace.  4. Blender dibuja (dos tomas a la vez, se puede retomar).  5. Remotion pone pausa, subtítulos y cierre."""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

log = logging.getLogger("trendverso.video3d")
ROOT = Path(__file__).resolve().parent.parent
MOTOR = ROOT / "herramientas" / "blender" / "video3d"
POLY = ROOT / "herramientas" / "blender" / "polyhaven"
KIT = ROOT / "animador-remotion"
BLENDER = os.getenv("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
FPS = 30
PCT, TAA = os.getenv("VIDEO3D_PCT", "100"), os.getenv("VIDEO3D_MUESTRAS", "32")   # 24 dic 2026 (el autor): la mayor calidad posible; medido en su Mac, unos 2,7 s por cuadro
# acabado de cine: contraste suave, resplandor en las luces, viñeta y grano fino
ACABADO = ("scale=1080:1920:flags=lanczos,format=gbrp,curves=all='0/0 0.25/0.225 0.5/0.505 0.78/0.81 1/1',split[a][b];[b]scale=270:480,curves=all='0/0 0.62/0 1/0.9',gblur=sigma=9,scale=1080:1920:flags=bilinear[c];"
           "[a][c]blend=all_mode=screen:all_opacity=0.42,vignette=angle=0.42,noise=alls=5:allf=t+u,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")


def pedido() -> bool:
    return os.getenv("TV_3D_COMPLETO", "").strip().lower() in ("1", "si", "sí")


def buscar_pausa(lineas: list[dict], palabras: list[dict], dur: float) -> dict | None:
    """La frase de mitad que pide like y seguir → {t0, t1, like, sigue}. None si el guion no la trae."""
    pide = re.compile(r"\blikes?\b|me gusta|s[ií]gue(me|nos)\b", re.I)
    cand = [i for i, l in enumerate(lineas) if pide.search(l["texto"]) and .22 * dur < l["t0"] < .74 * dur]
    if not cand:
        return None
    i = min(cand, key=lambda k: abs(lineas[k]["t0"] / dur - .45))
    a = float(lineas[i]["t0"])
    sig = float(lineas[i + 1]["t0"]) if i + 1 < len(lineas) else dur
    b = min(max(float(lineas[i]["t1"]) + .12, a + 2.0), sig - .02, a + 7)
    if b - a < 1.2:
        return None
    ws = [w for w in palabras if a - .05 <= w["t0"] < b]
    like = next((w["t0"] for w in ws if re.search(r"^likes?\b|^gusta", w["w"], re.I)), None)
    sigue = next((w["t0"] for w in ws if re.search(r"^s[ií]gue", w["w"], re.I)), None)
    like = like if like is not None else (sigue - .45 if sigue else a + .9)
    sigue = sigue if sigue is not None else like + .5
    return {"t0": round(a, 3), "t1": round(b, 3), "like": round(max(a + .3, like), 3), "sigue": round(min(sigue, b - .5), 3)}


def _cierre(plan: dict) -> dict:
    """La placa de redes entra cuando la voz pide seguir al final."""
    dur = plan["duracion"]
    fin = [w for w in plan["palabras"] if w["t0"] > dur - 9]
    s = next((w["t0"] for w in fin if re.search(r"^s[ií]g[ua]", w["w"], re.I)), dur - 3)
    red = next((w["t0"] for w in fin if w["t0"] >= s and re.search(r"^redes|^cuentas", w["w"], re.I)), s + .6)
    return {"t0": round(max(dur - 6.5, s - .35), 3), "sigue": round(min(red, dur - .9), 3)}


def _blender(d: Path, *a: str, t: int = 900) -> str:
    r = subprocess.run([BLENDER, "-b", "-P", "tomas.py", "--", *a], cwd=d, capture_output=True, text=True, timeout=t,
                       env={**os.environ, "TV_POLYHAVEN": str(POLY)})
    return (r.stdout or "") + (r.stderr or "")


def _errores(salida: str) -> str:
    m = re.search(r"Traceback.*?(?=\n(?:ERROR EN|Blender quit))", salida, re.S)
    return m.group(0)[-900:] if m else ("" if "ERROR EN" not in salida else salida[-600:])


def _huecos(tomas: dict, pausa: dict | None, dur: float) -> list[str]:
    P = []
    ts = sorted(tomas.items(), key=lambda x: x[1][0])
    if not ts:
        return ["guion.py no tiene tomas"]
    esp = 0.0
    for n, (a, b) in ts:
        if pausa and abs(esp - pausa["t0"]) < .034:
            esp = pausa["t1"]
        if abs(a - esp) > .034:
            P.append(f"{n} empieza en {a:.2f} y debía empezar en {esp:.2f}")
        if pausa and a < pausa["t0"] - .034 and b > pausa["t0"] + .034:
            P.append(f"{n} pasa por encima de la pausa ({pausa['t0']}–{pausa['t1']}): tiene que terminar en {pausa['t0']}")
        esp = b
    if esp < dur - .04:
        P.append(f"la última toma termina en {esp:.2f} y el video dura {dur:.2f}")
    return P


def _encargo(plan: dict, extra: str) -> str:
    lin = "\n".join(f"  [{l['t0']:.2f}–{l['t1']:.2f}] {l['texto']}" for l in plan["lineas"])
    son = "; ".join(f"{e.get('t')}: {e.get('tipo') or e.get('type')}" for e in plan.get("sonido", [])[:40])
    p = plan.get("pausa")
    ya = MOTOR / "mejoras.md"
    log_ = MOTOR / "mejoras_logradas.md"
    return f"""Eres el director de animación 3D de Trendverso. Vas a hacer TODO el video «{plan['titulo']}» en Blender con nuestro motor.
Trabajas en esta carpeta. Lee ENTERO GUIA.md (cómo se escribe y todas las reglas), mira en ejemplos/ cómo se escribió el primer video aprobado y abre ejemplos/mundos_muestra.jpg: son los escenarios nuevos (sección MUNDOS).
{('Lee también mejoras.md: lo que salió flojo en los videos anteriores; en este no se repite.' if ya.exists() else '')}
{('Lee mejoras_logradas.md: lo que cada video ya hizo mejor que el anterior; todo eso se mantiene.' if log_.exists() else '')}
CALIDAD (el autor, 24 dic 2026: «la mayor calidad posible e ir mejorando la animación cada día»): sale un solo video por día, así que hay tiempo. Este video tiene que verse MEJOR que el anterior y estrenar UNA mejora concreta
que se note en pantalla: más peso y anticipación, una actuación más fina, una luz más rica, un lugar con más vida, un movimiento de cámara o una idea visual nueva. Escríbela en mejora_nueva.txt en una sola línea (qué es, en qué tomas y cómo se
hizo, para que el siguiente la repita). Antes de entregar repasa TODAS las tomas y rehaz las tres más flojas.

GUION CON TIEMPOS (segundos; la voz ya está grabada):
{lin}
Dura {plan['duracion']:.2f} s. Las palabras con su segundo están en tiempos.json (úsalas para clavar las acciones a la voz).
PAUSA RÁPIDA: {f"de {p['t0']} a {p['t1']} s no se dibuja nada: una toma termina exactamente en {p['t0']} y la siguiente empieza exactamente en {p['t1']} con la misma pose y la misma acción" if p else "este guion no la trae; no dejes huecos"}.
SONIDOS ya mezclados (haz que algo visible pase en ese segundo): {son or 'ninguno'}
{extra}
QUÉ ENTREGAS
1. guion.py: entre 16 y 28 tomas que cubren de 0 a {plan['duracion']:.2f} sin huecos ni encimes (excepto la pausa). Cada frase tiene una acción que se entiende sin sonido:
   primero escribe plan_tomas.md con una línea por toma (segundos · lugar · qué hace · cámara · qué se mueve detrás) y comprueba que cuente la historia sola.
2. montaje.json: {{"portada": {{"toma": "T01", "cuadro": N, "texto": "2 A 5 PALABRAS", "resalta": "PALABRA"}}, "sin_subtitulos": [], "transiciones": [{{"t": 8.0, "tipo": "circulo", "x": 540, "y": 700}}], "titulos": [{{"t0": 20.1, "t1": 22.0, "texto": "EL TIEMPO", "resalta": "TIEMPO"}}]}} (reglas en GUIA.md)
3. PRUEBA (obligatorio). Blender se llama así, siempre desde esta carpeta:
   {BLENDER} -b -P tomas.py -- --lista tomas.json
   {BLENDER} -b -P tomas.py -- --toma T05 --salida prev --rapida --pct 40 --cuadros 5%,50%,95%
   {BLENDER} -b -P tomas.py -- --toma T05 --revisar eventos.json
   Mira con Read los cuadros de TODAS las tomas (al menos 3 de cada una) y corrige: encuadre, manos y pies, objetos que se atraviesan, textos cortados o sin
   contraste, fondos vacíos o que se vean infinitos, tomas parecidas seguidas. Repite hasta que cada toma se vea terminada. Revisa el movimiento con --revisar.
   No corras el dibujo final: eso lo hace el sistema.
Solo puedes escribir en esta carpeta y no tocas los archivos del motor. Al final responde en 3 líneas qué contaste y en qué lugares."""


def _agente(settings, prompt: str, d: Path) -> str:
    from .providers_router import run_agent_cli
    _, txt, _ = run_agent_cli("toma3d", settings, prompt=prompt, cwd=d, tools_claude="Read,Write,Edit,Glob,Grep,Bash",
                              allowed_tools_claude=f"Read,Write,Edit,Glob,Grep,Bash({BLENDER}:*),Bash(ls:*),Bash(mkdir:*)",
                              timeout=int(os.getenv("VIDEO3D_TIMEOUT", "12600")), model_override=os.getenv("VIDEO3D_MODEL", "opus"))
    return txt[:900]


def _tomas(d: Path) -> tuple[dict, str]:
    if not (d / "guion.py").exists():
        return {}, "falta guion.py"
    s = _blender(d, "--lista", "tomas.json", t=300)
    if "LISTA" not in s:
        return {}, _errores(s) or s[-600:]
    return json.loads((d / "tomas.json").read_text(encoding="utf-8")), ""


def _pruebas(d: Path, tomas: dict, carpeta: str) -> tuple[list[str], list[str]]:
    """tres cuadros por toma en hojas de 8 tomas; devuelve (hojas, errores)"""
    out = d / carpeta
    out.mkdir(exist_ok=True)
    err = []
    for n in tomas:
        if len(list(out.glob(f"{n}_*.jpg"))) >= 3:
            continue
        s = _blender(d, "--toma", n, "--salida", carpeta, "--rapida", "--pct", "35", "--cuadros", "6%,52%,96%", t=900)
        if "ERROR EN" in s or not list(out.glob(f"{n}_*.jpg")):
            err.append(f"{n}: {_errores(s) or 'no dibujó'}")
    hojas, ns = [], sorted(tomas, key=lambda k: tomas[k][0])
    for i in range(0, len(ns), 8):
        fs = [f for n in ns[i:i + 8] for f in sorted(out.glob(f"{n}_*.jpg"))[:3]]
        if fs:
            h = out / f"hoja{i // 8 + 1}.jpg"
            lst = out / f"l{i}.txt"
            lst.write_text("".join(f"file '{f.name}'\n" for f in fs))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", "scale=300:-1,tile=6x4:padding=4", "-frames:v", "1", str(h)], stdin=subprocess.DEVNULL)
            if h.exists():
                hojas.append(str(h.resolve()))
    return hojas, err


def _corrector(ctx, settings, d: Path, tomas: dict, hojas: list[str], comics: bool) -> dict:
    from .libre import PREVIA_SCHEMA
    from .llm import ask_json
    orden = ", ".join(f"{n} ({a:.1f}–{b:.1f}s)" for n, (a, b) in sorted(tomas.items(), key=lambda x: x[1][0]))
    return ask_json(settings, model=os.getenv("MODEL_REVISOR_ANIM", "opus"), effort="high", tools="Read", role="corrector_animacion", schema=PREVIA_SCHEMA,
                    system="Eres el Corrector de animación 3D de Trendverso. Revisas pruebas de un video antes de dibujarlo entero. Ábrelas con Read. Solo problemas reales y concretos: di la toma y qué cambiar.",
                    prompt=(f"Hojas (tres cuadros por toma, en orden: principio, medio y final): {hojas}\nTomas: {orden}\nGuion: "
                            + json.dumps([l["texto"] for l in json.loads((d / 'tiempos.json').read_text(encoding='utf-8'))["lineas"]], ensure_ascii=False)[:5000]
                            + "\nBusca: 1) la imagen no cuenta la frase; 2) fondo vacío, suelo que se pierde o que se vea infinito, lugar sin objetos, piso liso que llena media pantalla, demasiadas tomas oscuras o caras sin luz; 3) manos, brazos o pies rotos, cuerpos que se atraviesan o flotan; "
                              "4) texto cortado, borrado por el brillo o poco legible; 5) persona fuera de cuadro, o diminuta sin motivo (pequeña ante algo enorme a propósito está bien); 6) tomas seguidas casi iguales; 7) algo en la esquina de arriba a la derecha (marca de agua). "
                              "Los personajes son PALITOS EN 3D (líneas negras, cabeza de bola, cara de pocos trazos): es así a propósito. Revisa además: que el gesto de la cara cuadre con la frase; que el tono sea ADULTO (si parece para "
                              "niños es grave); que entre el 30 y el 50 % del video sean ideas visuales sin personaje; que nadie quede con los brazos en cruz (postura sin animar); y que los accesorios de cada persona no cambien entre tomas. "
                            + (" 8) COMICS: si aparece un personaje, traje o parecido de cómic o de anime es grave; el nombre del héroe (o de la obra, si es anime) se lee en un objeto en los primeros 3 s, nunca sobre la persona." if comics else "")
                            + " 9) CIFRAS Y NOMBRES (error real publicado: la voz decía «Luis 25 y Ana 26» y el cartel mostraba lo contrario): compara CADA número, nombre, fecha y porcentaje que se ve con la frase de esa toma. "
                              "Si el cartel dice otra cosa, o la cifra está junto a la persona equivocada, es GRAVE y la nota no pasa de 4."
                            + " nota 1-10."))


def _dibuja(d: Path, tomas: dict) -> None:
    """dos tomas a la vez; si se corta, sigue donde quedó"""
    (d / "cuadros").mkdir(exist_ok=True)
    ns = sorted(tomas, key=lambda k: tomas[k][0] - tomas[k][1])      # las largas primero
    lock, fallos = threading.Lock(), []

    def carril():
        while True:
            with lock:
                if not ns:
                    return
                n = ns.pop(0)
            a, b = tomas[n]
            for intento in (1, 2):
                try:
                    s = _blender(d, "--toma", n, "--salida", "cuadros", "--pct", PCT, "--taa", TAA, t=int(600 + (b - a) * 30 * 14))
                except subprocess.TimeoutExpired:
                    s = "tardó demasiado"
                if "TOMA LISTA" in s:
                    log.info("Video 3D: toma %s lista (%d por dibujar).", n, len(ns))
                    break
                (d / f"error_{n}_{intento}.log").write_text(s[-6000:], encoding="utf-8")
            else:
                with lock:
                    fallos.append(n)

    hilos = [threading.Thread(target=carril) for _ in range(int(os.getenv("VIDEO3D_CARRILES", "2")))]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    if fallos:
        raise RuntimeError(f"Blender no pudo dibujar: {', '.join(sorted(fallos))} (ver video3d/error_*.log)")


def _base(d: Path, tomas: dict, dur: float, dst: Path) -> None:
    """une los cuadros; en la pausa repite el último antes de congelar"""
    seq = d / "seq"
    shutil.rmtree(seq, ignore_errors=True)
    seq.mkdir()
    ult, n = None, int(-(-dur * FPS // 1))
    for f in range(1, n + 1):
        p = d / "cuadros" / f"f{f:05d}.jpg"
        ult = p if p.exists() else ult
        if ult is None:
            raise RuntimeError("falta el primer cuadro")
        os.symlink(ult.resolve(), seq / f"{f:05d}.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(seq / "%05d.jpg"), "-filter_complex", ACABADO, "-c:v", "libx264", "-preset", "fast", "-crf", "13",
                    "-g", "30", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(dst)], check=True, stdin=subprocess.DEVNULL)
    shutil.rmtree(seq, ignore_errors=True)


def _transiciones(m: dict, tomas: dict, pausa: dict | None) -> list[dict]:
    """las del guion, pegadas al corte más cercano; fuera las que caen en la pausa o lejos de un corte"""
    cortes, out = sorted(a for a, _b in tomas.values())[1:], []
    for x in m.get("transiciones") or []:
        try:
            t = min(cortes, key=lambda c: abs(c - float(x["t"])))
        except Exception:
            continue
        if abs(t - float(x["t"])) > .4 or (pausa and pausa["t0"] - .5 < t < pausa["t1"] + .1) or any(abs(t - o["t"]) < .6 for o in out):
            continue
        out.append({"t": round(t, 3), "tipo": x.get("tipo") if x.get("tipo") in ("circulo", "barrido", "zoom", "disuelve") else "disuelve", "x": float(x.get("x", 540)), "y": float(x.get("y", 860)), "dir": 1 if float(x.get("dir", 1)) >= 0 else -1})
    return out


def _portada(ctx, plan: dict, m: dict, slug: str, npx: str) -> None:
    """portada con el mismo dibujo del video y un título corto"""
    p = m.get("portada") or {}
    png = KIT / "out" / f"portada_{slug}.png"
    png.parent.mkdir(exist_ok=True)
    texto = str(p.get("texto") or ctx.story.scenes[0].on_screen_text or ctx.story.title).upper()
    props = {"foto": f"runs/{slug}/miniatura3d.png", "texto": " ".join(texto.split()[:6]), "resalta": str(p.get("resalta") or "").upper(), "abajo": bool(p.get("abajo"))}
    r = subprocess.run([npx, "remotion", "still", "src/video3d/index.tsx", "Portada3D", str(png), f"--props={json.dumps(props)}", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=300)
    if r.returncode or not png.exists():
        log.warning("Portada 3D: no salió (%s)", (r.stderr or r.stdout or "")[-200:])
        return
    for n in ("miniatura_palitos.png", "miniatura.png"):
        shutil.copy(png, ctx.run_dir / n)


def render(ctx, settings) -> Path:
    from .libre import _plan
    os.environ["TV_POLYHAVEN"] = str(POLY)      # lo usan también las pruebas que corre el agente
    slug = ctx.run_dir.name[:40]
    pub = KIT / "public" / "runs" / slug
    pub.mkdir(parents=True, exist_ok=True)
    plan = _plan(ctx, slug, pub)
    d = (ctx.run_dir / "video3d").resolve()
    d.mkdir(exist_ok=True)
    for f in MOTOR.iterdir():
        if f.is_file():
            shutil.copy(f, d / f.name)
    shutil.copytree(MOTOR / "ejemplos", d / "ejemplos", dirs_exist_ok=True)
    (d / "tiempos.json").write_text(json.dumps({"dur": plan["duracion"], "pausa": plan.get("pausa"), "lineas": plan["lineas"], "palabras": plan["palabras"], "sonido": plan["sonido"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    red = (ctx.run_dir / "plataforma.txt").read_text().strip() if (ctx.run_dir / "plataforma.txt").exists() else ""
    comics = red == "instagram"
    try:
        from .agents.crew import ordenes
        extra = ordenes("Animador")
    except Exception:
        extra = ""
    story = ctx.story
    extra += "\nIDEAS DEL GUIONISTA (puedes mejorarlas):\n" + "\n".join(f"  {s.index}. {s.on_screen_text} — {s.visual_prompt[:260]}" for s in story.scenes) + "\n"
    if comics:
        extra += ("COMICS: el protagonista es una persona común ligada al lado cotidiano del héroe (Spider-Man: fotógrafo con mochila; Superman: periodista; Flash: corredor; Hulk: científico), con objetos normales "
                  "de ese mundo. El nombre del héroe se lee en un cartel u objeto antes de los 3 s y vuelve en cada razón. La serie, el número y los autores, en tarjetas sobre una mesa o pared. Nada de personajes ni trajes. Si es anime o manga: mismos palitos, sin copiar su estilo de dibujo, peinados, uniformes ni símbolos.\n")
    elif red == "youtube":
        extra += "PELÍCULA O SERIE: cuenta la trama con nuestros palitos y lugares nuestros, sin copiar escenas, vestuario ni actores. El título se lee en un objeto (cartel de cine, entrada, afiche liso) antes de los 3 s.\n"
    elif red == "facebook":
        extra += "FINANZAS: gente y cosas de la vida diaria (cocina, recibos, alcancía, tienda, oficina). Las cifras del guion se ven en objetos (recibo, pantalla, etiqueta) justo cuando se dicen y exactamente iguales.\n"
    try:
        from .partes import referencias
        extra += referencias(ctx.run_dir, d)
    except Exception as e:
        log.warning("Parte 2: sin referencias de la parte 1 (%s)", str(e)[:120])
    tomas, err = _tomas(d)
    if not tomas:
        log.info("Video 3D completo: %.1f s. El agente escribe y prueba las tomas (1-3 h)…", plan["duracion"])
        log.info("Video 3D (agente): %s", _agente(settings, _encargo(plan, extra), d).replace("\n", " ")[:400])
        tomas, err = _tomas(d)
    for ronda in range(3):
        fallos = ([err] if err else []) + (_huecos(tomas, plan.get("pausa"), plan["duracion"]) if tomas else [])
        hojas: list[str] = []
        if tomas and not fallos:
            hojas, e2 = _pruebas(d, tomas, f"pruebas{ronda}")
            fallos += e2
        nota = {}
        if not fallos and not (d / "revisado.json").exists():
            try:
                nota = _corrector(ctx, settings, d, tomas, hojas, comics)
                (ctx.run_dir / "revision_animacion.json").write_text(json.dumps(nota, ensure_ascii=False, indent=1), encoding="utf-8")
                log.info("Corrector de animación (3D, ronda %d): nota %s/10 — %s", ronda, nota.get("nota"), "; ".join(nota.get("problemas", []))[:400])
            except Exception as e:
                log.warning("Corrector 3D: %s", str(e)[:150])
            if nota.get("nota", 10) <= int(os.getenv("TV_NOTA_REHACER", "4")) and ronda < 2:
                fallos = nota.get("problemas", [])
        if not fallos:
            (d / "revisado.json").write_text(json.dumps(nota, ensure_ascii=False), encoding="utf-8")
            break
        if ronda == 2:
            raise RuntimeError("El guion 3D sigue con fallos: " + "; ".join(fallos)[:300])
        log.info("Video 3D: hay que corregir → %s", "; ".join(fallos)[:300])
        _agente(settings, "Eres el director de animación 3D de Trendverso. Ya escribiste guion.py en esta carpeta (reglas en GUIA.md). Corrige SOLO esto, editando, sin rehacer lo que está bien:\n- "
                + "\n- ".join(fallos) + f"\nPrueba con {BLENDER} -b -P tomas.py -- --toma TXX --salida prev2 --rapida --pct 40 --cuadros 5%,50%,95% y mira los cuadros con Read. Responde en 2 líneas.", d)
        tomas, err = _tomas(d)
    log.info("Video 3D: dibujando %d tomas (2-3 h)…", len(tomas))
    _dibuja(d, tomas)
    _base(d, tomas, plan["duracion"], pub / "base3d.mp4")
    try:
        m = json.loads((d / "montaje.json").read_text(encoding="utf-8"))
    except Exception:
        m = {}
    plan["base"] = f"runs/{slug}/base3d.mp4"
    plan["montaje"] = {"transiciones": _transiciones(m, tomas, plan.get("pausa")), "titulos": m.get("titulos") or [], "sin_subtitulos": m.get("sin_subtitulos") or [], "cierre": _cierre(plan), "usuario": "@trendversotv"}
    (pub / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    pc = d / "cuadros" / f"f{int((m.get('portada') or {}).get('cuadro') or 60):05d}.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pc if pc.exists() else d / "cuadros" / "f00060.jpg"), str(pub / "miniatura3d.png")], stdin=subprocess.DEVNULL)
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    tmp, out = KIT / "out" / f"{slug}_3d.mp4", ctx.run_dir / "video.mp4"
    tmp.parent.mkdir(exist_ok=True)
    r = subprocess.run([npx, "remotion", "render", "src/video3d/index.tsx", "Video3D", str(tmp), f"--props={json.dumps({'planFile': f'runs/{slug}/plan.json'})}", "--concurrency=3", "--crf=17", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=5400)
    if r.returncode or not tmp.exists():
        raise RuntimeError(f"Montaje 3D falló: {(r.stderr or r.stdout)[-300:]}")
    shutil.move(str(tmp), str(out))
    (ctx.run_dir / "animacion.txt").write_text("3d completo\n", encoding="utf-8")
    (ctx.run_dir / "animacion.json").write_text(json.dumps({"pedida": "3d", "usada": "3d", "revision_visual": None}), encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", "fps=1/4,scale=216:384,tile=8x4", "-frames:v", "1", str(ctx.run_dir / "hoja_contacto.jpg")], stdin=subprocess.DEVNULL)
    try:      # la mejora que estrenó este video pasa a ser norma para los siguientes
        nueva = " ".join((d / "mejora_nueva.txt").read_text(encoding="utf-8").split())[:400]
        if nueva:
            f = MOTOR / "mejoras_logradas.md"
            viejo = [x for x in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if x.startswith("- ")]
            f.write_text("# Lo que cada video hizo mejor que el anterior (se mantiene en los siguientes)\n" + "\n".join(([f"- ({ctx.run_dir.name[:13]}) {nueva}"] + viejo)[:40]) + "\n", encoding="utf-8")
    except Exception:
        pass
    try:      # lo que el corrector señaló queda escrito para que el siguiente video salga mejor
        nota = json.loads((d / "revisado.json").read_text(encoding="utf-8"))
        if nota.get("problemas"):
            f = MOTOR / "mejoras.md"
            viejo = [x for x in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if x.startswith("- ")]
            f.write_text("# Lo que hay que mejorar respecto a los videos 3D anteriores\n" + "\n".join(([f"- ({ctx.run_dir.name[:13]}) {p}" for p in nota["problemas"]] + viejo)[:30]) + "\n", encoding="utf-8")
    except Exception:
        pass
    _portada(ctx, plan, m, slug, npx)
    try:
        from .kit import miniaturas
        (ctx.run_dir / "miniatura_palitos.png").exists() or miniaturas(ctx, settings, {"titulo": story.title, "reparto": {}, "fondo": f"runs/{slug}/miniatura3d.png"}, npx)
    except Exception as e:
        log.warning("Miniatura: %s", e)
    try:
        from .lemo import watermark
        watermark(ctx, out)
    except Exception as e:
        log.warning("Marca de agua: %s", e)
    if os.getenv("VIDEO3D_GUARDAR_CUADROS") != "1":
        shutil.rmtree(d / "cuadros", ignore_errors=True)      # unos 1,2 GB
    return out
