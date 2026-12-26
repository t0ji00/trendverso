"""Animador con Lemo-Opuscar: Claude Code dirige y programa un film a partir de story.json.

Requiere el plugin instalado en la Mac (claude plugin install lemo-opuscar@lemolab) y una sesión
de Claude Code. Es más lento y gasta más que Remotion; si falla, el pipeline usa Remotion.
"""

from __future__ import annotations

import json
import os

import logging
import shutil
import subprocess
from pathlib import Path

from .config import Settings
from .models import RunContext

log = logging.getLogger(__name__)

MASCOTA_SVG = Path(__file__).resolve().parent.parent / "marca" / "logos-y-banners" / "mascota.svg"
MASCOTA = ("joven de piel morena, rizos pequeños arriba con los lados cortos, sin barba, polo negro "
           "con una insignia de un planeta morado con anillo naranja")

PROMPT = """/lemo-opuscar:lemo-opuscar
Haz un film {orient} {size} en el estilo {style} de la biblioteca, a partir de story.json (en esta carpeta).
No hay nadie para responder preguntas: decide tú lo que falte. Pero SIGUE EL MÉTODO COMPLETO de la biblioteca
(AGENTS.md, DIRECTOR.md, TECHNIQUE.md); la calidad importa más que la velocidad:
1. Lee STYLE.md del estilo y escribe lemo/TREATMENT.md (tres estructuras, guion de tomas, mapa de cues).
2. Usa el motor del estilo (lee DEMO.md y el código del demo DESPUÉS del tratamiento) y dibuja TODO en
   código: personajes, escenarios, tarjetas, texto. PROHIBIDO usar las imágenes de images/ o cualquier imagen
   generada por IA. PROHIBIDO un pase de diapositivas o un zoom sobre imágenes fijas.
   IMÁGENES REALES (refs.json, carpeta refs/, todas con licencia libre): las de uso «referencia» MÍRALAS con Read
   antes de dibujar y copia su forma real (silueta, proporciones, arquitectura, ropa, objetos) en tus dibujos de
   código. Las de uso «insertar» puedes mostrarlas DENTRO del film en su escena: enmarcadas con el estilo, entrada
   animada y movimiento suave, 2-5 s cada una, máximo el 20 % del film, nunca a pantalla completa, y con un crédito
   pequeño legible junto a la foto («autor · licencia», 22-26 px). Si no aportan, no las uses.
   Si el tema es una marca, película o franquicia: NO dibujes sus personajes, logos, naves, tipografías ni
   escenas reconocibles; represéntalo con elementos genéricos (fechas, cifras, siluetas abstractas, iconos propios).
3. La página es lemo/index.html con window.render(t) y se renderiza con core/render/video.mjs
   (--size {size}). Movimiento en cada escena; ninguna toma fija de más de 4 s.
4. AUDIO TERMINADO: la pista final ya está mezclada en audio/mix.wav (tu voz + música + efectos, {dur:.2f} s).
   Úsala como ÚNICA pista, tal cual: no generes voz, música, efectos ni mezcla propia y no la recortes.
   El film dura exactamente {dur:.2f} s.
   SINCRONÍA (lo más importante): sigue storyboard.json (segundos absolutos de la pista) y audio/timing.json
   (cada palabra con su segundo). Cada texto en pantalla entra en el segundo EXACTO en que la voz dice esa
   palabra (storyboard.shots[].texts[].at); cada efecto de storyboard.sfx tiene un movimiento visual en ese
   mismo instante (corte, golpe, aparición); los momentos de música (build/stop/drop) se ven en pantalla.
   Las escenas empiezan en story.json scenes[].start; entre escenas hay un respiro: úsalo para la transición.
   APERTURA: de {t0:.1f} a {t1:.1f} s el tema en letras ENORMES: «{topic}», ocupando al menos el 80 % del ancho
   (cuerpo de 170-260 px, en 1-2 líneas), centrado y con entrada animada; la mascota no aparece todavía.
   Sin logos ni tipografías de marcas (tipografía del estilo).
   DATOS: fechas, años y cifras en pantalla SOLO como están en story.json; no inventes ni cambies ninguno.
   ACABADO PROFESIONAL: jerarquía tipográfica clara, márgenes seguros (nada a menos de 80 px del borde, nada
   cortado), easing en todo movimiento, nada quieto más de 3 s, textos que entran y salen con animación,
   subtítulos con la palabra clave resaltada y sin tapar la mascota ni los textos grandes.
5. Respeta el método de retención: gancho legible en el primer segundo, contador de pasos (campo step),
   palabra clave (keyword) resaltada en los subtítulos, giro y cierre que rima con el gancho.
6. Personaje guía: la mascota OFICIAL de Trendverso está en {mascota_svg}. Cópiala a lemo/ y úsala tal cual
   (inline): NO la redibujes ni cambies rasgos, colores, peinado o ropa, y no inventes otro guía ni robot.
   Solo puedes moverla/escalarla entera, animar la boca (#boca) solo mientras hay voz y parpadear los ojos
   (#ojo-izq, #ojo-der). Aparece en los momentos de storyboard.mascot, completa (nunca cortada por el borde).
   ZONAS (1080x1920): la mascota vive SOLO en su zona, esquina inferior derecha (x 760-1040, y 1380-1700),
   ~260 px de alto; los textos y gráficos van en x 80-1000, y 160-1360 (si la mascota está visible, nada
   entra en su zona); subtítulos en y 1720-1840. Ningún texto puede quedar tapado ni cortado: compruébalo en
   la hoja de contacto y corrige antes de entregar.
6b. ESTILO DE PERSONAJES ELEGIDO POR EL AUTOR: «PLANO MODERNO» (obligatorio en TODOS los personajes y videos).
   Antes de dibujar, MIRA con Read {refs_estilo}/estilo_plano_moderno.png y LEE el código fuente
   {refs_estilo}/estilo_plano_moderno.svg: ese es el estilo exacto. Reglas del estilo:
   - Vector limpio SIN CONTORNOS: formas planas redondeadas, 1 tono base + 1 tono de sombra (misma tinta, más
     oscura, ~35 % opacidad o color propio) del lado contrario a la luz. Sin degradados en el personaje.
   - Cabeza redonda grande (~1/4-1/3 del alto), orejas como círculos, ojos óvalo oscuro con 1 brillo blanco,
     cejas como trazos redondeados gruesos que actúan, nariz como curva corta del tono sombra, boca plana
     (sonrisa con dientes, abierta, cerrada, sorpresa, enojo) sincronizada con la voz. Pelo por bloques/círculos
     superpuestos del mismo color (rizos, coleta, calvo… según el personaje).
   - Cuerpo como forma suave (torso redondeado), brazos como trazos gruesos con extremos redondos (stroke-linecap
     round) y manos/puños redondos con 1 dedo cuando señalan. Ropa en colores planos con un pliegue de sombra.
   - Cada personaje con silueta y paleta propias (altura, peinado, ropa, tono de piel); fondos con color,
     estrellas/formas planas, planetas y objetos en el mismo lenguaje plano (como el planeta de la referencia).
   - Hazlo como FUNCIÓN reutilizable drawPerson(ctx, {{x, y, escala, piel, pelo, ropa, pose, boca, cejas, t}}) para
     que todos los personajes compartan el estilo; animación: respiración leve, parpadeo cada 2-4 s, gestos con
     anticipación y easing, brazos que señalan lo que se dice, cabeza que se inclina, rebote suave al hablar.
   - Personajes PROPIOS: personas reales como caricatura genérica respetuosa en este estilo (sin buscar parecido),
     nada de personajes, trajes, máscaras o símbolos de franquicias (Marvel, etc.).
   - MÁS EMPEÑO: más tomas por escena (cambia de plano cada 2-3 s), transiciones con movimiento (barridos,
     zoom, parallax de 3 planos), objetos que entran con rebote, y al menos 1 momento "wow" por escena.
   - CONTROL: renderiza 3 cuadros con still.mjs (primer plano del personaje, escena completa, gesto) y compáralos
     con la referencia; si no se parecen al estilo plano moderno, corrige antes de seguir.
6c. REGLAS DURAS (el último video se rechazó por esto; si alguna falla, el video NO se entrega):
   - TEXTO SIEMPRE COMPLETO: ningún título, tarjeta ni subtítulo puede salirse de la pantalla ni de su caja.
     Usa una función fitText(ctx, texto, maxAncho, tamañoMax) que mida con ctx.measureText y reduzca el tamaño
     o parta en 2-3 líneas hasta que quepa en x 80-1000. Subtítulos: caja centrada de máx. 920 px, en 1-2 líneas,
     tipografía ≥ 44 px; si no cabe, pártelos por frases según los tiempos. Nada de palabras cortadas como
     "OOMSDA" o "TRES UNIVERSO".
   - PERSONAJES EN ESTILO PLANO MODERNO EN ≥ 70 % DE LAS TOMAS, grandes (35-60 % del alto), actuando la frase:
     el narrador/presentador, el público, los actores como caricaturas genéricas, fans, periodistas… Las tarjetas,
     calendarios y diagramas acompañan a un personaje, no lo reemplazan. Siluetas negras o máscaras flotando NO
     cuentan como personaje. Cajas o paneles vacíos están prohibidos.
   - TIEMPO: tienes hasta 80 minutos; úsalos. Antes de entregar, renderiza una hoja de contacto cada 3 s, mírala
     con Read y escribe en lemo/CONTROL.md, toma por toma, si cumple (texto completo, personaje en estilo plano,
     sin cajas vacías). Corrige todo lo que falle y repite la hoja hasta que todas las tomas pasen.
7. Revisa tu trabajo antes de entregar: hoja de contacto con still.mjs cada 2 s, corrige y vuelve a mirar.
Formato: {fmt}. Promesa: {promise}
{extra}
Entrega el video final como lemo/film.mp4 y responde solo con su ruta."""


def _look(art: dict) -> str:
    try:
        from .agents.crew import LOOK_DESC
    except Exception:
        LOOK_DESC = {}
    lk = art.get("look") or "cartoon-brillante"
    return (f"\nLOOK VISUAL OBLIGATORIO de este video: «{lk}» — {LOOK_DESC.get(lk, lk)}. Adapta el estilo de la biblioteca "
            "a este look (paleta, luz, texturas, tipografía) para que NO se parezca a los videos anteriores.\n"
            "COLOR Y PERSONAJES (el autor se quejó del último: oscuro, bloques abstractos y casi sin personajes): fondos con "
            "color y luz (nada de negro o gris casi negro salvo look noir); en al menos 6 de cada 10 tomas hay PERSONAJES "
            "dibujados grandes (40-70 % del alto de la pantalla) que actúan la frase: público, fans, narrador, testigos, "
            "versiones caricaturizadas y genéricas de los roles; los cubos, fichas y diagramas solo acompañan. Nada de "
            "escudos, estrellas, cascos ni símbolos que imiten a los de Marvel u otras franquicias.")


def _lecciones() -> str:
    try:
        from .agents.crew import lecciones
        txt = lecciones("Animación y dibujo")
    except Exception:
        txt = ""
    return ("\nLECCIONES DE VIDEOS ANTERIORES (este video debe ser MEJOR que el último; cúmplelas todas):\n" + txt) if txt else ""


def available() -> bool:
    from .providers_router import find_agy, find_claude
    return find_claude() is not None or find_agy() is not None


def limit_wait_seconds(text: str, now=None) -> int | None:
    """Si Claude Code dice que se alcanzó el límite del plan ("resets 2:30am"), segundos hasta esa hora."""
    import re
    from datetime import datetime, timedelta
    m = re.search(r"hit your .{0,20}limit.*?resets\s+(\d{1,2})(?::(\d{2}))?\s*([ap]m)", text, re.I | re.S)
    if not m:
        return None
    h, mi, ap = int(m.group(1)) % 12, int(m.group(2) or 0), m.group(3).lower()
    h += 12 if ap == "pm" else 0
    now = now or datetime.now()
    t = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if t <= now:
        t += timedelta(days=1)
    return int((t - now).total_seconds()) + 120


def _board(ctx: RunContext) -> dict:
    try:
        return json.loads((ctx.run_dir / "storyboard.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def _art(ctx: RunContext) -> dict:
    try:
        return json.loads((ctx.run_dir / "art.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def _music_brief(ctx: RunContext) -> str:
    """La música que decidieron los investigadores en el debate (o una regla por tono si no hay)."""
    try:
        m = json.loads((ctx.run_dir / "debate.json").read_text(encoding="utf-8"))["juez"]["music"]
        return (f"energía {m['energy']}, {m['bpm']} BPM, {m['genre']} (decidido en el debate: {m['why']}).")
    except Exception:
        return ("elígela según el tono: movida 110-125 BPM (dembow/afro/house latino) para tendencias, humor, "
                "sorpresa o dinero; media 90-105 BPM para curiosidades; tranquila/cinematográfica 70-90 BPM "
                "para ciencia, historia, misterio o temas serios. Anota tu elección en TREATMENT.md.")


def render(ctx: RunContext, settings: Settings) -> Path:
    """Dirige el film con Lemo; si se agota el límite del plan, espera a que se renueve y reintenta (máx. 6 h)."""
    import time
    for attempt in range(3):
        try:
            return _render(ctx, settings)
        except LimitReached as e:
            if attempt == 2 or e.wait > 6 * 3600:
                raise
            log.warning("Límite del plan de Claude alcanzado; espero %d min y continúo con Lemo.", e.wait // 60)
            time.sleep(e.wait)
    raise RuntimeError("Lemo no pudo completar el film.")


class LimitReached(RuntimeError):
    def __init__(self, wait: int):
        super().__init__(f"límite del plan; se renueva en {wait // 60} min")
        self.wait = wait


def _render(ctx: RunContext, settings: Settings) -> Path:
    story = ctx.story
    long = story.format == "largo"
    style = settings.lemo_style_long if long else (settings.lemo_style_explainer if story.format == "explicativo" else settings.lemo_style_story)
    extra = ("VIDEO LARGO (5-10 min): constrúyelo por capítulos (campo chapter), un archivo de escenas por capítulo, "
             "renderiza por tramos con ?from=&to= si hace falta y únelos. Cada capítulo abre con su título en pantalla. "
             "Una metáfora visual única recorre todo el video (como un recorrido o una máquina de 8 piezas numeradas) "
             "y cada pieza (campo beat) se nota en pantalla. Varía las tomas: nada de la misma composición más de 6 s.") if long else ""
    if style == "auto":
        style = ("que mejor encaje con el tema, eligiendo entre iso-infographic, lowpoly-island, "
                 "assembly-line-diagram, flat-space-explainer y dark-keynote (anota tu elección en TREATMENT.md)")
    board = _board(ctx)
    tc = board.get("title_card") or {}
    art = _art(ctx)
    if art.get("style") and not long:
        style = art["style"]
    prompt = PROMPT.format(dur=float(board.get("duration") or sum(s.duration for s in story.scenes)),
                           topic=(story.topic or tc.get("text") or story.title).upper(),
                           t0=float(tc.get("t0", 0.0)), t1=float(tc.get("t1", 1.8)), style=style, fmt=story.format, promise=story.promise, mascota=MASCOTA, mascota_svg=str(MASCOTA_SVG),
                           refs_estilo=str(Path(__file__).resolve().parent.parent / "marca" / "referencias"),
                           orient="horizontal" if long else "vertical", size="1920x1080" if long else "1080x1920",
                           extra=extra + _look(art) + _lecciones())
    from .providers_router import run_agent_cli
    log.info("Lemo (%s): dirigiendo el film; puede tardar 20-40 min…", style)
    proc, text_out, used_prov = run_agent_cli(
        "animador",
        settings,
        prompt=prompt,
        cwd=ctx.run_dir,
        tools_claude="Bash,Read,Write,Edit,Glob,Grep,Skill",
        allowed_tools_claude="Bash,Read,Write,Edit,Glob,Grep,Skill",
        timeout=settings.lemo_timeout * (4 if long else 1),
        model_override=settings.lemo_model,
        output_format="text",
    )
    (ctx.run_dir / "lemo_log.txt").write_text((proc.stdout or "") + "\n--- stderr ---\n" + (proc.stderr or ""), encoding="utf-8")
    log.info("Lemo ejecutado con proveedor: %s", used_prov)
    wait = limit_wait_seconds(proc.stdout + proc.stderr)
    done = (ctx.run_dir / "lemo" / "film.mp4").exists() and (ctx.run_dir / "lemo" / "TREATMENT.md").exists()
    if wait is not None and not done:   # si el film ya quedó hecho, el límite al final no importa
        raise LimitReached(wait)
    out = ctx.run_dir / "lemo" / "film.mp4"
    if not out.exists():
        found = sorted((ctx.run_dir / "lemo").rglob("*.mp4"), key=lambda p: p.stat().st_mtime) if (ctx.run_dir / "lemo").exists() else []
        found = [p for p in found if "/out/" not in str(p)]
        if not found:
            raise RuntimeError(f"Lemo no entregó video (mira lemo_log.txt). Salida: {proc.stdout[-300:]}")
        out = found[-1]
    # Control de calidad: sin tratamiento ni página propia, es un atajo (diapositivas) y no se acepta.
    lemo_dir = ctx.run_dir / "lemo"
    if not (lemo_dir / "TREATMENT.md").exists() or not (lemo_dir / "index.html").exists():
        raise RuntimeError("Lemo no siguió el método (falta TREATMENT.md o index.html); se descarta.")
    final = ctx.run_dir / "video.mp4"
    mix = ctx.run_dir / "audio" / "mix.wav"
    if mix.exists():  # la imagen es de Lemo; el sonido siempre es nuestra mezcla (voz intacta)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-i", str(mix), "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                        str(final)], check=True)
    else:
        shutil.copyfile(out, final)
    watermark(ctx, final)
    return final


def watermark(ctx: RunContext, video: Path) -> None:
    """Marca de agua (logo + TRENDVERSO) en todo el video; esquina y opacidad las decide Arte y mascota."""
    logo = Path(__file__).resolve().parent.parent / "marca" / "logos-y-banners" / "marca_agua.png"
    if not logo.exists() or not video.exists():
        return
    wm = _art(ctx).get("watermark") or {}
    op = min(0.9, max(0.7, float(wm.get("opacity", 0.8))))
    x = "W-w-36"   # 10 dic 2026 (el autor): tapaba letras; siempre arriba-derecha, en la zona que el animador deja libre
    tmp = video.with_name("video_wm.mp4")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(logo), "-filter_complex",
                        f"[1:v]scale=300:-1,format=rgba,colorchannelmixer=aa={op:.2f}[w];[0:v][w]overlay={x}:40",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", "-movflags", "+faststart", str(tmp)], check=True)
        os.replace(tmp, video)
        log.info("Marca de agua aplicada (%s, %.0f%%).", wm.get("corner", "arriba-derecha"), op * 100)
    except Exception as e:  # nunca perder el video por la marca de agua
        log.warning("No pude poner la marca de agua: %s", e)
        tmp.unlink(missing_ok=True)
