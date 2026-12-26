"""Generador de ideas originales por red (22 dic 2026, el autor: «necesito más variedad»).

El botón «Tema random» sorteaba de una lista fija (random_topics.TOPIC_BANK) que se agota. Aquí un agente (rol
`generador_ideas`) inventa ideas nuevas dentro del nicho de cada red. La variedad no depende del modelo: antes de
preguntar se sortea una combinación distinta de SUBTEMA × FORMATO para cada idea, y después se descarta en código lo que
se parezca a lo ya hecho, lo que está en cola, lo ya propuesto y lo que el autor descartó.

Las ideas quedan en logs/ideas/<red>.json con estado nueva | usada | descartada.
"""

from __future__ import annotations

import json
import random
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from studio.random_topics import NICHE_LABELS, TOPIC_BANK, _normalize_text

REDES = ("facebook", "youtube", "instagram")
_IO = threading.RLock()
_GENERANDO = {r: threading.Lock() for r in REDES}

FORMATOS: dict[str, list[str]] = {
    "facebook": [
        "cifra pequeña en el tiempo: «Si <acción pequeña> con <monto redondo>, ¿qué pasa en <plazo>?»",
        "cuenta al revés: ¿cuánto falta para llegar a una meta redonda poniendo un monto pequeño?",
        "dos personas ponen el mismo dinero en momentos distintos y terminan muy diferente",
        "una deuda pequeña que crece mientras nadie la mira",
        "escena de riesgo: suena el teléfono y hay que decidir en segundos",
        "escena de riesgo: llega un mensaje con un enlace",
        "escena de riesgo: alguien te pone un papel delante para que firmes",
        "escena de riesgo: una oferta que parece un favor",
        "la primera quincena de un joven y su primera decisión",
        "un familiar te pide dinero y tienes que contestar ya",
    ],
    "youtube": [
        "estreno de las últimas semanas en cine",
        "estreno de las últimas semanas en streaming",
        "título que volvió a sonar por una secuela, un premio o una noticia",
        "joya poco vista con muy buena crítica",
        "miniserie que se termina en una noche",
        "película de otro país que no sea Estados Unidos",
        "basada en hechos reales",
        "ciencia ficción con una premisa rara",
        "suspenso en un solo lugar",
        "terror inteligente",
        "comedia negra o sátira",
        "animación para adultos o para toda la familia",
        "drama familiar con un secreto",
        "atracos, estafas o crimen",
        "clásico moderno que mucha gente aún no ha visto",
        "aventura o supervivencia",
    ],
    "instagram": [
        "por qué este sacrificio duele tanto",
        "la decisión que cambia cómo ves al villano",
        "lo que este héroe entendió al perder",
        "por qué ganar aquí se siente como perder",
        "la escena sin golpes que pesa más que la pelea",
        "qué dice de nosotros este personaje",
        "el error humano detrás del héroe",
        "por qué esta amistad convence",
        "lo que un padre reconoce en esta historia",
        "por qué rendirse era lo lógico y no lo hizo",
        "la idea de culpa que mueve al personaje",
        "cómo los autores logran que te importe",
        "por qué el villano cree tener razón",
        "lo que esta historia enseña sobre soltar",
    ],
}

SUBTEMAS: dict[str, list[tuple[str, str]]] = {
    "facebook": [
        ("cifra", "ahorro mensual"), ("cifra", "interés compuesto"), ("cifra", "inflación y dinero guardado"), ("cifra", "pago mínimo de la tarjeta"),
        ("cifra", "préstamo personal y abonos extra"), ("cifra", "fondo de emergencia"), ("cifra", "gastos pequeños de cada día"), ("cifra", "comisión de las remesas"),
        ("cifra", "presupuesto de la quincena"), ("cifra", "cuotas y compras a plazos"),
        ("riesgo", "llamada falsa del banco"), ("riesgo", "mensaje con enlace o código"), ("riesgo", "servir de garante"), ("riesgo", "préstamo rápido por el celular"),
        ("riesgo", "oferta de consolidar deudas"), ("riesgo", "inversión que promete demasiado"), ("riesgo", "aumento del límite de la tarjeta"), ("riesgo", "remesa enviada a la persona equivocada"),
        ("riesgo", "un familiar que pide prestado"), ("riesgo", "compra con la primera quincena"),
    ],
    "youtube": [("", s) for s in (
        "Netflix", "Prime Video", "Max", "Disney+", "Apple TV", "cartelera de cine", "cualquier plataforma, película",
        "cualquier plataforma, serie", "título de América Latina o España", "título de Asia", "título de Europa")],
    "instagram": [("marvel", s) for s in (
        "villanos", "héroes poco conocidos", "Vengadores", "X-Men y mutantes", "4 Fantásticos", "seres cósmicos", "magia y hechicería",
        "Spider-Man y la calle", "Iron Man y sus caídas", "Capitán América y sus compañeros", "Wakanda y reinos", "eventos de los cómics",
        "Asgard y los dioses", "Guardianes de la Galaxia", "antihéroes", "equipos menos conocidos", "Batman y su familia", "Superman", "Wonder Woman", "Flash y el legado", "Green Lantern y el miedo", "cómics independientes", "Hulk y Bruce Banner", "Daredevil y los héroes de barrio")]
    + [("anime", s) for s in (      # 25 dic 2026 (el autor): «también agreguemos anime»; una de cada tres ideas de Comics
        "anime de aventura y acción muy conocido", "anime de deportes", "anime de fantasía o magia", "anime de ciencia ficción", "anime psicológico o de suspenso", "anime de la vida diaria",
        "película de anime", "clásico del anime que marcó a una generación", "anime de los últimos años", "rivales y mentores del anime", "villanos del anime", "familia y amistad en el anime", "manga con una idea fuerte")],
}

REGLAS: dict[str, str] = {
    "facebook": (
        (Path(__file__).resolve().parent.parent / "marca" / "guia_finanzas.md").read_text(encoding="utf-8").strip()
        + "\nPara cada idea: `title` es el gancho, tal como lo diría la voz. En `prompt` pon el tipo (A o B), el giro, las cuentas que hay que calcular con código o lo que hay que verificar, y la "
        "ENSEÑANZA en una frase. En `cierre`, la pregunta para comentar."),
    "youtube": (
        "NICHO: UNA sola película o serie por video y LO QUE NOS ENSEÑA, SIN SPOILERS: el dilema del protagonista y una lección concreta para la vida diaria (ponla en `prompt`). Cada idea es un título REAL y concreto (campo `obra` con el nombre "
        "exacto en español latino), nunca una categoría. Comprueba con WebSearch que existe, su año y dónde se ve en Latinoamérica; si la "
        "plataforma no está confirmada, dilo en `prompt`. El título del video empieza con «Resumen de película: <NOMBRE>» o "
        "«Resumen de serie: <NOMBRE>» y añade el dilema o la enseñanza, sin revelar giros ni el final. Se hace en DOS videos cortos: la parte 1 llega hasta la decisión difícil y termina en un problema incompleto que deja una duda, y la parte 2 la responde y explica qué nos enseña; elige obras con un dilema que aguante los dos."),
    "instagram": (
        "NICHO: análisis de cómics de Marvel, DC y otras editoriales (alterna), con comentario propio. También entran ANIME y MANGA (cuando el subtema lo diga, la idea es de anime o manga, nunca de cómic). Cada idea defiende UNA tesis sobre un cómic, anime o manga publicado y concreto: por qué emociona, qué decisión lo "
        "sostiene o qué dice de nosotros. Pon en `prompt` la serie, el número (en anime o manga: el arco, tomo o capítulo) y los autores (compruébalos con WebSearch), la tesis, dos o tres razones la enseñanza que deja para la vida diaria y una metáfora visual cuyo protagonista sea una persona común ligada al lado cotidiano del personaje (oficio, edad o ambiente), con dos objetos normales de ese mundo; nunca un oficio o lugar sin relación. "
        "PROHIBIDO: recontar la trama escena por escena, noticias, teorías, «¿qué pasaría si…?», rankings, versus, perfiles de poder, costos y datos editoriales. "
        "En anime, el título nombra la obra o al protagonista y no revela el final ni muertes de una obra que siga saliendo; nada de copiar su estilo de dibujo, peinados, uniformes ni símbolos. El título plantea la idea en palabras que entiende quien no lee cómics ni ve anime, como se lo contarías a un amigo; nunca coletillas como «el cómo importa»."),
}

SCHEMA: dict[str, Any] = {
    "type": "object", "required": ["ideas"],
    "properties": {"ideas": {"type": "array", "items": {
        "type": "object", "required": ["combo", "title", "prompt", "cierre", "por_que"],
        "properties": {
            "combo": {"type": "integer", "description": "número de la combinación que cumple"},
            "title": {"type": "string", "description": "título del video, máximo 95 caracteres"},
            "prompt": {"type": "string", "description": "2-3 frases para el Investigador: ángulo, giro y qué debe verificar"},
            "cierre": {"type": "string", "description": "pregunta corta que abre conversación entre la gente: pide una experiencia, un consejo para otro o una postura con su porqué; nunca de sí o no a secas ni datos privados"},
            "por_que": {"type": "string", "description": "por qué alguien se detendría a verlo, máximo 15 palabras"},
            "obra": {"type": "string", "description": "solo YouTube: nombre exacto de la película o serie"},
        }}}},
}

_VACIAS = set("a al ante con contra de del desde el en entre es esta este la las lo los mas me mi no o para pero por que se si sin son su "
              "sus te tu tus un una uno unos unas y ya como cuando cuanto qué cual resumen pelicula serie marvel anime manga gta 6 the of".split())


def _palabras(t: str) -> set[str]:
    return {w[:6] for w in _normalize_text(t).split() if w not in _VACIAS and len(w) > 2}


def parecidos(a: str, b: str) -> bool:
    """¿Dos títulos cuentan prácticamente lo mismo? Compara palabras con contenido, no la redacción exacta."""
    x, y = _palabras(a), _palabras(b)
    if not x or not y:
        return False
    comun = len(x & y)
    return comun >= 2 and (comun / len(x | y) >= 0.45 or comun / min(len(x), len(y)) >= 0.75)


def _archivo(root: Path, red: str) -> Path:
    return root / "logs" / "ideas" / f"{red}.json"


def _leer(root: Path, red: str) -> list[dict[str, Any]]:
    try:
        d = json.loads(_archivo(root, red).read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except Exception:
        return []


def _guardar(root: Path, red: str, ideas: list[dict[str, Any]]) -> None:
    f = _archivo(root, red)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(ideas, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def ideas_nuevas(root: Path, red: str) -> list[dict[str, Any]]:
    with _IO:
        return [i for i in reversed(_leer(root, red)) if i.get("estado") == "nueva"]


def cambiar_estado(root: Path, red: str, idea_id: str, estado: str) -> bool:
    with _IO:
        ideas = _leer(root, red)
        hit = next((i for i in ideas if i.get("id") == idea_id), None)
        if not hit:
            return False
        hit["estado"] = estado
        _guardar(root, red, ideas)
        return True


def marcar_usada(root: Path, red: str, titulo: str) -> None:
    """Al encolar o producir un tema, su idea deja de ofrecerse."""
    if red not in REDES:
        return
    with _IO:
        ideas = _leer(root, red)
        t = _normalize_text(titulo)
        tocadas = [i for i in ideas if i.get("estado") == "nueva" and _normalize_text(i.get("title", "")) == t]
        for i in tocadas:
            i["estado"] = "usada"
        if tocadas:
            _guardar(root, red, ideas)


def titulos_previos(root: Path, red: str, legacy_output: Path | None = None) -> list[str]:
    """Lo ya hecho, en cola o propuesto, de lo más nuevo a lo más viejo."""
    filas: list[tuple[float, str]] = []
    for base in (root / "output", legacy_output):
        if not base or not base.exists():
            continue
        for run in base.iterdir():
            f = run / "story.json"
            if not f.is_file():
                continue
            try:
                pf = run / "plataforma.txt"
                if pf.is_file() and pf.read_text(encoding="utf-8").strip().lower() != red:
                    continue
                t = str(json.loads(f.read_text(encoding="utf-8", errors="ignore")).get("title") or "")
                if t:
                    filas.append((f.stat().st_mtime, t))
            except Exception:
                continue
    temas = root / "logs" / "temas"
    for carpeta in (temas, temas / "hechos"):
        for f in carpeta.glob("*.txt") if carpeta.exists() else []:
            try:
                txt = f.read_text(encoding="utf-8", errors="ignore")
                m = re.search(r"TEMA FIJO:\s*(.+)", txt, re.I)
                if m and f"[{red.upper()}]" in txt.upper():
                    filas.append((f.stat().st_mtime, m.group(1).strip().rstrip(".")))
            except Exception:
                continue
    propuestas = [str(i.get("title") or "") for i in reversed(_leer(root, red))]
    vistos: set[str] = set()
    salida = []
    for t in propuestas[:60] + [t for _, t in sorted(filas, reverse=True)]:
        k = _normalize_text(t)
        if k and k not in vistos:
            vistos.add(k)
            salida.append(t)
    return salida


def combinaciones(root: Path, red: str, n: int) -> list[dict[str, str]]:
    """Sortea n parejas subtema × formato sin repetir, evitando los usados en las últimas ideas."""
    recientes = _leer(root, red)[-16:]
    sub_rec = {i.get("subtema") for i in recientes}
    for_rec = {i.get("formato") for i in recientes[-8:]}

    def _mezcla(lista: list, usados: set, clave=lambda x: x) -> list:
        frescos = [x for x in lista if clave(x) not in usados]
        viejos = [x for x in lista if clave(x) in usados]
        random.shuffle(frescos)
        random.shuffle(viejos)
        return frescos + viejos

    grupos: dict[str, list[tuple[str, str]]] = {}
    for s in _mezcla(SUBTEMAS[red], sub_rec, lambda x: x[1]):
        grupos.setdefault(s[0], []).append(s)
    subs: list[tuple[str, str]] = []
    nombres = list(grupos)
    random.shuffle(nombres)
    if red == "instagram":
        nombres = ["marvel", "anime", "marvel"]      # dos de cómics por cada una de anime
    while len(subs) < n:  # alterna estilos: cifra/riesgo
        for g in nombres:
            lote = grupos[g]
            subs.append(lote[len([x for x in subs if x[0] == g]) % len(lote)])
    forms = _mezcla(FORMATOS[red], for_rec)
    if red == "facebook":   # guía de finanzas: cada formato va con su tipo de idea
        def tipo(f: str) -> str:
            return "riesgo" if re.search("riesgo|quincena|familiar", f) else "cifra"
        por = {t: [f for f in forms if tipo(f) == t] for t in ("cifra", "riesgo")}
        out, van = [], {"cifra": 0, "riesgo": 0}
        for est, sub in subs[:n]:
            out.append({"style": est, "subtema": sub, "formato": por[est][van[est] % len(por[est])]}); van[est] += 1
        return out
    return [{"style": subs[i][0], "subtema": subs[i][1], "formato": forms[i % len(forms)]} for i in range(n)]


def generar_ideas(root: Path, red: str, n: int = 8, inspiracion: str = "", legacy_output: Path | None = None) -> dict[str, Any]:
    """Pide n ideas al agente, filtra repetidas y guarda las que quedan. Devuelve las nuevas de esta tanda."""
    from trendverso.config import load_settings
    from trendverso.llm import ask_json

    if red not in REDES:
        raise ValueError("El generador funciona para Facebook, YouTube e Instagram.")
    n = max(3, min(int(n), 12))
    if not _GENERANDO[red].acquire(blocking=False):
        raise RuntimeError("Ya se están generando ideas para esa red; espera a que terminen.")
    try:
        previos = titulos_previos(root, red, legacy_output)
        combos = combinaciones(root, red, n)
        lista = "\n".join(f"{k}. {c['subtema']} — formato: {c['formato']}" for k, c in enumerate(combos, 1))
        ganadores = ""
        gf = root / "marca" / "formatos_ganadores.md"
        if gf.is_file():
            ganadores = "\n\nLo que mejor ha funcionado en el canal (aprende del gancho, no copies el tema):\n" + gf.read_text(encoding="utf-8")[:1500]
        extra = f"\n\nEl autor quiere que esta tanda vaya por aquí: «{inspiracion.strip()[:400]}». Úsalo como dirección en todas, sin salir del nicho." if inspiracion.strip() else ""
        data = ask_json(
            load_settings(), role="generador_ideas", model="claude-sonnet-5-6", effort="medium", max_tokens=8000,
            tools="" if red == "facebook" else "WebSearch",
            schema=SCHEMA,
            system=(
                "Eres el Generador de ideas de Trendverso, un canal de videos cortos animados en español latino neutro. Propones ideas ORIGINALES: "
                "una situación, pregunta o giro concreto que alguien le contaría a un amigo, no el nombre de un tema.\n"
                + REGLAS[red] +
                "\nORIGINALIDAD: nada de lo obvio que ya hizo todo el mundo. Cambia el protagonista, el lugar, la escala o el punto de vista. Dos ideas de la "
                "tanda no pueden empezar igual ni usar la misma estructura de título. No uses superlativos vacíos («impactante», «increíble», «nadie te cuenta»)."
                "\nGANCHO CON APRENDIZAJE (obligatorio): el título ya deja ver qué se aprende, unido a una situación concreta y con tensión; escribe también en `prompt` la primera frase del video (máximo 16 palabras), que lleva ese aprendizaje. Nada de refranes genéricos ni «hoy vas a aprender»."
                "\nVERDAD: no inventes cifras, estudios ni hechos. Si la idea necesita un dato que no comprobaste, no lo pongas en el título: pide en `prompt` que el "
                "Investigador lo busque. La idea tiene que poder animarse con dibujos nuestros, sin logos ni caras reales."
                + ("" if red == "facebook" else "\nHaz como máximo 6 búsquedas y entrega.")),
            prompt=(
                f"Hoy es {datetime.now():%d/%m/%Y}. Escribe {n} ideas, una por cada combinación (indica su número en `combo`). Si una combinación no da para una buena "
                f"idea, estírala, pero respeta el subtema:\n{lista}{extra}\n\nYA HECHO O YA PROPUESTO (no lo repitas ni con otras palabras):\n- "
                + "\n- ".join(previos[:90] or ["(nada todavía)"]) + ganadores),
        )
        aceptadas: list[dict[str, Any]] = []
        repetidas = 0
        for it in data.get("ideas") or []:
            titulo = re.sub(r"\s+", " ", str(it.get("title") or "")).strip().rstrip(".")
            obra = str(it.get("obra") or "").strip()
            if not titulo:
                continue
            if red == "youtube":
                on = _normalize_text(obra)
                hechos = [_normalize_text(t) for t in previos + [a["title"] for a in aceptadas]]
                if not on or on not in _normalize_text(titulo) or any(re.search(rf"\b{re.escape(on)}\b", t) for t in hechos):
                    repetidas += 1
                    continue
            elif any(parecidos(titulo, t) for t in previos + [a["title"] for a in aceptadas]):
                repetidas += 1
                continue
            k = it.get("combo")
            c = combos[k - 1] if isinstance(k, int) and 1 <= k <= len(combos) else {"style": "", "subtema": "", "formato": ""}
            aceptadas.append({
                "id": uuid.uuid4().hex[:10], "platform": red, "title": titulo, "prompt": str(it.get("prompt") or "").strip(),
                "cierre": str(it.get("cierre") or "").strip(), "por_que": str(it.get("por_que") or "").strip(), "obra": obra,
                **c, "estado": "nueva", "creada": datetime.now().isoformat(timespec="seconds"),
                "voice_mode": "normal" if red == "youtube" else "default",
            })
        with _IO:
            _guardar(root, red, (_leer(root, red) + aceptadas)[-400:])
        return {"ok": True, "platform": red, "ideas": aceptadas, "repetidas": repetidas, "pendientes": len(ideas_nuevas(root, red))}
    finally:
        _GENERANDO[red].release()


def tema_random(root: Path, red: str, exclude: str = "", legacy_output: Path | None = None) -> dict[str, Any] | None:
    """Para «Tema random»: primero una idea generada sin usar. None si no hay (entonces se usa la lista fija)."""
    if red not in REDES:
        return None
    ex = _normalize_text(exclude)
    nuevas = ideas_nuevas(root, red)
    libres = [i for i in nuevas if _normalize_text(i["title"]) != ex]
    if not libres:
        return None
    i = random.choice(libres)
    return {"ok": True, "platform": red, "niche": f"{NICHE_LABELS[red]} · idea original", "style": i.get("style", ""), "title": i["title"],
            "prompt": i["prompt"], "cierre": i["cierre"], "voice_mode": i["voice_mode"],
            "pool_size": len(nuevas) + len(TOPIC_BANK[red]), "available_count": len(nuevas)}
