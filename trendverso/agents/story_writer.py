"""Agente 2: escribe la historia, los personajes, las escenas y los diálogos."""

from __future__ import annotations

import dataclasses
import json
import os

from datetime import date

from ..llm import ask_json
from ..models import RunContext, Story
from .base import Agent

STORY_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "topic": {"type": "string", "description": "Nombre corto del tema (1-4 palabras) que abre el video en letras grandes"},
        "hook_type": {"type": "string", "enum": ["curiosidad", "dato_sorprendente", "afirmacion_audaz",
                                                  "dolor_identificable", "interrupcion", "en_medio_de_la_accion"]},
        "promise": {"type": "string", "description": "La pregunta o promesa que todo el video responde"},
        "recap": {"type": "string", "description": "Frase final que responde la promesa"},
        "hook": {"type": "string", "description": "Primera frase, engancha en menos de 2 segundos"},
        "synopsis": {"type": "string"},
        "art_style": {"type": "string", "description": "Estilo visual común a todas las imágenes"},
        "characters": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "voice_style": {"type": "string"},
                },
                "required": ["name", "description", "voice_style"],
                "additionalProperties": False,
            },
        },
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "visual_prompt": {"type": "string"},
                    "on_screen_text": {"type": "string"},
                    "beat": {"type": "string", "enum": ["gancho", "contexto", "desarrollo",
                                                         "giro", "recompensa", "cierre"]},
                    "step": {"type": "string"},
                    "chapter": {"type": "string"},
                    "keyword": {"type": "string"},
                    "lines": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "speaker": {"type": "string"},
                                "text": {"type": "string"},
                                "say": {"type": "string"},
                            },
                            "required": ["speaker", "text", "say"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["index", "beat", "visual_prompt", "on_screen_text", "step", "chapter", "keyword", "lines"],
                "additionalProperties": False,
            },
        },
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "topic", "hook_type", "promise", "recap", "hook", "synopsis", "art_style", "characters", "scenes", "caption", "hashtags"],
    "additionalProperties": False,
}

COMMON_RULES = """Eres el guionista de Trendverso ("Lo viral, convertido en historia").
TEMA EN PANTALLA (campo "topic"): el nombre corto y reconocible del tema, 1-4 palabras, sin emojis
("Star Wars", "La Casa de Alofoke", "Voltron", "El Titanic"). Abre el video en letras grandes.
PAUSAS: cada escena termina en una frase completa; nada de frases cortadas entre escenas.
PRONUNCIACIÓN (campo "say" de cada línea): es la MISMA frase escrita para que una voz en español latino
(dominicano) la lea perfecta: números, fechas, horas, porcentajes y dinero en palabras ("328 millones" →
"trescientos veintiocho millones", "28 de mayo de 2027" → "veintiocho de mayo de dos mil veintisiete");
nombres y palabras en inglés escritos como suenan ("Hollywood" → "Jólibud", "Ryan Gosling" → "Ráian Gósling",
"tráiler" → "tréiler"); SIGLAS (regla del autor, 9 dic 2026): en "text" y en "say" escribe SIEMPRE la palabra completa, nunca la sigla ni
la sigla deletreada: "IA" → "inteligencia artificial", "PC" → "computadora", "EE. UU." → "Estados Unidos",
"ONU" → "Naciones Unidas", "CPU" → "procesador", "GPU" → "tarjeta gráfica". Solo si la sigla ES el nombre propio y no
tiene forma larga usada (NASA, NBA, FIFA, VRAM) la dejas, escrita como se lee ("NASA" → "Nasa", "VRAM" → "vi ram").
Prohibido "i a", "pe ce" o cualquier sigla deletreada letra por letra.
sin emojis, símbolos, hashtags, paréntesis ni comillas. Usa comas para las pausas naturales.
Todo es ORIGINAL: no repites la noticia ni copias videos, memes, personajes, canciones ni marcas
de terceros.
SERIES: si el encargo dice «SERIE … CAPÍTULO N de M», el campo topic es exactamente «<Nombre de la serie> · Cap. N»
(se ve en letras grandes al abrir); la PRIMERA línea dice «Capítulo N de la serie <nombre>» seguida del gancho; la
ÚLTIMA línea anuncia el siguiente capítulo (o, en el último, cierra la serie) y pide seguir la cuenta para no perderlo.
Cada capítulo se entiende solo, pero recuerda en una frase lo que vimos antes cuando ayude.
HISTORIAS REALES: si el tema es un caso, hecho o persona real, usa los NOMBRES REALES de quienes participaron
(Rosa Parks, Jo Ann Robinson…) y SOLO hechos verificados; NUNCA les cambies el nombre ni inventes un personaje
que los reemplace. No pongas en boca de una persona real frases que no dijo: sus líneas son citas documentadas o
las cuenta el Narrador. Personajes inventados solo para historias de ficción o como testigo/espectador claramente
ficticio, nunca como protagonista de un hecho real. Nada de acusar de delitos a nadie que no fue condenado.

Reglas de sentido (obligatorias):
1. promise: UNA pregunta o promesa clara. El gancho (escena 1) la plantea en menos de 2 s.
2. Cada escena aporta UNA sola idea y se apoya en la anterior; si quitas una escena, se nota.
3. Un mismo ejemplo o conflicto concreto atraviesa todo el video, de principio a fin.
4. La última escena cumple la promesa (recap) y luego invita a seguir el canal en pocas palabras.
5. Nada de relleno: si una frase no avanza la idea, se elimina.

Método de retención (obligatorio). Cada escena tiene un "beat" y se respetan estos tiempos:
- gancho (0-3 s): escena 1. Tipo según hook_type: curiosidad, dato sorprendente, afirmación
  audaz, dolor identificable, interrupción (algo inesperado) o en medio de la acción. La primera
  frase plantea la promesa y abre un BUCLE GRANDE (algo que solo se resuelve al final).
  Máximo 12 palabras. Prohibido saludar, presentarse o decir "en este video".
- contexto (3-10 s): por qué importa, en una o dos frases.
- desarrollo: cada escena cierra una duda pequeña y abre la siguiente (micro-bucles:
  "pero eso no es lo más raro…", "y ahí viene el problema"). Cambio visual en cada escena.
- giro: alrededor del 70% del video, algo que el espectador no esperaba.
- recompensa: cierra el bucle grande y cumple la promesa (recap).
- cierre: una sola frase final que conecta con el gancho para que el video se vuelva a ver en
  bucle, más un motivo para mandárselo a alguien ("mándaselo a quien…") o para seguir el canal.
Promete solo lo que el video cumple: nada de clickbait.

Formato: video vertical 9:16 de {seconds} segundos (entre {smin} y {smax}; NUNCA más de {smax} s, unas {wmax} palabras habladas como máximo).
- characters: solo personajes de la historia; el "Narrador" NO va en esa lista.
- Cada escena: 1-3 líneas habladas cortas (máximo ~22 palabras cada una). El orador es
  "Narrador" o el nombre exacto de un personaje.
- VOZ NATURAL (obligatorio): escribe como alguien que le CUENTA algo a un amigo, no como titulares.
  Frases completas de 10 a 22 palabras con conectores ("y resulta que", "pero ojo", "o sea", "fíjate que"),
  que fluyan de una a otra. PROHIBIDO encadenar fragmentos telegráficos ("Tres revisiones." "Pista, no prueba."):
  como mucho UNA frase corta (menos de 6 palabras) por escena, y solo si es el remate de humor.
  Las cifras se dicen como se hablan ("casi nueve mil doscientos pesos", no "9 mil 199").
  Léelo en voz alta mentalmente: si suena a robot leyendo una lista, reescríbelo.
- IMITA CÓMO HABLAN los creadores de los videos virales de referencia del nicho (te los pasa el investigador):
  su ritmo, sus muletillas y cómo enganchan una idea con la siguiente. Habla como una persona real de Latinoamérica.
- COHERENCIA: cada frase debe seguir lógicamente a la anterior; si cambias de idea, dilo ("ahora, lo segundo es…").
  Nada de saltos sin sentido ni frases sueltas que el espectador no entienda sin ver la imagen.
  Ejemplo MAL: "Imagina que te enamoras de una lavadora. Tres revisiones. Revisa uno: qué precio hay debajo del precio tachado."
  Ejemplo BIEN: "Imagínate que ves una lavadora en oferta y ya te ves lavando feliz. Pero antes de pagar, haz tres
  revisiones rápidas. La primera: mira el precio tachado, porque muchas veces ese precio 'de antes' nunca existió."
- keyword: UNA palabra de las líneas de la escena que se resaltará en los subtítulos.
- on_screen_text: 2-5 palabras grandes para la escena.
- visual_prompt: en inglés, una sola toma vertical; repite SIEMPRE la descripción física exacta
  de cada personaje que aparece y el art_style, para que se vean iguales en todas las imágenes.
  Sin texto dentro de la imagen.
- caption: texto para la publicación, con 1-2 emojis. hashtags: 5-8 sin el símbolo #.
Idioma de diálogos, caption, on_screen_text y keyword: {language}."""

EXPLAINER_RULES = """
Hoy el formato es EXPLICATIVO: explica la tendencia (qué es, por qué importa o cómo funciona).
- Divide la explicación en 3 a 6 pasos numerados que se ACUMULAN: cada paso suma una pieza.
- step: "1/N", "2/N"… en las escenas de pasos; "" en el gancho y en el cierre.
- on_screen_text de cada paso: el nombre corto del paso.
- El cierre repasa todos los pasos juntos en una sola idea.
- Los datos deben ser correctos y generales; si no estás seguro de un dato, no lo uses.
- Puede haber un personaje guía (una mascota inventada) que acompaña la explicación."""

LONG_RULES = """
Hoy el formato es VIDEO LARGO de YouTube: horizontal 16:9, entre {min_m} y {max_m} minutos
(unas {words} palabras de narración en total). Ignora el límite de 60-90 s de arriba.
Estructura de 8 piezas (cada escena lleva en "beat" la pieza a la que pertenece):
1. gancho (0-15 s): promesa clara + un BUCLE GRANDE que solo se cierra al final.
2. freno (15-40 s): por qué importa y qué se va a llevar quien mire; anticipa la pieza final.
3. primer cuerpo: lo básico para entender, con un ejemplo concreto que acompañará todo el video.
4. bombilla: la idea clave que cambia cómo se ve el tema.
5. bucle abierto: una pregunta nueva que se deja sin resolver a propósito.
6. desarrollo: dos o tres bloques que profundizan; cada uno cierra una duda y abre otra.
7. último giro: algo que el espectador no esperaba, alrededor del 80% del video.
8. recompensa: cierra el bucle grande y el abierto, resume en una frase y pide suscribirse sin rogar.
Usa en "beat" solo estos valores: gancho, contexto (=freno), desarrollo (=primer cuerpo, bucle y bloques),
giro (=bombilla y último giro), recompensa, cierre.
- chapter: nombre corto del capítulo de YouTube al que pertenece la escena (5-8 capítulos en total; el
  primero se llama "Introducción"). Escenas seguidas del mismo capítulo llevan el mismo nombre.
- Entre 20 y 40 escenas; 1-3 líneas por escena. step: "" salvo que el capítulo sea una lista numerada.
- Una metáfora visual única que acompañe todo el video (como un recorrido o una máquina con piezas)."""

STORY_RULES = """
Hoy el formato es HISTORIA (real y verificada, o un ejemplo claramente ficticio) inspirada en la tendencia.
- Estructura: gancho → situación → conflicto que escala → giro → resolución.
- Máximo 2 personajes además del Narrador, siempre los mismos.
- step: "" en todas las escenas."""


VIRAL_RULES = """
Hoy el formato COPIA el del video viral del nicho: {formato}.
Estructura a replicar escena a escena: {estructura}
- Respeta esa estructura (si es un top, cuenta hacia el nº1; si es humor, situación reconocible → escalada → remate;
  si es versus, alterna los dos lados; si es curiosidades, un dato por escena; si es «qué pasaría si», escala
  la consecuencia paso a paso; si es humor, sketch corto con remate). No lo conviertas en historia si no lo es.
- step: "1/N", "2/N"… cuando haya elementos numerados; "" en el resto.
- Todo dato real lleva fuente en el contexto; si no estás seguro, no lo uses. Personajes inventados permitidos
  para sketches y ejemplos, nunca personas reales diciendo cosas que no dijeron."""


def _formato_viral(summary: str) -> tuple[str, str]:
    import re as _re
    m = _re.search(r"Formato del video viral a replicar: (.*?) — estructura: (.*)", summary or "")
    return (m.group(1).strip(), m.group(2).strip()) if m else ("", "")


def pick_format(setting: str, today: date | None = None) -> str:
    """Alterna explicativo/historia por día, salvo que FORMAT lo fije."""
    if setting in ("explicativo", "historia", "largo"):
        return setting
    today = today or date.today()
    return "explicativo" if today.toordinal() % 2 == 0 else "historia"



def _resumir(txt: str, maximo: int) -> str:
    """Recorta el contexto que recibe el guionista: demasiado texto lo vuelve lentísimo (más de 25 min)."""
    txt = (txt or "").strip()
    if len(txt) <= maximo:
        return txt
    lineas, out = txt.split("\n"), []
    for l in lineas:                      # conserva líneas completas (cada dato con su fuente) hasta el máximo
        if sum(len(x) + 1 for x in out) + len(l) > maximo:
            break
        out.append(l)
    return "\n".join(out) or txt[:maximo]


# Palabras por segundo de video terminado (24 dic 2026). La voz va a unas 2,2, pero la verificación y la pronunciación agregan cerca de un 8 % de palabras
# y hay pausas: con 2,3 los videos de 65-90 s salían de 108 s y los de 75-100 s, de 107 a 111 s.
# 25 dic 2026: con 2,0 «Mil pesos al mes» salió de 99,5 s (tope 90): tras el recorte, los correctores volvieron a sumar palabras hasta 224. Se deja más margen.
PPS = 1.8
MAXIMO_S = 70      # 25 dic 2026 (el autor): «que los videos no pasen de 70 segundos». Vale para Finanzas, Cine y Comics aunque el tema o la cola pidan más


def _tope(a: int, b: int) -> tuple[int, int]:
    return (a, b) if b <= MAXIMO_S else (min(a, 60), MAXIMO_S)


def _rango_tema() -> tuple[int, int]:
    """Duración pedida en el tema con la marca «[60-75 s]». Por defecto 65-70 s (regla del canal, 3 dic 2026)."""
    import re as _re
    _r = _re.match(r"\s*(\d{2,3})\s*-\s*(\d{2,3})", os.getenv("TV_RANGO", ""))   # 15 dic 2026: duración por plataforma (YouTube resúmenes 110-170 s)
    if _r:
        return _tope(int(_r.group(1)), int(_r.group(2)))
    if os.getenv("TV_POCA_VOZ"):   # 13 dic 2026 (el autor): prueba con poca voz; manda la animación, la música y los efectos
        return (22, 28)
    m = _re.search(r"\[(\d{2,3})\s*-\s*(\d{2,3})\s*s\]", os.getenv("TEMA_FIJO", ""))
    return _tope(int(m.group(1)), int(m.group(2))) if m else (60, 70)   # regla fija: 65-70 s


def _lecciones_guion() -> str:
    try:
        from .crew import lecciones
        txt = lecciones("Guion")
    except Exception:
        txt = ""
    personalidad = ("\nPERSONALIDAD: no hay presentador ni elenco fijo. Los personajes nacen de la historia de este video "
                    "y cada uno tiene su propia personalidad (que se note en cómo habla). Que sean espontáneos: reaccionan, "
                    "se ríen, opinan. El narrador es carismático y pícaro, con humor latino neutro (SIN JERGAS regionales: nada de motoconcho, nena, pana, chamba, vaina, guagua, colmado…; el autor 18 dic 2026). HUMOR OBLIGATORIO (los videos sin humor no tienen vistas): al menos 4 remates (uno en el gancho o justo después, y uno en el cierre); cada dato llega con una reacción, comparación exagerada en español neutro o comentario pícaro, nunca recitado en seco. Mete 4 o más chistes cortos "
                    "o comentarios jocosos/pícaros (cada 10-15 s), naturales y sin vulgaridades; si un remate se pasa de la raya, "
                    "córtalo a la mitad con «…» como si se censurara. Nunca bromas sobre tragedias reales ni sobre personas reales. "
                    "En las partes serias (datos, fechas, hechos) se pone serio: el humor nunca cambia un dato.")
    import os as _os
    if "camino a doomsday" in _os.getenv("TEMA_FIJO", "").lower():   # la serie se termina con su elenco
        personalidad = ("\nPERSONALIDAD (serie «Camino a Doomsday»): narra la voz de Trendverso (sin presentador en pantalla; los "
                        "personajes son random y no se llaman el autor, Vale, Profe ni Turbo): carismático, pícaro, coqueto y con humor latino neutro (SIN JERGAS regionales; el autor 18 dic 2026). HUMOR OBLIGATORIO (los videos sin humor no tienen vistas): al menos 4 remates (uno en el gancho o justo después, y uno en el cierre); cada dato llega con una reacción, comparación exagerada en español neutro o comentario pícaro, nunca recitado en seco. Mete 4 o más chistes cortos o comentarios "
                        "jocosos/pícaros (cada 10-15 s), sin vulgaridades; si un remate se pasa de la raya, córtalo con «…». Nunca bromas "
                        "sobre tragedias reales ni sobre personas reales. En las partes serias se pone serio: el humor nunca cambia un dato.")
    txt = _resumir(txt, 3000)
    return personalidad + (("\nLECCIONES DE VIDEOS ANTERIORES (cúmplelas; este video debe ser mejor que el último):\n" + txt) if txt else "")


class StoryWriter(Agent):
    name = "story_writer"

    def run(self, ctx: RunContext) -> None:
        if ctx.pick is None:
            raise RuntimeError("No hay tendencia elegida.")
        if self.settings.is_mock:
            data = MOCK_STORY
        else:
            pick = ctx.pick
            fmt = pick_format(self.settings.video_format)
            if fmt == "largo":
                lo, hi = self.settings.long_minutes
                extra = EXPLAINER_RULES + LONG_RULES.format(min_m=lo, max_m=hi, words=int((lo + hi) / 2 * 60 * 2.3))
            else:
                fv, est = _formato_viral(pick.trend.summary)
                if fv and not fv.lower().startswith(("historia", "explicativo")):
                    extra = VIRAL_RULES.format(formato=fv[:120], estructura=est[:600])
                    __import__("logging").getLogger(__name__).info("Guion: formato viral «%s».", fv[:60])
                else:
                    extra = EXPLAINER_RULES if (fv.lower().startswith("explicativo") or (not fv and fmt == "explicativo")) else STORY_RULES
            data = ask_json(
                dataclasses.replace(self.settings, claude_code_timeout=max(self.settings.claude_code_timeout, 1500)),
                system=COMMON_RULES.format(smin=_rango_tema()[0], smax=_rango_tema()[1], wmax=int(_rango_tema()[1] * PPS), seconds=_rango_tema()[1],
                                           language=self.settings.language) + extra + _lecciones_guion() + "\n" + __import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Guionista"),
                prompt=(
                    f"Tendencia: {pick.trend.title.split(' + ')[0][:200]}\n"
                    f"Contexto: {_resumir(pick.trend.summary, 2800)}\n"
                    f"Ángulo propuesto: {pick.angle}\n"
                    f"Público: {pick.audience}\n\n"
                    + (f"\nENCARGO DEL AUTOR (manda sobre todo lo demás): {os.getenv('TEMA_FIJO').replace('(reintento)', '').strip()}"
                       if os.getenv("TEMA_FIJO", "").strip() else "")
                    + "\nUsa SOLO los datos verificados del contexto; no inventes cifras. Escribe el guion."
                    + (f"\nCIERRE OBLIGATORIO: la última línea del video debe ser la pregunta «{os.getenv('CIERRE_FIJO').strip()}» "
                       "(puedes ajustar mínimamente para que suene natural con los nombres del tema; sin añadir nada después)."
                       if os.getenv("CIERRE_FIJO", "").strip() else "")
                ),
                schema=STORY_SCHEMA,
                effort="medium",
                model=self.settings.model_writer,
                role="guionista",
            )
            # PPS: ver arriba; se mide con el video ya terminado
            for _ in range(2):
                words = sum(len((l.get("text") or "").split()) for sc in data.get("scenes", []) for l in sc.get("lines", []))
                smin_, smax_ = _rango_tema()
                if fmt == "largo" or words >= smin_ * PPS:
                    break
                self.log.info("Guion corto (%d palabras, < %d s): pido que lo alargue.", words, smin_)
                data = ask_json(
                    dataclasses.replace(self.settings, claude_code_timeout=max(self.settings.claude_code_timeout, 1500)),
                    system=COMMON_RULES.format(smin=smin_, smax=smax_, wmax=int(smax_ * PPS), seconds=smax_, language=self.settings.language) + extra,
                    prompt=(f"Este guion es demasiado corto: el video debe durar entre {smin_} y {smax_} segundos "
                            f"({int(smin_ * PPS)}-{int(smax_ * PPS)} palabras habladas en total). Alárgalo con detalles verificados, "
                            "sin relleno ni repetir. Conserva gancho, tono y cierre.\n\n" + json.dumps(data, ensure_ascii=False)),
                    schema=STORY_SCHEMA, effort="medium", model=self.settings.model_writer, role="guionista")
            smin, smax = _rango_tema()
            for _ in range(2):
                words = sum(len((l.get("text") or "").split()) for sc in data.get("scenes", []) for l in sc.get("lines", []))
                if fmt == "largo" or words <= smax * PPS:
                    break
                self.log.info("Guion largo (%d palabras, > %d s): pido que lo recorte.", words, smax)
                data = ask_json(
                    dataclasses.replace(self.settings, claude_code_timeout=max(self.settings.claude_code_timeout, 1500)),
                    system=COMMON_RULES.format(smin=smin, smax=smax, wmax=int(smax * PPS), seconds=smax, language=self.settings.language) + extra,
                    prompt=(f"Este guion es demasiado largo: el video debe durar entre {smin} y {smax} segundos (máximo "
                            f"{int(smax * PPS)} palabras habladas en total). Recórtalo quitando lo menos importante; conserva "
                            "el gancho, los datos verificados, el chiste y el cierre.\n\n" + json.dumps(data, ensure_ascii=False)),
                    schema=STORY_SCHEMA, effort="medium", model=self.settings.model_writer, role="guionista")
        fmt = pick_format(self.settings.video_format) if not self.settings.is_mock else "historia"
        story = Story.from_dict({**data, "source_trend": ctx.pick.trend.title, "format": fmt})
        self._validate(story)
        ctx.story = story
        ctx.save("story.json", story)
        self.log.info("Historia: %s (%d escenas)", story.title, len(story.scenes))

    @staticmethod
    def _validate(story: Story) -> None:
        names = {c.name for c in story.characters} | {"Narrador"}
        for scene in story.scenes:
            for line in scene.lines:
                if line.speaker not in names:
                    line.speaker = "Narrador"  # orador desconocido: lo lee el narrador
        if not story.scenes:
            raise RuntimeError("La historia no tiene escenas.")


MOCK_STORY = {
    "title": "Michi quiere ser viral",
    "hook_type": "curiosidad",
    "promise": "¿Puede un gato hacerse viral a propósito?",
    "recap": "Michi no se hizo viral bailando, sino cayéndose: lo auténtico gana.",
    "hook": "Este gato juró que hoy se hacía famoso…",
    "synopsis": "Un gato naranja intenta un reto de baile para ser viral y termina famoso por otra razón.",
    "art_style": "3D animated movie style, soft lighting, vibrant purple and cyan palette",
    "characters": [
        {"name": "Michi", "description": "chubby orange tabby cat with big green eyes and a tiny gold chain",
         "voice_style": "hombre joven, dramático y vanidoso"},
        {"name": "Luna", "description": "small grey kitten with a pink bow",
         "voice_style": "niña alegre y sarcástica"},
    ],
    "scenes": [
        {"index": 1, "visual_prompt": "chubby orange tabby cat with a tiny gold chain staring at a smartphone on a tripod, determined face",
         "on_screen_text": "HOY SOY VIRAL",
         "lines": [{"speaker": "Narrador", "text": "Este gato juró que hoy se hacía famoso…"},
                   {"speaker": "Michi", "text": "Un millón de vistas. Mínimo."}]},
        {"index": 2, "visual_prompt": "orange tabby cat trying a dance move and slipping on a rug, motion blur",
         "on_screen_text": "INTENTO #1",
         "lines": [{"speaker": "Michi", "text": "¡Paso uno: el giro perfecto!"}]},
        {"index": 3, "visual_prompt": "small grey kitten with a pink bow laughing next to the fallen orange cat",
         "on_screen_text": "", "lines": [{"speaker": "Luna", "text": "Eso no fue un giro, fue un aterrizaje."}]},
        {"index": 4, "visual_prompt": "orange cat tangled in fairy lights, phone still recording, comedic",
         "on_screen_text": "INTENTO #47",
         "lines": [{"speaker": "Narrador", "text": "Cuarenta y siete intentos después…"}]},
        {"index": 5, "visual_prompt": "smartphone screen glowing with notifications, both cats amazed",
         "on_screen_text": "¿¡2 MILLONES!?",
         "lines": [{"speaker": "Luna", "text": "Michi… subiste los fallos por error."},
                   {"speaker": "Michi", "text": "Lo planeé todo. Obviamente."}]},
        {"index": 6, "visual_prompt": "orange cat wearing sunglasses posing like a star, confetti",
         "on_screen_text": "SÍGUENOS",
         "lines": [{"speaker": "Narrador", "text": "Lo viral, convertido en historia. Síguenos para la próxima."}]},
    ],
    "caption": "Michi solo quería un baile perfecto… 😼✨",
    "hashtags": ["trendverso", "gatos", "humor", "viral", "historias", "animacion"],
}
