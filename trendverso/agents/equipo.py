"""Equipo Trendverso v3 (7 dic 2026): 5 agentes, cada uno dueño de su resultado y revisando su propio trabajo.

1. Investigador (Sonnet + web): busca el nicho viral, elige el tema y verifica los datos. Uno solo, sin debate.
2. Productor (Sonnet): desglosa el video del nicho en un plan de producción (plan.json) que leen todos.
3. Guionista (Sonnet): guion contado a su público, se autorrevisa, verifica, marca pronunciación y escribe descripciones.
4. Editor (Opus): voz de Edwin, tiempos, arte, personajes, storyboard, escenas 3D, sonido y montaje.
5. Miniatura (Blender): una miniatura por red (YouTube, TikTok, Facebook, Instagram) + chequeo técnico local.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from ..llm import ask_json
from ..models import RunContext, Trend, TrendPick
from .base import Agent

GUIONISTA_EXTRA = """

CÓMO HABLA EL GUIONISTA (obligatorio, regla de Freddy del 7 dic 2026):
- Le estás CONTANDO esto a tu público, como un creador que habla a cámara: cercano, con «tú», preguntas, ejemplos de la vida diaria y humor cuando encaja.
- Gancho fuerte en los primeros 2 s. Historia con inicio, giro y cierre, no lista de datos sueltos. Cierra con pregunta o invitación a comentar.
- Frases completas y con sentido. Prohibido el estilo telegráfico («Tres revisiones. Lavadora.») y las ideas que no se entienden.
- Antes de entregar, léelo «en voz alta» mentalmente y reescribe cualquier frase que suene robótica, de informe o forzada.
"""


def _plan_texto(plan: dict) -> str:
    return "PLAN DE PRODUCCIÓN (del Productor; síguelo):\n" + json.dumps(plan, ensure_ascii=False, indent=1)


def _formatos_ganadores() -> str:
    """Formatos que ya fueron virales en NUESTRO canal (marca/formatos_ganadores.md): se pueden repetir con otro tema."""
    from ..config import ROOT
    f = Path(ROOT) / "marca" / "formatos_ganadores.md"
    if not f.exists():
        return ""
    return ("\nFORMATOS QUE YA FUNCIONARON EN NUESTRO CANAL (idea «Recreate» de Higgsfield): si encaja con el tema, prefiere "
            "repetir uno de estos formatos con un tema nuevo antes que inventar uno:\n" + f.read_text(encoding="utf-8")[:2500])


def _replica_viral() -> str:
    """Actualizado 18 dic 2026 (Freddy): Facebook equilibra temas profesionales de finanzas y temas cotidianos accesibles."""
    pl = os.getenv("TV_PLATAFORMA", "")
    if pl == "facebook":
        return ("\nREPLICA UN VIRAL DE FACEBOOK DE FINANZAS (actualizado 18 dic 2026, Freddy): busca reels de FACEBOOK "
                "(o Reels/TikTok/Shorts en español o inglés adaptados al español neutro) sobre finanzas e inversión con muchas "
                "vistas en las últimas semanas. Elige el que mejor funcione y REPLÍCALO: mismo tipo de gancho, misma estructura "
                "y ritmo, mismo formato (análisis con cifras, error financiero real, situación cotidiana con giro, comparación de "
                "estrategias), con nuestro tema, datos verificados y nuestros personajes. En viral_evidence pon el enlace DIRECTO "
                "al video que replicas (youtube.com/watch, /shorts/, tiktok.com/.../video/, instagram.com/reel/; nunca páginas de "
                "estadísticas como vidIQ o hooked.so) y sus vistas, y en desglose sus tomas segundo a segundo."
                "\nMIX EQUILIBRADO (~50/50 PROFESIONAL + COTIDIANO, Freddy 18 dic 2026): alterna para que el canal no sea ni 100% "
                "técnico ni solo básico:\n"
                "1) TEMAS PROFESIONALES: interés compuesto, inflación real, tasas de interés, crédito estratégico y apalancamiento, "
                "flujo de caja, activos vs. pasivos, fondos indexados/ETFs, diversificación, estrategia fiscal/impuestos, retiro, "
                "gestión de riesgo y decisiones patrimoniales.\n"
                "2) TEMAS COTIDIANOS ACCESIBLES (no tan técnicos): pagar solo el mínimo de la tarjeta, gastos hormiga y "
                "suscripciones fantasma, compras a cuotas sin intereses, prestar dinero a amigos o familiares, ganar más pero "
                "seguir justo a fin de mes, auto nuevo vs. usado, presupuesto 50/30/20, finanzas en pareja y estafas digitales.\n"
                "Tono claro y confiable en español latino neutro, cifras en dólares y datos verificados (PROHIBIDAS las jergas "
                "regionales como san, junta, pana, colmado fiao, guagua). Si usas un concepto técnico, explícalo en una frase "
                "clara con un ejemplo numérico real. Duración objetivo: 65-90 s (>60 s sweet spot de Meta Insights).")
    if pl == "youtube":
        return ("\nREPLICA UN VIRAL DE YOUTUBE (regla de Freddy, 10 dic 2026): busca Shorts de YouTube sobre herramientas de "
                "inteligencia artificial con muchas vistas (últimas semanas). Elige el que mejor funcione y REPLÍCALO: mismo tipo "
                "de gancho, estructura, ritmo y forma de mostrar la herramienta (demo, antes/después, «esto es gratis y nadie lo "
                "sabe» solo si es cierto), con nuestro tema y datos verificados. En viral_evidence pon el enlace y las vistas del "
                "Short que replicas y en desglose sus tomas segundo a segundo.")
    if pl == "instagram":
        return ("\nMÁS ACCIÓN (regla de Freddy, 10 dic 2026, Marvel/GTA): elige el ángulo con más acción visual: persecuciones, "
                "peleas, explosiones, poderes en uso, golpes de cámara. Busca virales de Reels de este nicho con mucha acción y "
                "replica su ritmo.")
    return ""


class Investigador(Agent):
    """Un solo investigador con búsqueda web: nicho viral → tema → datos verificados."""
    name = "investigador"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            t = Trend(title="Tendencia simulada de prueba", source="mock", summary="Formato de animación sugerido: kit")
            ctx.trends = [t]
            ctx.pick = TrendPick(trend=t, angle="Historia corta de prueba", why_it_works="Mock", audience="General")
            ctx.save("trends.json", ctx.trends)
            ctx.save("pick.json", ctx.pick)
            self.log.info("Investigador (mock): %s", t.title)
            return
        import dataclasses
        from . import researchers as R
        from .trend_hunter import TrendHunter
        th = TrendHunter(self.settings)
        trends = th.collect()
        ctx.trends = trends
        fmt = self.settings.video_format
        s_web = dataclasses.replace(self.settings, claude_code_model=os.getenv("MODEL_INVESTIGADOR", "sonnet"),
                                    claude_code_timeout=max(self.settings.claude_code_timeout, 1500))
        vir = [t for t in trends if t.source in ("shorts_virales", "youtube")][:25]
        virales = ("Videos virales de la semana (YouTube):\n" + "\n".join(f"- {t.title} {t.url}" for t in vir) + "\n") if vir else ""
        señales = "\n".join(f"- [{t.source}] {t.title}" for t in trends[:40])
        avoid = "; ".join(list(th._recent()) + R._catalogo()) or "ninguno"
        self.log.info("Investigador: buscando nicho viral, tema y datos…")
        p = ask_json(
            s_web, tools="WebSearch,WebFetch", effort="high", role="investigador",
            system=(R._ord("Investigadores") + "Eres el Investigador de Trendverso (único). Primero buscas qué NICHO de videos "
                    "cortos está viral ahora, después el video que más se comparte en ese nicho y propones NUESTRA versión. "
                    + R.FOCUS["A"] + R.REDES + "\n" + R.RULES + (R.CASE_RULES if fmt != "largo" else "")
                    + "\nREVISA TU TRABAJO antes de entregar: que el nicho tenga 3+ creadores con vistas altas reales y que cada dato tenga fuente que abriste con WebFetch."
                    + _replica_viral() + _formatos_ganadores()),
            prompt=(f"{R._context(self.settings, fmt)}\n{virales}Señales de hoy:\n{señales}\n"
                    f"Temas ya publicados (no repetir): {avoid}.\nNichos/formatos recientes (busca variedad): {R._recientes_formatos()}\n"
                    f"{R._formato_obligado()}Investiga con al menos 8 búsquedas y verifica con WebFetch. Propón UN tema y su música."),
            schema=R.PROPOSAL_SCHEMA)
        ctx.save("investigacion.json", p)
        facts = [f'{f["fact"]} (fuente: {f["source"]})' for f in p.get("facts", [])]
        d = p.get("desglose") or {}
        summary = ("Datos verificados para usar:\n- " + "\n- ".join(facts)
                   + f"\nFormato de animación sugerido: {p.get('animacion', 'kit')}"
                   + f"\nTécnicas de los videos virales a imitar: {p.get('tecnicas', '')}"
                   + (f"\nDesglose del video viral: {d.get('video', '')} — ritmo: {d.get('ritmo', '')} — tomas: " + " | ".join(d.get("tomas", [])[:30]) if d else "")
                   + f"\nFormato del video viral a replicar: {p.get('formato_viral', '')} — estructura: {p.get('estructura', '')}"
                   + f"\nMiniatura del nicho a replicar: {p.get('miniatura_nicho', '')}"
                   + (f"\nNicho viral: {p['nicho'].get('name', '')} — {p['nicho'].get('why', '')}" if isinstance(p.get("nicho"), dict) else "")
                   + ("\nVideos virales de referencia: " + "; ".join(f"{e.get('platform')} {e.get('views')} {e.get('url')}" for e in p.get("viral_evidence", [])[:4]) if p.get("viral_evidence") else ""))
        try:   # 10 dic 2026: medir el video viral REAL (cortes, ritmo, lo que dice), no solo su descripción
            from ..viral_ref import analizar
            urls = [e.get("url", "") for e in p.get("viral_evidence", [])] + [d.get("video", "")]
            summary += analizar(ctx.run_dir, urls)
        except Exception as e:
            self.log.warning("Video viral: no pude analizarlo (%s)", str(e)[:150])
            try:   # Freddy: si yt-dlp falla (también al instalarse), avisarle
                from .. import viral_ref as _vr
                _vr._FALLOS[:] = [f"error general: {str(e)[:200]}"]
                _vr._avisar(ctx.run_dir)
            except Exception:
                pass
        ctx.pick = TrendPick(trend=Trend(title=p["title"], source="investigador", summary=summary),
                             angle=p.get("angle", ""), why_it_works=p.get("why", ""), audience=p.get("audience", ""))
        ctx.save("trends.json", ctx.trends)
        ctx.save("pick.json", ctx.pick)
        self.log.info("Investigador eligió: %s", p["title"])


PLAN_SCHEMA = {
    "type": "object",
    "required": ["formato_video", "animacion", "por_que_animacion", "duracion_s", "estructura", "tono_narracion", "estilo_visual", "personajes", "escenas_clave", "musica", "miniatura"],
    "properties": {
        "formato_video": {"type": "string", "description": "Tipo de video (top, versus, historia, mito o realidad, POV/humor, tutorial, «qué pasaría si», comparación…), distinto a los recientes"},
        "animacion": {"type": "string", "description": "UN código del catálogo (p. ej. lemo:ink-wash, mg:isometric, cas:kurzgesagt, como_funciona, mapa, fisica, chat), con «+3d» si lleva tomas de Blender. Prohibido «kit» y prohibido repetir los de los últimos 6 videos"},
        "por_que_animacion": {"type": "string"},
        "duracion_s": {"type": "integer"},
        "estructura": {"type": "array", "items": {"type": "object", "required": ["parte", "segundos", "objetivo"],
                       "properties": {"parte": {"type": "string"}, "segundos": {"type": "string"}, "objetivo": {"type": "string"}}}},
        "tono_narracion": {"type": "string"},
        "estilo_visual": {"type": "string"},
        "personajes": {"type": "array", "items": {"type": "string"}},
        "escenas_clave": {"type": "array", "items": {"type": "string"}},
        "musica": {"type": "string"},
        "miniatura": {"type": "object", "required": ["idea", "texto", "emocion", "youtube", "tiktok", "facebook", "instagram"],
                      "properties": {k: {"type": "string"} for k in ("idea", "texto", "emocion", "youtube", "tiktok", "facebook", "instagram")}},
    },
}


def _recientes(n: int = 6) -> tuple[list[str], list[str]]:
    """Animaciones usadas y formatos de los últimos videos terminados (más reciente primero)."""
    from ..config import ROOT
    anims, fmts = [], []
    for d in sorted((Path(ROOT) / "output").glob("2*/"), reverse=True):
        a = d / "animacion.json"
        if not a.exists():
            continue
        try:
            j = json.loads(a.read_text(encoding="utf-8"))
            anims.append((j.get("usada") or j.get("pedida") or "?").split("+")[0])
            pl = d / "plan.json"
            fmts.append(json.loads(pl.read_text(encoding="utf-8")).get("formato_video", "?") if pl.exists() else "?")
        except Exception:
            continue
        if len(anims) >= n:
            break
    return anims, fmts


def _catalogo_anim() -> str:
    from ..config import ROOT
    b = Path(ROOT) / "herramientas" / "animacion"
    lemo = sorted(p.name for p in (b / "lemo-opuscar" / "styles").iterdir() if p.is_dir() and not p.name.startswith("_"))
    mg = sorted(p.stem.split("-", 1)[1] for p in (b / "mg-styles-15" / "prompts").glob("*.md"))
    cas = sorted([p.name for p in (b / "claude-animation-skills" / "skills").iterdir() if p.is_dir()] + ["animation-3d"])
    return ("Formatos propios: como_funciona, mapa, fisica, chat, historia_dibujada.\n"
            f"mg: {', '.join('mg:' + x for x in mg)}\n"
            f"cas: {', '.join('cas:' + x for x in cas)}\n"
            f"hf: hf:motion, hf:story, hf:look, hf:film, hf:overlays (HyperFrames, guías profesionales de cine; OBLIGATORIO desde el 10 dic 2026: Freddy pidió HyperFrames en lugar de lemo, que ya no se usa)")


class Productor(Agent):
    """Desglosa el video del nicho en un plan de producción para guionista, editor y miniatura."""
    name = "productor"

    def run(self, ctx: RunContext) -> None:
        if ctx.pick is None:
            raise RuntimeError("El Productor necesita la investigación (pick.json).")
        if self.settings.is_mock:
            plan = {
                "formato_video": "historia",
                "animacion": "hf:film",
                "por_que_animacion": "Mock",
                "duracion_s": self.settings.target_seconds,
                "estructura": [{"parte": "Gancho", "segundos": "0-3", "objetivo": "Atrapar"}],
                "tono_narracion": "Cercano",
                "estilo_visual": "Oscuro",
                "personajes": ["Narrador"],
                "escenas_clave": ["Escena 1"],
                "musica": "media 100 BPM",
                "miniatura": {"idea": "Mock", "texto": "PRUEBA", "emocion": "sorpresa", "youtube": "16:9", "tiktok": "9:16", "facebook": "9:16", "instagram": "9:16"},
            }
            ctx.save("plan.json", plan)
            self.log.info("Productor (mock): plan listo.")
            return
        self.log.info("Productor: desglosando el video del nicho en un plan de producción…")
        anims, fmts = _recientes()
        plan = ask_json(
            self.settings, model=os.getenv("MODEL_PRODUCTOR", "sonnet"), effort="high", role="productor",
            system=(__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Productor") + "Eres el Productor de Trendverso. Tomas la investigación (nicho viral, video de referencia y datos) y la "
                    "desglosas en un PLAN DE PRODUCCIÓN concreto para que el guionista, el editor y el de la miniatura sepan "
                    "exactamente qué hacer: estructura con segundos (gancho 0-2 s, desarrollo, giro, cierre), tono de narración "
                    "(cercano, contado al público, nada robótico), estilo visual que imite al nicho, personajes (sin franquicias ni "
                    "personas reales; los humanos protagonistas son de PIEL BLANCA; máximo 1 protagonista y 1-2 secundarios; NINGÚN objeto o mascota con cara, regla de Freddy del 10 dic 2026), escenas clave, música y la miniatura (idea, texto de 2-4 palabras, emoción, y cómo adaptarla "
                    "a YouTube 16:9, TikTok 9:16 con zonas seguras, Facebook 9:16 y Instagram 9:16 con centro seguro 4:5/1:1). "
                    "REVISA TU PLAN antes de entregar: que sea realizable con animación y Blender, y que cuadre con la duración."),
            prompt=(f"Tema: {ctx.pick.trend.title}\nÁngulo: {ctx.pick.angle}\nPúblico: {ctx.pick.audience}\n"
                    f"Investigación:\n{ctx.pick.trend.summary[:6000]}\nDuración objetivo: {self.settings.target_seconds} s.\n\n"
                    f"VARIEDAD (obligatoria, regla de Freddy del 7 dic 2026): los últimos videos usaron estas animaciones: "
                    f"{', '.join(anims) or 'ninguna'}; y estos formatos: {', '.join(fmts) or 'ninguno'}. Elige una animación y un "
                    f"formato DISTINTOS a los de los últimos 6 videos (NUNCA repetir animación, regla de Freddy del 8 dic; aunque el tema se repita), que encajen con el nicho. "
                    f"«kit» está prohibido.\nCatálogo de animaciones:\n{_catalogo_anim()}"),
            schema=PLAN_SCHEMA)
        from ..libre import normalizar_animacion
        cod = normalizar_animacion(plan.get("animacion", ""))
        if not cod.startswith("hf:"):   # 10 dic 2026 (Freddy): siempre HyperFrames
            cod = "hf:film" + ("+3d" if cod.endswith("+3d") else "")
            plan["animacion"] = cod
        base = cod.split("+")[0]
        if base == "kit" or base in anims:
            reserva = ["hf:film", "hf:story", "hf:look", "hf:motion", "hf:overlays"]   # 10 dic 2026: HyperFrames en lugar de lemo
            nuevo = next((r for r in reserva if r not in anims), reserva[0])
            self.log.warning("Productor repitió/eligió «%s»; uso «%s» para que haya variedad.", cod, nuevo)
            cod = nuevo + ("+3d" if cod.endswith("+3d") else "")
            plan["animacion"] = cod
        import re as _re
        if _re.search(r"Formato de animación sugerido:[^\n]*", ctx.pick.trend.summary):
            ctx.pick.trend.summary = _re.sub(r"Formato de animación sugerido:[^\n]*", f"Formato de animación sugerido: {cod}", ctx.pick.trend.summary)
        else:
            ctx.pick.trend.summary += f"\nFormato de animación sugerido: {cod}"
        self.log.info("Productor: formato «%s», animación «%s» (recientes: %s)", plan.get("formato_video"), cod, ", ".join(anims[:3]))
        ctx.save("plan.json", plan)
        ctx.pick.trend.summary = ctx.pick.trend.summary + "\n" + _plan_texto(plan)
        ctx.save("pick.json", ctx.pick)
        self.log.info("Plan listo: %d partes, %d escenas clave.", len(plan["estructura"]), len(plan["escenas_clave"]))


def _plan(ctx: RunContext) -> dict:
    f = ctx.run_dir / "plan.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


_AVISO = None


def _gancho_limpio(ctx, log) -> None:
    """Regla de Freddy (9 dic 2026): el gancho va al inicio y nada lo frena. Quita de las 3 primeras frases
    los avisos dichos en voz («Es una historia ficticia», «Escenas ficticias», «Creado con IA»): van en pantalla y en la descripción."""
    import re
    global _AVISO
    _AVISO = _AVISO or re.compile(r"\b(es una )?(historia|escena|escenas|caso) fictici[ao]s?( y [^.:]{0,40})?[.:,]\s*|\bcread[oa] con (i ?a|inteligencia artificial)[.:,]\s*", re.I)
    story = ctx.story
    if story is None:
        return
    lineas = [l for s in story.scenes for l in s.lines][:3]
    cambios = 0
    for l in lineas:
        for campo in ("text", "say"):
            v = getattr(l, campo, None)
            if v:
                nuevo = _AVISO.sub("", v).strip()
                if nuevo != v.strip():
                    setattr(l, campo, nuevo[:1].upper() + nuevo[1:] if nuevo else nuevo)
                    cambios += 1
    if cambios:
        ctx.save("story.json", story)
        log.info("Gancho: quité %d aviso(s) de ficción/IA de las primeras frases (van en pantalla y descripción).", cambios)


class Guionista(Agent):
    """Guion + autorrevisión + verificación + pronunciación + descripciones para redes."""
    name = "guionista"

    def run(self, ctx: RunContext) -> None:
        from . import story_writer as SW
        from .crew import Captioner, FactChecker, Pronouncer
        base = SW.COMMON_RULES
        plan = _plan(ctx)
        extra = GUIONISTA_EXTRA + ("\n" + _plan_texto(plan) if plan else "")
        if os.getenv("TV_PLATAFORMA") == "instagram":   # 10 dic 2026 (Freddy): Marvel/GTA con más acción
            extra += ("\nMÁS ACCIÓN (Marvel/GTA, regla de Freddy 10 dic 2026): cada escena tiene una acción visual concreta y "
                      "fuerte (persecución, pelea, poder en uso, choque, explosión, caída, escape). Frases cortas y con verbos de "
                      "acción; nada de escenas de personajes solo hablando o parados. El gancho abre en plena acción.")
        SW.COMMON_RULES = base + extra.replace("{", "{{").replace("}", "}}")
        try:
            SW.StoryWriter(self.settings).run(ctx)
        finally:
            SW.COMMON_RULES = base
        # 10 dic 2026 (Freddy): sin GuionQA (Haiku); lo reemplaza el Corrector de guion (Opus, paso revisor_guion)
        for paso in (FactChecker, Pronouncer, Captioner):
            paso(self.settings).run(ctx)
        _gancho_limpio(ctx, self.log)
        viejo = ctx.run_dir / "toma3d"   # guion nuevo → las escenas 3D del guion anterior ya no sirven
        if viejo.exists():
            import time
            viejo.rename(ctx.run_dir / f"toma3d.anterior-{int(time.time())}")
            self.log.info("Guion nuevo: aparté las tomas 3D anteriores para que el editor las rediseñe.")


class Editor(Agent):
    """Dueño del video completo: voz, tiempos, arte, personajes, storyboard, escenas, sonido y montaje."""
    name = "editor"

    def run(self, ctx: RunContext) -> None:
        from .crew import ArtDirector, Director, ImageScout, SoundDesigner
        from .visual_creator import ImageCreator, VideoEditor
        from .voice_generator import Timing, VoiceGenerator
        from .crew import Pronouncer
        # 9 dic 2026: la voz se prepara SIEMPRE del guion final (el que ven los subtítulos y la animación).
        # Antes, si el guion se corregía después de la pronunciación, el narrador leía la versión vieja (cifras distintas).
        pasos = [Pronouncer, VoiceGenerator, Timing, ArtDirector, ImageScout, ImageCreator, Director, SoundDesigner, VideoEditor]
        if (ctx.run_dir / "revision_guion.json").exists():
            pasos.remove(Pronouncer)   # 10 dic 2026 (Freddy): el Corrector de guion ya dejó la pronunciación final
        for paso in pasos:
            self.log.info("Editor → %s", paso.__name__)
            paso(self.settings).run(ctx)


MINIS = {  # red: (ancho, alto, indicación)
    "youtube": (1280, 720, "16:9 horizontal; texto grande de 2-4 palabras, cara con emoción fuerte, alto contraste; legible en pequeño"),
    "tiktok": (1080, 1920, "9:16; gancho en el centro; nada importante en el 15% superior, 25% inferior ni franja derecha (botones)"),
    "facebook": (1080, 1920, "9:16 reel; limpia y cálida, poco texto, protagonista claro"),
    "instagram": (1080, 1920, "9:16; todo lo importante dentro del centro 1080x1350 (recorte 4:5) y legible en 1:1 de la cuadrícula"),
}


class Miniatura(Agent):
    """Miniaturas en Blender, una por red, con los personajes del video. Al final, chequeo técnico local (sin tokens)."""
    name = "miniatura"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            d = ctx.run_dir / "miniaturas"
            d.mkdir(exist_ok=True)
            self.log.info("Miniatura (mock): omitida.")
            return
        from .. import toma3d
        from ..providers_router import find_agy, find_claude, run_agent_cli
        d = ctx.run_dir / "miniaturas"
        d.mkdir(exist_ok=True)
        plan = _plan(ctx)
        if toma3d.disponible() and (find_claude() or find_agy()):
            base3d = ctx.run_dir / "toma3d" / "miniatura3d.py"
            pedido = "\n".join(f"- miniatura_{k}.png: {w}x{h}. {txt}" for k, (w, h, txt) in MINIS.items())
            enc = (__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Miniatura") + "\n" + f"Eres el agente de MINIATURAS de Trendverso. Haz en Blender (todo con código, sin modelos descargados, sin "
                   f"personas reales; el logo de la herramienta o marca del video sí puede ir) las miniaturas de este video, una por red:\n{pedido}\n"
                   f"Idea del Productor: {json.dumps(plan.get('miniatura', {}), ensure_ascii=False)}\n"
                   f"Título del video: {ctx.story.title if ctx.story else ''}\n"
                   "ESTILO 3D VISIBLE (regla de Freddy, 8 dic 2026): la miniatura tiene que VERSE 3D, tipo película animada 3D: "
                   "volumen, materiales con brillo, luz principal + luz de borde (rim light) de color, sombras suaves, profundidad "
                   "de campo con fondo desenfocado y una cámara con algo de perspectiva. PROHIBIDO el sombreado plano tipo toon, los "
                   "contornos negros (Freestyle) y cualquier cosa que imite un dibujo 2D. Render EEVEE con bloom/AO si existen, o Cycles con pocas muestras. "
                   f"Los personajes y objetos son los del video, pero modelados en 3D con volumen (mira ../toma3d/*.py y ../miniatura.png si existen"
                   f"{'; parte de ../toma3d/miniatura3d.py' if base3d.exists() else ''}). Ejemplo de script Blender: ejemplo.py. "
                   f"Blender: {toma3d.BLENDER} -b -P <script>. Escribe un script por red (mini_<red>.py) que guarde miniatura_<red>.png "
                   "en esta carpeta, el texto en español puesto en la imagen (grande, con borde) . "
                   "REVISA TU TRABAJO: abre cada PNG con Read, compruébalo también reducido (como se ve en el feed) y corrige "
                   "texto ilegible, recortes o caras tapadas por la interfaz de cada app.")
            shutil.copy(toma3d.EJEMPLO, d / "ejemplo.py")
            permitidas = f"Read,Write,Edit,Glob,Grep,Bash({toma3d.BLENDER}:*),Bash(ls:*)"
            self.log.info("Miniatura: diseñando las 4 miniaturas en Blender…")
            try:
                _, _, used_prov = run_agent_cli(
                    "miniatura",
                    self.settings,
                    prompt=enc,
                    cwd=d,
                    tools_claude="Read,Write,Edit,Glob,Grep,Bash",
                    allowed_tools_claude=permitidas,
                    add_dirs=[ctx.run_dir],
                    timeout=int(os.getenv("MINIATURA_TIMEOUT", "1800")),
                    model_override=os.getenv("MODEL_MINIATURA", "sonnet"),
                )
                self.log.info("Miniatura completada con proveedor: %s", used_prov)
            except subprocess.TimeoutExpired:
                self.log.warning("Miniatura: el agente tardó demasiado; uso lo que dejó.")
            except Exception as e:
                self.log.warning("Miniatura: el agente falló (%s); uso lo que dejó.", str(e)[:150])
            hechas = [k for k in MINIS if (d / f"miniatura_{k}.png").exists()]
            self.log.info("Miniaturas listas: %s", ", ".join(hechas) or "ninguna")
            if "tiktok" in hechas and not (ctx.run_dir / "miniatura.png").exists():
                shutil.copy(d / "miniatura_tiktok.png", ctx.run_dir / "miniatura.png")
        else:
            self.log.warning("Miniatura: Blender o claude no disponibles; queda la miniatura del editor.")
        self._control(ctx)
        self._tarjeta_post(ctx)

    def _tarjeta_post(self, ctx: RunContext) -> None:
        """Regla de Freddy (9 dic 2026): cada video va también como post fijo en su red → post_facebook.jpg (4:5)."""
        import json as _j, subprocess as _sp, sys as _sys
        try:
            spec = _j.loads((ctx.run_dir / "descripciones.json").read_text(encoding="utf-8")).get("post_tarjeta")
        except Exception:
            spec = None
        if not spec:
            self.log.info("Post: sin datos de tarjeta en descripciones.json; no la hago.")
            return
        f = ctx.run_dir / "post_tarjeta.json"; f.write_text(_j.dumps(spec, ensure_ascii=False), encoding="utf-8")
        script = Path(__file__).resolve().parents[2] / "scripts" / "post_facebook.py"
        try:   # 10 dic 2026: el .venv del pipeline no tenía Pillow y los posts/historias/fichas no salían
            from .crew import _ensure
            _ensure(Path(_sys.executable), ["pillow"])
        except Exception as e:
            self.log.warning("Post: no pude instalar Pillow (%s)", str(e)[:120])
        r = _sp.run([_sys.executable, str(script), str(ctx.run_dir), str(f)], capture_output=True, text=True)
        self.log.info("Post: %s", "tarjeta lista → post_facebook.jpg" if r.returncode == 0 else f"no salió ({r.stderr.strip()[-200:]})")
        # 15 dic 2026 (Freddy): en Facebook el post va TIPO MEME → post_facebook.jpg sale de scripts/post_meme.py
        # (la tarjeta se guarda como post_tarjeta.jpg por si hace falta).
        try:
            meme = _j.loads((ctx.run_dir / "descripciones.json").read_text(encoding="utf-8")).get("post_meme")
        except Exception:
            meme = None
        if meme and (ctx.run_dir / "post_facebook.jpg").exists():
            import shutil as _sh
            _sh.copy(ctx.run_dir / "post_facebook.jpg", ctx.run_dir / "post_tarjeta.jpg")
            fm = ctx.run_dir / "post_meme.json"; fm.write_text(_j.dumps(meme, ensure_ascii=False), encoding="utf-8")
            rm = _sp.run([_sys.executable, str(script.with_name("post_meme.py")), str(ctx.run_dir), str(fm)], capture_output=True, text=True)
            self.log.info("Post meme: %s", "listo → post_facebook.jpg" if rm.returncode == 0 else f"no salió, queda la tarjeta ({rm.stderr.strip()[-200:]})")
            if rm.returncode != 0:
                _sh.copy(ctx.run_dir / "post_tarjeta.jpg", ctx.run_dir / "post_facebook.jpg")
        r = _sp.run([_sys.executable, str(script), str(ctx.run_dir), str(f), "historia"], capture_output=True, text=True)
        self.log.info("Historia: %s", "lista → historia.jpg" if r.returncode == 0 else f"no salió ({r.stderr.strip()[-200:]})")
        # Instagram (Freddy, 9 dic 2026): el post va en estilo «ficha» (claro) para que se distinga de los reels en el perfil.
        r = _sp.run([_sys.executable, str(script), str(ctx.run_dir), str(f), "ficha"], capture_output=True, text=True)
        self.log.info("Post Instagram: %s", "ficha lista → post_instagram.jpg" if r.returncode == 0 else f"no salió ({r.stderr.strip()[-200:]})")

    def _sin_musica(self, ctx: RunContext) -> None:
        """video_sin_musica.mp4 (voz + efectos) para ponerle una canción viral de la biblioteca de Instagram al publicar."""
        r = ctx.run_dir
        wav, vid = r / "audio" / "mix_sin_musica.wav", r / "video.mp4"
        if not (wav.exists() and vid.exists()):
            return
        ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
        try:
            subprocess.run([ff, "-y", "-v", "error", "-i", str(vid), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                            str(r / "video_sin_musica.mp4")], check=True, timeout=600)
            self.log.info("Versión sin música lista (video_sin_musica.mp4) para Instagram.")
        except Exception as e:
            self.log.warning("No pude hacer la versión sin música (%s)", str(e)[:150])

    def _control(self, ctx: RunContext) -> None:
        """Chequeo técnico local (duración, formato, audio). Sin agente: cada agente ya revisó lo suyo."""
        from .reviewer import Review, audio_issues, technical_issues
        video = Path(ctx.video_path) if ctx.video_path else (ctx.run_dir / "video.mp4")
        issues, checks = technical_issues(ctx.story, video if video.exists() else None, self.settings.platforms,
                                          require_video=not self.settings.is_mock)
        issues += audio_issues(ctx.run_dir, self.settings.ear_min_score)
        ok = not any(i["severity"] == "alta" for i in issues)
        review = Review(approved=ok, quality_score=10 if ok else 0, summary="Chequeo técnico local (equipo v3).", checks=checks)
        review.issues = issues
        ctx.review = review
        ctx.save("review.json", review)
        self.log.info("Chequeo técnico: %s, %d observaciones", "OK" if ok else "CON PROBLEMAS", len(issues))
        for i in issues:
            self.log.info("  [%s] %s: %s", i["severity"], i["area"], i["problem"])


EVAL_SCHEMA = {
    "type": "object",
    "required": ["nota", "resumen", "fortalezas", "mejoras", "pronunciacion"],
    "properties": {
        "nota": {"type": "integer", "minimum": 1, "maximum": 10},
        "resumen": {"type": "string"},
        "fortalezas": {"type": "array", "items": {"type": "string"}},
        "mejoras": {"type": "array", "items": {"type": "object", "required": ["segundo", "agente", "que_mejorar"],
                    "properties": {"segundo": {"type": "string"}, "agente": {"type": "string"}, "que_mejorar": {"type": "string"}}}},
        "pronunciacion": {"type": "array", "items": {"type": "string"}},
    },
}


def _reglas_red() -> str:
    """10 dic 2026: el Corrector de guion verifica también las reglas por red."""
    pl = os.getenv("TV_PLATAFORMA", "")
    r = {"facebook": "Facebook: el tema y el gancho deben ser una situación de dinero con la que la gente SE IDENTIFIQUE, gancho en segunda persona («Si cobras el 15 y el 20…»).",
         "instagram": "Instagram (Marvel/GTA): cada escena con una ACCIÓN visual concreta; el gancho abre en plena acción.",
         "youtube": "YouTube (UNA película o serie que te recomiendo ver, 18 dic 2026; un solo título por video, nada de listas; 110-170 s, nunca más de 3 min): narración continua de 280-360 palabras; dónde verla (solo si una fuente lo confirma), qué es, planteamiento SIN SPOILERS, personajes y 2-3 razones para verla; gancho «Esta película/serie te recomiendo verla…»; cierre «¿La vas a ver?»; solo lo que dicen las fuentes."}.get(pl, "")
    return ("REGLAS DE LA RED (verifícalas y corrige si no se cumplen): " + r + "\nTARJETAS DE TÍTULO: marca 2-4 frases clave "
            "(gancho, giro, idea central, cierre) que funcionen como título cinematográfico de 1-6 palabras; si la frase es larga, "
            "deja que su idea central quepa en 6 palabras.\n\n") if r else ""


def _reglas_pron() -> str:
    """Reglas de pronunciación del canal (marca/pronunciacion.txt + reglas del guionista) para el Corrector de guion."""
    from ..config import ROOT
    from . import story_writer as SW
    try:
        pron = (Path(ROOT) / "marca" / "pronunciacion.txt").read_text(encoding="utf-8")
    except Exception:
        pron = ""
    i = SW.COMMON_RULES.find("PRONUNCIACIÓN")
    base = SW.COMMON_RULES[i:SW.COMMON_RULES.find("Todo es ORIGINAL")] if i >= 0 else ""
    return ("REGLAS DE PRONUNCIACIÓN DEL CANAL (síguelas en el campo voz de cada cambio y revisa que TODO el guion las "
            "cumpla; si una frase no las cumple, corrígela):\n" + base + "\nDiccionario (Escrito = Como se dice):\n"
            + pron[-5000:] + "\n\n")


def _parecidas(a: str, b: str) -> bool:
    import difflib
    a, b = a.lower().strip(), b.lower().strip()
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def _repetidas(lineas: list[dict]) -> list[str]:
    """10 dic 2026: el guion de remesas salió con el final repetido (datos + llamado a comentar dos veces)."""
    out = []
    for i, x in enumerate(lineas):
        for y in lineas[:i]:
            if _parecidas(x["texto"], y["texto"]):
                out.append(f"[{x['escena']}.{x['linea']}] repite [{y['escena']}.{y['linea']}]: «{x['texto'][:60]}»")
                break
    return out


class RevisorGuion(Agent):
    """Corrector del guion ANTES de grabar la voz (Freddy, 10 dic 2026: no gastar voz ni animación en errores de guion).
    Ojos frescos sobre story.json: gancho/título engañoso, datos confusos, siglas (palabra completa), frases que la voz
    puede pegar o confundir («compu se duerme», «agente» → «la gente»), cierre. Corrige story.json y deja su nota."""
    name = "revisor_guion"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            ctx.save("revision_guion.json", {"nota": 8, "titulo": "", "problemas": [], "cambios": []})
            self.log.info("Corrector de guion (mock): OK.")
            return
        r = ctx.run_dir
        story = json.loads((r / "story.json").read_text(encoding="utf-8"))
        lineas = [{"escena": i, "linea": j, "texto": l.get("text", ""), "voz": l.get("say", "")}
                  for i, sc in enumerate(story.get("scenes", [])) for j, l in enumerate(sc.get("lines", []))]
        rep = _repetidas(lineas)
        if rep:
            self.log.warning("Corrector de guion: frases repetidas detectadas: %s", "; ".join(rep)[:300])
        try:
            data = ask_json(
                self.settings, model=os.getenv("MODEL_REVISOR", "opus"), effort=os.getenv("EFFORT_REVISOR", "high"), role="revisor_guion",  # Freddy 10 dic: Opus high
                system=(__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Revisor") + "\n" + "Eres el Corrector de guion de Trendverso. Revisas el guion ANTES de grabar la voz, como un espectador "
                        "exigente de Reels/Shorts. Busca y CORRIGE: 1) título o gancho que promete algo que el video luego "
                        "contradice (p. ej. dice «gratis» y luego se paga); 2) datos confusos o contradictorios; 3) siglas: "
                        "siempre la palabra completa («inteligencia artificial», «computadora», «tarjeta gráfica»), salvo nombres "
                        "propios sin forma larga (NASA, NBA); 4) frases que una voz sintética puede pegar o confundir (palabras "
                        "cortas pegadas como «compu se duerme» → «computadora se duerme»; «el plan del agente» puede oírse «la "
                        "gente»: reformula); 5) frases demasiado largas para leerse de un tirón; 6) cierre flojo. Cambia SOLO lo "
                        "necesario, conserva datos verificados, tono y longitud (±20 %). 7) BLOQUES REPETIDOS: si una frase o un dato se dice "
                        "dos veces, o el llamado a comentar/seguir aparece más de una vez, BORRA la repetición poniendo texto y voz "
                        "vacíos (el cierre va UNA sola vez, al final). En cada cambio escribe texto (pantalla) "
                        "y voz (cómo se lee: números en palabras, sin siglas). nota 1-10 del guion DESPUÉS de tus cambios."),
                prompt=_reglas_pron() + _reglas_red() + (("BLOQUES REPETIDOS DETECTADOS (bórralos con texto vacío: el video no puede repetir "
                         "datos ni el llamado a comentar): " + "; ".join(rep) + "\n\n") if rep else "") + "TÍTULO: " + story.get("title", "") + "\nGANCHO: " + story.get("hook", "")
                       + "\n\nFRASES:\n" + json.dumps(lineas, ensure_ascii=False)[:10000],
                schema=REV_SCHEMA)
        except Exception as e:   # si el revisor falla, el video sigue con el guion del Guionista
            self.log.warning("Corrector de guion: no pude revisar (%s)", str(e)[:200]); return
        n = 0
        for c in data.get("cambios", []):
            try:
                ln = story["scenes"][c["escena"]]["lines"][c["linea"]]
            except (IndexError, KeyError, TypeError):
                continue
            if not c["texto"].strip():
                self.log.info("Corrector de guion: [%s.%s] BORRO «%s» (%s)", c["escena"], c["linea"], ln.get("text", "")[:60], c["por_que"][:80])
                ln["_borrar"] = True; n += 1
                continue
            if c["texto"].strip() and c["texto"].strip() != ln.get("text"):
                self.log.info("Corrector de guion: [%s.%s] «%s» → «%s» (%s)", c["escena"], c["linea"],
                              ln.get("text", "")[:60], c["texto"][:60], c["por_que"][:80])
                ln["text"] = c["texto"].strip(); ln["say"] = (c.get("voz") or c["texto"]).strip(); n += 1
        for sc in story.get("scenes", []):
            sc["lines"] = [l for l in sc.get("lines", []) if not l.pop("_borrar", False)]
        story["scenes"] = [sc for sc in story.get("scenes", []) if sc.get("lines")]
        if _repetidas([{"escena": i, "linea": j, "texto": l.get("text", "")} for i, sc in enumerate(story["scenes"])
                       for j, l in enumerate(sc["lines"])]):
            self.log.warning("Corrector de guion: siguen frases repetidas; las quito automáticamente.")
            vistos, nuevas = [], []
            for sc in story["scenes"]:
                keep = []
                for l in sc["lines"]:
                    if any(_parecidas(l.get("text", ""), v) for v in vistos):
                        continue
                    vistos.append(l.get("text", "")); keep.append(l)
                sc["lines"] = keep
            story["scenes"] = [sc for sc in story["scenes"] if sc["lines"]]
        t = (data.get("titulo") or "").strip()
        if t and t != story.get("title"):
            viejo = story.get("title", "")
            self.log.info("Corrector de guion: título «%s» → «%s»", viejo, t)
            story["title"] = t
            if story.get("hook") == viejo:
                story["hook"] = t
            dj = r / "descripciones.json"
            if viejo and dj.exists():
                dj.write_text(dj.read_text(encoding="utf-8").replace(viejo, t), encoding="utf-8")
        (r / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
        from ..models import Story
        ctx.story = Story.from_dict(story)
        ctx.save("revision_guion.json", data)
        self.log.info("Corrector de guion: nota %s/10, %d frases corregidas antes de grabar la voz.", data.get("nota"), n)


REV_SCHEMA = {
    "type": "object",
    "required": ["nota", "titulo", "problemas", "cambios"],
    "properties": {
        "nota": {"type": "integer", "minimum": 1, "maximum": 10},
        "titulo": {"type": "string", "description": "título nuevo solo si el actual engaña; si no, vacío"},
        "problemas": {"type": "array", "items": {"type": "string"}},
        "cambios": {"type": "array", "items": {"type": "object", "required": ["escena", "linea", "texto", "voz", "por_que"],
                    "properties": {"escena": {"type": "integer"}, "linea": {"type": "integer"}, "texto": {"type": "string"},
                                   "voz": {"type": "string"}, "por_que": {"type": "string"}}}},
    },
}


def _chequeo_tecnico(r: Path) -> list[str]:
    """10 dic 2026 (idea de OpenMontage): revisión técnica del video terminado, local y sin tokens.
    Archivo válido, audio presente, sin tramos negros, sin silencios largos, sin saturación, subtítulos presentes."""
    import re as _re
    v = r / "video.mp4"
    if not v.exists():
        return ["no existe video.mp4"]
    def ff(args):
        return subprocess.run(["ffmpeg", "-hide_banner", "-i", str(v), *args, "-f", "null", "-"],
                              capture_output=True, text=True, timeout=600).stderr
    fallos = []
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json", str(v)],
                        capture_output=True, text=True)
    try:
        info = json.loads(pr.stdout)
        tipos = [x.get("codec_type") for x in info.get("streams", [])]
        dur = float(info.get("format", {}).get("duration", 0))
    except Exception:
        return ["ffprobe no puede leer el video (archivo dañado)"]
    if "video" not in tipos:
        fallos.append("sin pista de video")
    if "audio" not in tipos:
        fallos.append("sin pista de audio")
    if dur < 10:
        fallos.append(f"dura solo {dur:.1f} s")
    negros = _re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", ff(["-vf", "blackdetect=d=0.5:pix_th=0.08", "-an"]))
    for a, b, d in negros:
        # 14 dic 2026: las transiciones de partículas sobre fondo negro (estilo poca voz) no son pantallas negras:
        # si el cuadro del medio tiene puntos/texto claros, no cuenta como fallo.
        try:
            _m = (float(a) + float(b)) / 2
            _raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{_m:.2f}", "-i", str(v), "-frames:v", "1",
                                   "-vf", "scale=270:480,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60).stdout
            if _raw and sum(1 for px in _raw if px > 100) > len(_raw) * 0.002:
                continue
        except Exception:
            pass
        fallos.append(f"pantalla negra {float(a):.1f}-{float(b):.1f} s")
    if "audio" in tipos:
        sil = _re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+) \| silence_duration: ([\d.]+)",
                          ff(["-af", "silencedetect=n=-45dB:d=1.2", "-vn"]))
        for a, b, d in sil:
            if float(a) < dur - 1.5:   # el final puede ir en silencio
                fallos.append(f"silencio {float(a):.1f}-{float(b):.1f} s (posible corte de sonido)")
        mx = _re.search(r"max_volume: (-?[\d.]+) dB", ff(["-af", "volumedetect", "-vn"]))
        if mx and float(mx.group(1)) >= -0.1:
            fallos.append(f"audio saturado (pico {mx.group(1)} dB)")
    plan = None
    for p in (r / "audio" / "timing.json",):
        if p.exists():
            plan = json.loads(p.read_text(encoding="utf-8"))
    if plan is not None and not (plan.get("words") or plan.get("lines")):
        fallos.append("sin tiempos de palabras: los subtítulos no se pueden mostrar")
    return fallos


class Evaluador(Agent):
    """10 dic 2026 (Freddy): ya no hay evaluador con tokens al final. Las correcciones se hacen ANTES (guion antes de la
    voz, animación antes del render) y Freddy revisa el video terminado. Este paso solo junta la nota de los correctores
    en evaluacion.json (panel y lecciones la siguen leyendo). Sin tokens."""
    name = "evaluador"

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            ctx.save("revision_guion.json", {"nota": 8, "titulo": "", "problemas": [], "cambios": []})
            self.log.info("Corrector de guion (mock): OK.")
            return
        r = ctx.run_dir
        def jl(f):
            try:
                return json.loads((r / f).read_text(encoding="utf-8"))
            except Exception:
                return {}
        g, a = jl("revision_guion.json"), jl("revision_animacion.json")
        notas = [x["nota"] for x in (g, a) if isinstance(x.get("nota"), int)]
        nota = round(sum(notas) / len(notas)) if notas else 0
        mejoras = ([{"segundo": "-", "agente": "Guionista", "que_mejorar": f"(corregido antes de la voz) {p}"} for p in g.get("problemas", [])]
                   + [{"segundo": "-", "agente": "Editor", "que_mejorar": f"(corregido antes del render) {p}"} for p in a.get("problemas", [])])
        data = {"nota": nota, "resumen": f"Nota de los correctores: guion {g.get('nota', '?')}/10, animación {a.get('nota', '?')}/10. "
                                         "Falta la revisión de Freddy.",
                "fortalezas": [], "mejoras": mejoras, "pronunciacion": []}
        tec = _chequeo_tecnico(r)
        try:   # 10 dic 2026: verificar que el sonido aplicó las técnicas nuevas
            sr = json.loads((r / "audio" / "sound_report.json").read_text(encoding="utf-8"))
            if not sr.get("golpes_con_silencio"):
                data["mejoras"].append({"segundo": "-", "agente": "Sonido", "que_mejorar": "No hubo subida tonal → silencio → golpe en el giro."})
            data["sonido"] = {k: sr.get(k) for k in ("sfx", "golpes_con_silencio", "track")}
        except Exception:
            pass
        if tec:
            data["mejoras"] += [{"segundo": "-", "agente": "Técnico", "que_mejorar": t} for t in tec]
            data["resumen"] += " CHEQUEO TÉCNICO: " + "; ".join(tec)
            (r / "retener.txt").write_text("Chequeo técnico: " + "; ".join(tec), encoding="utf-8")
            self.log.warning("Chequeo técnico FALLÓ (video retenido): %s", "; ".join(tec))
        else:
            self.log.info("Chequeo técnico: OK (archivo, cuadros negros, silencios, saturación, subtítulos).")
        try:   # medidor de viralidad (10 dic 2026), local y sin tokens
            from ..viralidad import predecir
            ctx.save("evaluacion.json", data)
            vi = predecir(r)
            if vi:
                data["viralidad"] = vi
                data["resumen"] += f" Índice de viralidad: {vi['indice']}/100 ({vi['veredicto']})."
                self.log.info("Índice de viralidad: %s/100 (%s) %s — %s", vi["indice"], vi["veredicto"], vi["puntos"], "; ".join(vi["a_mejorar"])[:300])
        except Exception as e:
            self.log.warning("Medidor de viralidad: %s", str(e)[:150])
        ctx.save("evaluacion.json", data)
        self.log.info("Nota de los correctores: %s/10 (guion %s, animación %s). Lo revisa Freddy.", nota, g.get("nota", "?"), a.get("nota", "?"))
