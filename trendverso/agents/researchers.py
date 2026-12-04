"""Debate de investigadores: dos agentes con búsqueda web proponen un tema cada uno, cada uno critica
la propuesta del otro y un juez elige. Sustituye a la selección simple del cazador de tendencias.

- Investigador A: lo que es tendencia AHORA (últimos 3-7 días).
- Investigador B: lo que más retiene y se comparte (curiosidad, dato sorprendente) conectado a lo actual.
Todo queda guardado en debate.json para que puedas ver por qué se eligió el tema.
"""

from __future__ import annotations

import dataclasses
import os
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
         "Encuentra el que más se está compartiendo y convierte su tema en una historia de Trendverso: qué pasó, "
         "por qué se volvió viral y el dato o la historia real que casi nadie conoce detrás.",
    "B": "Tu enfoque: los VIDEOS VIRALES de redes sociales de esta semana (TikTok, YouTube Shorts, Reels, X). "
         "Busca de forma independiente y elige el tema con más POTENCIAL DE RETENCIÓN Y DE COMPARTIR: una pregunta "
         "que la gente quiere ver resuelta, un giro, algo que se manda por DM y genera debate. Vale cultura latina "
         "y dominicana.",
}
# Revisión obligatoria de redes: el tema sale de lo que ya está siendo viral en videos cortos.
REDES = (" MÉTODO DEL CANAL (obligatorio, desde el 3 dic 2026): 1) BUSCA UN VIDEO VIRAL de los últimos 7 días en TikTok, "
         "YouTube Shorts, Instagram Reels o X (búsquedas como «viral TikTok esta semana», «video viral hoy», «trending Shorts», "
         "en español e inglés, en República Dominicana, México y EE. UU.; usa también la lista «Videos virales de la semana» si viene). "
         "Anota en viral_evidence 1-3 videos que lo prueben (plataforma, URL, vistas aproximadas, qué muestra). "
         "2) DESGLOSA SU ESTRATEGIA para replicarla: si tienes herramientas de OpenMotion (openmotion_*), úsalas para analizar el video "
         "de referencia (orden de tomas, tiempos, transiciones, ritmo — su Motion.md); si no, desglósalo tú: título, gancho de los "
         "primeros 2 s, estructura, ritmo de cortes, voz, música, cierre y por qué se comparte. Escríbelo en tecnicas. "
         "3) Tu propuesta es NUESTRA versión: misma estrategia, guion propio y datos verificados (nunca copiar el video). "
         "4) ELIGE LA ANIMACIÓN que mejor le caiga entre TODAS las opciones (campo animacion): los 6 formatos de marca/formatos "
         "(como_funciona, mapa, fisica, chat, historia_dibujada, kit = personajes y escenarios random) o un estilo de la biblioteca "
         "herramientas/animacion (escribe «lemo:<estilo>» p. ej. lemo:news-package, lemo:map-explainer, lemo:comic-history, "
         "lemo:manga-panels, lemo:watercolor…, o «mg:<estilo>» p. ej. mg:isometric, mg:flat-vector, mg:collage). "
         "REGLAS FIJAS: video de 65-70 s (nunca más), una sola voz (la del canal), personajes solo si hacen falta y variados "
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
                 "viral_evidence", "tecnicas", "animacion"],
    "properties": {
        "title": {"type": "string"}, "hook": {"type": "string"},
        "format": {"type": "string", "enum": ["explicativo", "historia"]},
        "why_now": {"type": "string"}, "why_share": {"type": "string"},
        "facts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                  "required": ["fact", "source"], "properties": {"fact": {"type": "string"}, "source": {"type": "string"}}}},
        "risks": {"type": "string"},
        "viral_evidence": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                           "required": ["platform", "url", "views", "what"],
                           "properties": {"platform": {"type": "string"}, "url": {"type": "string"},
                                          "views": {"type": "string"}, "what": {"type": "string"}}}},
        "tecnicas": {"type": "string", "description": "Título, gancho, voz y ritmo de los videos virales que lo inspiran"},
        "animacion": {"type": "string", "description": "Formato elegido: como_funciona | mapa | fisica | chat | historia_dibujada | kit | lemo:<estilo> | mg:<estilo>"},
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
    "required": ["winner", "angle", "audience", "why", "facts_to_use", "facts_to_avoid", "music", "animacion", "tecnicas"],
    "properties": {"animacion": {"type": "string", "description": "como_funciona | mapa | fisica | chat | historia_dibujada | kit | lemo:<estilo> | mg:<estilo>"},
                   "tecnicas": {"type": "string"}, "winner": {"type": "string", "enum": ["A", "B", "combinar"]}, "angle": {"type": "string"},
                   "audience": {"type": "string"}, "why": {"type": "string"},
                   "facts_to_use": {"type": "array", "items": {"type": "string"}},
                   "facts_to_avoid": {"type": "array", "items": {"type": "string"}},
                   "music": {"type": "object", "additionalProperties": False,
                  "required": ["energy", "bpm", "genre", "why"],
                  "properties": {"energy": {"type": "string", "enum": ["alta", "media", "tranquila", "suspenso", "inspirador"]},
                                 "bpm": {"type": "integer"}, "genre": {"type": "string"}, "why": {"type": "string"}}}},
}


def _herramientas() -> str:
    """Búsqueda web siempre; OpenMotion si está conectado (scripts/Instalar OpenMotion.command crea marca/openmotion.ok)."""
    from ..config import ROOT
    return "WebSearch,WebFetch" + (",mcp__openmotion" if (ROOT / "marca" / "openmotion.ok").exists() else "")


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
        data = ask_json(settings, model=settings.model_scout, effort="low",
                        system="Eres el scout de Trendverso. De una lista de tendencias, noticias y efemérides, "
                               "propón ideas de HISTORIAS (con personaje, conflicto y giro), no noticias. Prefiere "
                               "casos reales polémicos y muy famosos (actuales o antiguos), misterios, escándalos, juicios célebres, "
                               "y también efemérides y orígenes curiosos. " + RULES + CASE_RULES,
                        prompt=f"Señales de hoy:\n{raw}\n\nPropón 12 ideas de historia (una línea cada una) y por qué enganchan.",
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
    avoid = "; ".join(recent) or "ninguno"
    vir = [t for t in trends if t.source in ("shorts_virales", "youtube")][:25]
    virales = ("Videos virales de la semana (YouTube):\n" + "\n".join(
        f"- {t.title} ({t.summary[:90]}) {t.url}" for t in vir) + "\n") if vir else ""
    base = _context(settings, fmt)
    focus = FOCUS_LONG if fmt == "largo" else FOCUS
    props = {}
    for who in ("A", "B"):
        log.info("Investigador %s: investigando en la web y armando su propuesta…", who)
        props[who] = ask_json(
            s_web, tools=_herramientas(), effort="high",
            system=f"Eres el Investigador {who} de Trendverso. {focus[who]}{'' if os.getenv('TEMA_FIJO', '').strip() else REDES}\n{RULES}{CASE_RULES if fmt != 'largo' else ''}",
            prompt=(f"{base}\n{virales}Ideas de historia del scout (pista; puedes proponer otra mejor):\n{listing}\n"
                    f"Temas ya publicados recientemente (no los repitas): {avoid}.\n"
                    "Investiga con al menos 8 búsquedas distintas y verifica con WebFetch. Propón UN tema y la música que le "
                    "va (energía alta/media/tranquila/suspenso/inspirador, BPM 70-128, género concreto y por qué encaja con el tono)."),
            schema=PROPOSAL_SCHEMA)
    log.info("Propuestas: A «%s» · B «%s»", props["A"]["title"][:70], props["B"]["title"][:70])
    crit = {}
    for who, other in (("A", "B"), ("B", "A")):
        log.info("Críticas: el Investigador %s revisa la propuesta de %s…", who, other)
        crit[who] = ask_json(
            s_web, tools=_herramientas(), effort="high",
            system=f"Eres el Investigador {who} de Trendverso. {focus[who]}\n{RULES}{CASE_RULES if fmt != 'largo' else ''}",
            prompt=(f"{base}\nTu propuesta:\n{json.dumps(props[who], ensure_ascii=False)}\n\n"
                    f"Propuesta del Investigador {other}:\n{json.dumps(props[other], ensure_ascii=False)}\n\n"
                    "Debate con honestidad: la crítica más fuerte a la otra propuesta (si de verdad hay videos virales que la respalden, retención, que se comparta, "
                    "exactitud, frescura, si se puede mostrar en animación, si su música encaja con el tono), la mejor defensa de la tuya, y tu veredicto. "
                    "Si la otra es mejor, dilo. Puedes verificar algo dudoso con 1-2 búsquedas."),
            schema=CRITIQUE_SCHEMA)
    log.info("Juez: comparando propuestas y críticas, y eligiendo la música…")
    judge = ask_json(
        settings, effort="high", model=settings.model_editor,
        system=("Eres el editor jefe de Trendverso. Decide el tema del próximo video entre dos propuestas tras su "
                "debate. Prioriza: que retenga y se comparta, exactitud verificable, frescura y que se pueda animar "
                "sin fotos reales. Da más peso a la propuesta con pruebas de videos virales recientes (viral_evidence). Elige el formato de animación (animacion) y resume las técnicas a imitar de esos videos: título, gancho de 2 s, voz y ritmo (tecnicas). Puedes combinar lo mejor de ambas. Decide también la música final según el tono del "
                "tema: movida (110-125 BPM) para tendencias, humor, sorpresa o dinero; media (90-105) para curiosidades "
                "y explicaciones; tranquila/cinematográfica (70-90) para ciencia o temas serios; suspenso (70-85) para misterios, crímenes, giros y videojuegos de acción; inspirador (85-100) para hazañas, superación y logros. Solo usa datos que traigan fuente; descarta "
                "datos con una sola fuente dudosa.\n" + RULES),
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
               + ("\nVideos virales de referencia: " + "; ".join(f"{e['platform']} {e['views']} {e['url']}" for e in ev[:4]) if ev else "")
               + ("\nNo usar: " + "; ".join(judge["facts_to_avoid"]) if judge["facts_to_avoid"] else ""))
    trend = Trend(title=title, source="debate", summary=summary)
    return TrendPick(trend=trend, angle=judge["angle"], why_it_works=judge["why"], audience=judge["audience"])
