"""Agentes de la arquitectura v2 (cada uno con su propio modelo, barato salvo la animación).

- FactChecker  (Haiku + web): verifica cada dato del guion; lo que no tenga fuente se corrige o se quita.
- Pronouncer   (Haiku): escribe cómo se dice cada frase (campo "say"); luego se aplican reglas fijas.
- ArtDirector  (Haiku): estilo de animación, color de acento y momentos de la mascota.
- Director     (Sonnet): storyboard con tiempos reales de cada palabra, efectos y gestos de la mascota.
- SoundDesigner (local, 0 tokens): música + efectos + tu voz, sin tapar nunca la voz.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from ..config import ROOT
from ..llm import ask_json
from ..models import RunContext
from .base import Agent

LOOKS = ["cartoon-brillante", "comic-pop", "acuarela-calida", "neon-synthwave", "papel-recortado-color",
         "retro-cine-70s", "pastel-suave", "noir-dramatico"]
LOOK_DESC = {
    "cartoon-brillante": "dibujo 2D plano y luminoso (tipo explicador moderno): cielos claros, colores saturados, sombras suaves",
    "comic-pop": "viñetas de cómic con contornos gruesos, tramas de puntos, onomatopeyas y colores primarios vivos",
    "acuarela-calida": "texturas de acuarela y papel, luz dorada, tonos cálidos y bordes suaves",
    "neon-synthwave": "atardecer magenta/naranja, rejilla retro, luces de neón y brillos; nada de negro plano",
    "papel-recortado-color": "capas de papel de colores con sombras entre capas y textura de cartulina",
    "retro-cine-70s": "grano de película, colores ocres y turquesa, tipografía de cartel de cine de los 70",
    "pastel-suave": "paleta pastel luminosa, formas redondeadas, ambiente amable",
    "noir-dramatico": "claroscuro de cine negro con un solo color de acento (solo para crímenes o misterios)",
}
LEMO_STYLES = ["dark-keynote", "flat-space-explainer", "paper-popup", "iso-infographic",
               "lowpoly-island", "assembly-line-diagram"]


def _lines(story) -> list[dict]:
    return [{"scene": s.index, "line": n, "text": l.text} for s in story.scenes for n, l in enumerate(s.lines)]


# ───────────────────────── Verificador ─────────────────────────
VERIFY_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["topic", "checks", "edits"],
    "properties": {
        "topic": {"type": "string"},
        "checks": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                   "required": ["claim", "status", "source"],
                   "properties": {"claim": {"type": "string"},
                                  "status": {"type": "string", "enum": ["verificado", "dudoso", "falso"]},
                                  "source": {"type": "string"}}}},
        "edits": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                  "required": ["scene", "line", "text", "reason"],
                  "properties": {"scene": {"type": "integer"}, "line": {"type": "integer"},
                                 "text": {"type": "string"}, "reason": {"type": "string"}}}},
    },
}


class FactChecker(Agent):
    name = "verificador"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        context = ""
        pick = ctx.run_dir / "pick.json"
        if pick.exists():
            try:
                context = json.loads(pick.read_text(encoding="utf-8"))["trend"]["summary"][:3000]
            except Exception:
                pass
        data = ask_json(
            self.settings, model=self.settings.model_verify, effort="medium", tools="WebSearch,WebFetch", role="verificador",
            system=(ordenes("Verificador") + "Eres el verificador de datos de Trendverso. Revisa cada afirmación concreta del guion (fechas, "
                    "cifras, nombres, 'hoy/mañana', récords, quién hace qué). Búscala en la web. Una afirmación es "
                    "'verificado' solo si la confirma una fuente fiable (o dos para algo sorprendente). Para cada "
                    "línea con algo 'dudoso' o 'falso', reescribe la línea (mismo tono, misma duración aproximada, "
                    "sin perder el gancho) dejando solo lo verificado. No toques las líneas que están bien. "
                    "Devuelve también 'topic': el nombre corto del tema (1-4 palabras) para mostrar en grande al inicio."),
            prompt=(f"Fecha de hoy: {__import__('datetime').date.today():%d/%m/%Y}\n"
                    f"Datos que trajeron los investigadores (con fuentes):\n{context}\n\n"
                    f"Guion (escena, línea, texto):\n{json.dumps(_lines(story), ensure_ascii=False, indent=1)}"),
            schema=VERIFY_SCHEMA)
        by_key = {(s.index, n): l for s in story.scenes for n, l in enumerate(s.lines)}
        for e in data["edits"]:
            line = by_key.get((e["scene"], e["line"]))
            if line and e["text"].strip() and e["text"].strip() != line.text:
                self.log.info("Corrijo escena %d: «%s» → «%s» (%s)", e["scene"], line.text[:60], e["text"][:60],
                              e["reason"][:80])
                line.text, line.say = e["text"].strip(), ""
        story.topic = story.topic or data["topic"].strip()
        bad = [c for c in data["checks"] if c["status"] != "verificado"]
        self.log.info("Datos revisados: %d · dudosos/falsos corregidos: %d · tema: %s",
                      len(data["checks"]), len(bad), story.topic)
        ctx.save("factcheck.json", data)
        ctx.save("story.json", story)


# ───────────────────────── Pronunciación ─────────────────────────
PRON_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["lines"],
    "properties": {"lines": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                   "required": ["scene", "line", "say"],
                   "properties": {"scene": {"type": "integer"}, "line": {"type": "integer"}, "say": {"type": "string"}}}}},
}


_CARD = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
         "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós",
         "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve", "treinta"]
_ORD = ["", "primero", "segundo", "tercero", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno", "décimo"]
_REGIOS = {"felipe", "carlos", "isabel", "enrique", "luis", "benedicto", "león", "pío", "fernando", "alfonso", "jorge",
           "eduardo", "napoleón", "juan", "pablo", "pedro", "francisco", "guillermo", "jaime", "ricardo", "catalina",
           "maría", "gregorio", "clemente", "inocencio", "isabella", "victoria", "alejandro", "nicolás", "iván"}


def _romano(r: str) -> int:
    v = {"I": 1, "V": 5, "X": 10}
    n = 0
    for i, c in enumerate(r):
        n += -v[c] if i + 1 < len(r) and v[c] < v[r[i + 1]] else v[c]
    return n


def romanos_en_palabras(say: str) -> str:
    """Números romanos → número en español («GTA VI» → «GTA seis», «siglo XV» → «siglo quince»,
    «Felipe II» → «Felipe segundo»). Si estaban dentro de [[en:…]], salen fuera para decirse en español."""
    import re as _re
    def conv(prev: str, r: str) -> str | None:
        if not _re.fullmatch(r"X{0,3}(IX|IV|V?I{0,3})", r) or not r:
            return None
        n = _romano(r)
        if not 1 <= n <= 30:
            return None
        if prev.lower().strip("[]:,.") in _REGIOS and n <= 10:
            return _ORD[n]
        return _CARD[n]
    # 1) dentro de [[en:…]]: «[[en:GTA VI]]» → «[[en:GTA]] seis»
    def en_block(m):
        txt = m.group(1).rstrip()
        mm = _re.match(r"(.*\S)\s+([IVX]+)$", txt)
        if mm and (len(mm.group(2)) > 1 or mm.group(2) == "V"):
            w = conv(mm.group(1).split()[-1], mm.group(2))
            if w:
                return f"[[en:{mm.group(1)}]] {w}"
        return m.group(0)
    say = _re.sub(r"\[\[en:([^\]]+)\]\]", en_block, say)
    # 2) fuera: II… siempre; «V» suelta solo tras una palabra con mayúscula (GTA V, Rocky V)
    def fuera(m):
        prev, r = m.group(1), m.group(2)
        if len(r) == 1 and not (r == "V" and prev[:1].isupper()):
            return m.group(0)
        w = conv(prev, r)
        return f"{prev} {w}" if w else m.group(0)
    return _re.sub(r"(\S+)\s+([IVX]+)(?![\w\]])", fuera, say)


class Pronouncer(Agent):
    name = "pronunciacion"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        data = ask_json(
            self.settings, model=self.settings.model_pronounce, effort="medium", role="pronunciacion",  # 10 dic: low→medium (Freddy)
            system=(ordenes("Pronunciación") + "Eres el editor de pronunciación de Trendverso. REGLA DE ORO: todo nombre o frase en INGLÉS "
                    "(títulos de películas y series, actores, personajes, lugares, marcas, frases como 'New mask, same task') "
                    "va envuelto así: [[en:Texto original en inglés]] — la voz lo dirá en inglés nativo con la misma voz "
                    "(ej.: 'la dirigen [[en:Anthony]] y [[en:Joe Russo]], los de [[en:Infinity War]]'). No lo adaptes "
                    "fonéticamente ni lo traduzcas; el resto de la frase va en español normal. "
                    "Para cada línea escribe 'say': la MISMA frase "
                    "como debe leerla en voz alta un narrador dominicano/latino, para que un sintetizador de voz "
                    "la pronuncie perfecto: números, años, fechas, horas, porcentajes y dinero en palabras "
                    "('1984' → 'mil novecientos ochenta y cuatro'); nombres y frases en inglés en [[en:...]] "
                    "('Ryan Gosling' → '[[en:Ryan Gosling]]', 'Star Wars' → '[[en:Star Wars]]'); palabras ya "
                    "españolizadas se quedan ('tráiler'); NÚMEROS ROMANOS como número en español y FUERA de [[en:]] ('GTA VI' → '[[en:GTA]] seis', 'GTA V' → '[[en:GTA]] cinco', 'Rocky II' → '[[en:Rocky]] dos', 'siglo XV' → 'siglo quince'; reyes y papas en ordinal: 'Felipe II' → 'Felipe segundo'); siglas españolas como se dicen ('NBA' → 'ene be a'), EXCEPTO «IA», que SIEMPRE se dice completa: 'inteligencia artificial' (nunca 'i a'), «PC», que se dice 'computadora' (nunca 'pe ce'), y «VRAM», que se dice 'vi ram' en español, sin [[en:]] (reglas de Freddy); "
                    "sin emojis, paréntesis ni comillas (los corchetes [[en:]] sí); comas donde se "
                    "respira. No cambies el sentido ni agregues palabras."),
            prompt=json.dumps(_lines(story), ensure_ascii=False, indent=1),
            schema=PRON_SCHEMA)
        by_key = {(s.index, n): l for s in story.scenes for n, l in enumerate(s.lines)}
        for e in data["lines"]:
            line = by_key.get((e["scene"], e["line"]))
            if line and e["say"].strip():
                line.say = romanos_en_palabras(e["say"].strip())
        self.log.info("Pronunciación preparada para %d frases.", len(data["lines"]))
        ctx.save("story.json", story)


# ───────────────────────── Arte y mascota ─────────────────────────
ART_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["style", "look", "why", "accent", "mascot", "watermark"],
    "properties": {
        "style": {"type": "string", "enum": LEMO_STYLES}, "why": {"type": "string"},
        "look": {"type": "string", "enum": LOOKS},
        "accent": {"type": "string", "description": "color de acento en hex"},
        "mascot": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                   "required": ["scene", "action"],
                   "properties": {"scene": {"type": "integer"},
                                  "action": {"type": "string", "enum": ["presenta", "señala", "sorprendido",
                                                                        "piensa", "celebra", "despide", "fuera"]}}}},
        "watermark": {"type": "object", "additionalProperties": False, "required": ["corner", "opacity"],
                      "properties": {"corner": {"type": "string", "enum": ["arriba-derecha", "arriba-izquierda"]},
                                     "opacity": {"type": "number", "description": "0.7-0.9"}}},
    },
}


class ArtDirector(Agent):
    name = "arte"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        music = _music(ctx)
        recent = _recent_styles(ctx)
        allowed = [st for st in LEMO_STYLES if st not in recent] or LEMO_STYLES
        schema = json.loads(json.dumps(ART_SCHEMA))
        schema["properties"]["style"]["enum"] = allowed
        recent_looks = _recent_looks(ctx)
        schema["properties"]["look"]["enum"] = [l for l in LOOKS if l not in recent_looks] or LOOKS
        data = ask_json(
            self.settings, model=self.settings.model_art, effort="medium", role="director_arte",
            system=(ordenes("Director de arte") + "Eres el director de arte de Trendverso (marca: violeta #7b2ff7 y naranja #ff7a1a; el fondo y la luz los decide el look). "
                    "Elige el estilo de animación de la biblioteca que mejor cuente ESTA historia y un LOOK visual (paleta y acabado) "
                    "distinto a los últimos videos: " + "; ".join(f"{k}: {v}" for k, v in LOOK_DESC.items()) + ". "
                    "Prefiere looks luminosos y con color; noir solo para crímenes. Además, un color de acento "
                    "y qué hace la mascota oficial en cada escena (aparece en 3-5 escenas, no en todas; en el gancho "
                    "presenta y en el cierre despide). También decides la MARCA DE AGUA (logo + TRENDVERSO, fija todo el video): \
esquina superior donde menos estorbe al título y a los textos grandes, y opacidad 0.7-0.9 (debe verse siempre). Estilos: dark-keynote (datos, cifras, tecnología), "
                    "flat-space-explainer (espacio, ciencia), paper-popup (historias con personajes, cuentos), "
                    "iso-infographic (procesos, ciudades, negocios), lowpoly-island (aventura, naturaleza, "
                    "exploración), assembly-line-diagram (cómo se fabrica/funciona algo)."),
            prompt=json.dumps({"titulo": story.title, "tema": story.topic, "formato": story.format,
                               "musica": music, "escenas": [{"i": s.index, "beat": s.beat, "texto": s.on_screen_text,
                                                             "lineas": [l.text for l in s.lines]} for s in story.scenes]},
                              ensure_ascii=False),
            schema=schema)
        if recent:
            self.log.info("Arte: estilos de los últimos videos %s → este usa otro.", ", ".join(recent))
        ctx.save("art.json", data)
        wm = data.get("watermark") or {}
        self.log.info("Marca de agua: %s, opacidad %.2f", wm.get("corner", "arriba-derecha"), float(wm.get("opacity", 0.55)))
        self.log.info("Arte: estilo %s, acento %s (%s)", data["style"], data["accent"], data["why"][:80])


def _recent_looks(ctx: RunContext, n: int = 3) -> list[str]:
    out_dir = ctx.run_dir.parent
    arts = sorted((p for p in out_dir.glob("*/art.json") if p.parent != ctx.run_dir),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    seen = []
    for p in arts:
        try:
            lk = json.loads(p.read_text(encoding="utf-8")).get("look")
        except Exception:
            continue
        if lk and lk not in seen:
            seen.append(lk)
        if len(seen) >= n:
            break
    return seen


def _recent_styles(ctx: RunContext, n: int = 3) -> list[str]:
    """Estilos de animación de los últimos videos, para que cada video se vea distinto."""
    out_dir = ctx.run_dir.parent
    arts = sorted((p for p in out_dir.glob("*/art.json") if p.parent != ctx.run_dir),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    seen = []
    for p in arts:
        try:
            st = json.loads(p.read_text(encoding="utf-8")).get("style")
        except Exception:
            continue
        if st and st not in seen:
            seen.append(st)
        if len(seen) >= n:
            break
    return seen


def _music(ctx: RunContext) -> dict:
    """Música según el plan del Productor (plan.json → «musica»). Antes leía debate.json (flujo viejo) y siempre caía en el defecto."""
    try:
        return json.loads((ctx.run_dir / "debate.json").read_text(encoding="utf-8"))["juez"]["music"]
    except Exception:
        pass
    import unicodedata
    txt = ""
    try:
        txt = json.loads((ctx.run_dir / "plan.json").read_text(encoding="utf-8")).get("musica", "") or ""
    except Exception:
        pass
    g = "".join(c for c in unicodedata.normalize("NFD", txt.lower()) if unicodedata.category(c) != "Mn")
    def has(*ks): return any(k in g for k in ks)
    if has("despecho", "suspens", "misterio", "tension", "noir", "detectiv", "intriga"):
        energy = "suspenso"
    elif has("epic", "orquest", "trailer", "heroic", "cinemat"):
        energy = "epica"
    elif has("melancol", "nocturn", "triste", "lento", "calma", "tranquil", "piano suave", "r&b", "rnb", "ambient"):
        energy = "tranquila"
    elif has("inspira", "emotiv", "esperanz", "country", "navidad"):
        energy = "inspirador"
    elif has("bailable", "house", "energ", "rapido", "rock", "electro", "fiesta"):
        energy = "alta"
    else:
        energy = "media"
    if has("reggaeton", "dembow", "romant", "pareja", "amor", "despecho"):
        g += " reggaeton romantico dembow latino"
    return {"energy": energy, "bpm": 100, "genre": g or "pop electronico latino", "why": "plan del Productor: " + txt[:120]}


# ───────────────────────── Director de escenas ─────────────────────────
DIRECTOR_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["title_card", "shots", "sfx", "mascot", "music"],
    "properties": {
        "title_card": {"type": "object", "additionalProperties": False, "required": ["text", "t0", "t1"],
                       "properties": {"text": {"type": "string"}, "t0": {"type": "number"}, "t1": {"type": "number"}}},
        "shots": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                  "required": ["scene", "t0", "t1", "visual", "motion", "texts"],
                  "properties": {"scene": {"type": "integer"}, "t0": {"type": "number"}, "t1": {"type": "number"},
                                 "visual": {"type": "string"}, "motion": {"type": "string"},
                                 "texts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                           "required": ["text", "at"],
                                           "properties": {"text": {"type": "string"}, "at": {"type": "number"}}}}}}},
        "sfx": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                "required": ["t", "type"],
                "properties": {"t": {"type": "number"},
                               "type": {"type": "string", "enum": ["whoosh", "swipe", "pop", "click", "tick", "riser",
                                                                   "impact", "boom", "shimmer", "ding", "cash", "glitch",
                                                                   "scratch", "boing"]}}}},
        "mascot": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                   "required": ["t0", "t1", "action"],
                   "properties": {"t0": {"type": "number"}, "t1": {"type": "number"},
                                  "action": {"type": "string", "enum": ["presenta", "señala", "sorprendido",
                                                                        "piensa", "celebra", "despide"]}}}},
        "music": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                  "required": ["t", "type"],
                  "properties": {"t": {"type": "number"},
                                 "type": {"type": "string", "enum": ["drop", "stop", "build", "soft", "swell", "dip"]}}}},
    },
}


class Director(Agent):
    name = "director"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        timing = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
        art = json.loads((ctx.run_dir / "art.json").read_text(encoding="utf-8")) if (ctx.run_dir / "art.json").exists() else {}
        words = " ".join(f"{w['w']}@{w['t0']:.2f}" for w in timing["words"])
        data = ask_json(
            self.settings, model=self.settings.model_director, effort="medium", role="director_escenas",
            system=(ordenes("Director de escenas") + "Eres el director de escenas de Trendverso. Con los tiempos REALES de cada palabra de la voz, "
                    "diseña el storyboard de un reel vertical profesional:\n"
                    "- title_card: el tema en letras grandes de 0.0 a ~1.8 s.\n"
                    "- shots: 2-4 tomas por escena (ninguna quieta más de 3 s), cada una con un visual concreto "
                    "dibujable en código (sin fotos, sin logos ni personajes de marcas), un movimiento (cámara o "
                    "elementos) y los textos en pantalla con el segundo EXACTO en que aparecen = cuando la voz dice "
                    "esa palabra.\n"
                    "- sfx: POCOS efectos y SOLO cuando hacen falta (regla de Freddy, 8 dic 2026: demasiados efectos hacen que el video parezca un drama). Entre 4 y 8 por video, separados al menos 3 s: un whoosh o swipe suave en los cortes de escena importantes, un pop o click cuando aparece un texto clave, cash solo si se habla de dinero, y UN SOLO efecto de impacto (boom, scratch o ding) en el remate o el giro principal. CADA EFECTO COINCIDE CON ALGO QUE APARECE O SE MUEVE EN PANTALLA en ese mismo instante (regla del 10 dic 2026). El «riser» es una subida musical tonal: úsalo una vez, 2 s antes del giro; el mezclador hace silencio y golpe solo. Ponlos en las PAUSAS de la voz, nunca encima de una palabra: el efecto de un corte de escena TERMINA al menos 0,2 s antes de la primera palabra de la escena nueva (Freddy, 10 dic 2026: en GTA los cortes tapaban «Ronda»), y el «stop/drop» de la música también cae antes o después de esa palabra, no encima. Si dudas, no lo pongas.\n"
                    "- STOPS DE ANTICIPACIÓN (Freddy, 10 dic 2026, lo que mejor funcionó en GTA): en videos por partes (rondas, pasos, versus, top, mito o realidad) pon en «music» un «stop» total en CADA cambio de parte (unos 0,4-0,6 s ANTES de la palabra que abre la parte: «Ronda dos», «Paso tres», «Número uno») y un «drop» justo cuando empieza esa palabra. También uno en el gancho (segundo 1-3). Entre 3 y 6 stops por video, nunca dos seguidos a menos de 6 s.\n"
                    "- mascot: la mascota oficial aparece en 3-5 momentos (presenta en el gancho, despide al final) "
                    "y nunca tapa textos.\n"
                    "- music: build antes del giro, stop corto justo antes de la frase clave, drop después.\n"
                    "- SONIDO 100% SINCRONIZADO CON LA IMAGEN (Freddy, 13 dic 2026): el sonido es lo que atrapa y retiene. Cada efecto y cada momento de música cae en el MISMO instante que un evento visible (corte, aparición, transformación, golpe de texto) y el animador recibe estos tiempos para dibujar ese evento justo ahí. La música SUBE y BAJA con la historia: «swell» (sube unos 3 s) en el clímax, el momento firma o una pausa sin voz; «dip» (baja unos 2 s) antes de un dato clave o para crear tensión; «stop» y «drop» en los cambios de parte. Nunca música plana todo el video: al menos 1 swell y 1 dip.\n"
                    "Usa los segundos de las palabras; no inventes tiempos fuera de la duración total."),
            prompt=json.dumps({"tema": story.topic, "desglose_video_viral": "\n".join(l for l in (getattr(getattr(ctx.pick, "trend", None), "summary", "") or "").splitlines() if l.startswith(("Desglose del video viral", "Formato del video viral", "Técnicas de los videos virales")))[:2500], "estilo": art.get("style"), "acento": art.get("accent"),
                               "mascota_por_escena": art.get("mascot"), "duracion": timing["duration"],
                               "escenas": [{"i": sc["index"], "inicio": sc["start"], "fin": sc["end"],
                                            "beat": s.beat, "paso": s.step, "texto": s.on_screen_text,
                                            "clave": s.keyword, "lineas": [l.text for l in s.lines]}
                                           for sc, s in zip(timing["scenes"], story.scenes)],
                               "palabras": words}, ensure_ascii=False),
            schema=DIRECTOR_SCHEMA)
        data["duration"] = timing["duration"]
        ctx.save("storyboard.json", data)
        self.log.info("Storyboard: %d tomas, %d efectos, %d momentos de mascota.",
                      len(data["shots"]), len(data["sfx"]), len(data["mascot"]))


# ───────────────────────── Diseñador de sonido (local) ─────────────────────────
class SoundDesigner(Agent):
    name = "sonido"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            return
        py = ROOT / ".venv-voz" / "bin" / "python"
        job = {"run_dir": str(ctx.run_dir.resolve()), "music": _music(ctx)}
        try:
            _ensure(py, ["scipy", "soundfile"])
            import os as _os
            env = dict(_os.environ)
            try:   # 18 dic 2026 (Freddy): música propia con Lyria (manual deja el prompt; auto la genera)
                from ..musica_gemini import preparar as _musica_google
                env.update(_musica_google(ctx, job["music"]))
            except Exception as e:
                self.log.warning("Música de Google no disponible (%s); uso la biblioteca.", str(e)[:200])
            proc = subprocess.run([str(py), str(ROOT / "scripts" / "sonido.py"), json.dumps(job)],
                                  capture_output=True, text=True, timeout=900, env=env)
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr[-500:])
        except Exception as e:  # sin mezcla propia: Lemo usa solo la voz (nunca se queda sin audio)
            self.log.warning("El diseñador de sonido falló (%s); sigo solo con la voz.", str(e)[:300])
            import shutil
            shutil.copyfile(ctx.run_dir / "audio" / "voz.wav", ctx.run_dir / "audio" / "mix.wav")
            (ctx.run_dir / "audio" / "sound_report.json").write_text(json.dumps({"sfx": 0, "error": str(e)[:300]}))
            return
        rep = json.loads((ctx.run_dir / "audio" / "sound_report.json").read_text(encoding="utf-8"))
        self.log.info("Mezcla lista: música %s %s BPM · %d efectos (%d movidos fuera de la voz).",
                      rep.get("genre"), rep.get("bpm"), rep.get("sfx", 0), rep.get("moved", 0))


def _ensure(py: Path, packages: list[str]) -> None:
    """Instala en .venv-voz lo que falte (una sola vez)."""
    missing = []
    for p in packages:
        mod = {"faster-whisper": "faster_whisper", "yt-dlp": "yt_dlp", "pillow": "PIL"}.get(p, p)
        if subprocess.run([str(py), "-c", f"import {mod}"], capture_output=True).returncode != 0:
            missing.append(p)
    if not missing:
        return
    import shutil
    attempts = [[str(py), "-m", "pip", "install", "-q", *missing]]
    for uv in (shutil.which("uv"), str(Path.home() / ".local/bin/uv"), "/opt/homebrew/bin/uv", "/usr/local/bin/uv"):
        if uv and Path(uv).exists():
            attempts.append([uv, "pip", "install", "--python", str(py), "-q", *missing])
    attempts.append(None)  # ensurepip y pip
    for cmd in attempts:
        if cmd is None:
            subprocess.run([str(py), "-m", "ensurepip", "-q"], capture_output=True)
            cmd = [str(py), "-m", "pip", "install", "-q", *missing]
        if subprocess.run(cmd, capture_output=True, timeout=1800).returncode == 0:
            return
    raise RuntimeError(f"No pude instalar {missing} en .venv-voz")


CAPTION_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["facebook", "facebook_post", "post_tarjeta", "post_meme", "instagram", "youtube_titulo", "youtube_descripcion", "tiktok"],
    "properties": {**{k: {"type": "string"} for k in
                   ("facebook", "facebook_post", "instagram", "youtube_titulo", "youtube_descripcion", "tiktok")},
                   "post_tarjeta": {"type": "object", "additionalProperties": False,
                                    "required": ["titulo", "puntos", "pregunta", "nota"],
                                    "properties": {"titulo": {"type": "string"},
                                                   "puntos": {"type": "array", "items": {"type": "string"}},
                                                   "pregunta": {"type": "string"}, "nota": {"type": "string"}}},
                   # 15 dic 2026 (Freddy): el post de Facebook va TIPO MEME (scripts/post_meme.py, cuadros del propio video)
                   "post_meme": {"type": "object", "additionalProperties": False,
                                 "required": ["formato", "texto", "izq", "der", "escenas"],
                                 "properties": {"formato": {"type": "string", "enum": ["caption", "comparacion"]},
                                                "texto": {"type": "string"}, "izq": {"type": "string"}, "der": {"type": "string"},
                                                "escenas": {"type": "array", "items": {"type": "integer"}}}}},
}


class Captioner(Agent):
    """Descripciones listas para pegar en Facebook, Instagram, YouTube y TikTok (Haiku) → descripciones.md."""
    name = "descripciones"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        try:
            fc = json.loads((ctx.run_dir / "factcheck.json").read_text(encoding="utf-8"))
        except Exception:
            fc = {}
        data = ask_json(
            self.settings, model=self.settings.model_review, effort="low", role="descripciones",
            system=(ordenes("Descripciones") + "Escribes las descripciones de Trendverso (español latino, público dominicano/latino, tono cercano). "
                    "Solo datos que estén en el guion (no inventes cifras ni fechas). Gancho en la primera línea, 2-4 "
                    "líneas de historia, termina con la misma pregunta/llamado del cierre del video. Facebook: OBLIGATORIO MENOS DE 400 CARACTERES EN TOTAL (ideal 180-360 chars, regla Meta Insights para máxima calidad y alcance): "
                    "gancho corto en la primera línea + 1-2 líneas de valor real + cierra con una pregunta abierta o invitación a comentar/dar like "
                    "(«¿Tú qué harías?», «Etiqueta a quien…»); 1-2 hashtags como mucho. PROHIBIDO pasar de 400 caracteres. "
                    "Facebook_post (regla de Freddy, 9 dic 2026): una PUBLICACIÓN de Facebook aparte del reel, sobre el mismo tema, que se entienda sola "
                    "sin ver el video: gancho fuerte en la primera línea (pregunta o dato que sorprenda), luego 4-7 líneas cortas con lo más útil "
                    "(pasos, señales, números verificados o la lección), 2-4 emojis como viñetas, y cierra con una pregunta que invite a comentar; "
                    "nada de «historia ficticia» ni «creado con IA» al inicio (si hace falta, al final); 1-2 hashtags como mucho (#Trendverso). "
                    "Post_tarjeta: los datos de la imagen fija del post (tarjeta 4:5, sirve para Facebook, Instagram y YouTube): titulo de máximo 8 palabras "
                    "que resuma lo que se habla en el video (no el gancho de suspenso), 'puntos': 3-4 frases de máximo 14 palabras con lo más útil o los datos "
                    "verificados del video, 'pregunta' de máximo 10 palabras para comentar, y 'nota' de máximo 8 palabras con la fuente o aclaración (o vacía). "
                    "Post_meme (regla de Freddy, 15 dic 2026: el post de Facebook es TIPO MEME, hecho como los memes con más reacciones): "
                    "lo que más se comparte según los estudios de memes virales es UNA sola imagen con un PERSONAJE y su CARA/EXPRESIÓN bien visible, "
                    "POCO texto (máximo 12 palabras; los virales casi nunca pasan de 15) y una situación UNIVERSAL que cualquiera reconoce sin contexto; "
                    "el humor que más likes, comentarios y compartidos saca es el de reírse de uno mismo («Yo…», «Mi cuenta de banco cuando…», «POV: …», «Nadie: / Yo: …»), "
                    "con emoción fuerte (risa, frustración, sorpresa), nunca burlándose de otros. "
                    "Por eso usa formato 'caption' CASI SIEMPRE: 'texto' arriba en primera persona y 'escenas' = UNA escena donde se vea un personaje con expresión clara "
                    "(la que mejor case con el chiste). Se publica con estilo TUIT (ejemplos de Freddy, 17 dic 2026, de @tvtoonsmx): frase de vida adulta que cualquiera vive, "
                    "dicha como confesión natural y sin emojis ni hashtags, p. ej. «A esta edad ya elijo mi outfit dependiendo de qué tan inflamado ande»; la imagen "
                    "EXAGERA la situación (el personaje con la expresión o postura que lo dice todo). 'comparacion' es el formato ANTES // DESPUÉS: izq y der son dos frases "
                    "cortas (máximo 8 palabras cada una) del mismo personaje en dos momentos, la segunda da la vuelta a la primera, p. ej. «Gracias por darme chamba, no le voy "
                    "a fallar» // «Voy a crear un sindicato»; escenas = 2 cuadros que muestren el cambio (tranquilo → harto, feliz → derrotado). Úsalo solo si el chiste "
                    "es un contraste; con 'caption', izq y der van vacíos. Elige escenas SIN textos grandes del video en el cuadro. Hecho con cuadros del propio video (personajes nuestros; nada de plantillas con fotos de "
                    "personas reales ni de franquicias), sin jerga regional y sin inventar datos. "
                    "Como el post es un meme, Facebook_post es CORTO: 1 línea con el chiste, 2-3 líneas con lo útil del video (datos verificados) y cierra pidiendo "
                    "ETIQUETAR a alguien que se identifique («Etiqueta a quien…»; etiquetar hace que el post llegue más lejos) o con una pregunta para comentar. "
                    "Instagram: OBLIGATORIO MENOS DE 400 CARACTERES EN TOTAL (ideal 160-340 chars, regla Meta Insights), "
                    "gancho en la primera línea + 1 frase corta con valor + 'Sigue a @trendversotv' y SOLO 2-3 hashtags "
                    "(incluye #Trendverso). YouTube: título ≤ 70 caracteres con #shorts y descripción "
                    "de 2-3 frases + 3-4 hashtags (incluye #Shorts). TikTok: ≤ 150 caracteres + 4-5 hashtags (incluye #fyp)."),
            prompt=json.dumps({"titulo": story.title, "tema": story.topic, "gancho": story.hook,
                               "guion": [l.text for s in story.scenes for l in s.lines],
                               "escenas": [{"n": i + 1, "voz": " ".join(l.text for l in s.lines)} for i, s in enumerate(story.scenes)],
                               "verificacion": fc}, ensure_ascii=False)[:12000],
            schema=CAPTION_SCHEMA)
        md = (f"# Descripciones — {story.title}\n\n## Facebook\n{data['facebook']}\n\n## Facebook — post aparte\n{data.get('facebook_post', '')}\n\n## Instagram\n{data['instagram']}\n\n"
              f"## YouTube Shorts\n**Título:** {data['youtube_titulo']}\n\n{data['youtube_descripcion']}\n\n"
              f"## TikTok\n{data['tiktok']}\n")
        try:
            refs = json.loads((ctx.run_dir / "refs.json").read_text(encoding="utf-8"))
        except Exception:
            refs = []
        shown = [r for r in refs if r.get("uso") == "insertar"]
        if shown:
            md += "\n## Créditos de imágenes (añádelos al final de la descripción)\n" + "\n".join(
                f"- {r['titulo']} — {r['autor']} · {r['licencia']} · {r['fuente']}" for r in shown) + "\n"
        (ctx.run_dir / "descripciones.md").write_text(md, encoding="utf-8")
        ctx.save("descripciones.json", data)
        for plat_key in ("facebook", "instagram"):
            txt_p = (data.get(plat_key) or "").strip()
            if len(txt_p) > 400:
                self.log.warning("Meta Insights: caption de %s tiene %d chars (> 400 recomendados); considera acortarlo.", plat_key, len(txt_p))
        self.log.info("Descripciones listas → descripciones.md")


REFS_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["busquedas"],
    "properties": {"busquedas": {"type": "array", "maxItems": 6, "items": {
        "type": "object", "additionalProperties": False, "required": ["q", "scene", "uso", "para"],
        "properties": {"q": {"type": "string", "description": "búsqueda corta en inglés para Wikimedia Commons"},
                       "scene": {"type": "integer"},
                       "uso": {"type": "string", "enum": ["referencia", "insertar"]},
                       "para": {"type": "string", "description": "qué se dibuja o muestra con ella"}}}}},
}
OK_LICENSES = ("public domain", "pd", "cc0", "cc by", "cc-by")


def _clean_html(s: str) -> str:
    import re
    return re.sub(r"<[^>]+>", "", s or "").strip()[:120]


class ImageScout(Agent):
    """Imágenes y personajes: busca fotos y dibujos con licencia libre (Wikimedia Commons) para que el animador
    dibuje formas reales y, cuando aporta, muestre una imagen real dentro del video (con crédito)."""
    name = "imagenes"

    def run(self, ctx: RunContext) -> None:
        import urllib.parse
        import urllib.request
        story = ctx.story
        if self.settings.is_mock or story is None:
            return
        plan = ask_json(
            self.settings, model=self.settings.model_art, effort="low", role="director_arte",
            system=(ordenes("Imágenes de referencia") + "Eres el agente de imágenes y personajes de Trendverso. Para el guion, elige 3-6 búsquedas de "
                    "imágenes en Wikimedia Commons: lugares, objetos, artefactos, mapas, animales, edificios, "
                    "paisajes, obras antiguas, documentos históricos. 'referencia' = el animador la mira para dibujar "
                    "la forma real (personajes, siluetas, arquitectura); 'insertar' = vale la pena mostrar la foto "
                    "real dentro del video (máx. 2). NUNCA: personas vivas o famosos, logos, marcas, publicidad o fotos donde se vea una marca, serie o película, carátulas, portadas o páginas de cómics (aunque sea foto de un cómic), capturas "
                    "de videojuegos/películas/series, arte de franquicias. Búsquedas en inglés, concretas."),
            prompt=json.dumps({"titulo": story.title, "tema": story.topic,
                               "escenas": [{"i": s.index, "texto": s.on_screen_text, "lineas": [l.text for l in s.lines]}
                                           for s in story.scenes]}, ensure_ascii=False),
            schema=REFS_SCHEMA)
        out = ctx.run_dir / "refs"
        out.mkdir(exist_ok=True)
        ua = "TrendversoBot/1.0 (https://github.com/t0ji00/trendverso; trendversotv@gmail.com)"
        found = []
        for b in plan.get("busquedas", []):
            params = urllib.parse.urlencode({
                "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 6,
                "gsrsearch": f"{b['q']} filetype:bitmap", "prop": "imageinfo",
                "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1080})
            try:
                req = urllib.request.Request(f"https://commons.wikimedia.org/w/api.php?{params}", headers={"User-Agent": ua})
                pages = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("query", {}).get("pages", {})
            except Exception as e:
                self.log.warning("Imágenes: búsqueda «%s» falló (%s)", b["q"], e)
                continue
            for p in sorted(pages.values(), key=lambda p: p.get("index", 99)):
                ii = (p.get("imageinfo") or [{}])[0]
                meta = ii.get("extmetadata", {})
                lic = _clean_html(meta.get("LicenseShortName", {}).get("value", ""))
                if not any(k in lic.lower() for k in OK_LICENSES) or ii.get("mime") not in ("image/jpeg", "image/png"):
                    continue
                if (ii.get("width") or 0) < 600:
                    continue
                n = len(found) + 1
                dest = out / f"ref_{n:02}.jpg"
                try:
                    req = urllib.request.Request(ii.get("thumburl") or ii["url"], headers={"User-Agent": ua})
                    dest.write_bytes(urllib.request.urlopen(req, timeout=30).read())
                except Exception:
                    continue
                found.append({"file": f"refs/{dest.name}", "scene": b["scene"], "uso": b["uso"], "para": b["para"],
                              "titulo": p.get("title", "").replace("File:", ""),
                              "autor": _clean_html(meta.get("Artist", {}).get("value", "")) or "desconocido",
                              "licencia": lic, "fuente": ii.get("descriptionurl", "")})
                break
        found += self._fotos_propias(story, out)
        ctx.save("refs.json", found)
        self.log.info("Imágenes: %d de referencia/inserción con licencia libre (%s).", len(found),
                      ", ".join(f"{r['uso']}:{r['para'][:25]}" for r in found) or "ninguna")


    def _fotos_propias(self, story, out):
        """Fotos que Freddy pone en marca/fotos/ (con permiso para usarlas: kit de prensa, propias…). El nombre del
        archivo es la persona o la escena ('Robert Downey Jr.jpg'); si aparece en el guion, se inserta (máx. 3).
        Créditos opcionales en marca/fotos/creditos.txt  ->  Robert Downey Jr.jpg = Foto: Marvel Studios (kit de prensa)"""
        import shutil
        import unicodedata
        carpeta = ROOT / "marca" / "fotos"
        if not carpeta.is_dir():
            return []
        norm = lambda t: unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
        creditos = {}
        cf = carpeta / "creditos.txt"
        if cf.exists():
            for ln in cf.read_text(encoding="utf-8").splitlines():
                if "=" in ln and not ln.strip().startswith("#"):
                    k, v = ln.split("=", 1)
                    creditos[k.strip()] = v.strip()
        res = []
        for f in sorted(carpeta.iterdir()):
            if f.suffix.lower() not in (".jpg", ".jpeg", ".png") or len(res) >= 3:
                continue
            clave = norm(re.sub(r"[_\-]+", " ", re.sub(r"\s*\(\d+\)$", "", f.stem))).strip()
            for sc in story.scenes:
                txt = norm(" ".join([sc.on_screen_text or ""] + [l.text for l in sc.lines]))
                if clave and clave in txt:
                    dest = out / f"foto_{len(res) + 1:02}{f.suffix.lower()}"
                    shutil.copy(f, dest)
                    res.append({"file": f"refs/{dest.name}", "scene": sc.index, "uso": "insertar",
                                "para": f"foto real de {f.stem} cuando se le menciona (marco limpio, entra con zoom suave)",
                                "titulo": f.name, "autor": creditos.get(f.name, "aportada por Trendverso"),
                                "licencia": "con permiso", "fuente": creditos.get(f.name, "")})
                    break
        return res


LEARN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["animacion", "voz", "guion", "pronunciacion"],
    "properties": {
        "animacion": {"type": "array", "maxItems": 10, "items": {"type": "string"}},
        "voz": {"type": "array", "maxItems": 8, "items": {"type": "string"}},
        "guion": {"type": "array", "maxItems": 10, "items": {"type": "string"}},
        "pronunciacion": {"type": "array", "maxItems": 10, "items": {
            "type": "object", "additionalProperties": False, "required": ["escrito", "dice"],
            "properties": {"escrito": {"type": "string"}, "dice": {"type": "string"}}}},
    },
}


class Improver(Agent):
    """Mejora continua: después de cada video junta lo que falló (revisor, oído, verificador, feedback de Freddy)
    y actualiza marca/lecciones.md (que leen guionista y animador) y marca/pronunciacion.txt."""
    name = "mejora"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            return
        marca = ROOT / "marca"
        rd = ctx.run_dir

        def jl(name):
            try:
                return json.loads((rd / name).read_text(encoding="utf-8"))
            except Exception:
                return None
        ear = jl("audio/ear.json") or {}
        misheard = [{"texto": v.get("texto"), "se_oyó": v.get("dicho")} for v in ear.values()
                    if isinstance(v, dict) and (v.get("parecido") or 1) < 0.93]
        review = jl("review.json") or {}
        prev = (marca / "lecciones.md").read_text(encoding="utf-8") if (marca / "lecciones.md").exists() else ""
        fb = (marca / "feedback.txt").read_text(encoding="utf-8") if (marca / "feedback.txt").exists() else ""
        data = ask_json(
            self.settings, model=self.settings.model_editor, effort="low", role="revisor_visual",
            system=(ordenes("Jefe de calidad") + "Eres el jefe de calidad de Trendverso. Tu trabajo: que CADA video sea mejor que el anterior. "
                    "Con lo que falló en este video, el feedback de Freddy y las lecciones previas, escribe la lista "
                    "ACTUALIZADA de lecciones (reemplaza a la anterior: fusiona, quita repetidas u obsoletas, deja las "
                    "más importantes primero). Cada lección es una instrucción concreta y accionable (qué hacer), no "
                    "una queja. Nunca pidas papeleo ni entregables extra (tablas, mediciones, constancias, informes) ni contradigas la «Lista del revisor». 'pronunciacion': solo palabras que el oído escuchó mal, con cómo escribirlas para que "
                    "la voz las diga bien (p. ej. Taylor Swift → Téilor Suift)."),
            prompt=json.dumps({"lecciones_previas": prev[-6000:], "feedback_freddy": fb[-3000:],
                               "revisor": {"puntuacion": review.get("quality_score"), "problemas": review.get("issues")},
                               "oido_mal_escuchado": misheard[:20]}, ensure_ascii=False),
            schema=LEARN_SCHEMA)
        md = ["# Lecciones de Trendverso (se actualizan solas después de cada video)", ""]
        for key, title in (("animacion", "Animación y dibujo"), ("voz", "Voz y sonido"), ("guion", "Guion")):
            md += [f"## {title}"] + [f"- {x}" for x in data.get(key, [])] + [""]
        (marca / "lecciones.md").write_text("\n".join(md), encoding="utf-8")
        pron = marca / "pronunciacion.txt"
        have = pron.read_text(encoding="utf-8") if pron.exists() else ""
        new = [f"{p['escrito']} = {p['dice']}" for p in data.get("pronunciacion", [])
               if p["escrito"].strip() and p["escrito"].lower() not in have.lower()]
        if new:
            with open(pron, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(new) + "\n")
        self.log.info("Mejora: %d lecciones de animación, %d de voz, %d de guion; %d pronunciaciones nuevas.",
                      len(data["animacion"]), len(data["voz"]), len(data["guion"]), len(new))


def ordenes(*agentes: str) -> str:
    """Órdenes del pipeline (marca/pipeline.md): «Reglas de todos» + la sección de cada agente pedido."""
    p = ROOT / "marca" / "pipeline.md"
    if not p.exists():
        return ""
    import re
    txt = p.read_text(encoding="utf-8")
    partes = []
    # Equipo v3: cada sub-tarea lee la sección completa de su agente
    DUENO = {"Investigadores": "Investigador", "Scout": "Investigador", "Debate": "Investigador", "Juez": "Investigador",
             "Verificador": "Guionista", "Revisión del guion": "Guionista", "Pronunciación": "Guionista", "Descripciones": "Guionista",
             "Revisor": "Guionista", "Director de arte": "Editor", "Imágenes de referencia": "Editor", "Director de escenas": "Editor",
             "Sonido": "Editor", "Tomas 3D (Blender)": "Editor", "Animador": "Editor", "Jefe de calidad": "Editor"}
    agentes = tuple(dict.fromkeys(DUENO.get(a, a) for a in agentes))
    extra = ("Lista del revisor",) if "Guionista" in agentes else ()
    import os
    if os.environ.get("TV_POCA_VOZ"):   # 13 dic 2026: prueba «poca voz» → todos los agentes reciben esa sección primero
        extra = ("Poca voz (prueba)",) + extra
    if os.environ.get("TV_INTRO_TRAILER"):   # 15 dic 2026: la intro tráiler también va sin poca voz (YouTube resúmenes)
        extra = ("Intro tráiler",) + extra
    for sec in ("Reglas de todos",) + extra + agentes:
        m = re.search(rf"^## {re.escape(sec)}\n(.*?)(?=^## |\Z)", txt, re.S | re.M)
        if m:
            partes.append(f"[{sec}]\n" + m.group(1).strip())
    # 15 dic 2026 (Freddy): TODOS los agentes reciben el nicho de su red (antes solo el Investigador) y la regla de franquicias.
    _pl = os.environ.get("TV_PLATAFORMA", "").strip().upper()
    if _pl and "Investigador" not in agentes:
        _n = re.search(rf"^\s*- \[{_pl}\][^\n]*", txt, re.M)
        _f = re.search(r"^\s*Referencias a franquicias[^\n]*", txt, re.M)
        _bl = [x.group(0).strip() for x in (_n, _f) if x]
        if _bl:
            partes.append("[Nicho de esta red]\n" + "\n".join(_bl))
    # Lecciones del jefe de calidad (marca/lecciones.md) que le tocan a cada agente.
    mapa = {"Investigador": None, "Productor": None, "Guionista": ["Guion"], "Editor": ["Animación y dibujo", "Voz y sonido"],
            "Investigadores": None, "Juez": None, "Scout": None, "Revisor": None,      # None = todas
            "Verificador": ["Guion"], "Debate": ["Guion"],
            "Animador": ["Animación y dibujo"], "Director de escenas": ["Animación y dibujo"],
            "Director de arte": ["Animación y dibujo"], "Tomas 3D (Blender)": ["Animación y dibujo"],
            "Miniatura": ["Animación y dibujo"], "Descripciones": ["Guion"],
            "Pronunciación": ["Voz y sonido"], "Sonido": ["Voz y sonido"]}
    lp = ROOT / "marca" / "lecciones.md"
    lec = []
    if lp.exists():
        for ag in agentes:
            if ag not in mapa:
                continue
            if mapa[ag] is None:
                lec = [lp.read_text(encoding="utf-8").strip()[-5000:]]
                break
            lec += [f"{sec}:\n{t}" for sec in mapa[ag] if (t := lecciones(sec))]
    if lec:
        partes.append("[Lecciones del jefe de calidad — revísalas y cúmplelas; el video debe ser mejor que el anterior]\n"
                      + "\n".join(dict.fromkeys(lec))[:5000])
    return ("ÓRDENES DEL PIPELINE (marca/pipeline.md; mandan si algo choca):\n" + "\n".join(partes) + "\n\n") if partes else ""


def lecciones(section: str) -> str:
    """Texto de una sección de marca/lecciones.md («Animación y dibujo», «Voz y sonido», «Guion»)."""
    p = ROOT / "marca" / "lecciones.md"
    if not p.exists():
        return ""
    import re
    m = re.search(rf"## {re.escape(section)}\n(.*?)(?:\n## |\Z)", p.read_text(encoding="utf-8"), re.S)
    return m.group(1).strip() if m else ""


# ───────────────────────── Revisión del guion (antes de grabar) ─────────────────────────
GUION_QA_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["ok", "problemas", "cambios"],
    "properties": {
        "ok": {"type": "boolean"},
        "problemas": {"type": "array", "items": {"type": "string"}},
        "cambios": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                    "required": ["scene", "lines", "on_screen_text"],
                    "properties": {"scene": {"type": "integer"},
                                   "lines": {"type": "array", "items": {"type": "string"},
                                             "description": "TODAS las líneas nuevas de la escena (las dice el Narrador)"},
                                   "on_screen_text": {"type": "string"}}}},
    },
}


# GuionQA (Haiku) eliminado el 10 dic 2026: lo reemplaza el Corrector de guion (equipo.RevisorGuion, Opus).


