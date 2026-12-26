"""Catálogo curado de temas aleatorios por nicho y plataforma para Trendverso Studio.

Permite proponer o lanzar un tema alineado al nicho fijo de cada red sin gastar
tokens de LLM y evitando repetir títulos ya producidos o en cola.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from pathlib import Path
from typing import Any

NICHE_LABELS: dict[str, str] = {
    "facebook": "Finanzas · cifra en el tiempo + escena de riesgo · 60-70s",
    "youtube": "Cine con enseñanza · 2 partes de 60-70s",
    "instagram": "Comics y anime · Análisis con enseñanza · 60-70s",
    "tiktok": "Resumen / Tendencia · 60-90s",
    "satisfactorio": "My Marble World · satisfactorio en inglés, sin voz · 70-78s",
}

TEMPLATE_FILES: dict[str, str] = {
    "facebook": "3-facebook.txt",
    "youtube": "1-youtube.txt",
    "instagram": "2-instagram.txt",
}

TOPIC_BANK: dict[str, list[dict[str, str]]] = {
    "satisfactorio": [],   # la música libre se lee de trendverso/satisfactorio/biblioteca.py
    "facebook": [   # guía del autor, 23 dic 2026: cifra pequeña en el tiempo y escena de riesgo, alternadas
        {"style": "cifra", "title": "Si le quitas veinte pesos diarios al antojo, ¿cuánto juntas en un año?", "prompt": "Cuenta con 20 pesos por día: el año, cinco años sin interés y cinco años con una tasa de ejemplo. Giro: lo que pesa no es el antojo, es no decidirlo. ENSEÑANZA: elige un solo gasto pequeño y págate esa cantidad a ti primero.", "cierre": "¿Qué gasto pequeño cambiarías tú?"},
        {"style": "riesgo", "title": "Te escribe tu hijo desde un número nuevo y te pide dinero: ¿se lo mandas?", "prompt": "Don Ramón recibe el mensaje a la hora del almuerzo. La escena muestra la prisa, la excusa y la duda. Verifica cómo recomiendan las autoridades comprobar la identidad. ENSEÑANZA: llama al número de siempre antes de mandar un peso.", "cierre": "¿Tú qué le preguntarías?"},
        {"style": "cifra", "title": "Si pagas solo el mínimo de una tarjeta de diez mil pesos, ¿cuándo terminas?", "prompt": "Simula con código el pago mínimo con una tasa de ejemplo y compáralo con pagar una cantidad fija. Giro: el mínimo baja cuando baja la deuda, y por eso se alarga. ENSEÑANZA: paga siempre la misma cantidad, aunque el mínimo baje.", "cierre": "¿Tú pagas el mínimo o una cantidad fija?"},
        {"style": "riesgo", "title": "Te aprueban un préstamo en tres minutos por el celular: ¿lo aceptas?", "prompt": "Kelvin acaba de cobrar su primera quincena y le falta para la renta. Giro: la app pide acceso a sus contactos y el costo real aparece al final. Verifica qué revisar antes de aceptar. ENSEÑANZA: mira el total que devuelves y los permisos que pide, no la rapidez.", "cierre": "¿Tú le darías acceso a tus contactos?"},
        {"style": "cifra", "title": "Si abonas quinientos pesos extra a tu préstamo cada mes, ¿cuánto tiempo te quitas?", "prompt": "Calcula un préstamo de ejemplo con y sin abono extra. Giro: los primeros abonos valen más que los últimos. ENSEÑANZA: pide que el abono extra vaya al capital y guarda el comprobante.", "cierre": "¿Cuánto podrías abonar de más este mes?"},
        {"style": "riesgo", "title": "Te piden el código que te llegó por mensaje: ¿lo dices?", "prompt": "Doña Altagracia vende por internet y un «comprador» necesita un código para pagarle. Giro: el código no es para recibir dinero, es para entrar a su cuenta. ENSEÑANZA: ningún código que te llega a ti sirve para que otro te pague.", "cierre": "¿Te han pedido un código así?"},
        {"style": "cifra", "title": "Si guardas la mitad de cada aumento, ¿cómo estás en diez años?", "prompt": "Compara a dos personas con el mismo sueldo y los mismos aumentos: una sube sus gastos y la otra guarda la mitad. Giro: ninguna siente que vive peor. ENSEÑANZA: decide a dónde va el aumento antes de cobrarlo.", "cierre": "¿Qué hiciste con tu último aumento?"},
        {"style": "riesgo", "title": "Te suben el límite de la tarjeta sin que lo pidas: ¿es un premio?", "prompt": "Wendy recibe la noticia y va directo a la tienda. Giro: el límite no es dinero suyo, es deuda disponible. ENSEÑANZA: decide tu propio límite y pide que lo bajen si hace falta.", "cierre": "¿Lo aceptarías o lo bajarías?"},
        {"style": "cifra", "title": "Si tu dinero duerme diez años en la cuenta, ¿cuánto pierde sin que lo toques?", "prompt": "Calcula el poder de compra de 50.000 pesos con una inflación de ejemplo. Giro: el número no cambia, lo que cambia es lo que compra. No repitas el de la gaveta. ENSEÑANZA: separa lo que vas a usar pronto de lo que no tocarás en años.", "cierre": "¿Tienes dinero dormido?"},
        {"style": "riesgo", "title": "Te ofrecen juntar todas tus deudas en una cuota más baja: ¿firmas?", "prompt": "Don Rafael compara dos hojas en la mesa. Calcula con código una deuda de ejemplo con plazo corto y con plazo largo. Giro: paga menos al mes y más al final. ENSEÑANZA: pregunta el total a pagar, no solo la cuota.", "cierre": "¿Tú firmarías?"},
        {"style": "cifra", "title": "Si mandas remesas cada mes, ¿cuánto se queda por el camino en cinco años?", "prompt": "Suma comisión y diferencia de cambio de un envío mensual de ejemplo. Giro: la comisión que no ves está en el tipo de cambio. ENSEÑANZA: compara cuánto llega, no cuánto cobran por enviar.", "cierre": "¿Sabes cuánto llega de cada envío?"},
        {"style": "riesgo", "title": "Tu primo te promete duplicar tu dinero en un mes: ¿entras?", "prompt": "Yaneli ve que los primeros sí cobraron. Giro: a los primeros se les paga con el dinero de los que entran. Explica cómo reconocerlo y verifica una fuente oficial de alertas. ENSEÑANZA: si la ganancia depende de traer gente, aléjate.", "cierre": "¿Qué le dirías a tu primo?"},
        {"style": "cifra", "title": "Si juntas mil pesos por quincena, ¿en cuánto tiempo aguantas tres meses sin sueldo?", "prompt": "Calcula un fondo de emergencia para gastos de ejemplo. Giro: el primer mes de fondo ya evita la mayoría de los préstamos urgentes. ENSEÑANZA: empieza por cubrir un mes, no seis.", "cierre": "¿Cuántas semanas aguantarías hoy?"},
        {"style": "riesgo", "title": "Mandaste dinero a la persona equivocada: ¿qué haces en la primera hora?", "prompt": "Miguel se da cuenta al ver el comprobante. Muestra los pasos en orden. Verifica qué aconsejan los bancos y aclara que depende del banco y del país. ENSEÑANZA: confirma el nombre antes de tocar enviar.", "cierre": "¿Te ha pasado?"},
        {"style": "cifra", "title": "Si compras el celular a doce cuotas, ¿cuántas quincenas trabajas para pagarlo?", "prompt": "Convierte el precio total a quincenas con un sueldo de ejemplo. Giro: la cuota se ve pequeña porque nadie suma las otras. ENSEÑANZA: suma todas tus cuotas antes de aceptar una más.", "cierre": "¿Cuántas cuotas pagas ahora mismo?"},
        {"style": "riesgo", "title": "Cobraste tu primera quincena y todos te piden prestado: ¿por quién empiezas?", "prompt": "Luisito llega a su casa con el sobre. Giro: si no aparta lo suyo primero, el viernes está pidiendo él. ENSEÑANZA: aparta lo tuyo el mismo día que cobras.", "cierre": "¿Qué hiciste con tu primera quincena?"},
    ],
    "youtube": [
        {
            "title": "Thriller psicológico reciente en tendencia que atrapa desde el minuto uno",
            "prompt": "Busca UNA sola película o serie de thriller psicológico estrenada recientemente o en tendencia actual en streaming. Confirma en qué plataforma se ve en Latinoamérica, da la premisa SIN SPOILERS y usa el gancho «Esta película/serie te recomiendo verla: <NOMBRE>…». Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Serie de ciencia ficción actual mejor valorada para ver este fin de semana",
            "prompt": "Elige UNA sola serie de ciencia ficción reciente y muy comentada (con fuentes confirmadas en Rotten Tomatoes/IMDb y plataforma en Latinoamérica). Empieza con «Esta serie te recomiendo verla: <NOMBRE>…», cero spoilers. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Miniserie corta basada en hechos reales que se devora en una noche",
            "prompt": "Selecciona UNA miniserie reciente o tendencia actual basada en hechos reales, confirma plataforma en Latinoamérica y episodios/duración, sin revelar el desenlace. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Película de acción y suspenso que lidera el top de streaming esta semana",
            "prompt": "Elige UNA sola película de acción/suspenso actualmente en el top de Netflix, Prime Video, Max o Disney+ en Latinoamérica. Explica premisa y reparto confirmado sin spoilers. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Drama criminal o policial aclamado por la crítica que pocos han visto",
            "prompt": "Encuentra UNA serie o película criminal reciente con excelentes reseñas verificadas y confirma dónde verla en Latinoamérica. Sin spoilers del final. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Película de terror o misterio inteligente que está dando de qué hablar",
            "prompt": "Elige UNA película de terror o misterio reciente (sin clichés baratos ni spoilers) confirmando cartelera o plataforma en Latinoamérica. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Joya oculta reciente en Netflix, Prime Video o Max que merece más vistas",
            "prompt": "Selecciona UNA película o serie reciente muy bien calificada pero subestimada, con plataforma verificada en Latinoamérica y 3 razones concretas para verla. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Estreno reciente de cine o streaming con uno de los mejores giros iniciales del año",
            "prompt": "Elige UN estreno reciente en cines o streaming, cuenta únicamente el planteamiento inicial SIN SPOILERS y confirma dónde verla en Latinoamérica. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Serie de misterio y conspiración que vuelve a ser tendencia en redes",
            "prompt": "Selecciona UNA serie de misterio muy comentada en las últimas semanas, verifica plataforma oficial en Latinoamérica y presenta personajes sin spoilers. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
        {
            "title": "Docuserie impactante que todos comentan esta semana en streaming",
            "prompt": "Elige UNA docuserie real reciente en tendencia en streaming Latinoamérica, verifica datos oficiales y plataforma, y explica 3 motivos para verla sin arruinar sorpresas. Dedica la segunda mitad a lo que nos enseña la historia, con una lección concreta para la vida diaria.",
            "cierre": "¿La vas a ver? Déjalo en los comentarios",
        },
    ],
    "instagram": [
        {
            "title": "Batman: Año uno y el policía que decide no mirar a otro lado",
            "prompt": "Análisis con opinión propia de Batman #404-407 (1987, Frank Miller y David Mazzucchelli, DC). Tesis: hacer lo correcto sale caro cuando a tu alrededor nadie lo hace. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Cuándo te costó hacer lo correcto?",
        },
        {
            "title": "Green Lantern: por qué el miedo no se vence, se acompaña",
            "prompt": "Análisis con opinión propia de The Sinestro Corps War (2007, Geoff Johns, DC). Tesis: valiente no es quien no siente miedo, sino quien decide con él encima. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Qué hiciste con miedo y salió bien?",
        },
        {
            "title": "Kraven ganó, y por eso perdió",
            "prompt": "Análisis con opinión propia de Kraven's Last Hunt (1987, J. M. DeMatteis y Mike Zeck). Tesis: vencer a tu rival no arregla lo que te falta por dentro. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Qué meta te dejó vacío al cumplirla?",
        },
        {
            "title": "El Soldado del Invierno: pelear contra alguien sin dejar de quererlo",
            "prompt": "Análisis con opinión propia de The Winter Soldier (Captain America, 2005, Ed Brubaker). Tesis: a veces ayudar a un amigo es recordarle quién era. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿A qué amigo no soltarías?",
        },
        {
            "title": "El villano de Thor que hizo una pregunta difícil",
            "prompt": "Análisis con opinión propia de The God Butcher (Thor: God of Thunder, 2012-2013, Jason Aaron y Esad Ribić). Tesis: un buen villano nace de un dolor que cualquiera entiende. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Tenía algo de razón?",
        },
        {
            "title": "Daredevil: qué queda cuando te lo quitan todo",
            "prompt": "Análisis con opinión propia de Born Again (Daredevil #227-233, 1986, Frank Miller y David Mazzucchelli). Tesis: tocar fondo te quita también el miedo a perder. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Cómo te levantaste tú la última vez?",
        },
        {
            "title": "Silver Surfer: el precio de salvar a los tuyos",
            "prompt": "Análisis con opinión propia de Silver Surfer #1 (1968, Stan Lee y John Buscema). Tesis: un sacrificio pesa más cuando sigues vivo para extrañar lo que dejaste. Da dos o tres razones apoyadas en hechos verificados del cómic, con imágenes nuestras de una persona común ligada al lado cotidiano del personaje; no recuentes la trama escena por escena. Termina con una enseñanza concreta para la vida diaria.",
            "cierre": "¿Qué dejarías por salvar a los tuyos?",
        },
    ],
    "tiktok": [
        {
            "title": "Must-watch recent thriller movie or series you can stream this weekend (no spoilers)",
            "prompt": "Recommendation in ENGLISH of ONE trending thriller movie/series, confirming streaming availability, hook in first 2 seconds with the title, zero spoilers.",
            "cierre": "Would you watch this tonight? Drop it in the comments",
        },
        {
            "title": "Underrated sci-fi series everyone is suddenly talking about (no spoilers)",
            "prompt": "Recommendation in ENGLISH of ONE trending sci-fi series with verified facts and streaming platform, continuous narration.",
            "cierre": "Have you seen this one yet?",
        },
        {
            "title": "Compound interest vs. inflation: what $10,000 loses sitting in cash for 10 years",
            "prompt": "Short professional finance breakdown in English with verified historical inflation and index numbers.",
            "cierre": "Where are you parking your cash right now?",
        },
        {
            "title": "The Rule of 72 explained in 60 seconds with real numbers",
            "prompt": "Fast visual finance explainer in English comparing 8% investing vs. 30% credit card APR.",
            "cierre": "Did you already use the Rule of 72?",
        },
        {
            "title": "Crime miniseries based on a true story you can finish in one weekend",
            "prompt": "Recommendation in ENGLISH of ONE trending true-crime miniseries, verified platform and episode count, zero spoilers.",
            "cierre": "Adding this to your watchlist?",
        },
        {
            "title": "Action movie dominating streaming charts right now (worth the hype?)",
            "prompt": "Recommendation in ENGLISH of ONE trending action movie with verified cast/rating and zero spoilers.",
            "cierre": "Hit or skip? Tell us below",
        },
        {
            "title": "Index ETFs vs. high-fee bank funds: the silent 2% fee trap",
            "prompt": "Professional wealth breakdown in English showing long-term dollar impact of management fees.",
            "cierre": "Do you check expense ratios before buying?",
        },
        {
            "title": "Mind-bending mystery movie with a plot that hooks you immediately",
            "prompt": "Recommendation in ENGLISH of ONE trending mystery film, setup only, zero ending spoilers.",
            "cierre": "Guess the genre twist without spoiling!",
        },
    ],
}


def _normalize_text(text: str) -> str:
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9\s]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _existing_titles(root: Path, legacy_output: Path | None = None) -> set[str]:
    """Recopila títulos ya producidos o en cola para evitar repetir temas."""
    seen: set[str] = set()

    def _scan_output(base: Path | None) -> None:
        if not base or not base.exists():
            return
        for run in base.iterdir():
            if not run.is_dir():
                continue
            for fname in ("story.json", "debate.json"):
                fp = run / fname
                if not fp.exists():
                    continue
                try:
                    data = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                if isinstance(data, dict):
                    t = data.get("title") or data.get("topic") or ""
                    if t:
                        seen.add(_normalize_text(str(t)))
                    winner = data.get("juez", {}).get("winner") if isinstance(data.get("juez"), dict) else None
                    if winner and isinstance(data.get(winner), dict) and data[winner].get("title"):
                        seen.add(_normalize_text(str(data[winner]["title"])))

    _scan_output(root / "output")
    _scan_output(legacy_output)

    temas_dir = root / "logs" / "temas"
    if temas_dir.exists():
        for p in [*temas_dir.glob("*.txt"), *(temas_dir / "hechos").glob("*.txt")]:
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            m = re.search(r"TEMA FIJO:\s*(.+)", txt, re.I)
            if m:
                seen.add(_normalize_text(m.group(1)))

    seen.discard("")
    return seen


def pick_random_topic(
    platform: str,
    root: Path,
    exclude: str = "",
    legacy_output: Path | None = None,
) -> dict[str, Any]:
    """Selecciona un tema aleatorio alineado al nicho de `platform`, evitando repetidos."""
    plat = (platform or "facebook").strip().lower()
    if plat == "satisfactorio":   # ninguna melodía se repite: solo música sin usar y que no esté ya en la cola
        from trendverso.satisfactorio.biblioteca import musica_libre

        cola = " ".join(p.read_text(encoding="utf-8", errors="ignore").lower() for p in (root / "logs" / "temas").glob("*.txt"))
        libres = [m for m in musica_libre() if m["titulo"].lower() not in cola]
        m = next((x for x in libres if x["titulo"] != exclude), None) or (libres[0] if libres else None)
        titulo = m["titulo"] if m else "Falta música nueva"
        return {"ok": True, "platform": plat, "niche": NICHE_LABELS[plat], "style": "", "title": titulo, "cierre": "", "voice_mode": "default", "pool_size": len(libres), "available_count": len(libres),
                "prompt": "Un solo escenario, que nunca se ha usado, se va extendiendo con esta música hasta que se ve completo. Más complejo que el del video anterior." if m else "Agrega canciones de Flow Music en musica/satisfactorio: ninguna melodía se repite."}
    if plat not in TOPIC_BANK:
        plat = "facebook"

    bank = TOPIC_BANK[plat]
    existing = _existing_titles(root, legacy_output=legacy_output)
    excl_norm = _normalize_text(exclude)

    def _matches_any(title: str) -> bool:
        tn = _normalize_text(title)
        if not tn:
            return False
        if excl_norm and tn == excl_norm:
            return True
        for s in existing:
            if tn == s or (len(tn) > 16 and (tn in s or s in tn)):
                return True
        return False

    candidates = [item for item in bank if not _matches_any(item["title"])]
    if not candidates:
        candidates = [item for item in bank if _normalize_text(item["title"]) != excl_norm] or list(bank)

    picked = random.choice(candidates)
    style = picked.get("style", "")
    niche_label = NICHE_LABELS[plat]
    if plat == "facebook" and style in ("cifra", "riesgo"):
        niche_label = "Finanzas · Cifra en el tiempo · 60-70s" if style == "cifra" else "Finanzas · Escena de riesgo · 60-70s"
    return {
        "ok": True,
        "platform": plat,
        "niche": niche_label,
        "style": style,
        "title": picked["title"],
        "prompt": picked.get("prompt", ""),
        "cierre": picked.get("cierre", ""),
        "voice_mode": "normal" if plat == "youtube" else "default",
        "pool_size": len(bank),
        "available_count": len(candidates),
    }


def load_niche_template_text(root: Path, platform: str) -> str:
    """Lee la plantilla del nicho desde marca/plantillas_temas/ o logs/temas_plantillas/."""
    tpl_name = TEMPLATE_FILES.get((platform or "").strip().lower())
    if not tpl_name:
        return ""
    for base in (root / "marca" / "plantillas_temas", root / "logs" / "temas_plantillas"):
        p = base / tpl_name
        if p.exists():
            return p.read_text(encoding="utf-8", errors="ignore").strip()
    return ""
