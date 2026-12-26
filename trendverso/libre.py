"""Animador libre (3 dic 2026): Claude Code dibuja el video ENTERO en código siguiendo la animación que eligió el juez
(formatos 1-5 de marca/formatos o un estilo de la biblioteca herramientas/animacion: «lemo:<estilo>», «mg:<estilo>»).

Cómo funciona:
1. Prepara en animador-remotion/public/runs/<slug>/ el plan (frases, palabras con tiempos, escenas, duración) y el audio.
2. Copia la guía del estilo a animador-remotion/libre_ref/<slug>/ (para que el agente la lea).
3. Lanza Claude Code como agente dentro de animador-remotion/ con permisos limitados (leer/escribir archivos y SOLO
   `npx tsc` / `npx remotion still` en la terminal). El agente escribe src/libre/Actual.tsx, renderiza cuadros de prueba,
   los mira y corrige.
4. Renderiza la composición «Libre», hace la hoja de contacto, la miniatura y la marca de agua.
5. Siempre deja src/libre/Actual.tsx como estaba (plantilla vacía), para que un error nunca rompa el kit.
Si algo falla, visual_creator vuelve al kit (formato 6).
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

from .config import ROOT, Settings
from .models import RunContext

log = logging.getLogger("trendverso.libre")
KIT = ROOT / "animador-remotion"
ACTUAL = KIT / "src" / "libre" / "Actual.tsx"
PLANTILLA = '''// Plantilla vacía del animador libre. El agente la reemplaza en cada video y el pipeline la restaura al terminar.
import React from "react";
import { AbsoluteFill } from "remotion";
export const Libre: React.FC<{ plan: any }> = () => <AbsoluteFill style={{ background: "#000" }} />;
'''
FORMATOS = {"como_funciona": "1 - Como funciona", "mapa": "2 - Mapas", "fisica": "3 - Fisica",
            "chat": "4 - Chat de personajes", "historia_dibujada": "5 - Historia dibujada"}


HF_VALIDOS = ("hf:film", "hf:story", "hf:look", "hf:motion", "hf:overlays")


def animacion_elegida(ctx: RunContext) -> str:
    """La animación oficial HyperFrames elegida (ANIMACION → TEMA_FIJO → plan.json → pick.trend.summary → hf:film)."""
    forzada = os.getenv("ANIMACION", "").strip()
    if forzada:
        return normalizar_animacion(forzada)
    m = re.search(r"ANIMACI[OÓ]N:\s*([\w:+-]+)", os.getenv("TEMA_FIJO", ""))   # tema de la cola con animación pedida
    if m:
        return normalizar_animacion(m.group(1).strip())
    plan_file = getattr(ctx, "run_dir", None)
    if plan_file is not None:
        pj = Path(plan_file) / "plan.json"
        if pj.exists():
            try:
                plan_anim = str(json.loads(pj.read_text(encoding="utf-8")).get("animacion") or "").strip()
                if plan_anim:
                    return normalizar_animacion(plan_anim)
            except Exception:
                pass
    resumen = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
    m = re.search(r"Formato de animación sugerido:\s*([^\n]+)", resumen)
    return normalizar_animacion(m.group(1) if m else "hf:film")


def normalizar_animacion(txt: str) -> str:
    """Normaliza estrictamente a uno de los 5 estilos HyperFrames permitidos (`hf:*`), con `+3d` opcional."""
    t = (txt or "").strip().strip("«»\"' .")
    con3d = bool(re.search(r"\+\s*3d|tomas?\s+3d|blender", t, re.I))
    m = re.search(r"\bhf\s*:\s*([a-z0-9][a-z0-9_-]*)", t, re.I)
    cod = f"hf:{m.group(1).lower()}" if m else "hf:film"
    if cod not in HF_VALIDOS:
        cod = "hf:film"
    return cod + ("+3d" if con3d else "")


def _guia(anim: str, destino: Path) -> list[str]:
    """Copia las guías oficiales de HyperFrames (únicos estilos permitidos en el pipeline)."""
    destino.mkdir(parents=True, exist_ok=True)
    if anim not in HF_VALIDOS:
        raise ValueError(f"Animación no permitida (solo HyperFrames hf:*): {anim}")
    base = ROOT / "herramientas" / "animacion" / "hyperframes" / "skills" / "hyperframes"
    tema = anim.split(":", 1)[1].strip() or "motion"
    refs = base / "references"
    elegidos = [refs / f"{n}.md" for n in dict.fromkeys([tema, "story", "motion", "look", "sound", "captions", "review"])]
    fuentes = [f for f in elegidos if f.exists()]
    if not fuentes:
        raise FileNotFoundError("No encuentro las guías de HyperFrames")
    copiados = []
    for f in fuentes:
        shutil.copy(f, destino / f.name)
        copiados.append(f.name)
    return copiados


def _plan(ctx: RunContext, slug: str, pub: Path) -> dict:
    t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
    pal = [{"w": w["w"], "t0": round(float(w["t0"]), 3), "t1": round(float(w["t1"]), 3)} for w in t.get("words", [])]
    from .media import duration as _d
    dur = round(max(float(t.get("duration") or 0), _d(ctx.run_dir / "audio" / "mix.wav"),
                    (pal[-1]["t1"] + 1.2) if pal else 0), 2)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ctx.run_dir / "audio" / "mix.wav"), "-b:a", "192k",
                    str(pub / "mix.mp3")], check=True)
    story = ctx.story
    plan = {"duracion": dur, "audio": f"runs/{slug}/mix.mp3", "titulo": story.title, "gancho": story.hook,
            "lineas": [{"escena": l["scene"], "t0": l["start"], "t1": l["end"], "texto": l["text"]} for l in t.get("lines", [])],
            "escenas": [{"indice": s["index"], "t0": s["start"], "t1": s["end"],
                         "texto_en_pantalla": next((sc.on_screen_text for sc in story.scenes if sc.index == s["index"]), "")}
                        for s in t.get("scenes", [])],
            "palabras": pal}
    # 13 dic 2026 (el autor): sonido y animación 100% sincronizados → el animador recibe cada evento de sonido
    try:
        plan["sonido"] = json.loads((ctx.run_dir / "audio" / "sound_report.json").read_text(encoding="utf-8")).get("eventos", [])
    except Exception:
        plan["sonido"] = []
    try:   # 24 dic 2026 (el autor): pausa rápida en todos los videos
        from .video3d import buscar_pausa
        plan["pausa"] = buscar_pausa(plan["lineas"], pal, dur)
    except Exception:
        plan["pausa"] = None
    (pub / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    return plan


MUESTRAS = ROOT / "marca" / "muestras"


def _clave(anim: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "_", anim.lower()).strip("_")


def _muestras(anim: str, destino: Path) -> list[str]:
    """Imágenes de cómo debe verse el estilo: hojas de videos anteriores aprobados con ese estilo
    (marca/muestras/<estilo>/) o, para los formatos de marca, cuadros de su prueba.mp4."""
    carpeta = MUESTRAS / _clave(anim)
    carpeta.mkdir(parents=True, exist_ok=True)
    if not any(carpeta.glob("*.jpg")) and anim in FORMATOS:
        prueba = ROOT / "marca" / "formatos" / FORMATOS[anim] / "prueba.mp4"
        if prueba.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(prueba), "-vf", "fps=1/4,scale=216:384,tile=6x2",
                            "-frames:v", "1", str(carpeta / "prueba.jpg")], capture_output=True)
    out = []
    for f in sorted(carpeta.glob("*.jpg"), key=lambda x: x.stat().st_mtime, reverse=True)[:3]:
        shutil.copy(f, destino / f"muestra_{f.name}")
        out.append(f"muestra_{f.name}")
    return out


VISUAL_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["coincide", "nota", "problemas"],
                 "properties": {"coincide": {"type": "boolean"}, "nota": {"type": "integer"},
                                "problemas": {"type": "array", "items": {"type": "string"}}}}


def _revision_visual(ctx: RunContext, settings: Settings, anim: str, ref: Path, muestras: list[str], pedida: str) -> None:
    """Compara la hoja de contacto con la guía y las muestras del estilo. Si no coincide, retiene el video
    (no se re-anima solo, para no gastar tokens). Si coincide, la hoja pasa a ser muestra del estilo."""
    hoja = ctx.run_dir / "hoja_contacto.jpg"
    reg = {"pedida": pedida, "usada": anim, "revision_visual": None}
    if hoja.exists():
        try:
            from .llm import ask_json
            guia = next((ref / g for g in os.listdir(ref) if g.endswith(".md")), None)
            archivos = [str(hoja.resolve())] + [str((ref / m).resolve()) for m in muestras] + ([str(guia.resolve())] if guia else [])
            r = ask_json(settings, model=settings.model_review, effort="high", tools="Read", role="revisor_visual",
                         system="Revisas si un video animado tiene el estilo visual pedido. Mira las imágenes con Read.",
                         prompt=(f"Estilo pedido: «{anim}». Archivos: {archivos}. El primero es la hoja de contacto del video "
                                 "(un cuadro cada 4 s). Los demás son muestras y la guía del estilo. ¿El video se ve en ese "
                                 "estilo (técnica de dibujo, paleta, composición)? coincide=false solo si claramente es otro "
                                 "estilo o salió vacío/roto. nota 1-10 y problemas concretos."),
                         schema=VISUAL_SCHEMA)
            reg["revision_visual"] = r
            log.info("Revisión visual del estilo «%s»: %s (nota %s) %s", anim, "coincide" if r["coincide"] else "NO coincide",
                     r.get("nota"), "; ".join(r.get("problemas", []))[:200])
            if not r["coincide"]:
                (ctx.run_dir / "retener.txt").write_text(
                    f"La animación no se parece al estilo pedido ({anim}): {'; '.join(r.get('problemas', []))[:300]}",
                    encoding="utf-8")
            elif r.get("nota", 0) >= 7:
                carpeta = MUESTRAS / _clave(anim)
                carpeta.mkdir(parents=True, exist_ok=True)
                shutil.copy(hoja, carpeta / f"{ctx.run_dir.name[:15]}.jpg")
        except Exception as e:
            log.warning("Revisión visual: %s", str(e)[:150])
    (ctx.run_dir / "animacion.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")


def _encargo(anim: str, guias: list[str], slug: str, plan: dict, extra: str = "") -> str:
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    fr = [int(plan["duracion"] * 30 * k) for k in (0.03, 0.18, 0.35, 0.5, 0.68, 0.85, 0.97)]
    return f"""Eres el animador de Trendverso. Vas a dibujar UN video vertical completo, todo en código, en el estilo «{anim}».

ARCHIVOS:
- Guía del estilo (léela COMPLETA antes de escribir código): {', '.join('libre_ref/' + slug + '/' + g for g in guias)}
- Plan del video: public/runs/{slug}/plan.json → duracion (s), audio, titulo, gancho, lineas (texto y tiempos de cada frase),
  escenas (con texto_en_pantalla) y palabras (cada palabra con t0/t1 en segundos).
- Fuentes disponibles: public/fonts/ (cárgalas con FontFace + staticFile).

TU TAREA: escribe src/libre/Actual.tsx (puedes crear más archivos dentro de src/libre/) que exporte
`export const Libre: React.FC<{{ plan: any }}>` para Remotion (useCurrentFrame, AbsoluteFill, Audio, staticFile, delayRender
para las fuentes). Ya existe la composición «Libre» (1080x1920, 30 fps, duración = plan.duracion) que le pasa el plan.

REGLAS:
1. Sigue el estilo de la guía (paleta, trazo, texturas, tipo de movimiento, transiciones), adaptado a vertical 1080x1920.
2. Incluye <Audio src={{staticFile(plan.audio)}} />. La imagen va sincronizada con la voz: cada frase (plan.lineas) tiene
   su imagen; las palabras clave aparecen cuando se dicen (plan.palabras).
2b. SONIDO = IMAGEN (el autor, 13 dic 2026): plan.sonido trae cada efecto y cada momento de música con su segundo (t) y tipo
   (whoosh, pop, click, golpe_*, subida_tonal, musica_stop, musica_drop, musica_swell, musica_dip, cambio_de_pista…). En el
   MISMO cuadro (±2 cuadros, frame = round(t*30)) tiene que pasar algo visible que lo justifique: whoosh/swipe → corte o
   barrido; pop/click/tick → aparece un texto u objeto; golpe → impacto con sacudida y flash; subida_tonal → zoom o tensión
   que crece hasta el golpe; musica_stop → todo se congela o va a negro; musica_drop/cambio_de_pista → corte fuerte y título
   con golpe; musica_swell → la cámara se abre, más movimiento; musica_dip → la imagen se calma y se acerca. Ningún sonido
   sin imagen y ningún corte fuerte sin sonido.
2c. PAUSA RÁPIDA (OBLIGATORIA si plan.pausa no es null; el autor, 24 dic 2026): lee src/kit/pausa.tsx y envuelve TODAS las escenas con <PausaRapida t p={{plan.pausa}}>,
   pasándoles el tiempo de tiempoPausa(t, plan.pausa). La escena anterior tiene que estar en pleno movimiento y en su mejor momento justo en plan.pausa.t0 (algo a punto
   de caer, un salto, una puerta que se abre) y la siguiente retoma esa MISMA acción en plan.pausa.t1. No dibujes un cartel «ALTO AHÍ» ni otros corazones: la pieza ya
   trae ⏸, corazón, seguir y ▶. Los subtítulos van fuera, con el tiempo normal. En ese tramo no hay cambio de escena ni tarjeta de título.
2d. FONDOS Y DETALLES (el autor, 24 dic 2026: «los detalles en la escena, todo es importante»): el fondo cierra el lugar según el escenario: en la ciudad, edificios con ventanas y
   comercios; en un barrio, casas, árboles y cerros; en un interior, pared con ventana, muebles y cosas de uso. PROHIBIDO un piso que se pierde en la nada o un degradado
   vacío detrás del personaje (salvo tarjeta de título). Tres planos siempre (algo cerca, el personaje, el fondo), al menos cinco objetos que cuenten quién vive o trabaja
   ahí, y algo del fondo en movimiento (gente, autos, hojas, cortina, luces). El último plano va más claro y borroso para dar profundidad.
3. Algo cambia cada 2-3 s; la cámara nunca está quieta; transición en cada cambio de escena; arranca con acción en el cuadro 0.
4. Subtítulos de 1-3 palabras (de plan.palabras, tal como están escritas) en amarillo con borde oscuro, grandes, en la franja
   y 1400-1650, sin tapar lo importante.
5. Personajes SOLO si la historia los necesita, adultos de piel blanca, máximo 1 protagonista y 1-2 secundarios, variados en edad y ropa, en el estilo de la guía; escenarios variados.
6. Todo dibujado en código (SVG/Canvas 2D/CSS), menos las manos, que salen de src/kit/manos.tsx (juego aprobado). Sin imágenes ni fuentes de internet, sin WebGL. Nada de Clawd, personajes con derechos
   (Marvel, etc.) ni caras de personas reales. Los logos de las herramientas o marcas de las que habla el video sí se
   pueden dibujar o recrear fielmente.
7. Determinista: todo depende del número de cuadro (si usas azar, con semilla). Que cada cuadro se dibuje rápido.
8. Solo puedes tocar archivos dentro de src/libre/. No modifiques nada más.

COMPRUEBA TU TRABAJO (obligatorio):
- `npx tsc --noEmit -p .` sin errores.
- Renderiza cuadros de prueba y MÍRALOS (léelos con Read): para cada F en {fr}:
  `npx remotion still src/index.ts Libre out/libre_{slug}_F.png --frame=F --props='{props}'`
  Revisa: que el estilo se note, que nada quede cortado ni encimado, que el subtítulo se lea, que no haya cuadros vacíos.
  Subtítulos: máximo 3 palabras por grupo y el ancho del texto nunca pasa de 820 px, con 130 px de margen a cada lado
  (tamaño de letra según el largo: fontSize = min(120, 820/(letras*0.64))). Comprueba en los cuadros de prueba que ningún subtítulo toque el borde.
  Deja libre la franja de abajo (y > 1450) para los subtítulos: ningún cartel o fecha ahí. Deja libre la esquina de arriba a la derecha
  (x > 640, y < 200): ahí va la marca de agua (siempre arriba a la DERECHA); ningún cartel, título ni letra puede entrar en esa zona,
  ni siquiera parcialmente: centra o corre los carteles de arriba hacia la izquierda. Los textos dentro de carteles deben caber en su cartel.
  No dibujes marca de agua ni el nombre TRENDVERSO: el pipeline pone la marca de agua después (saldría doble).
  Los rótulos de cabecera deben caber en su cartel (calcula el tamaño de letra según el largo).
  Datos: cifras estimadas se rotulan como estimadas; no llames a personas reales con insultos (usa «desmentido», «falso», etc.).
- ANTI-DIAPOSITIVAS (10 dic 2026, de bang-motion y video-talkcraft): el fondo NUNCA está quieto (siempre una deriva o
  movimiento suave); cada escena tiene un empuje o alejamiento lento de cámara; CADA frase trae al menos un cambio visible;
  nada de fundidos a negro entre ideas; máximo dos niveles de texto en pantalla; texto de 30 px o más; un mismo mundo o
  personaje recorre todo el video; transiciones variadas. Ningún tramo de 2 s con la imagen congelada, salvo la pausa rápida (se mide al final).
- ANIMACIÓN MADURA, NO INFANTIL (el autor, 10 dic 2026): look de tráiler/documental animado para adultos. Paleta sobria y
  cinematográfica (oscuros profundos, 1-2 colores de acento, contraste de luz y sombra, grano y viñeta sutiles); nada de colores
  caramelo ni fondos de guardería. Movimiento con peso y easing suave, sin rebotes elásticos, sin «boing», sin estrellitas ni
  corazones saltando. Personajes con expresiones contenidas y poses naturales; humor seco, no payasadas. Tipografía sobria y gruesa.
- TARJETAS DE TÍTULO CINEMATOGRÁFICAS (el autor, 10 dic 2026; reel de referencia DgsqsdkzCQX): en 2-4 momentos clave (el gancho,
  el giro, la idea central y el cierre) CORTE SECO a un fondo LISO (negro, o el color más oscuro de la paleta) con SOLO un título:
  1-6 palabras en MAYÚSCULAS, tipografía gruesa y condensada, blanca, centrada, grande (una sola palabra puede ocupar el ancho,
  p. ej. «RECUERDA»). Entra con un corte seco o un leve empuje de escala (1.06→1.0 en 6-8 cuadros), dura lo que dura esa frase
  y sale con corte seco a la escena. Variante: el mismo título sobre la escena OSCURECIDA y desaturada (capa negra al 55-70 %).
  Nada de adornos, iconos ni subtítulo encima de la tarjeta (la tarjeta ES el subtítulo de esa frase). Sincroniza el corte con
  el golpe del sonido. Esto da el aire de tráiler/cine: úsalo con intención, no en cada frase.
- CÁMARA DE CINE (10 dic 2026, catálogo inspirado en los presets de Higgsfield; recréalos en código, interpolate/spring):
  · Dolly in (acercarse despacio): tensión, revelación, frase importante. · Dolly out (alejarse): conclusión, contexto.
  · Crash zoom (zoom brusco 6-10 cuadros): impacto, dato sorpresa, golpe. · Whip pan (barrido rápido con desenfoque): cambio de escena o de lugar.
  · Órbita (girar alrededor del personaje/objeto con parallax): momento de poder, producto, héroe.
  · Grúa arriba/abajo: mostrar escala, apertura o final épico. · Seguimiento lateral (tracking): persecución, caminar, viaje.
  · FPV/dron (vuelo rápido entre capas hacia el sujeto): apertura de acción. · Snorricam (cámara pegada al personaje, el fondo se mueve): pánico, correr, caos.
  · Dutch angle (cámara inclinada): peligro, algo va mal. · Shake/temblor: explosión, golpe, susto (corto, 4-8 cuadros).
  · Push-through (atravesar un objeto/ventana hacia la siguiente escena): transición mágica. · Rack focus (desenfocar fondo/frente): señalar lo importante.
  · Speed ramp (cámara lenta → rápida): el instante clave de la acción. · Bullet time (todo congelado y la cámara gira): el momento cumbre.
  Usa como mínimo 5 movimientos distintos por video y nunca el mismo dos veces seguidas. En videos de acción: crash zoom,
  snorricam, shake, speed ramp y bullet time son obligatorios donde la historia lo permita.
- EFECTOS VIRALES DIBUJADOS EN CÓDIGO (inspirado en los «viral presets» de Higgsfield; nunca imágenes de terceros): explosión estilizada
  (anillo de choque + partículas + destello), onda expansiva, transformación/morph del personaje u objeto, portal o cambio de mundo,
  glitch/distorsión RGB, congelado con etiqueta («este soy yo»), pantalla dividida antes/después, contador que sube con golpe, objeto que
  se rompe en piezas, rayo de poder/energía. Elige 1-2 como MOMENTO FIRMA del video (el que la gente recordará y compartirá) y colócalo
  en el giro o en el clímax; anótalo en un comentario al inicio de Actual.tsx.
  EJECUCIÓN SOBRIA Y CINEMATOGRÁFICA (OBLIGATORIO, manda sobre la lista anterior): el efecto se ejecuta con el look maduro de las
  referencias (libre_ref/*/madura_*): paleta sobria, contraluz, siluetas, luz de atardecer o de noche, partículas finas y pocas.
  Nada de caricatura: sin estrellitas, sin colores chillones, sin rebotes cómicos, sin onomatopeyas, sin destellos tipo meme ni
  formas infladas. Ejemplos de momento firma correcto: revelación a contraluz, zoom lento con silencio y golpe, corte seco a negro
  con una tarjeta de título, objeto que se rompe en cámara lenta con polvo fino, onda expansiva tenue sobre el paisaje.
  En los videos de acción puede haber más energía, pero con el mismo acabado maduro, nunca infantil.
- TRANSICIONES POR TRANSFORMACIÓN (el autor, 13 dic 2026; refs 8bitmind y biologistmichael): en vez de cortar, una forma se
  convierte en la siguiente sin parar (morph continuo: flecha → cápsula → flecha, una figura que se deforma en la otra), con
  partículas o líneas finas que siguen el contorno, sobre fondo negro, y cada cambio cae en el pulso de la música. Usa al menos
  2 transiciones así por video. Movimiento hipnótico y constante: nada queda quieto, pero sin saltos bruscos.
- TEXTO CON GOLPE EN LOS STOPS (el autor, 10 dic 2026): en cada cambio de parte (ronda, paso, giro) y en el gancho, el título
  entra con movimiento sincronizado al silencio de la música: punch-in (escala 1.25→1 con rebote corto), zoom rápido de cámara
  hacia el texto o letras que caen una a una; luego un zoom lento (1.0→1.06) mientras se lee. Nunca texto quieto.
- ESTILO VIRAL DE REFERENCIA (el autor, 10 dic 2026; hojas en libre_ref/*/viral_*): 
  a) METÁFORA VISUAL MINIMALISTA: fondo oscuro casi negro, figuras simples blancas o claras, UNA idea visual que explica el tema
     sin palabras (p. ej. dos caminos en paralelo: uno se ve bien por fuera y se cae; el otro crece despacio con raíces fuertes bajo
     tierra). Pocos elementos, mucho espacio negro, luz tenue y un acento de color. La comparación A contra B en la misma toma funciona.
  b) PALABRAS SOBRE NEGRO: tarjetas de una a tres palabras grandes, blancas, centradas sobre negro, que entran al ritmo del golpe
     musical; alternan con las escenas. Úsalas en el gancho y en el giro.
  c) Cortes al ritmo de la música, movimientos lentos, nada recargado. Mira las hojas viral_* con Read antes de planear.
- Corrige y vuelve a comprobar hasta que se vea bien (máximo 4 rondas).
- ACABADO (el autor, 22 dic 2026): haz que lo visual se vea mejor de lo mínimo que cumple. Más cuidado en luz, volumen, materiales,
  profundidad y detalle de los personajes y del lugar, sin recargar la pantalla ni salir del look sobrio.
{extra}
Al final responde en 2-3 líneas qué hiciste."""


def _agente(settings: Settings, encargo: str) -> str:
    from .providers_router import run_agent_cli

    permitidas = ("Read,Write,Edit,Glob,Grep,Skill,Bash(npx tsc:*),Bash(npx remotion still:*),Bash(ls:*),Bash(mkdir:*)")
    encargo = ("SKILLS OFICIALES DE REMOTION (instaladas en .claude/skills y .agents/skills): antes de escribir código lee "
               ".claude/skills/remotion-best-practices/SKILL.md y las reglas que apliquen a este video (animaciones, "
               "timing, secuencias, transiciones, textos, subtítulos, audio, 3D). Síguelas: evitan patrones web que se "
               "rompen al renderizar.\n"
               "MOVIMIENTO hf:motion (siempre, en cualquier estilo): lee también .claude/guias/hf-motion.md (principios de "
               "movimiento de HyperFrames) y aplícalos a cada entrada, salida, transición y texto, traducidos a Remotion "
               "(interpolate/spring con easing, nada de CSS transitions ni setTimeout).\n\n") + encargo
    _, text_out, _ = run_agent_cli(
        "animador",
        settings,
        prompt=encargo,
        cwd=KIT,
        tools_claude="Read,Write,Edit,Glob,Grep,Bash,Skill",
        allowed_tools_claude=permitidas,
        timeout=int(os.getenv("LIBRE_TIMEOUT", "3600")),
        model_override=settings.claude_code_model,
    )
    return text_out[:900]


PREVIA_SCHEMA = {"type": "object", "required": ["nota", "problemas"],
                 "properties": {"nota": {"type": "integer", "minimum": 1, "maximum": 10},
                                "problemas": {"type": "array", "items": {"type": "string"}}}}


def _revision_previa(ctx: RunContext, settings: Settings, slug: str, plan: dict, npx: str) -> None:
    """Corrector de animación ANTES del render completo (el autor, 10 dic 2026: renderizar tarda y animar cuesta tokens).
    Saca cuadros sueltos (rápido), los revisa con ojos frescos contra el guion y, si hay problemas, el animador los
    corrige editando su código (no redibuja todo). Solo después se renderiza el video entero."""
    rondas = int(os.getenv("TV_RONDAS_ANIM", "1"))
    extra_max = int(os.getenv("TV_RONDA_EXTRA_ANIM", "1"))
    rehacer_hasta = int(os.getenv("TV_NOTA_REHACER", "4"))   # 23 dic 2026 (el autor): las escenas se rehacen SOLO con 4 o menos; con 5 o más, al render
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    dur = float(plan.get("duracion") or 60)
    cuadros = [int(dur * 30 * k) for k in (0.02, 0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88, 0.97)]
    story = json.loads((ctx.run_dir / "story.json").read_text(encoding="utf-8"))
    brief = {"titulo": story.get("title"), "personajes": story.get("characters"),
             "escenas": [{"texto": " ".join(l.get("text", "") for l in sc.get("lines", [])),
                          "en_pantalla": sc.get("on_screen_text")} for sc in story.get("scenes", [])]}
    res = {}
    for n in range(rondas + extra_max + 1):
        imgs = []
        for f in cuadros:
            png = KIT / "out" / f"previa_{slug}_{f}.png"
            r = subprocess.run([npx, "remotion", "still", "src/index.ts", "Libre", str(png), f"--frame={f}", f"--props={props}",
                                "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=300)
            if r.returncode == 0 and png.exists():
                imgs.append(str(png.resolve()))
        if len(imgs) < 3:
            log.warning("Corrector de animación: no pude sacar cuadros de prueba; sigo al render.")
            return
        try:
            from .llm import ask_json
            res = ask_json(settings, model=os.getenv("MODEL_REVISOR_ANIM", "opus"), effort=os.getenv("EFFORT_REVISOR_ANIM", "high"), tools="Read", role="corrector_animacion",
                           system=(__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Animador") + "\n" + "Eres el Corrector de animación de Trendverso. Revisas cuadros sueltos del video ANTES de "
                                   "renderizarlo entero. Ábrelos con Read. Busca solo problemas reales y concretos: personajes "
                                   "que cambian de aspecto entre cuadros o no coinciden con el guion, personajes que no salen en "
                                   "momentos clave, planos vacíos, subtítulos que tapan caras o se salen, texto con poco "
                                   "contraste o cortado, carteles encimados, cierre sin personaje (tarjeta estática de golpe). "
                                   "RIESGO DE PRESENTACIÓN DE DIAPOSITIVAS (OpenMontage): revisa también 1) repetición de la misma "
                                   "composición, 2) imágenes solo decorativas que no cuentan nada, 3) movimiento débil (cuadros que "
                                   "parecen estáticos), 4) tomas sin intención clara, 5) demasiado texto en pantalla haciendo el "
                                   "trabajo de la imagen, 6) promesas visuales del guion que no se ven. Si el video parece una "
                                   "presentación de diapositivas, dilo como problema y propone qué acción o movimiento agregar. "
                                   "CIFRAS Y NOMBRES: compara cada número y nombre que se ve con lo que dice la voz en ese momento; si el cartel dice otra cosa o la cifra está junto a la persona equivocada, es GRAVE y la nota no pasa de 4. " "Para cada problema di el cuadro y qué cambiar. nota 1-10 de la animación tal como está."),
                           prompt=(f"Cuadros (en orden, número de cuadro a 30 fps en el nombre): {imgs}\n"
                                   f"Código del animador (léelo con Read): {sorted(str(x) for x in ACTUAL.parent.glob('*.tsx'))}\n"
                                   "VERIFICA ADEMÁS QUE SE APLICARON LAS REGLAS NUEVAS (10 dic 2026; si falta alguna, es un PROBLEMA):\n"
                                   "1) 2-4 TARJETAS DE TÍTULO cinematográficas: corte a fondo liso oscuro (o escena oscurecida) con un "
                                   "título de 1-6 palabras en mayúsculas, blanco, grueso y centrado, en gancho/giro/idea central/cierre.\n"
                                   "2) Al menos 5 MOVIMIENTOS DE CÁMARA distintos del catálogo (dolly, crash zoom, whip pan, órbita, "
                                   "grúa, FPV, snorricam, shake, push-through, rack focus, speed ramp, bullet time…), mirando el código.\n"
                                   "3) 1-2 MOMENTOS FIRMA (efecto viral dibujado) anotados en el comentario inicial de Actual.tsx, ejecutados de forma SOBRIA y cinematográfica (contraluz, siluetas, partículas finas, silencio y golpe); si el efecto se ve de caricatura o tipo meme (estrellitas, colores chillones, rebotes, onomatopeyas), es un fallo.\n"
                                   "4) ANTI-DIAPOSITIVAS: fondo que se mueve, un cambio visible por frase, máx. 2 niveles de texto.\n"
                                   "4b) PAUSA RÁPIDA: si plan.pausa existe, el código usa <PausaRapida> de src/kit/pausa.tsx y congela una acción en marcha; si no, es un fallo.\n"
                                   "4c) FONDOS: cada lugar se cierra según el escenario (ciudad: edificios; barrio: casas y árboles; interior: pared con ventana y muebles) y tiene objetos con sentido; un piso que se pierde, un degradado vacío detrás del personaje o un lugar sin cosas es un fallo.\n"
                                   "5b) MARCA DE AGUA: ningún texto ni cartel invade la esquina de arriba a la derecha (x > 640, y < 200); si algo entra ahí es un fallo.\n"
                                   "6b) PERSONAJES: los humanos protagonistas tienen PIEL BLANCA (tono claro), rasgos bien definidos, ropa con pliegues y el mismo aspecto en todo el video; máximo 1 protagonista y 1-2 secundarios; ningún objeto con ojos o boca; actuación sutil (parpadeo, respiración, mirada); primer plano de la cara en los momentos emocionales (el autor, 10 dic 2026). BRAZOS, MANOS Y PELO (el autor, 19 dic 2026): revisa específicamente en planos medios/cerrados que los hombros tengan caída natural (no esquinas de 90°), que los brazos NO sean tubos/rectángulos rectos y rígidos, que tengan codo articulado y antebrazo afinado hacia la muñeca, que las manos tengan palma orgánica, pulgar opuesto y 4 dedos bien proporcionados (sin garras, mitones ni objetos pegados sin agarre), y que el PELO tenga volumen sobre el cráneo, mechones en capas con 2-3 tonos, patillas/nacimiento natural y sombra sutil sobre la frente (nunca casco plano ni rayas pegadas). Si un brazo se ve tieso, una mano rara o el pelo plano, es un fallo obligatorio. MANOS (22 dic 2026): deben salir del juego aprobado (<Mano> o <ManoSvg> de ../kit/manos). Una mano visible dibujada aparte es un fallo: pide cambiarla por la pose del juego que corresponda. Revisa también que la manga continúe el brazo sin corte ni cambio de color y que la mano mida como la cara.\n"
                                   "6d) SONIDO SINCRONIZADO: compara plan.sonido con el código; cada evento de sonido tiene un evento visible en su mismo cuadro (±2). Un sonido sin imagen o un corte fuerte sin sonido es un fallo (el autor, 13 dic 2026).\n"
                                   "6c) MOVIMIENTO: hay al menos 2 transiciones por transformación (una forma se convierte en otra sin cortar) y los títulos de los cambios de parte entran con golpe (punch-in o zoom); texto quieto o cortes planos en esos momentos es un fallo. Compara con el video anterior: este tiene que verse MEJOR en animación y personajes (el autor, 13 dic 2026).\n"
                                   "6) ANIMACIÓN MADURA: personajes con proporciones ADULTAS (nada de chibi ni cabezas gigantes), paleta sobria y cinematográfica, sin colores caramelo, rebotes elásticos ni "
                                   "adornos infantiles (estrellitas, corazones). Si se ve infantil, es un problema.\n"
                                   + ("5) COMICS ES ANÁLISIS: las imágenes son metáforas nuestras con gente común y objetos; si aparece un personaje de cómic o de anime, un parecido o una escena del cómic, es un problema grave. También es grave que, sin sonido, no se note de qué personaje se habla: el protagonista es una persona común ligada a su lado cotidiano (oficio, edad, ambiente), con al menos dos objetos normales de ese mundo, y el nombre del héroe se lee en una tarjeta u objeto en los primeros 3 s, nunca sobre la persona. Movimiento y tensión física en las metáforas.\n"
                                      if (ctx.run_dir / "plataforma.txt").exists() and "instagram" in (ctx.run_dir / "plataforma.txt").read_text() else "")
                                   + f"Guion resumido: {json.dumps(brief, ensure_ascii=False)[:6000]}"),
                           schema=PREVIA_SCHEMA)
        except Exception as e:
            log.warning("Corrector de animación: %s", str(e)[:150]); return
        log.info("Corrector de animación (ronda %d): nota %s/10 — %s", n, res.get("nota"), "; ".join(res.get("problemas", []))[:300])
        if not res.get("problemas") or res.get("nota", 0) > rehacer_hasta or n >= rondas + extra_max:
            break
        _agente(settings, ("Eres el animador de Trendverso. Ya escribiste src/libre/Actual.tsx (y archivos en src/libre/). El "
                           "Corrector de animación revisó cuadros sueltos ANTES del render y encontró estos problemas. "
                           "CORRÍGELOS EDITANDO tu código (no lo rehagas desde cero; conserva estilo, personajes y lo que "
                           "está bien):\n- " + "\n- ".join(res["problemas"])
                           + ("\n\nRONDA EXTRA: corrige SOLO los fallos graves (manos, brazos, personaje que cambia, planos vacíos, texto "
                              "que no se lee, sonido sin imagen). Deja los detalles menores como están." if n >= rondas else "")
                           + f"\n\nComprueba con `npx tsc --noEmit -p .` y mirando de nuevo esos cuadros con "
                           f"`npx remotion still src/index.ts Libre out/fix_F.png --frame=F --props='{props}'`. "
                           "Solo puedes tocar archivos dentro de src/libre/. Al final responde en 2 líneas qué cambiaste."))
    (ctx.run_dir / "revision_animacion.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def render(ctx: RunContext, settings: Settings) -> Path:
    from . import video3d
    from . import palitos
    if video3d.pedido() or palitos.activo(ctx.run_dir) or (ctx.run_dir / "video3d").is_dir():   # (si se cortó, sigue en 3D)  # 24 dic 2026 (el autor): video entero en Blender
        return video3d.render(ctx, settings)
    anim_raw = animacion_elegida(ctx)
    con3d = "+3d" in anim_raw.lower() or os.getenv("TOMAS_3D", "").strip().lower() in ("1", "si", "sí", "siempre")
    anim = re.sub(r"\+3d", "", anim_raw, flags=re.I).strip()
    if anim not in HF_VALIDOS:
        anim = "hf:film"
    slug = ctx.run_dir.name[:40]
    pub = KIT / "public" / "runs" / slug
    pub.mkdir(parents=True, exist_ok=True)
    ref = KIT / "libre_ref" / slug
    guias = _guia(anim, ref)
    muestras = _muestras(anim, ref)
    plan = _plan(ctx, slug, pub)
    resumen_pick = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
    tecnica = "\n".join(l for l in resumen_pick.splitlines()
                        if l.startswith(("Técnicas de los videos virales", "Videos virales de referencia", "Nicho viral", "Desglose del video viral")))
    extra_m = ("\nMUESTRAS DEL ESTILO (OBLIGATORIO mirarlas con Read antes de dibujar; así debe verse el video): "
               + ", ".join(f"libre_ref/{slug}/{m}" for m in muestras)
               + ". OJO (10 dic 2026): de las muestras copia el estilo de FONDO, encuadre y técnica; los personajes de las muestras "
                 "viejas son chibi y YA NO valen: dibuja personajes con el estilo maduro de abajo.\n") if muestras else ""
    try:  # plantilla de personajes aprobada por el autor (personaje de la cuchara)
        _pp = Path(__file__).resolve().parent.parent / "marca" / "personajes"
        if (_pp / "plantilla.jpg").exists():
            shutil.copy2(_pp / "plantilla.jpg", Path(ref) / "personajes_plantilla.jpg")
            extra_m += ("\nPLANTILLA DE PERSONAJES (OBLIGATORIO mirarla con Read: libre_ref/" + slug + "/personajes_plantilla.jpg).")
        _rm = Path(__file__).resolve().parent.parent / "marca" / "referencias_madura"
        if _rm.exists():   # 10 dic 2026: look maduro y cinematográfico
            _imgs = sorted(p.name for p in _rm.glob("0*.jpg"))
            for _n in _imgs:
                shutil.copy2(_rm / _n, Path(ref) / f"madura_{_n}")
        _rv = Path(__file__).resolve().parent.parent / "marca" / "referencias_virales_editor"
        if _rv.exists():
            _vs = sorted(p.name for p in _rv.glob("0*.jpg"))
            for _n in _vs:
                shutil.copy2(_rv / _n, Path(ref) / f"viral_{_n}")
            extra_m += ("\nREFERENCIAS VIRALES (hojas de fotogramas, mirarlas con Read): "
                        + ", ".join(f"libre_ref/{slug}/viral_{n}" for n in _vs)
                        + ". Imita la IDEA (metáfora minimalista, palabras sobre negro, ritmo), nunca sus dibujos ni textos.\n")
            extra_m += ("\nREFERENCIAS DE LOOK MADURO (OBLIGATORIO mirarlas con Read antes de dibujar): "
                        + ", ".join(f"libre_ref/{slug}/madura_{n}" for n in _imgs)
                        + ". Son fotogramas de videos hechos en código: copia su LUZ (contraluz, atardecer, noche con reflejos), "
                        "PALETA sobria, SILUETAS, atmósfera y proporciones adultas. Nunca copies sus dibujos, textos ni composiciones.\n")
        extra_m += ("\nTONO DE PIEL Y ANATOMÍA (el autor, 10 y 19 dic 2026): los humanos protagonistas tienen PIEL BLANCA (tono claro). Mejora su dibujo: rasgos definidos y proporcionados, ropa con pliegues y sombras suaves, expresiones sutiles. PELO (crítico): prohibido el cabello tipo casco plano, bloques rígidos o rayas sueltas sobre la frente; dale volumen sobre el cráneo, línea de nacimiento y patillas naturales, mechones en capas con 2-3 tonos (base oscura, masa principal y brillos/luz de borde) y sombra sutil del flequillo sobre la frente. BRAZOS Y MANOS (crítico): prohibidos los brazos tipo tubo recto, mangas rectangulares rígidas, hombros cuadrados de 90° y manos flotantes o tipo garra. Dibuja hombros con caída y deltoides redondeado, codo SIEMPRE articulado (ligera flexión incluso en reposo), antebrazo afinado hacia la muñeca, pliegues de tela en el codo/axila, y manos a escala real con palma orgánica, pulgar opuesto y 4 dedos con segmentos (sombreados, no palitos iguales). Si sostiene un objeto (billetes, celular, tableta), los dedos deben envolverlo con sombra de contacto. ANTES de animar dibuja una HOJA DEL PERSONAJE (frente, 3/4, perfil, 3 expresiones y 2 poses de brazo/mano) en un componente aparte y reutilízalo en todo el video. Máximo 1 protagonista y 1-2 secundarios. Ningún objeto con cara (carteras, monedas, aparatos sin ojos ni boca). Movimiento con peso y actuación sutil; primer plano de la cara en lo emocional. Lee marca/personajes/LEEME.md.\n")
        extra_m += ("\nPERSONAJES (OBLIGATORIO). Todos los personajes se dibujan así, aunque el estilo de fondo sea otro:\n"
                    + (_pp / "LEEME.md").read_text(encoding="utf-8") + "\n")
        _pm = _pp / "manos"   # 22 dic 2026 (el autor, estilo C): manos ya dibujadas en src/kit/manos.tsx
        if (_pm / "LEEME.md").exists() and (KIT / "src" / "kit" / "manos.tsx").exists():
            shutil.copy2(_pm / "hoja_manos.jpg", Path(ref) / "manos.jpg")
            extra_m += (f"\n(hoja de poses de manos, OBLIGATORIO mirarla con Read: libre_ref/{slug}/manos.jpg)\n"
                        + (_pm / "LEEME.md").read_text(encoding="utf-8") + "\n")
    except Exception:
        pass
    extra = extra_m + (("\nIMITA LA TÉCNICA DEL VIDEO VIRAL DEL NICHO (cortes, ritmo, gancho de los 2 primeros segundos, "
             "rótulos, cierre), con nuestro guion y nuestro estilo:\n" + tecnica[:2800] + "\n") if tecnica else "")
    hv = ctx.run_dir / "viral_ref" / "hoja_viral.jpg"   # 10 dic 2026: ritmo del viral REAL
    if hv.exists():
        try:
            shutil.copy2(hv, Path(ref) / "hoja_viral.jpg")
            extra += (f"\nVIDEO VIRAL A REPLICAR: mira con Read libre_ref/{slug}/hoja_viral.jpg (un cuadro cada 2 s del viral "
                      "real) y copia su ritmo de cortes, encuadres y forma de mostrar las cosas (los tiempos de corte medidos "
                      "están en el desglose). Con nuestro estilo y personajes; nunca copies sus imágenes.\n")
        except Exception:
            pass
    try:   # 19 dic 2026 (el autor): mismo formato visual y transiciones; solo la historia se narra escena a escena
        if (ctx.run_dir / "plataforma.txt").read_text().strip() == "youtube":
            extra += ("\nPELÍCULA/SERIE (el autor, 19 dic 2026): mantén el formato visual habitual de Trendverso "
                      "(gancho fuerte primero, luego las transiciones, subtítulos en su posición normal y cierre con @trendversotv). "
                      "No muevas los subtítulos arriba ni cambies la plantilla. Acompaña la narración escena a escena mostrando "
                      "claramente el avance de la trama, los objetos clave y la luz acorde a cada giro.\n")
    except Exception:
        pass
    try:   # 10 dic 2026 (el autor): Instagram (Marvel) con más acción
        if (ctx.run_dir / "plataforma.txt").read_text().strip() == "instagram":
            extra += ("\nCOMICS ES ANÁLISIS (el autor, 23 dic 2026): el video comenta un cómic y defiende una idea. Dibuja metáforas NUESTRAS de esa "
                      "idea con gente común y objetos, con movimiento, peso y tensión física, y una pausa en el momento emocional. No dibujes personajes "
                      "de Marvel, DC, anime, manga ni otra editorial, ni parecidos, ni trajes, armas, poderes, lugares, escenas o viñetas del cómic. REFERENCIA CLARA: el protagonista es una persona común de diseño nuestro ligada al lado cotidiano del personaje (para Spider-Man, un joven fotógrafo con mochila en la ciudad), con objetos normales de ese mundo; el nombre del héroe se lee en una tarjeta u objeto en los primeros 3 s. Nada de oficios o lugares sin relación. La serie, el número y los autores van en texto pequeño.\n")
    except Exception:
        pass
    try:
        from .agents.crew import ordenes
        extra = ordenes("Animador") + extra
    except Exception:
        pass
    try:
        from .partes import referencias
        extra += referencias(ctx.run_dir, ref)
    except Exception as e:
        log.warning("Parte 2: sin referencias de la parte 1 (%s)", str(e)[:120])
    if con3d and os.getenv("TOMAS_3D", "").strip().lower() not in ("0", "no"):
        try:
            from . import toma3d
            resumen = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
            nicho = "; ".join(l for l in resumen.splitlines() if l.startswith(("Nicho viral", "Técnicas", "Miniatura del nicho")))[:600]
            hechas = toma3d.tomas(ctx, settings, slug, pub, plan, nicho=nicho, n_max=int(os.getenv("TOMAS_3D_MAX", "6")))
            try:   # 18 dic 2026 (el autor): tomas de video con Google (Veo/Omni), modo mixto; nunca frena el video
                from . import veo
                hechas = veo.integrar(ctx, settings, slug, pub, hechas)
            except Exception as e:
                log.warning("Veo falló (%s); sigo con las tomas de Blender.", str(e)[:200])
            extra += toma3d.instrucciones(hechas)
        except Exception as e:
            log.warning("Tomas 3D fallaron (%s); sigo sin 3D.", str(e)[:200])
    log.info("Animador libre: estilo «%s» (%s); %.1f s. El agente dibuja y revisa (puede tardar 20-40 min)…",
             anim, ", ".join(guias), plan["duracion"])
    ACTUAL.parent.mkdir(parents=True, exist_ok=True)
    respaldo = ACTUAL.read_text(encoding="utf-8") if ACTUAL.exists() else PLANTILLA
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    out = ctx.run_dir / "video.mp4"
    try:
        resumen = _agente(settings, _encargo(anim, guias, slug, plan, extra))
        log.info("Agente: %s", resumen.replace("\n", " ")[:300])
        _revision_previa(ctx, settings, slug, plan, npx)   # 10 dic 2026: corrige la animación ANTES del render largo
        (ctx.run_dir / "libre_Actual.tsx").write_text(ACTUAL.read_text(encoding="utf-8"), encoding="utf-8")  # copia
        try:  # guarda también los archivos auxiliares que escribió el agente (escenas, subtítulos…)
            dst = ctx.run_dir / "libre_src"; dst.mkdir(exist_ok=True)
            for f in ACTUAL.parent.glob("*.ts*"):
                shutil.copy(f, dst / f.name)
        except Exception:
            pass
        tmp = KIT / "out" / f"{slug}_libre.mp4"
        tmp.parent.mkdir(exist_ok=True)
        props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
        for conc in ("3", "1"):
            r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Libre", str(tmp), f"--props={props}",
                                f"--concurrency={conc}", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=5400)
            (ctx.run_dir / "libre_render.log").write_text((r.stdout or "")[-20000:] + "\n--- stderr ---\n" + (r.stderr or "")[-20000:])
            if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 100000:
                break
        else:
            raise RuntimeError(f"Render libre falló: {(r.stderr or r.stdout)[-300:]}")
        shutil.move(str(tmp), str(out))
    finally:
        ACTUAL.write_text(PLANTILLA if "plantilla vacía" in respaldo.lower() else respaldo, encoding="utf-8")
    (ctx.run_dir / "animacion.txt").write_text(anim + (" +3d" if (pub / "toma3d_1.mp4").exists() else "") + "\n", encoding="utf-8")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", "fps=1/4,scale=216:384,tile=8x3",
                        "-frames:v", "1", str(ctx.run_dir / "hoja_contacto.jpg")], check=True)
    except Exception:
        pass
    _revision_visual(ctx, settings, anim, ref, muestras, pedida=animacion_elegida(ctx))
    try:
        from .kit import miniaturas
        fondo = f"runs/{slug}/miniatura3d.png" if (pub / "miniatura3d.png").exists() else ""
        miniaturas(ctx, settings, {"titulo": ctx.story.title, "reparto": {}, "fondo": fondo}, npx)
    except Exception as e:
        log.warning("Miniatura: %s", e)
    try:
        from .lemo import watermark
        watermark(ctx, out)
    except Exception as e:
        log.warning("Marca de agua: %s", e)
    return out
