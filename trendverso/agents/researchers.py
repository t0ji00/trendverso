"""Debate de investigadores: dos agentes con búsqueda web proponen un tema cada uno, cada uno critica
la propuesta del otro y un juez elige. Sustituye a la selección simple del cazador de tendencias.

- Investigador A: lo que es tendencia AHORA (últimos 3-7 días).
- Investigador B: lo que más retiene y se comparte (curiosidad, dato sorprendente) conectado a lo actual.
Todo queda guardado en debate.json para que puedas ver por qué se eligió el tema.
"""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path
import json
from datetime import datetime

from ..llm import ask_json
from ..models import RunContext, Trend, TrendPick
import logging
log = logging.getLogger("trendverso.researchers")

RULES = """Reglas del canal Trendverso (descarta lo que no cumpla): apto para todo público; nada de tragedias,
muertes, política partidista, temas médicos delicados, menores de edad, ni nada que obligue a hablar de una
persona real de forma que pueda difamarla o parecer que la respalda. Debe poder contarse con datos verificables.
No inventes datos ni fuentes: cada dato lleva su URL; si algo no lo pudiste verificar en una fuente, no lo pongas."""

FOCUS = {
    # Los dos investigadores buscan lo mismo: videos virales en redes. Así compiten sobre el mismo terreno.
    "A": "Tu enfoque: los VIDEOS VIRALES de redes sociales de esta semana (TikTok, YouTube Shorts, Reels, X). "
         "Primero identifica el NICHO viral (el tipo de video que varios creadores están haciendo explotar), luego el video "
         "que más se está compartiendo dentro de ese nicho, y replica su fórmula con nuestro tema: sea historia, explicación, top, versus, curiosidades, "
         "«qué pasaría si», truco/tutorial, mito o realidad, sketch de humor animado o cualquier otro formato que esté funcionando.",
    "B": "Tu enfoque: los VIDEOS VIRALES de redes sociales de esta semana (TikTok, YouTube Shorts, Reels, X). "
         "Busca de forma independiente (otro NICHO viral distinto al obvio, con sus videos virales como prueba) y elige el tema con más POTENCIAL DE RETENCIÓN Y DE COMPARTIR: una pregunta "
         "que la gente quiere ver resuelta, un giro, algo que se manda por DM y genera debate. Vale cultura latina "
         "y dominicana.",
}
# Revisión obligatoria de redes: el tema sale de lo que ya está siendo viral en videos cortos.
REDES = (" MÉTODO DEL CANAL (obligatorio, desde el 4 dic 2026): 0) PRIMERO EL NICHO, NO EL TEMA: busca qué NICHO de videos cortos "
         "está explotando ahora (p. ej. desastres aéreos evitados, misterios sin resolver, récords de videojuegos, famosos antes de ser famosos, "
         "datos de dinero, tops y rankings, «qué pasaría si», comparaciones de tamaño/precio, mitos o realidad, "
         "trucos y life hacks, herramientas y novedades de IA explicadas en español (qué hace, para quién sirve, gratis o de pago, sin exagerar lo que promete), curiosidades rápidas, sketches de humor animados, explicaciones de cómo funciona algo…). "
         "NO tiene que ser historia ni noticia: vale CUALQUIER tipo de video viral que podamos replicar con animación. "
         "VARIEDAD: no repitas el nicho ni el formato de los últimos videos (te los paso en la lista de temas recientes). Un nicho cuenta si VARIOS creadores distintos (al menos 3) tienen "
         "videos recientes con muchas vistas de ese tipo, en español o en inglés. Busca canales y cuentas que "
         "crecen rápido, sus videos más vistos del último mes y el patrón que repiten (formato, duración, gancho, estilo). "
         "Anótalo en nicho (nombre, por qué funciona y 3+ videos de distintos creadores con vistas) y prefiere nichos que "
         "Trendverso aún no ha usado o que ya nos dieron vistas. 1) DENTRO DE ESE NICHO, BUSCA EL VIDEO VIRAL de los últimos 7-30 días en TikTok, "
         "YouTube Shorts, Instagram Reels o X (búsquedas como «viral TikTok esta semana», «video viral hoy», «trending Shorts», "
         "en español e inglés, en República Dominicana, México y EE. UU.; usa también la lista «Videos virales de la semana» si viene). "
         "Anota en viral_evidence 1-3 videos que lo prueben (plataforma, URL, vistas aproximadas, qué muestra); deben ser videos reales que encontraste, nunca inventados. "
         "2) DESGLOSE: mira el video viral y anota en desglose sus tomas con segundos, "
         "cortes por segundo, gancho de 2 s y cierre (herramienta=manual) y pon en desglose.video la URL exacta del video viral principal. "
         "Además, para el desglose completo: "
         "(orden de tomas, tiempos, transiciones, ritmo); título, gancho de los "
         "primeros 2 s, estructura, ritmo de cortes, voz, música, cierre y por qué se comparte. Escríbelo en tecnicas. "
         "3) Tu propuesta es NUESTRA versión: misma estrategia, guion propio y datos verificados (nunca copiar el video). "
         "4) LA ANIMACIÓN DEBE IMITAR EL ESTILO VISUAL DE LOS VIDEOS DEL NICHO (campo animacion): si el nicho usa dibujos "
         "de palo, cómic, mapas, chats, collage o 3D, elige la opción nuestra que más se le parezca. Si los videos del nicho usan "
         "tomas 3D cinematográficas o realistas (aviones, autos, lugares, desastres, espacio…), añade «+3d» a la animación "
         "(p. ej. «lemo:comic-history+3d»): el canal mete las tomas 3D hechas en Blender que el video necesite (sin límite fijo, hasta 6) en los momentos clave. "
         "Opciones: los 6 formatos de marca/formatos "
         "(como_funciona, mapa, fisica, chat, historia_dibujada, kit = personajes y escenarios random) o un estilo de la biblioteca "
         "herramientas/animacion (escribe «lemo:<estilo>» p. ej. lemo:news-package, lemo:map-explainer, lemo:comic-history, "
         "lemo:manga-panels, lemo:watercolor…, o «mg:<estilo>» p. ej. mg:isometric, mg:flat-vector, mg:collage). "
         "5) LA MINIATURA/PORTADA TAMBIÉN SE REPLICA (campo miniatura_nicho): mira las portadas de esos videos virales del nicho y describe su forma: dónde va el texto (arriba, abajo, centro, mitad y mitad), cuántas palabras, estilo de letra (blanca con borde, caja de color detrás, cifra gigante), colores dominantes, y elementos gráficos (flecha roja, círculo, antes/después dividido, cara de reacción, objeto protagonista grande, fondo oscuro o 3D). Solo describe lo que viste, nunca copies logos ni caras reales. "
         "REGLAS FIJAS: video de 65-70 s (solo se alarga, hasta unos 85 s, si hace falta para cerrar con una frase de conclusión), una sola voz (la del canal), personajes solo si hacen falta y variados "
         "según el estilo de animación, escenarios variados, una miniatura por video.")

# Reglas para casos polémicos (las aplican ambos investigadores y el juez)
CASE_RULES = (" CASOS POLÉMICOS: solo hechos con fuente seria; separa lo probado de lo alegado («fue acusado», "
              "«según la fiscalía»); nada de acusar a personas vivas de delitos por los que no fueron condenadas; "
              "sin detalles morbosos ni gráficos de violencia; respeto por las víctimas; nada de menores como "
              "protagonistas de crímenes.")

# En el video largo el tema no tiene que ser tendencia: vale cualquier gran idea para el canal.
FOCUS_LONG = {
    "A": "Tu enfoque: IDEAS PROPIAS DEL CANAL para un video largo de YouTube, no hace falta que sean tendencia. "
         "Temas que encajan con Trendverso ('Lo viral, convertido en historia'): cómo funciona lo viral y los "
         "algoritmos, historias detrás de fenómenos de internet, tecnología e IA explicadas, ciencia y curiosidades "
         "cotidianas, cultura latina y dominicana contada con datos. Busca un tema con profundidad para 5-10 minutos "
         "y que pueda volverse una serie.",
    "B": "Tu enfoque: el tema con más POTENCIAL DE RETENCIÓN para un video largo de YouTube: una pregunta que la "
         "gente quiera ver resuelta hasta el final, con varias capas de sorpresa. Puede ser actual o atemporal; "
         "lo importante es que sostenga 5-10 minutos y que el público latino lo comparta.",
}

PROPOSAL_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["title", "hook", "format", "why_now", "why_share", "facts", "risks", "backups", "music",
                 "viral_evidence", "tecnicas", "animacion", "nicho", "miniatura_nicho", "desglose", "formato_viral", "estructura"],
    "properties": {
        "title": {"type": "string"}, "hook": {"type": "string"},
        "format": {"type": "string", "enum": ["explicativo", "historia"]},
        "formato_viral": {"type": "string", "description": "Tipo de video que replicamos: historia | explicativo | top | versus | curiosidades | que_pasaria_si | truco | mito_o_realidad | humor | otro:<cuál>"},
        "estructura": {"type": "string", "description": "Estructura escena a escena del formato del video viral (p. ej. top 5 de menor a mayor con el nº1 sorpresa; humor: situación reconocible, escalada y remate final)"},
        "why_now": {"type": "string"}, "why_share": {"type": "string"},
        "facts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                  "required": ["fact", "source"], "properties": {"fact": {"type": "string"}, "source": {"type": "string"}}}},
        "risks": {"type": "string"},
        "viral_evidence": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                           "required": ["platform", "url", "views", "what"],
                           "properties": {"platform": {"type": "string"}, "url": {"type": "string"},
                                          "views": {"type": "string"}, "what": {"type": "string"}}}},
        "nicho": {"type": "object", "additionalProperties": False, "required": ["name", "why", "creators_evidence"],
                  "properties": {"name": {"type": "string"}, "why": {"type": "string"},
                                 "creators_evidence": {"type": "array", "items": {"type": "string"},
                                                       "description": "3+ videos de creadores distintos: cuenta, plataforma, vistas, URL"}}},
        "tecnicas": {"type": "string", "description": "Título, gancho, voz y ritmo de los videos virales que lo inspiran"},
        "desglose": {"type": "object", "additionalProperties": False, "required": ["herramienta", "video", "tomas", "ritmo"],
                     "properties": {"herramienta": {"type": "string", "description": "manual"},
                                    "video": {"type": "string", "description": "URL del video viral desglosado"},
                                    "tomas": {"type": "array", "items": {"type": "string"}, "description": "«0.0-1.8 s: qué se ve / texto / transición»"},
                                    "ritmo": {"type": "string", "description": "cortes por segundo, duración media de toma, gancho y cierre"}}},
        "miniatura_nicho": {"type": "string", "description": "Forma de las portadas del nicho a replicar: posición del texto, nº de palabras, estilo de letra, colores, flecha/círculo/división, protagonista"},
        "animacion": {"type": "string", "description": "Formato elegido (imita el estilo del nicho): como_funciona | mapa | fisica | chat | historia_dibujada | kit | lemo:<estilo> | mg:<estilo> | cas:<estilo> (cas: low-poly, kurzgesagt, minecraft, stick-figure, zach-d-films, minimalistic-graphics, map-route, breakdown, graph, dan-koe, animation-3d = isométrico/juguete 3D) | hf:<tema> (principios de HyperFrames para motion graphics profesionales: hf:motion, hf:story, hf:look, hf:film, hf:overlays), con «+3d» si el nicho usa tomas 3D"},
        "backups": {"type": "array", "items": {"type": "string"}},
        "music": {"type": "object", "additionalProperties": False,
                  "required": ["energy", "bpm", "genre", "why"],
                  "properties": {"energy": {"type": "string", "enum": ["alta", "media", "tranquila", "suspenso", "inspirador"]},
                                 "bpm": {"type": "integer"}, "genre": {"type": "string"}, "why": {"type": "string"}}},
    },
}
CRITIQUE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["critique", "defense", "verdict", "reason"],
    "properties": {"critique": {"type": "string"}, "defense": {"type": "string"},
                   "verdict": {"type": "string", "enum": ["mia", "la_otra"]}, "reason": {"type": "string"}},
}
JUDGE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["winner", "angle", "audience", "why", "facts_to_use", "facts_to_avoid", "music", "animacion", "tecnicas", "miniatura", "formato_viral", "estructura"],
    "properties": {"animacion": {"type": "string", "description": "como_funciona | mapa | fisica | chat | historia_dibujada | kit | lemo:<estilo> | mg:<estilo> | cas:<estilo> (cas: low-poly, kurzgesagt, minecraft, stick-figure, zach-d-films, minimalistic-graphics, map-route, breakdown, graph, dan-koe, animation-3d = isométrico/juguete 3D) | hf:<tema> (principios de HyperFrames para motion graphics profesionales: hf:motion, hf:story, hf:look, hf:film, hf:overlays), con «+3d» para meter tomas 3D de Blender; debe imitar el estilo visual del nicho"},
                   "tecnicas": {"type": "string"}, "miniatura": {"type": "string", "description": "Forma de miniatura a replicar del nicho (de miniatura_nicho)"}, "formato_viral": {"type": "string"}, "estructura": {"type": "string"}, "winner": {"type": "string", "enum": ["A", "B", "combinar"]}, "angle": {"type": "string"},
                   "audience": {"type": "string"}, "why": {"type": "string"},
                   "facts_to_use": {"type": "array", "items": {"type": "string"}},
                   "facts_to_avoid": {"type": "array", "items": {"type": "string"}},
                   "music": {"type": "object", "additionalProperties": False,
                  "required": ["energy", "bpm", "genre", "why"],
                  "properties": {"energy": {"type": "string", "enum": ["alta", "media", "tranquila", "suspenso", "inspirador"]},
                                 "bpm": {"type": "integer"}, "genre": {"type": "string"}, "why": {"type": "string"}}}},
}


def _ord(*a: str) -> str:
    try:
        from .crew import ordenes
        return ordenes(*a)
    except Exception:
        return ""


DESGLOSE_SCHEMA = PROPOSAL_SCHEMA["properties"]["desglose"]


FORMATOS_DISTINTOS = ("humor", "top", "versus", "que_pasaria_si")


def _catalogo() -> list[str]:
    """Todos los videos ya hechos (carpetas de videos/<categoría>/<video>), para no repetir tema."""
    from ..config import ROOT
    try:
        out = sorted(f"{d.parent.name}: {d.name}" for d in (ROOT / "videos").glob("*/*") if d.is_dir() and d.parent.name != "Para revisar")
    except Exception:
        out = []
    # 14 dic 2026 (Freddy: «el de Galactus se repitió, igual que Meta Ads»): también los videos de output/ (el título
    # de cada uno), que antes no entraban en el catálogo y por eso se repetían temas.
    try:
        import json as _j
        for d in sorted((ROOT / "output").glob("2026*")):
            st = d / "story.json"
            if d.is_dir() and st.exists():
                t = (_j.loads(st.read_text(encoding="utf-8")).get("title") or "").strip()
                if t:
                    out.append("hecho: " + t[:90])
    except Exception:
        pass
    return out


def _formato_obligado() -> str:
    """De cada 3 videos, al menos 1 no es explicativo: si los 2 últimos no fueron humor/top/versus/qué pasaría si, este debe serlo."""
    from ..config import ROOT
    _nf = Path(os.environ["TV_NICHO_FILE"]) if os.environ.get("TV_NICHO_FILE") else ROOT / "logs" / "nicho_forzado.txt"
    _forz = (" NICHO OBLIGATORIO (lo pidió Freddy): " + _nf.read_text(encoding="utf-8").strip() + " Elige el tema DENTRO de este nicho, sin repetir temas del catálogo. ") if _nf.exists() else ""
    ult = []
    for f in sorted((ROOT / "output").glob("2*/debate.json"))[-2:]:
        try:
            d = json.loads(f.read_text(encoding="utf-8")); j = d.get("juez", {})
            w = d.get(j.get("winner"), d.get("A", {}))
            ult.append((j.get("formato_viral") or w.get("formato_viral") or "").lower())
        except Exception:
            ult.append("")
    titulos = []
    for f in sorted((ROOT / "output").glob("2*/debate.json"))[-5:]:
        try:
            d = json.loads(f.read_text(encoding="utf-8")); j = d.get("juez", {})
            titulos.append((d.get(j.get("winner")) or d.get("A", {})).get("title", ""))
        except Exception:
            pass
    tema = ("\nTEMA NUEVO: prohibido repetir el objeto, lugar o tema central de los últimos videos (ni de cerca: si uno fue "
            "de neveras o frío, nada de neveras, comida fría ni congeladores; si ya hubo uno de GTA 6 contra Avengers, nada de "
            "récords de ventas de GTA ni Marvel). Últimos: " + " | ".join(t for t in titulos if t)
            + "\nCATÁLOGO COMPLETO de videos ya hechos (ninguno se repite ni se parece): " + " | ".join(_catalogo()) + "\n")
    humor = ("\nHUMOR de verdad: si el formato es humor, tiene que ser un sketch o meme animado (personajes en una situación "
             "cotidiana reconocible que escala hasta un remate), NO una explicación con chistes. Si lo que propones es explicar "
             "algo, su formato es explicativo y no cuenta para la rotación.\n")
    if len(ult) == 2 and not any(any(k in u for k in FORMATOS_DISTINTOS) for u in ult):
        return _forz + ("\nFORMATO OBLIGATORIO EN ESTE VIDEO (rotación de variedad): los 2 últimos fueron explicativos, así que este "
                "TIENE que ser humor/meme animado (situaciones cotidianas universales, «cuando tu mamá…», POV), top, versus o «qué pasaría si…» "
                "(formato_viral = humor | top | versus | que_pasaria_si). Busca el video viral de ese formato en un nicho que funcione. "
                "Nada de quiz.\n") + tema + humor
    return _forz + tema + humor


def _recientes_formatos(n: int = 6) -> str:
    """Nicho y formato de los últimos videos (de output/*/debate.json), para buscar variedad."""
    from ..config import ROOT
    out = []
    for f in sorted((ROOT / "output").glob("2*/debate.json"))[-n:]:
        try:
            d = json.loads(f.read_text(encoding="utf-8")); j = d.get("juez", {})
            w = d.get(j.get("winner"), d.get("A", {}))
            out.append(f"{(w.get('nicho') or {}).get('name', '?')} / {j.get('formato_viral') or w.get('formato_viral') or w.get('format', '?')}")
        except Exception:
            pass
    return "; ".join(out) or "ninguno"


def _herramientas() -> str:
    """Los investigadores solo usan búsqueda web."""
    return "WebSearch,WebFetch"

def _context(settings, fmt: str) -> str:
    now = datetime.now().strftime("%A %d de %B de %Y, %H:%M")
    length = "un video LARGO de YouTube (5-10 minutos, horizontal)" if fmt == "largo" else "un video vertical de 60-90 s"
    fixed = os.getenv("TEMA_FIJO", "").replace("(reintento)", "").strip()
    extra = (f"\nTEMA OBLIGATORIO (lo pidió el autor): «{fixed}». Ambos investigadores proponen sobre ESTE tema "
             "(no otro): busca lo más reciente y verificado y el mejor ángulo de HISTORIA con gancho. "
             "Ignora la regla de no repetir temas.") if fixed else ""
    return (f"Canal Trendverso, en {settings.language}, público latino (autor en República Dominicana). "
            f"Fecha actual: {now}. Es para {length}.{extra}")


SCOUT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["ideas"],
    "properties": {"ideas": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                   "required": ["idea", "why"], "properties": {"idea": {"type": "string"}, "why": {"type": "string"}}}}},
}


def scout(settings, trends: list[Trend], fmt: str) -> str:
    """Scout (modelo barato): convierte la lista cruda de fuentes en 12 ideas de HISTORIA para los investigadores."""
    if not trends:
        return ""
    raw = "\n".join(f"- [{t.source}] {t.title} {('— ' + t.summary[:120]) if t.summary else ''}" for t in trends[:90])
    try:
        log.info("Scout: buscando historias entre %d señales…", len(trends))
        data = ask_json(settings, model=settings.model_scout, effort="low", role="investigador",
                        system=_ord("Scout") + "Eres el scout de Trendverso. De una lista de tendencias, noticias y efemérides, "
                               "propón ideas de VIDEOS variados (historias, tops, versus, curiosidades, «qué pasaría si», trucos, mitos, humor y memes animados…); nada de quizzes, no solo noticias. Agrúpalas por NICHO viral (el tipo de video que varios creadores están haciendo explotar: aviación, misterios, dinero, videojuegos, famosos…) y marca las que vienen de videos virales. Prefiere "
                               "casos reales polémicos y muy famosos (actuales o antiguos), misterios, escándalos, juicios célebres, "
                               "y también efemérides y orígenes curiosos. " + RULES + CASE_RULES,
                        prompt=f"Señales de hoy:\n{raw}\n\nPropón 12 ideas variadas de video (una línea cada una, con su formato) y por qué enganchan.",
                        schema=SCOUT_SCHEMA)
        return "\n".join(f"- {i['idea']} ({i['why']})" for i in data["ideas"][:12])
    except Exception as e:
        log.warning("Scout falló (%s); uso la lista cruda.", str(e)[:120])
        return ""


def debate(settings, ctx: RunContext, trends: list[Trend], fmt: str, recent: list[str]) -> TrendPick:
    s_web = dataclasses.replace(settings, claude_code_model=settings.debate_model,
                                claude_code_timeout=max(settings.claude_code_timeout, 1500))
    listing = scout(settings, trends, fmt) or "\n".join(
        f"- [{t.source}/{t.region or 'global'}] {t.title}" for t in trends[:40]) or "(sin lista)"
    avoid = "; ".join(list(recent) + _catalogo()) or "ninguno"
    vir = [t for t in trends if t.source in ("shorts_virales", "youtube")][:25]
    virales = ("Videos virales de la semana (YouTube):\n" + "\n".join(
        f"- {t.title} ({t.summary[:90]}) {t.url}" for t in vir) + "\n") if vir else ""
    base = _context(settings, fmt)
    focus = FOCUS_LONG if fmt == "largo" else FOCUS
    props = {}
    for who in ("A", "B"):
        log.info("Investigador %s: investigando en la web y armando su propuesta…", who)
        props[who] = ask_json(
            s_web, tools="WebSearch,WebFetch", effort="high", role="investigador",
            system=_ord("Investigadores") + f"Eres el Investigador {who} de Trendverso. {focus[who]}{REDES + ((chr(10) + 'TEMA FIJADO POR FREDDY: aplica el método al tema pedido (busca los videos virales de esta semana SOBRE ese tema y su estrategia); no cambies de tema.') if os.getenv('TEMA_FIJO', '').strip() else '')}\n{RULES}{CASE_RULES if fmt != 'largo' else ''}",
            prompt=(f"{base}\n{virales}Ideas del scout (pista; puedes proponer otra mejor):\n{listing}\n"
                    f"Temas ya publicados recientemente (no los repitas): {avoid}.\n"
                    f"Nichos y formatos de los últimos videos (busca OTRO para que haya variedad): {_recientes_formatos()}\n"
                    f"{_formato_obligado()}"
                    "Investiga con al menos 8 búsquedas distintas y verifica con WebFetch. Propón UN tema y la música que le "
                    "va (energía alta/media/tranquila/suspenso/inspirador, BPM 70-128, género concreto y por qué encaja con el tono)."),
            schema=PROPOSAL_SCHEMA)
    log.info("Propuestas: A «%s» · B «%s»", props["A"]["title"][:70], props["B"]["title"][:70])
    for k in ("A", "B"):
        d = props[k].get("desglose") or {}
        log.info("Investigador %s: desglose del video viral con %s (%d tomas) %s", k, d.get("herramienta", "—"), len(d.get("tomas", [])), d.get("video", "")[:90])
    crit = {}
    for who, other in (("A", "B"), ("B", "A")):
        log.info("Críticas: el Investigador %s revisa la propuesta de %s…", who, other)
        crit[who] = ask_json(
            s_web, tools="WebSearch,WebFetch", effort="high", role="investigador",
            system=_ord("Debate") + f"Eres el Investigador {who} de Trendverso. {focus[who]}\n{RULES}{CASE_RULES if fmt != 'largo' else ''}",
            prompt=(f"{base}\nTu propuesta:\n{json.dumps(props[who], ensure_ascii=False)}\n\n"
                    f"Propuesta del Investigador {other}:\n{json.dumps(props[other], ensure_ascii=False)}\n\n"
                    "Debate con honestidad: la crítica más fuerte a la otra propuesta (si de verdad hay videos virales que la respalden, retención, que se comparta, "
                    "exactitud, frescura, si se puede mostrar en animación, si su música encaja con el tono), la mejor defensa de la tuya, y tu veredicto. "
                    "Si la otra es mejor, dilo. Puedes verificar algo dudoso con 1-2 búsquedas."),
            schema=CRITIQUE_SCHEMA)
    log.info("Juez: comparando propuestas y críticas, y eligiendo la música…")
    judge = ask_json(
        settings, effort="high", model=settings.model_editor, role="productor",
        system=(_ord("Juez") + "Eres el editor jefe de Trendverso. Decide el tema del próximo video entre dos propuestas tras su "
                "debate. Prioriza: que retenga y se comparta, exactitud verificable, frescura y que se pueda animar "
                "sin fotos reales. Da más peso a la propuesta con un NICHO viral probado (nicho: 3+ creadores distintos con vistas altas) y pruebas de videos virales recientes (viral_evidence); descarta nichos sin pruebas. Elige el formato de animación (animacion) que IMITE el estilo visual de los videos del nicho (con «+3d» si usan tomas 3D) y resume las técnicas a imitar de esos videos: título, gancho de 2 s, cortes y ritmo, voz, música y cierre (tecnicas), y la forma de la miniatura del nicho que vamos a replicar (miniatura), y el formato del video viral (formato_viral) con su estructura escena a escena (estructura). No tiene que ser historia: premia la VARIEDAD frente a los últimos videos. Puedes combinar lo mejor de ambas. Decide también la música final según el tono del "
                "tema: movida (110-125 BPM) para tendencias, humor, sorpresa o dinero; media (90-105) para curiosidades "
                "y explicaciones; tranquila/cinematográfica (70-90) para ciencia o temas serios; suspenso (70-85) para misterios, crímenes, giros y videojuegos de acción; inspirador (85-100) para hazañas, superación y logros. Solo usa datos que traigan fuente; descarta "
                "datos con una sola fuente dudosa.\n" + RULES + _formato_obligado()),
        prompt=(f"{base}\nPropuesta A:\n{json.dumps(props['A'], ensure_ascii=False)}\nCrítica de A:\n"
                f"{json.dumps(crit['A'], ensure_ascii=False)}\n\nPropuesta B:\n{json.dumps(props['B'], ensure_ascii=False)}\n"
                f"Crítica de B:\n{json.dumps(crit['B'], ensure_ascii=False)}"),
        schema=JUDGE_SCHEMA)
    ctx.save("debate.json", {"A": props["A"], "B": props["B"], "critica_A": crit["A"], "critica_B": crit["B"], "juez": judge})

    chosen = props["A"] if judge["winner"] == "A" else props["B"] if judge["winner"] == "B" else None
    title = chosen["title"] if chosen else f'{props["A"]["title"]} + {props["B"]["title"]}'
    facts = judge["facts_to_use"] or [f'{f["fact"]} (fuente: {f["source"]})' for f in (chosen or props["A"])["facts"]]
    ev = [e for p_ in (props["A"], props["B"]) for e in p_.get("viral_evidence", [])]
    summary = ("Datos verificados para usar:\n- " + "\n- ".join(facts)
               + f"\nFormato de animación sugerido: {judge.get('animacion', 'kit')}"
               + f"\nTécnicas de los videos virales a imitar: {judge.get('tecnicas', '')}"
               + "".join(f"\nDesglose del video viral ({k}, {p_['desglose'].get('herramienta','?')}): {p_['desglose'].get('video','')} — ritmo: {p_['desglose'].get('ritmo','')} — tomas: " + " | ".join(p_['desglose'].get('tomas', [])[:30]) for k, p_ in props.items() if p_.get("desglose") and (not chosen or p_ is chosen))
               + f"\nFormato del video viral a replicar: {judge.get('formato_viral') or (chosen or props['A']).get('formato_viral', '')} — estructura: {judge.get('estructura') or (chosen or props['A']).get('estructura', '')}"
               + (f"\nMiniatura del nicho a replicar: {judge.get('miniatura') or (chosen or props['A']).get('miniatura_nicho', '')}")
               + "".join(f"\nNicho viral ({k}): {p_['nicho']['name']} — {p_['nicho']['why']}" for k, p_ in props.items() if p_.get("nicho"))
               + ("\nVideos virales de referencia: " + "; ".join(f"{e['platform']} {e['views']} {e['url']}" for e in ev[:4]) if ev else "")
               + ("\nNo usar: " + "; ".join(judge["facts_to_avoid"]) if judge["facts_to_avoid"] else ""))
    trend = Trend(title=title, source="debate", summary=summary)
    return TrendPick(trend=trend, angle=judge["angle"], why_it_works=judge["why"], audience=judge["audience"])
