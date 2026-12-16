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


def animacion_elegida(ctx: RunContext) -> str:
    """La animación que eligió el juez (o ANIMACION=… para forzarla)."""
    forzada = os.getenv("ANIMACION", "").strip()
    if forzada:
        return forzada
    m = re.search(r"ANIMACI[OÓ]N:\s*([\w:+-]+)", os.getenv("TEMA_FIJO", ""))   # tema de la cola con animación pedida
    if m:
        return m.group(1).strip()
    resumen = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
    m = re.search(r"Formato de animación sugerido:\s*([^\n]+)", resumen)
    return normalizar_animacion(m.group(1) if m else "kit")


_FORMATOS_COD = ("como_funciona", "mapa", "fisica", "chat", "historia_dibujada", "kit")


def normalizar_animacion(txt: str) -> str:
    """El juez a veces escribe la animación con explicación («mg:isometric — corte por capas… dos tomas 3D»).
    Se queda con el código (lemo:<estilo> | mg:<estilo> | formato) y añade +3d si lo pidió."""
    t = (txt or "").strip().strip("«»\"' .")
    con3d = bool(re.search(r"\+\s*3d|tomas?\s+3d|blender", t, re.I))
    m = re.search(r"\b(lemo|mg|cas|hf)\s*:\s*([a-z0-9][a-z0-9_-]*)", t, re.I)
    if m:
        cod = f"{m.group(1).lower()}:{m.group(2).lower()}"
    else:
        cod = next((f for f in _FORMATOS_COD if re.search(rf"\b{f}\b", t, re.I)), "kit")
    return cod + ("+3d" if con3d else "")


def _guia(anim: str, destino: Path) -> list[str]:
    """Copia la guía del estilo (y su código de referencia) a destino. Devuelve los archivos copiados."""
    destino.mkdir(parents=True, exist_ok=True)
    fuentes: list[Path] = []
    if anim.startswith("lemo:"):
        base = ROOT / "herramientas" / "animacion" / "lemo-opuscar"
        slug = anim.split(":", 1)[1].strip()
        st = base / "styles" / slug
        if not (st / "STYLE.md").exists():
            raise FileNotFoundError(f"No existe el estilo lemo «{slug}»")
        fuentes += [st / "STYLE.md"] + [base / n for n in ("DIRECTOR.md", "TECHNIQUE.md") if (base / n).exists()]
    elif anim.startswith("mg:"):
        base = ROOT / "herramientas" / "animacion" / "mg-styles-15" / "prompts"
        nombre = anim.split(":", 1)[1].strip().lower()
        hits = [p for p in sorted(base.glob("*.md")) if nombre in p.stem.lower()]
        if not hits:
            raise FileNotFoundError(f"No existe el estilo mg «{nombre}»")
        fuentes.append(hits[0])
    elif anim.startswith("cas:"):  # claude-animation-skills (three.js/GSAP): guía + código de referencia del estilo
        base = ROOT / "herramientas" / "animacion" / "claude-animation-skills"
        slug = anim.split(":", 1)[1].strip()
        st = base / "skills" / slug if (base / "skills" / slug).exists() else base / "extra" / slug
        if not (st / "SKILL.md").exists():
            raise FileNotFoundError(f"No existe el estilo cas «{slug}»")
        fuentes.append(st / "SKILL.md")
        fuentes += [f for f in sorted(st.rglob("*")) if f.is_file() and f.suffix in (".md", ".js", ".mjs", ".py", ".html", ".json")
                    and "node_modules" not in f.parts and f.name != "SKILL.md" and f.stat().st_size < 200_000][:12]
    elif anim.startswith("hf:"):  # HyperFrames (HeyGen): principios de historia, movimiento, look y sonido; se anima en Remotion
        base = ROOT / "herramientas" / "animacion" / "hyperframes" / "skills" / "hyperframes"
        tema = anim.split(":", 1)[1].strip() or "motion"
        refs = base / "references"
        elegidos = [refs / f"{n}.md" for n in dict.fromkeys([tema, "story", "motion", "look", "sound", "captions", "review"])]
        fuentes += [f for f in elegidos if f.exists()]
        if not fuentes:
            raise FileNotFoundError("No encuentro las guías de HyperFrames")
    elif anim in FORMATOS:
        carpeta = ROOT / "marca" / "formatos" / FORMATOS[anim]
        fuentes.append(carpeta / "REGLAS.md")
        fuentes += sorted((carpeta / "codigo").glob("*.tsx"))
    else:
        raise ValueError(f"Animación desconocida: {anim}")
    copiados = []
    for f in fuentes:
        if f.exists():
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
    # 13 dic 2026 (Freddy): sonido y animación 100% sincronizados → el animador recibe cada evento de sonido
    try:
        plan["sonido"] = json.loads((ctx.run_dir / "audio" / "sound_report.json").read_text(encoding="utf-8")).get("eventos", [])
    except Exception:
        plan["sonido"] = []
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
            r = ask_json(settings, model=settings.model_review, effort="high", tools="Read",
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
2b. SONIDO = IMAGEN (Freddy, 13 dic 2026): plan.sonido trae cada efecto y cada momento de música con su segundo (t) y tipo
   (whoosh, pop, click, golpe_*, subida_tonal, musica_stop, musica_drop, musica_swell, musica_dip, cambio_de_pista…). En el
   MISMO cuadro (±2 cuadros, frame = round(t*30)) tiene que pasar algo visible que lo justifique: whoosh/swipe → corte o
   barrido; pop/click/tick → aparece un texto u objeto; golpe → impacto con sacudida y flash; subida_tonal → zoom o tensión
   que crece hasta el golpe; musica_stop → todo se congela o va a negro; musica_drop/cambio_de_pista → corte fuerte y título
   con golpe; musica_swell → la cámara se abre, más movimiento; musica_dip → la imagen se calma y se acerca. Ningún sonido
   sin imagen y ningún corte fuerte sin sonido.
3. Algo cambia cada 2-3 s; la cámara nunca está quieta; transición en cada cambio de escena; arranca con acción en el cuadro 0.
4. Subtítulos de 1-3 palabras (de plan.palabras, tal como están escritas) en amarillo con borde oscuro, grandes, en la franja
   y 1400-1650, sin tapar lo importante.
5. Personajes SOLO si la historia los necesita, adultos de piel blanca, máximo 1 protagonista y 1-2 secundarios, variados en edad y ropa, en el estilo de la guía; escenarios variados.
6. Todo dibujado en código (SVG/Canvas 2D/CSS). Sin imágenes ni fuentes de internet, sin WebGL. Nada de Clawd, personajes con derechos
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
  personaje recorre todo el video; transiciones variadas. Ningún tramo de 2 s con la imagen congelada (se mide al final).
- ANIMACIÓN MADURA, NO INFANTIL (Freddy, 10 dic 2026): look de tráiler/documental animado para adultos. Paleta sobria y
  cinematográfica (oscuros profundos, 1-2 colores de acento, contraste de luz y sombra, grano y viñeta sutiles); nada de colores
  caramelo ni fondos de guardería. Movimiento con peso y easing suave, sin rebotes elásticos, sin «boing», sin estrellitas ni
  corazones saltando. Personajes con expresiones contenidas y poses naturales; humor seco, no payasadas. Tipografía sobria y gruesa.
- TARJETAS DE TÍTULO CINEMATOGRÁFICAS (Freddy, 10 dic 2026; reel de referencia DgsqsdkzCQX): en 2-4 momentos clave (el gancho,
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
  Usa como mínimo 5 movimientos distintos por video y nunca el mismo dos veces seguidas. En videos de acción (Marvel/GTA): crash zoom,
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
  En Instagram (Marvel/GTA) puede haber más acción y energía, pero con el mismo acabado maduro, nunca infantil.
- TRANSICIONES POR TRANSFORMACIÓN (Freddy, 13 dic 2026; refs 8bitmind y biologistmichael): en vez de cortar, una forma se
  convierte en la siguiente sin parar (morph continuo: flecha → cápsula → flecha, una figura que se deforma en la otra), con
  partículas o líneas finas que siguen el contorno, sobre fondo negro, y cada cambio cae en el pulso de la música. Usa al menos
  2 transiciones así por video. Movimiento hipnótico y constante: nada queda quieto, pero sin saltos bruscos.
- TEXTO CON GOLPE EN LOS STOPS (Freddy, 10 dic 2026): en cada cambio de parte (ronda, paso, giro) y en el gancho, el título
  entra con movimiento sincronizado al silencio de la música: punch-in (escala 1.25→1 con rebote corto), zoom rápido de cámara
  hacia el texto o letras que caen una a una; luego un zoom lento (1.0→1.06) mientras se lee. Nunca texto quieto.
- ESTILO VIRAL DE REFERENCIA (Freddy, 10 dic 2026; hojas en libre_ref/*/viral_*): 
  a) METÁFORA VISUAL MINIMALISTA: fondo oscuro casi negro, figuras simples blancas o claras, UNA idea visual que explica el tema
     sin palabras (p. ej. dos caminos en paralelo: uno se ve bien por fuera y se cae; el otro crece despacio con raíces fuertes bajo
     tierra). Pocos elementos, mucho espacio negro, luz tenue y un acento de color. La comparación A contra B en la misma toma funciona.
  b) PALABRAS SOBRE NEGRO: tarjetas de una a tres palabras grandes, blancas, centradas sobre negro, que entran al ritmo del golpe
     musical; alternan con las escenas. Úsalas en el gancho y en el giro.
  c) Cortes al ritmo de la música, movimientos lentos, nada recargado. Mira las hojas viral_* con Read antes de planear.
- Corrige y vuelve a comprobar hasta que se vea bien (máximo 4 rondas).
{extra}
Al final responde en 2-3 líneas qué hiciste."""


def _agente(settings: Settings, encargo: str) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("No encuentro el comando `claude`.")
    permitidas = ("Read,Write,Edit,Glob,Grep,Skill,Bash(npx tsc:*),Bash(npx remotion still:*),Bash(ls:*),Bash(mkdir:*)")
    encargo = ("SKILLS OFICIALES DE REMOTION (instaladas en .claude/skills, 7 dic 2026): antes de escribir código lee "
               ".claude/skills/remotion-best-practices/SKILL.md y las reglas que apliquen a este video (animaciones, "
               "timing, secuencias, transiciones, textos, subtítulos, audio, 3D). Síguelas: evitan patrones web que se "
               "rompen al renderizar.\n"
               "MOVIMIENTO hf:motion (siempre, en cualquier estilo): lee también .claude/guias/hf-motion.md (principios de "
               "movimiento de HyperFrames) y aplícalos a cada entrada, salida, transición y texto, traducidos a Remotion "
               "(interpolate/spring con easing, nada de CSS transitions ni setTimeout).\n\n") + encargo
    cmd = [exe, "-p", encargo, "--output-format", "json", "--model", settings.claude_code_model, "--effort", "high",
           "--tools", "Read,Write,Edit,Glob,Grep,Bash,Skill", "--allowedTools", permitidas,
           "--strict-mcp-config", "--no-session-persistence"]
    r = subprocess.run(cmd, cwd=KIT, capture_output=True, text=True, timeout=int(os.getenv("LIBRE_TIMEOUT", "3600")))
    salida = r.stdout or r.stderr or ""
    if re.search(r"hit your .{0,20}limit|usage limit|rate limit", salida, re.I):
        raise RuntimeError("El modelo llegó a su límite de uso; el video no se anima a medias. " + salida[-200:])
    try:
        return str(json.loads(r.stdout).get("result", ""))[:900]
    except Exception:
        return salida[-600:]


PREVIA_SCHEMA = {"type": "object", "required": ["nota", "problemas"],
                 "properties": {"nota": {"type": "integer", "minimum": 1, "maximum": 10},
                                "problemas": {"type": "array", "items": {"type": "string"}}}}


def _revision_previa(ctx: RunContext, settings: Settings, slug: str, plan: dict, npx: str) -> None:
    """Corrector de animación ANTES del render completo (Freddy, 10 dic 2026: renderizar tarda y animar cuesta tokens).
    Saca cuadros sueltos (rápido), los revisa con ojos frescos contra el guion y, si hay problemas, el animador los
    corrige editando su código (no redibuja todo). Solo después se renderiza el video entero."""
    rondas = int(os.getenv("TV_RONDAS_ANIM", "1"))
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    dur = float(plan.get("duracion") or 60)
    cuadros = [int(dur * 30 * k) for k in (0.02, 0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88, 0.97)]
    story = json.loads((ctx.run_dir / "story.json").read_text(encoding="utf-8"))
    brief = {"titulo": story.get("title"), "personajes": story.get("characters"),
             "escenas": [{"texto": " ".join(l.get("text", "") for l in sc.get("lines", [])),
                          "en_pantalla": sc.get("on_screen_text")} for sc in story.get("scenes", [])]}
    res = {}
    for n in range(rondas + 1):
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
            res = ask_json(settings, model=os.getenv("MODEL_REVISOR_ANIM", "opus"), effort=os.getenv("EFFORT_REVISOR_ANIM", "high"), tools="Read",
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
                                   "Para cada problema di el cuadro y qué cambiar. nota 1-10 de la animación tal como está."),
                           prompt=(f"Cuadros (en orden, número de cuadro a 30 fps en el nombre): {imgs}\n"
                                   f"Código del animador (léelo con Read): {sorted(str(x) for x in ACTUAL.parent.glob('*.tsx'))}\n"
                                   "VERIFICA ADEMÁS QUE SE APLICARON LAS REGLAS NUEVAS (10 dic 2026; si falta alguna, es un PROBLEMA):\n"
                                   "1) 2-4 TARJETAS DE TÍTULO cinematográficas: corte a fondo liso oscuro (o escena oscurecida) con un "
                                   "título de 1-6 palabras en mayúsculas, blanco, grueso y centrado, en gancho/giro/idea central/cierre.\n"
                                   "2) Al menos 5 MOVIMIENTOS DE CÁMARA distintos del catálogo (dolly, crash zoom, whip pan, órbita, "
                                   "grúa, FPV, snorricam, shake, push-through, rack focus, speed ramp, bullet time…), mirando el código.\n"
                                   "3) 1-2 MOMENTOS FIRMA (efecto viral dibujado) anotados en el comentario inicial de Actual.tsx, ejecutados de forma SOBRIA y cinematográfica (contraluz, siluetas, partículas finas, silencio y golpe); si el efecto se ve de caricatura o tipo meme (estrellitas, colores chillones, rebotes, onomatopeyas), es un fallo.\n"
                                   "4) ANTI-DIAPOSITIVAS: fondo que se mueve, un cambio visible por frase, máx. 2 niveles de texto.\n"
                                   "5b) MARCA DE AGUA: ningún texto ni cartel invade la esquina de arriba a la derecha (x > 640, y < 200); si algo entra ahí es un fallo.\n"
                                   "6b) PERSONAJES: los humanos protagonistas tienen PIEL BLANCA (tono claro), rasgos bien definidos, manos de 5 dedos, ropa con pliegues y el mismo aspecto en todo el video; máximo 1 protagonista y 1-2 secundarios; ningún objeto con ojos o boca; actuación sutil (parpadeo, respiración, mirada); primer plano de la cara en los momentos emocionales (Freddy, 10 dic 2026).\n"
                                   "6d) SONIDO SINCRONIZADO: compara plan.sonido con el código; cada evento de sonido tiene un evento visible en su mismo cuadro (±2). Un sonido sin imagen o un corte fuerte sin sonido es un fallo (Freddy, 13 dic 2026).\n"
                                   "6c) MOVIMIENTO: hay al menos 2 transiciones por transformación (una forma se convierte en otra sin cortar) y los títulos de los cambios de parte entran con golpe (punch-in o zoom); texto quieto o cortes planos en esos momentos es un fallo. Compara con el video anterior: este tiene que verse MEJOR en animación y personajes (Freddy, 13 dic 2026).\n"
                                   "6) ANIMACIÓN MADURA: personajes con proporciones ADULTAS (nada de chibi ni cabezas gigantes), paleta sobria y cinematográfica, sin colores caramelo, rebotes elásticos ni "
                                   "adornos infantiles (estrellitas, corazones). Si se ve infantil, es un problema.\n"
                                   + ("5) INSTAGRAM (Marvel/GTA): MÁS ACCIÓN en cada escena (persecución, poder, impacto).\n"
                                      if (ctx.run_dir / "plataforma.txt").exists() and "instagram" in (ctx.run_dir / "plataforma.txt").read_text() else "")
                                   + f"Guion resumido: {json.dumps(brief, ensure_ascii=False)[:6000]}"),
                           schema=PREVIA_SCHEMA)
        except Exception as e:
            log.warning("Corrector de animación: %s", str(e)[:150]); return
        log.info("Corrector de animación (ronda %d): nota %s/10 — %s", n, res.get("nota"), "; ".join(res.get("problemas", []))[:300])
        if not res.get("problemas") or res.get("nota", 0) >= 9 or n == rondas:
            break
        _agente(settings, ("Eres el animador de Trendverso. Ya escribiste src/libre/Actual.tsx (y archivos en src/libre/). El "
                           "Corrector de animación revisó cuadros sueltos ANTES del render y encontró estos problemas. "
                           "CORRÍGELOS EDITANDO tu código (no lo rehagas desde cero; conserva estilo, personajes y lo que "
                           "está bien):\n- " + "\n- ".join(res["problemas"])
                           + f"\n\nComprueba con `npx tsc --noEmit -p .` y mirando de nuevo esos cuadros con "
                           f"`npx remotion still src/index.ts Libre out/fix_F.png --frame=F --props='{props}'`. "
                           "Solo puedes tocar archivos dentro de src/libre/. Al final responde en 2 líneas qué cambiaste."))
    (ctx.run_dir / "revision_animacion.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def render(ctx: RunContext, settings: Settings) -> Path:
    anim = animacion_elegida(ctx)
    con3d = "+3d" in anim.lower() or os.getenv("TOMAS_3D", "").strip().lower() in ("1", "si", "sí", "siempre")
    if anim in ("", "kit") and not con3d:
        raise ValueError("kit")
    anim = anim or "kit"
    anim = re.sub(r"\+3d", "", anim, flags=re.I).strip() or "lemo:comic-history"
    if anim == "kit":  # el kit no admite tomas 3D: uso la historia dibujada, que sí
        anim = "historia_dibujada"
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
    try:  # plantilla de personajes aprobada por Freddy (personaje de la cuchara)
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
        extra_m += ("\nTONO DE PIEL (Freddy, 10 dic 2026): los humanos protagonistas tienen PIEL BLANCA (tono claro). Mejora su dibujo: rasgos definidos y proporcionados, manos de 5 dedos, ropa con pliegues y sombras suaves, cabello con volumen, expresiones sutiles. ANTES de animar dibuja una HOJA DEL PERSONAJE (frente, 3/4, perfil, 3 expresiones) en un componente aparte y reutilízalo en todo el video. Máximo 1 protagonista y 1-2 secundarios. Ningún objeto con cara (carteras, monedas, aparatos sin ojos ni boca). Movimiento con peso y actuación sutil; primer plano de la cara en lo emocional. Lee marca/personajes/LEEME.md.\n")
        extra_m += ("\nPERSONAJES (OBLIGATORIO). Todos los personajes se dibujan así, aunque el estilo de fondo sea otro:\n"
                    + (_pp / "LEEME.md").read_text(encoding="utf-8") + "\n")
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
    try:   # 10 dic 2026 (Freddy): Instagram (Marvel/GTA) con más acción
        if (ctx.run_dir / "plataforma.txt").read_text().strip() == "instagram":
            extra += ("\nMÁS ACCIÓN (Marvel/GTA, regla de Freddy): movimiento constante y fuerte: persecuciones, golpes de "
                      "cámara (shake, zoom rápido, whip pan), líneas de velocidad, impactos con destello, partículas, personajes "
                      "corriendo/saltando/peleando. Nunca un personaje parado más de 2 s. Personajes originales, nunca de Marvel.\n")
    except Exception:
        pass
    try:
        from .agents.crew import ordenes
        extra = ordenes("Animador") + extra
    except Exception:
        pass
    if con3d and os.getenv("TOMAS_3D", "").strip().lower() not in ("0", "no"):
        try:
            from . import toma3d
            resumen = getattr(getattr(ctx.pick, "trend", None), "summary", "") or ""
            nicho = "; ".join(l for l in resumen.splitlines() if l.startswith(("Nicho viral", "Técnicas", "Miniatura del nicho")))[:600]
            hechas = toma3d.tomas(ctx, settings, slug, pub, plan, nicho=nicho, n_max=int(os.getenv("TOMAS_3D_MAX", "6")))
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
