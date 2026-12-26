"""Animador «kit»: Remotion + kit de personajes en estilo plano moderno (animador-remotion/).

1. El director (Claude) escribe un plan de tomas (plan.json) con personajes, poses, tarjetas y objetos del kit.
2. Python valida y corrige el plan (tiempos continuos, posiciones seguras, textos fuera de los subtítulos).
3. Remotion lo renderiza con la mezcla de audio; luego se pone la marca de agua.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

from .config import Settings
from .llm import ask_json
from .models import RunContext

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "animador-remotion"

POSES = ["reposo", "presenta", "senala", "senala_arriba", "saluda", "brazos_arriba", "explica", "pensando",
         "encoge", "sorpresa", "cruzados", "celebra", "manos_cadera", "mano_pecho", "pulgar_arriba", "facepalm", "risa", "sostiene"]
REACCIONES = ["!", "?", "corazon", "risa", "fuego", "idea"]
SOSTIENE = ["claqueta", "telefono", "tarjeta", "microfono"]
CAMARAS = ["acerca", "aleja", "paneo", "quieta", "cara"]
TRANSICIONES = ["zoom", "barrido", "deslizar", "corte", "planeta", "destello"]
ANIMOS = ["feliz", "neutral", "sorpresa", "serio", "enojado", "triste", "picaro"]
FONDOS = ["set", "noticias", "sala_cine", "gamer", "espacio", "escenario", "ciudad", "estudio", "formas", "cine", "alerta", "cuarto"]
OBJETOS = ["planeta", "calendario", "claqueta", "estrella", "flecha", "numero", "linea_tiempo", "rayo", "corazon", "signo"]
ESTILOS = ["titulo", "etiqueta", "cita", "sello", "gigante"]
PEINADOS = ["rizos", "corto", "largo", "coleta", "calvo", "afro", "peinado_atras", "mono"]
ROPAS = ["camiseta", "chaqueta", "traje", "sudadera", "vestido", "bata"]
# Personaje del autor (aprobado 2 dic): cara alargada, cruz bajo el ojo, físico atlético, camiseta manga corta,
# tatuajes en los brazos, tenis altos blanco/rojo (sin logos), cabeza 0.86.
NARRADOR = {"piel": "morena", "pelo": "rizos", "colorPelo": "negro", "colorRopa": "#17151c", "pin": True, "semilla": 7,
            "cara": "angular", "fisico": "atletico", "tatuajeCara": "cruz", "tatuajesBrazos": True, "ropa": "camiseta",
            "tenis": "altos", "colorTenis": ["#f5f5f5", "#d62828", "#ffffff"], "barba": "no", "altura": 1.06,
            "colorPantalon": "#2b3a55", "cabeza": 0.86, "estampado": True, "cadena": True}
ELENCO = {   # elenco fijo de Trendverso (looks originales del kit). el autor es "narrador".
    "vale": {"piel": "clara", "pelo": "largo", "colorPelo": "castano", "ropa": "traje", "colorRopa": "#b5179e", "colorInterior": "#1f2937",
             "colorPantalon": "#1b1446", "altura": 0.98, "complexion": 0.9, "cara": "angular", "cabeza": 0.9},
    "profe": {"piel": "clara", "pelo": "peinado_atras", "colorPelo": "canoso", "barba": "candado", "lentes": "normales", "ropa": "chaqueta",
              "colorRopa": "#7a5230", "colorInterior": "#e9e1cf", "colorPantalon": "#3a3a44", "altura": 1.0, "complexion": 1.08, "cara": "angular", "cabeza": 0.9},
    "turbo": {"piel": "media", "pelo": "corto", "colorPelo": "castano", "gorra": "#2563eb", "ropa": "sudadera", "colorRopa": "#f97316",
              "colorPantalon": "#264653", "tenis": "bajos", "colorTenis": ["#fbbf24", "#111827", "#ffffff"], "altura": 0.95},
}
ESTILO_TV = {"contorno": 6, "ojosGrandes": True}   # estilo cartoon con contorno para todo el reparto

SCHEMA = {
    "type": "object", "required": ["reparto", "tomas", "claves"],
    "properties": {
        "claves": {"type": "array", "items": {"type": "string"}},
        "reparto": {"type": "array", "items": {"type": "object", "required": ["id"], "properties": {
            "id": {"type": "string"}, "quien": {"type": "string"},
            "piel": {"type": "string", "enum": ["clara", "media", "morena", "oscura", "muy_oscura"]},
            "pelo": {"type": "string", "enum": PEINADOS},
            "colorPelo": {"type": "string", "enum": ["negro", "castano", "rubio", "pelirrojo", "canoso", "morado"]},
            "barba": {"type": "string", "enum": ["no", "barba", "bigote", "candado"]},
            "lentes": {"type": "string", "enum": ["no", "normales", "sol"]},
            "ropa": {"type": "string", "enum": ROPAS}, "colorRopa": {"type": "string"}, "colorInterior": {"type": "string"},
            "colorPantalon": {"type": "string"}, "gorra": {"type": "string"},
            "altura": {"type": "number"}, "complexion": {"type": "number"}}}},
        "tomas": {"type": "array", "items": {"type": "object", "required": ["t0", "t1", "fondo"], "properties": {
            "t0": {"type": "number"}, "t1": {"type": "number"},
            "fondo": {"type": "object", "required": ["tipo"], "properties": {"tipo": {"type": "string", "enum": FONDOS}, "color": {"type": "string"}}},
            "transicion": {"type": "string", "enum": ["zoom", "barrido", "deslizar", "corte"]},
            "camara": {"type": "string", "enum": ["acerca", "aleja", "paneo", "quieta"]},
            "sacudida": {"type": "array", "items": {"type": "number"}},
            "personajes": {"type": "array", "items": {"type": "object", "required": ["id", "x"], "properties": {
                "id": {"type": "string"}, "x": {"type": "number"}, "y": {"type": "number"}, "escala": {"type": "number"},
                "mira": {"type": "integer", "enum": [1, -1]}, "habla": {"type": "boolean"},
                "entra": {"type": "string", "enum": ["abajo", "izquierda", "derecha", "pop"]},
                "poses": {"type": "array", "items": {"type": "object", "required": ["t", "pose"], "properties": {
                    "t": {"type": "number"}, "pose": {"type": "string", "enum": POSES}}}},
                "animos": {"type": "array", "items": {"type": "object", "required": ["t", "animo"], "properties": {
                    "t": {"type": "number"}, "animo": {"type": "string", "enum": ANIMOS}}}}}}},
            "publico": {"type": "object", "properties": {"reaccion": {"type": "string", "enum": ["nada", "aplauso", "sorpresa", "celebra"]},
                                                          "desde": {"type": "number"}}},
            "tarjetas": {"type": "array", "items": {"type": "object", "required": ["at", "texto", "y"], "properties": {
                "at": {"type": "number"}, "hasta": {"type": "number"}, "texto": {"type": "string"}, "sub": {"type": "string"},
                "x": {"type": "number"}, "y": {"type": "number"}, "ancho": {"type": "number"}, "color": {"type": "string"},
                "estilo": {"type": "string", "enum": ESTILOS}, "resaltar": {"type": "array", "items": {"type": "string"}},
                "giro": {"type": "number"}}}},
            "objetos": {"type": "array", "items": {"type": "object", "required": ["tipo", "x", "y"], "properties": {
                "tipo": {"type": "string", "enum": OBJETOS}, "at": {"type": "number"}, "x": {"type": "number"}, "y": {"type": "number"},
                "escala": {"type": "number"}, "color": {"type": "string"}, "texto": {"type": "string"},
                "datos": {"type": "object", "properties": {"dia": {"type": "integer"}, "mes": {"type": "string"},
                                                          "puntos": {"type": "array", "items": {"type": "object", "properties": {"label": {"type": "string"}}}}}}}}}}}},
    },
}

SCHEMA_MIN = {"type": "object", "required": ["reparto", "tomas"], "properties": {
    "reparto": {"type": "array", "items": {"type": "object"}}, "tomas": {"type": "array", "items": {"type": "object"}},
    "claves": {"type": "array", "items": {"type": "string"}}}}

def es_serie_doomsday() -> bool:
    """La serie «Camino a Doomsday» se termina con el elenco fijo (continuidad). Todo lo demás: personajes espontáneos."""
    import os as _os
    return "camino a doomsday" in _os.getenv("TEMA_FIJO", "").lower()


ELENCO_SERIE = """
ESTILO «PERSONAJES Y ESCENARIOS RANDOM» (formato 6, el aprobado por el autor el 3 dic 2026): sin presentador ni elenco
fijo. Inventa 3-6 personajes distintos y variados (edad, piel, peinado, ropa y colores diferentes; fans, críticos,
testigos, expertos, público) que actúan cada frase con su pose y su cara; nunca parecidos a personas reales ni a
personajes con derechos. Escenarios RANDOM: usa muchos fondos distintos del kit (no uses "set"), cambia de fondo en casi
cada toma y nunca repitas el mismo dos veces seguidas. Cada toma llena: 2-3 personajes reaccionando, tarjetas cortas y
objetos; nada de un personaje solo sobre fondo liso más de una vez seguida. La primera toma arranca con acción en el
cuadro 0 (sin intro lenta)."""

SYSTEM = """Eres el director de animación de Trendverso. Escribes el PLAN DE TOMAS de un video vertical 1080x1920
que se anima con un kit de personajes en estilo «plano moderno» (vector sin contornos). No dibujas: eliges piezas.
KIT: personajes armables (reparto) con poses {poses}; ánimos {animos}; fondos {fondos}; objetos {objetos}
(calendario usa datos.dia y datos.mes; linea_tiempo usa datos.puntos [{{label}}]; numero/signo/claqueta usan texto);
tarjetas con estilo titulo | etiqueta (corta, 1 línea) | cita | sello (corto, inclinado) | gigante (2-4 palabras enormes).
SIN PRESENTADOR NI ELENCO FIJO: en cada video inventa los personajes que la historia necesite (protagonistas, testigos,
público, expertos, un narrador si hace falta), con looks distintos que encajen con la historia (época, oficio, lugar) y una
personalidad clara cada uno, que se note en sus poses y ánimos. Que se sientan espontáneos y vivos: reaccionan, se ríen,
se asustan, se ponen serios. Nunca se parecen a personas reales ni a personajes con derechos (Marvel, etc.).
REGLAS:
- FONDOS: elige los que cuenten la historia (cine, ciudad, espacio, cuarto, noticias, gamer, alerta para golpes…).
  "set" (el estudio de Trendverso con letrero de neón) es opcional: solo si encaja. En "set" y "cuarto" los personajes
  quedan con pies en y 1560-1700 (sobre la alfombra) y las tarjetas en y 150-900 (no taparán el letrero si
  van en y ≥ 360).
- MEJORAS (úsalas todas, con medida): camara "cara" (acercamiento a la cara) en las 2-4 frases más fuertes;
  transiciones "planeta" (barrido con el planeta de Trendverso) y "destello" (flash) en los giros, el resto zoom,
  barrido, deslizar o corte; "reacciones" sobre la cabeza [{{t, tipo: ! | ? | corazon | risa | fuego | idea}}] en
  sorpresas, dudas o datos bomba (máx. 1 por toma); "sostiene" (claqueta | telefono | tarjeta | microfono, con
  "textoObjeto" corto para la tarjeta, p. ej. un año o cifra) junto con la pose "sostiene"; gestos nuevos
  mano_pecho, pulgar_arriba, facepalm, risa; "companero": true en las tomas del narrador en el set (un planetita
  que lo acompaña). Fondos extra: "noticias" (datos y anuncios), "sala_cine" (estrenos), "gamer" (videojuegos).
- GANCHO: la toma 0 empieza con "transicion": "destello", "sacudida" en 0.15 y una tarjeta gigante que aparece en
  at 0.05; un personaje entra sorprendido o señalando.
- Entradas: usa "camina_izq" / "camina_der" para que los personajes entren caminando al empezar una escena nueva
  (máx. 1 de cada 3 tomas); en las demás "pop", "abajo", "izquierda" o "derecha".
- Tomas contiguas que cubren de 0 a la duración; cambia de toma cada 2-3.5 s siguiendo las frases. Varía fondos,
  cámaras y transiciones (no repitas el mismo fondo más de 2 tomas seguidas).
- PERSONAJES en al menos el 85 % de las tomas, grandes: pies en y 1380-1520 con escala 0.85-1.25 (plano general) o
  pies en y 1700-1800 con escala 1.4-1.7 (primer plano). Que ACTÚEN la frase: cambia de pose en las palabras clave
  (usa los tiempos de las palabras) y de ánimo cuando cambia la emoción. Máx. 3 personajes por toma, x entre 200 y 880,
  separados ≥ 300 px. El que mira algo a su izquierda usa mira -1.
- Personas reales (actores, directores, productores): caricaturas GENÉRICAS del kit (ropa, peinado, lentes), sin
  intentar parecido y SIN trajes, máscaras, armaduras, escudos ni símbolos de franquicias (Marvel, Fox, etc.).
  Los personajes de ficción NO se dibujan: se nombran en tarjetas o se representan con objetos/siluetas del kit.
- Textos: cortos (títulos ≤ 6 palabras). Tarjetas solo en y 150-1050; si hay dos visibles a la vez, separadas ≥ 230 px
  en y. Nunca en y 1100-1900 (ahí van los pies, el público y los subtítulos). Objetos en y 500-1100.
- Público ("publico") en momentos de emoción (estrenos, revelaciones, giros), como máx. en 1 de cada 3 tomas.
- "sacudida" en golpes fuertes (giros, revelaciones). "claves": 4-8 palabras del guion para resaltar.
- INTRO: si "primera_palabra" es > 1 s, de 0 a ese instante suena solo música y efectos (riser y golpe al final):
  haz 1 toma de intro con título gigante (serie / capítulo), el narrador entrando sorprendido o señalando, objetos
  que aparecen, y "sacudida" en primera_palabra - 0.25. La siguiente toma empieza en primera_palabra.
- El primer segundo debe enganchar (gigante o personaje sorprendido). La última toma invita a seguir la cuenta.
Responde solo con el JSON."""


def _palabras(ctx: RunContext) -> tuple[list[dict], dict]:
    t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text(encoding="utf-8"))
    pal = [{"w": w["w"], "t0": round(float(w["t0"]), 3), "t1": round(float(w["t1"]), 3)} for w in t.get("words", [])]
    return pal, t


def _clamp(v, a, b, d):
    try:
        return max(a, min(b, float(v)))
    except Exception:
        return d


def sanear(plan: dict, dur: float) -> dict:
    def _ok(x):
        try:
            return isinstance(x, dict) and float(x.get("t1", 0)) > float(x.get("t0", 0))
        except Exception:
            return False
    tomas = sorted([x for x in plan.get("tomas", []) if _ok(x)], key=lambda x: float(x["t0"]))
    if not tomas:
        tomas = [{"t0": 0, "t1": dur, "fondo": {"tipo": "espacio"}}]
    tomas[0]["t0"] = 0.0
    for i, x in enumerate(tomas):
        x["t1"] = tomas[i + 1]["t0"] if i + 1 < len(tomas) else dur
        x["t0"], x["t1"] = round(float(x["t0"]), 3), round(float(x["t1"]), 3)
        if not isinstance(x.get("fondo"), dict) or x["fondo"].get("tipo") not in FONDOS:
            x["fondo"] = {"tipo": "formas"}
        ps = []
        for p in [p for p in (x.get("personajes") or []) if isinstance(p, dict) and p.get("id")][:3]:
            p["x"] = _clamp(p.get("x"), 180, 900, 540)
            p["escala"] = _clamp(p.get("escala", 1), 0.6, 1.8, 1)
            p["y"] = _clamp(p.get("y", 1480 if p["escala"] < 1.35 else 1760), 1300, 1820, 1480)
            p["poses"] = [q for q in p.get("poses") or [] if q.get("pose") in POSES] or [{"t": x["t0"], "pose": "explica"}]
            p["animos"] = [q for q in p.get("animos") or [] if q.get("animo") in ANIMOS]
            if p.get("mira") not in (1, -1):
                p.pop("mira", None)
            p["reacciones"] = [r for r in p.get("reacciones") or [] if isinstance(r, dict) and r.get("tipo") in REACCIONES][:2]
            if p.get("sostiene") not in SOSTIENE:
                p.pop("sostiene", None)
            if p.get("entra") not in ("abajo", "izquierda", "derecha", "pop", "camina_izq", "camina_der"):
                p.pop("entra", None)
            ps.append(p)
        x["personajes"] = ps
        if x.get("camara") not in CAMARAS:
            x["camara"] = "acerca"
        if x.get("transicion") not in TRANSICIONES:
            x["transicion"] = "zoom"
        if x["fondo"]["tipo"] == "set" and any(p["id"] == "narrador" for p in ps):
            x.setdefault("companero", True)
        cards = []
        for c in [c for c in (x.get("tarjetas") or []) if isinstance(c, dict) and str(c.get("texto", "")).strip()]:
            c["y"] = _clamp(c.get("y"), 150, 1050, 300)
            c["ancho"] = _clamp(c.get("ancho", 880), 300, 960, 880)
            c["x"] = _clamp(c.get("x", 540), 120 + c["ancho"] / 2 if c["ancho"] < 760 else 540, 960 - c["ancho"] / 2 if c["ancho"] < 760 else 540, 540)
            c["at"] = _clamp(c.get("at", x["t0"] + 0.2), x["t0"], x["t1"] - 0.3, x["t0"] + 0.2)
            if c.get("estilo") not in ESTILOS:
                c["estilo"] = "titulo"
            for o in cards:   # separa tarjetas que se ven a la vez
                if abs(o["y"] - c["y"]) < 230:
                    c["y"] = min(1050, o["y"] + 260) if o["y"] < 800 else max(150, o["y"] - 260)
            cards.append(c)
        x["tarjetas"] = cards
        x["objetos"] = [dict(o, x=_clamp(o.get("x"), 150, 930, 540), y=_clamp(o.get("y"), 450, 1100, 800))
                        for o in x.get("objetos") or [] if o.get("tipo") in OBJETOS]
    plan["tomas"] = [acomodar(x) for x in tomas]
    t0 = plan["tomas"][0]                               # gancho del primer segundo
    t0["transicion"] = "destello"
    t0["sacudida"] = sorted(set([0.15] + [v for v in t0.get("sacudida") or [] if isinstance(v, (int, float))]))
    return plan


def acomodar(x):
    """Evita que tarjetas tapen cabezas: sube la tarjeta y, si no cabe, baja/achica personajes; objetos debajo."""
    H = {"gigante": 190, "titulo": 120, "cita": 150, "etiqueta": 40, "sello": 60}
    chars = x.get("personajes") or []
    cards = sorted(x.get("tarjetas") or [], key=lambda c: c["y"])
    if not cards:
        return x
    if any(c.get("estilo") == "gigante" for c in cards):   # con letras gigantes, personaje en plano general
        for c in cards:
            if c.get("estilo") == "gigante":
                c["y"] = min(c["y"], 330)
        for p in chars:
            p["escala"] = min(p["escala"], 0.95)
            p["y"] = min(p["y"], 1500)

    def head_top():
        return min([p["y"] - 880 * p["escala"] for p in chars] or [1900])
    for c in cards:
        h = H.get(c.get("estilo", "titulo"), 120) + (50 if c.get("sub") else 0)
        lim = head_top() - 30
        if c["y"] + h > lim:
            c["y"] = max(130 + h, lim - h)
        if c["y"] + h > head_top() - 30:
            need = c["y"] + h + 30 - head_top()
            for p in chars:
                p["y"] = min(1820, p["y"] + need)
                if p["y"] - 880 * p["escala"] < c["y"] + h + 30:
                    p["escala"] = max(0.6, min(p["escala"], (p["y"] - c["y"] - h - 30) / 880))
    for i in range(1, len(cards)):
        a, b = cards[i - 1], cards[i]
        ha = H.get(a.get("estilo", "titulo"), 120) + (50 if a.get("sub") else 0)
        hb = H.get(b.get("estilo", "titulo"), 120) + (50 if b.get("sub") else 0)
        if b["y"] - a["y"] < ha + hb + 20:
            b["y"] = a["y"] + ha + hb + 20
    x["tarjetas"] = cards
    fondo_tarj = max(c["y"] + H.get(c.get("estilo", "titulo"), 120) + (50 if c.get("sub") else 0) for c in cards)
    for o in x.get("objetos") or []:
        o["y"] = max(o["y"], fondo_tarj + 230 * o.get("escala", 1))
    return x


def plan_de(ctx: RunContext, settings: Settings) -> dict:
    story = ctx.story
    pal, timing = _palabras(ctx)
    dur = float(timing.get("duration") or 0)
    if pal:
        dur = max(dur, pal[-1]["t1"] + 1.5)          # que nunca se corte la última frase
    try:
        from .media import duration as _d
        dur = max(dur, _d(ctx.run_dir / "audio" / "mix.wav"))
    except Exception:
        pass
    dur = round(dur, 2)
    try:
        board = json.loads((ctx.run_dir / "storyboard.json").read_text(encoding="utf-8"))
    except Exception:
        board = {}
    try:
        art = json.loads((ctx.run_dir / "art.json").read_text(encoding="utf-8"))
    except Exception:
        art = {}
    datos = {
        "titulo": story.title, "duracion": dur, "primera_palabra": pal[0]["t0"] if pal else 0, "look": art.get("look"), "acento": art.get("accent"),
        "frases": [{"t0": l["start"], "t1": l["end"], "texto": l["text"]} for l in timing.get("lines", [])],
        "palabras": " ".join(f"{w['t0']:.1f}:{w['w']}" for w in pal),
        "ideas_del_storyboard": [{"t0": s.get("t0"), "t1": s.get("t1"), "visual": s.get("visual", "")[:220]} for s in board.get("shots", [])],
    }
    sysmsg = SYSTEM.format(poses=", ".join(POSES), animos=", ".join(ANIMOS), fondos=", ".join(FONDOS), objetos=", ".join(OBJETOS))
    sysmsg += ELENCO_SERIE   # formato 6: personajes y escenarios random (estilo por defecto del kit)
    import dataclasses
    st = dataclasses.replace(settings, claude_code_timeout=max(1500, settings.claude_code_timeout))
    ejemplo = (KIT / "public" / "plan.json")
    ej = ""
    if ejemplo.exists():
        e = json.loads(ejemplo.read_text(encoding="utf-8"))
        ej = "\nEJEMPLO DE FORMATO (de otro video; copia la estructura, no el contenido):\n" + json.dumps(
            {"reparto": [{"id": k, **v} for k, v in e.get("reparto", {}).items()], "tomas": e.get("tomas", [])[:3],
             "claves": e.get("claves", [])}, ensure_ascii=False)
    plan = ask_json(st, system=sysmsg + ej, prompt=json.dumps(datos, ensure_ascii=False), schema=SCHEMA_MIN,
                    effort="low", max_tokens=32000, model=settings.model_director, role="director_escenas")
    OK = {"piel": ["clara", "media", "morena", "oscura", "muy_oscura"], "pelo": PEINADOS,
          "colorPelo": ["negro", "castano", "rubio", "pelirrojo", "canoso", "morado"], "barba": ["no", "barba", "bigote", "candado"],
          "lentes": ["no", "normales", "sol"], "ropa": ROPAS}
    reparto = {}
    for r in plan.get("reparto", []) if isinstance(plan.get("reparto"), list) else []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        v = {}
        for k, val in r.items():
            if k in OK and val in OK[k]:
                v[k] = val
            elif k in ("colorRopa", "colorInterior", "colorPantalon", "gorra") and isinstance(val, str) and val.startswith("#"):
                v[k] = val
            elif k in ("altura", "complexion") and isinstance(val, (int, float)):
                v[k] = max(0.85, min(1.2, float(val)))
        reparto[str(r["id"])] = v
    # sin elenco fijo: cada personaje es el que inventó el director para esta historia; si una toma usa un id
    # que no está en el reparto, se le da un look por defecto (variado por la semilla) para que no falle.
    for x in plan.get("tomas", []) if isinstance(plan.get("tomas"), list) else []:
        for p_ in x.get("personajes", []) if isinstance(x, dict) else []:
            if isinstance(p_, dict) and p_.get("id") and str(p_["id"]) not in reparto:
                reparto[str(p_["id"])] = {}
    for i, (k, v) in enumerate(reparto.items()):
        v.setdefault("semilla", 11 + i * 7)
        v.update(ESTILO_TV)
    out = {"duracion": dur, "palabras": pal, "reparto": reparto, "tomas": plan.get("tomas", []),
           "claves": plan.get("claves", [])[:8], "subtitulos": True, "titulo": story.title, "seguir": True}
    return sanear(out, dur)


SFX_DIR = ROOT / "marca" / "eleven" / "sfx"


def eventos_sfx(plan: dict) -> list[tuple[float, str, float]]:
    """(tiempo, tipo, volumen) de efectos ligados a lo que pasa en pantalla."""
    ev = []
    for i, x in enumerate(plan["tomas"]):
        tr = x.get("transicion", "zoom")
        if i > 0:
            ev.append((x["t0"], {"destello": "impact", "planeta": "whoosh", "barrido": "swipe", "deslizar": "swipe", "corte": "click"}.get(tr, "whoosh"), 0.35))
        for s0 in x.get("sacudida") or []:
            ev.append((float(s0), "impact", 0.45))
        for c in x.get("tarjetas") or []:
            ev.append((float(c.get("at", x["t0"])), "pop", 0.3))
        for p in x.get("personajes") or []:
            if str(p.get("entra", "")).startswith("camina"):
                ev += [(x["t0"] + 0.1 + k * 0.32, "tick", 0.22) for k in range(4)]
            for r in p.get("reacciones") or []:
                ev.append((float(r["t"]), "shimmer" if r["tipo"] in ("idea", "corazon") else "pop", 0.3))
        if x.get("camara") == "cara":
            ev.append((x["t0"] + 0.2, "riser", 0.25))
    return sorted(e for e in ev if e[0] >= 0)


def mezclar_sfx(mix_in: Path, mix_out: Path, plan: dict) -> int:
    import random
    ev = [e for e in eventos_sfx(plan) if list(SFX_DIR.glob(f"{e[1]}_*.mp3"))][:80]
    if not ev:
        shutil.copy(mix_in, mix_out)
        return 0
    rng = random.Random(7)
    args, filt = ["ffmpeg", "-v", "error", "-y", "-i", str(mix_in)], []
    for i, (t, tipo, vol) in enumerate(ev, 1):
        f = rng.choice(sorted(SFX_DIR.glob(f"{tipo}_*.mp3")))
        args += ["-i", str(f)]
        ms = int(t * 1000)
        filt.append(f"[{i}:a]volume={vol},adelay=delays={ms}:all=1,apad[s{i}]")
    filt.append("[0:a]" + "".join(f"[s{i}]" for i in range(1, len(ev) + 1)) +
                f"amix=inputs={len(ev) + 1}:duration=first:normalize=0[out]")
    subprocess.run(args + ["-filter_complex", ";".join(filt), "-map", "[out]", "-b:a", "192k", str(mix_out)], check=True)
    return len(ev)


def available() -> bool:
    return (KIT / "node_modules" / "remotion").exists() and bool(shutil.which("npx") or Path("/opt/homebrew/bin/npx").exists())


def render(ctx: RunContext, settings: Settings) -> Path:
    if not available():
        raise RuntimeError("Falta instalar el kit: doble clic en scripts/_Instalar Remotion.command")
    import os as _os
    pk = ctx.run_dir / "plan_kit.json"
    if _os.getenv("REUSAR_PLAN") and pk.exists():      # re-render sin volver a dirigir: mismo plan, palabras al día
        plan = json.loads(pk.read_text(encoding="utf-8"))
        plan["palabras"] = _palabras(ctx)[0]
        log.info("Kit: reuso el plan existente (REUSAR_PLAN).")
    else:
        plan = plan_de(ctx, settings)
    slug = ctx.run_dir.name[:40]
    pub = KIT / "public" / "runs" / slug
    pub.mkdir(parents=True, exist_ok=True)
    mix = ctx.run_dir / "audio" / "mix.wav"
    try:
        n_sfx = mezclar_sfx(mix, pub / "mix.mp3", plan)
        log.info("Kit: %d efectos ligados a acciones (pasos, tarjetas, transiciones, reacciones).", n_sfx)
    except Exception as e:
        log.warning("Efectos por acción: %s", e)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mix), "-b:a", "192k", str(pub / "mix.mp3")], check=True)
    plan["audio"] = f"runs/{slug}/mix.mp3"
    (pub / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    (ctx.run_dir / "plan_kit.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    n_p = sum(1 for x in plan["tomas"] if x.get("personajes"))
    log.info("Kit: plan con %d tomas (%d con personajes), %d personajes en el reparto.", len(plan["tomas"]), n_p, len(plan["reparto"]))
    out = ctx.run_dir / "video.mp4"
    npx = shutil.which("npx") or "/opt/homebrew/bin/npx"
    props = json.dumps({"planFile": f"runs/{slug}/plan.json"})
    tmp = KIT / "out" / f"{slug}.mp4"
    tmp.parent.mkdir(exist_ok=True)
    for conc in ("3", "1"):
        r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Video", str(tmp), f"--props={props}",
                            f"--concurrency={conc}", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=3600)
        (ctx.run_dir / "kit_render.log").write_text((r.stdout or "")[-20000:] + "\n--- stderr ---\n" + (r.stderr or "")[-20000:])
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 100000:
            break
        log.warning("Remotion falló con concurrencia %s; reintento (ver kit_render.log).", conc)
    else:
        # respaldo: renderizar por partes y unirlas
        log.warning("Render por partes (respaldo)…")
        total = int(plan["duracion"] * 30)
        partes, ok = [], True
        for k in range(3):
            a, b = k * total // 3, (k + 1) * total // 3 - 1
            pf = KIT / "out" / f"{slug}_p{k}.mp4"
            r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Video", str(pf), f"--props={props}",
                                f"--frames={a}-{b}", "--concurrency=1", "--log=error"], cwd=KIT, capture_output=True, text=True, timeout=3600)
            ok = ok and r.returncode == 0 and pf.exists()
            partes.append(pf)
        if not ok:
            raise RuntimeError(f"Remotion falló: {(r.stderr or r.stdout)[-500:]}")
        lista = KIT / "out" / f"{slug}_lista.txt"
        lista.write_text("".join(f"file '{p_.name}'\n" for p_ in partes))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(tmp)], check=True, cwd=KIT / "out")
    shutil.move(str(tmp), str(out))
    # hoja de contacto (cada 4 s) para revisar rápido
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", "fps=1/4,scale=216:384,tile=8x3",
                        "-frames:v", "1", str(ctx.run_dir / "hoja_contacto.jpg")], check=True)
    except Exception:
        pass
    # portada (thumbnail) con el personaje y el título
    try:
        port = {"duracion": 1, "palabras": [], "reparto": plan["reparto"], "subtitulos": False, "seguir": False,
                "tomas": [{"t0": 0, "t1": 1, "fondo": {"tipo": "set"}, "transicion": "corte", "camara": "quieta", "companero": True,
                           "personajes": [{"id": next(iter(plan["reparto"]), "narrador"), "x": 560, "y": 1880, "escala": 1.6, "entra": "pop", "habla": False,
                                           "poses": [{"t": 0, "pose": "senala_arriba"}], "animo": "sorpresa"}],
                           "tarjetas": [{"at": 0, "texto": (plan.get("titulo") or "").split("|")[-1].strip()[:60] or "TRENDVERSO",
                                         "y": 330, "estilo": "gigante", "color": "#1d1220", "ancho": 980}]}]}
        (pub / "portada.json").write_text(json.dumps(port, ensure_ascii=False))
        subprocess.run([npx, "remotion", "still", "src/index.ts", "Video", str(ctx.run_dir / "portada.png"), "--frame=25",
                        f"--props={json.dumps({'planFile': f'runs/{slug}/portada.json'})}"], cwd=KIT, capture_output=True, timeout=600)
    except Exception as e:
        log.warning("Portada: %s", e)
    try:
        miniaturas(ctx, settings, plan, npx)
    except Exception as e:
        log.warning("Miniaturas: %s", e)
    try:
        from .lemo import watermark
        watermark(ctx, out)
    except Exception as e:
        log.warning("Marca de agua: %s", e)
    shutil.rmtree(pub, ignore_errors=True)
    return out


MINI_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["texto", "resaltar", "icono", "color", "poses", "posTexto", "estiloTexto", "colorResalte", "flecha", "circulo", "dividida"],
    "properties": {
        "posTexto": {"type": "string", "enum": ["arriba", "centro", "abajo"], "description": "dónde ponen el texto las portadas del nicho"},
        "estiloTexto": {"type": "string", "enum": ["borde", "caja"], "description": "borde = letras blancas con contorno negro; caja = letras negras sobre cajas de color"},
        "colorResalte": {"type": "string", "description": "color hex de la palabra resaltada (amarillo, rojo, verde… como en el nicho)"},
        "flecha": {"type": "boolean"}, "circulo": {"type": "boolean"},
        "dividida": {"type": "boolean", "description": "portada partida en dos (antes/después, versus)"},
        "texto": {"type": "string", "description": "2-6 palabras en MAYÚSCULAS, en 2-3 líneas separadas por |"},
        "resaltar": {"type": "array", "items": {"type": "string"}, "description": "1-2 palabras del texto en amarillo"},
        "icono": {"type": "string", "description": "1 emoji que resuma el tema"},
        "color": {"type": "string", "description": "color de fondo intenso en hex (#rrggbb)"},
        "poses": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["pose", "animo"],
                  "properties": {"pose": {"type": "string", "enum": ["senala_arriba", "sorpresa", "brazos_arriba", "celebra", "pensando",
                                                                     "facepalm", "mano_pecho", "cruzados", "encoge", "senala"]},
                                 "animo": {"type": "string", "enum": ["sorpresa", "feliz", "serio", "enojado", "triste", "picaro"]}}}},
    },
}


def miniaturas(ctx: RunContext, settings: Settings, plan: dict, npx: str) -> None:
    """Dos miniaturas por video (vertical 1080x1920 para Shorts/Reels/TikTok y horizontal 1280x720 para YouTube):
    fondo de explosión de color, texto enorme de 2-6 palabras y 1-2 personajes del reparto con cara expresiva."""
    import re as _re
    story = ctx.story
    titulo = (plan.get("titulo") or getattr(story, "title", "") or "")
    resumen = getattr(getattr(ctx, "pick", None), "trend", None)
    resumen = getattr(resumen, "summary", "") or ""
    forma = "; ".join(l for l in resumen.splitlines() if l.startswith(("Miniatura del nicho", "Nicho viral")))[:700]
    try:
        m = ask_json(settings, model=settings.model_scout, effort="low", role="miniatura",
                     system=(__import__("trendverso.agents.crew", fromlist=["ordenes"]).ordenes("Miniatura") + "Diseñas miniaturas de YouTube/Shorts para Trendverso. Texto corto que da curiosidad sin "
                             "mentir ni repetir el título entero: una cifra o palabra fuerte, 2-6 palabras en MAYÚSCULAS. "
                             "Tiene que ser VERDAD literal según el guion (nada que se pueda malinterpretar: si alguien solo audicionó, "
                             "no digas que lo fue). Nada de nombres de marcas como logo; sin comillas."),
                     prompt=f"Título: {titulo}\nGancho: {getattr(story, 'hook', '')}\nDevuelve texto, palabras a resaltar, "
                            "un emoji, un color de fondo intenso y la pose/ánimo de 2 personajes."
                            + (f"\nREPLICA LA FORMA de las portadas del nicho viral (posición del texto, estilo de letra, colores, "
                               f"flecha/círculo/división, número de palabras): {forma}" if forma else
                               "\nSin datos del nicho: texto arriba, estilo borde, resalte amarillo, sin flecha/círculo/división."),
                     schema=MINI_SCHEMA, max_tokens=1500)
    except Exception as e:
        log.warning("Miniatura: texto automático falló (%s); uso el título.", str(e)[:100])
        palabras = (titulo.split("|")[-1].split(":")[-1]).strip().upper().split()[:6]
        m = {"texto": " ".join(palabras[:3]) + "|" + " ".join(palabras[3:]), "resaltar": palabras[:1], "icono": "",
             "color": "#7c3aed", "poses": []}
    import os as _os
    fuente = titulo + " " + _os.getenv("TEMA_FIJO", "")
    serie = _re.search(r"camino a doomsday", fuente, _re.I)
    cap = _re.search(r"cap(?:ítulo|\.)?\s*(\d+)", fuente, _re.I) or _re.search(r"EP\.?\s*(\d+)", fuente)
    insignia = (f"Camino a Doomsday · Cap {cap.group(1)}" if serie and cap else "")
    ids = list((plan.get("reparto") or {}).keys())[:2]
    poses = m.get("poses") or []
    personajes = [{"look": plan["reparto"][k], **(poses[i] if i < len(poses) else {"pose": "sorpresa", "animo": "sorpresa"})}
                  for i, k in enumerate(ids)]
    if not personajes:   # animador libre: sin reparto del kit → dos personajes variados al azar (semilla por título)
        import random as _rnd
        g = _rnd.Random(titulo)
        looks = [{"piel": g.choice(["clara", "media", "morena"]), "pelo": g.choice(["corto", "rizos", "largo", "coleta", "afro"]),
                  "colorPelo": g.choice(["negro", "castano", "rubio"]), "ropa": g.choice(["camiseta", "sudadera", "chaqueta"]),
                  "colorRopa": g.choice(["#16a34a", "#0ea5e9", "#f97316", "#a855f7", "#e11d48"]), "semilla": g.randint(1, 99),
                  "contorno": 6, "ojosGrandes": True} for _ in range(2)]
        personajes = [{"look": l, **(poses[i] if i < len(poses) else {"pose": "sorpresa", "animo": "sorpresa"})}
                      for i, l in enumerate(looks)]
    color = m.get("color") if _re.fullmatch(r"#[0-9a-fA-F]{6}", str(m.get("color", ""))) else "#7c3aed"
    for ancho, alto, nombre in ((1080, 1920, "miniatura.png"),):   # regla: UNA miniatura por video (vertical)
        props = {"ancho": ancho, "alto": alto, "texto": m["texto"], "resaltar": m.get("resaltar", []), "insignia": insignia,
                 "color": color, "icono": m.get("icono", ""), "personajes": personajes}
        for k in ("estiloTexto", "flecha", "circulo", "dividida"):
            if k in m:
                props[k] = m[k]
        if _re.fullmatch(r"#[0-9a-fA-F]{6}", str(m.get("colorResalte", ""))):
            props["colorResalte"] = m["colorResalte"]
        props["posTexto"] = m.get("posTexto", "arriba")
        if plan.get("fondo"):
            props["fondo"] = plan["fondo"]
        elif props["posTexto"] != "arriba":   # con personajes del kit abajo, el texto va arriba para no taparlos
            props["posTexto"] = "arriba"
        pf = ctx.run_dir / f"{nombre}.props.json"
        pf.write_text(json.dumps(props, ensure_ascii=False))
        r = subprocess.run([npx, "remotion", "still", "src/index.ts", "Miniatura", str((ctx.run_dir / nombre).resolve()),
                            f"--props={pf.resolve()}"],
                           cwd=KIT, capture_output=True, text=True, timeout=600)
        if r.returncode:
            log.warning("Miniatura %s: %s", nombre, (r.stderr or r.stdout)[-300:])
    hechas = [n for n in ("miniatura.png",) if (ctx.run_dir / n).exists()]
    log.info("Miniatura (%d/1): %s · forma: texto %s, %s%s%s%s", len(hechas), m["texto"].replace("|", " "), m.get("posTexto", "arriba"),
             m.get("estiloTexto", "borde"), " +flecha" if m.get("flecha") else "", " +círculo" if m.get("circulo") else "", " +dividida" if m.get("dividida") else "")
