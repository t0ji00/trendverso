"""Prepara el texto para que tu voz clonada lo pronuncie bien: números en palabras y nombres difíciles.

Solo afecta lo que se habla; los subtítulos conservan el texto original.
Puedes añadir pronunciaciones en marca/pronunciacion.txt (una por línea: Escrito = Como se dice).
"""
from __future__ import annotations

import re
from pathlib import Path

_U = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis "
      "diecisiete dieciocho diecinueve veinte veintiuno veintidós veintitrés veinticuatro veinticinco "
      "veintiséis veintisiete veintiocho veintinueve").split()
_T = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_H = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos",
      7: "setecientos", 8: "ochocientos", 9: "novecientos"}

DEFAULT = {
    # marcas y plataformas
    "Alofoke": "Alofoque", "TikTok": "Tik Tok", "YouTube": "Yutub", "IG": "Instagram", "X": "equis",
    "Facebook": "Feisbuk", "WhatsApp": "Guatsap", "Netflix": "Nétflix", "Disney": "Disni", "Marvel": "Márvel",
    "Google": "Gúgol", "Apple": "Ápol", "iPhone": "Ai fon", "Microsoft": "Máicrosoft", "Amazon": "Ámazon",
    "Spotify": "Espotifai", "PlayStation": "Pléisteishon", "Xbox": "Equis box", "Nintendo": "Nintendo",
    "OpenAI": "Open ei ai", "ChatGPT": "Chat ye pe te", "Hollywood": "Jólibud", "Broadway": "Brodguei",
    "Guinness": "Guines", "IMAX": "Áimax", "Wi-Fi": "Guaifai", "wifi": "guaifai",
    # anglicismos
    "tráiler": "tréiler", "trailer": "tréiler", "tráilers": "tréilers", "reality": "rialiti", "streaming": "estrímin",
    "influencer": "influénser", "influencers": "influénsers", "gamer": "guéimer", "gamers": "guéimers",
    "spoiler": "espóiler", "spoilers": "espóilers", "spin-off": "espín of", "remake": "riméik", "show": "chou",
    "live": "laiv", "online": "onláin", "fan": "fan", "fans": "fans", "hashtag": "jáshtag", "meme": "meme",
    "Star Wars": "Estar Guors", "Starfighter": "Estár fáiter", "Gosling": "Gósling",
    # símbolos y abreviaturas
    "%": " por ciento", "&": " y ", "vs.": "contra", "vs": "contra", "km": "kilómetros", "kg": "kilos",
    "EE. UU.": "Estados Unidos", "EE.UU.": "Estados Unidos", "EEUU": "Estados Unidos", "RD": "República Dominicana",
}
# Siglas que se leen como palabra (no se deletrean)
WORD_ACRONYMS = {"NASA", "ONU", "OTAN", "UNESCO", "UNICEF", "FIFA", "OVNI", "SIDA", "PIB", "ADN", "COVID", "LEGO",
                 "IMAX", "OPEP", "UEFA", "MLB", "NBA", "NFL"}
_LETTERS = {"A": "a", "B": "be", "C": "ce", "D": "de", "E": "e", "F": "efe", "G": "ge", "H": "ache", "I": "i",
            "J": "jota", "K": "ka", "L": "ele", "M": "eme", "N": "ene", "Ñ": "eñe", "O": "o", "P": "pe", "Q": "cu",
            "R": "erre", "S": "ese", "T": "te", "U": "u", "V": "uve", "W": "doble uve", "X": "equis", "Y": "ye", "Z": "zeta"}
_SPELL_SPECIAL = {"NBA": "ene be a", "NFL": "ene efe ele", "MLB": "eme ele be", "ADN": "a de ene", "PIB": "pe i be"}


ORD = {1: "primero", 2: "segundo", 3: "tercero", 4: "cuarto", 5: "quinto", 6: "sexto", 7: "séptimo",
       8: "octavo", 9: "noveno", 10: "décimo"}


def _small(n: int) -> str:
    if n < 30:
        return _U[n]
    if n < 100:
        t, u = divmod(n, 10)
        return _T[t] + (f" y {_U[u]}" if u else "")
    if n == 100:
        return "cien"
    h, r = divmod(n, 100)
    return _H[h] + (f" {_small(r)}" if r else "")


def _un(w: str) -> str:
    return "veintiún" if w == "veintiuno" else (w.removesuffix("uno") + "un" if w.endswith("uno") else w)


def number_words(n: int) -> str:
    if n < 1000:
        return _small(n)
    if n < 1_000_000:
        k, r = divmod(n, 1000)
        head = "mil" if k == 1 else f"{_un(_small(k))} mil"
        return head + (f" {_small(r)}" if r else "")
    m, r = divmod(n, 1_000_000)
    head = "un millón" if m == 1 else f"{_un(number_words(m))} millones"
    return head + (f" {number_words(r)}" if r else "")


_NO_SUST = {"de", "del", "y", "o", "u", "e", "por", "en", "a", "al", "que", "con", "para", "sin", "entre", "millón", "coma", "punto", "más", "menos", "es", "son", "fue", "era", "solo", "sólo"}
_MASC_A = {"día", "días", "mapa", "mapas", "problema", "problemas", "programa", "programas", "sistema", "sistemas", "planeta",
           "planetas", "idioma", "idiomas", "tema", "temas", "clima", "dilema", "drama", "esquema", "poema", "pijama", "sofá", "dálmata", "dálmatas", "atleta", "atletas", "mil", "millones"}


_FEM = {"vez", "veces", "noche", "noches", "mujer", "mujeres", "imagen", "imágenes", "parte", "partes", "gente", "muerte",
        "suerte", "llave", "llaves", "nube", "nubes", "red", "redes", "ley", "leyes", "piel", "flor", "flores", "luz", "luces",
        "voz", "voces", "foto", "fotos", "mano", "manos", "moto", "motos", "fuente", "fuentes", "clase", "clases", "calle",
        "calles", "carne", "leche", "sal", "miel", "nieve", "torre", "torres", "base", "bases", "frase", "frases", "serie", "series"}


def _apocope(t: str) -> str:
    """Delante de un sustantivo: uno -> un (veintiún, treinta y un, ciento un…); ante femenino -> una (veintiuna)."""
    def rep(m):
        num, nxt = m.group(1), m.group(2)
        w = nxt.lower()
        if re.search(r"(?:n[úu]mero|turno|puesto|nivel|lugar|el|la)\s+$", t[:m.start()], re.I):   # 15 dic: «el número uno cobra» no es «una cobra»
            return m.group(0)
        if w in _NO_SUST:
            return m.group(0)
        fem = w in _FEM or (w.endswith("a") or w.endswith("as") or w.endswith("ción") or w.endswith("ciones") or w.endswith("dad")
               or w.endswith("dades")) and w not in _MASC_A
        if fem:
            base = num[:-1] + "a"                       # uno -> una, veintiuno -> veintiuna
        else:
            base = "veintiún" if num.lower() == "veintiuno" else num[:-1]   # uno -> un
        if num[0].isupper():
            base = base[0].upper() + base[1:]
        return f"{base} {nxt}"
    return re.sub(r"\b((?:[Vv]eintiuno|[Uu]no))\s+([a-záéíóúñA-ZÁÉÍÓÚÑ]+)\b", rep, t)


def _load_custom() -> dict[str, str]:
    from .config import ROOT
    p = Path(ROOT) / "marca" / "pronunciacion.txt"
    out = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                a, b = line.split("=", 1)
                out[a.strip()] = b.strip()
    return out


def _spoken(text: str) -> str:
    t = text
    # dinero: $5, US$ 20, 5 dólares
    t = re.sub(r"(?:US)?\$\s?(\d[\d.,]*)(\s?(?:millones|mil))?", lambda m: f"{m.group(1)}{m.group(2) or ''}{' de' if m.group(2) and 'millones' in m.group(2) else ''} dólares", t)
    # horas: 3:40 -> tres y cuarenta
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: f"{number_words(int(m.group(1)))}" +
               (f" y {number_words(int(m.group(2)))}" if int(m.group(2)) else " en punto"), t)
    # ordinales y décadas: 1º, 2ª, los 80s / años 80
    t = re.sub(r"\b(\d{1,2})[ºo°]\b", lambda m: ORD.get(int(m.group(1)), m.group(1)), t)
    t = re.sub(r"\b(\d{1,2})[ªa]\b", lambda m: ORD.get(int(m.group(1)), m.group(1))[:-1] + "a", t)
    t = re.sub(r"\b(?:los )?(?:19)?([2-9]0)s\b", lambda m: f"los {number_words(int(m.group(1)))}", t)
    t = t.replace("+", " más ").replace("#", " número ")
    # 328,000,000 / 328.000.000 -> 328000000
    t = re.sub(r"\b\d{1,3}(?:[.,]\d{3})+\b", lambda m: re.sub(r"[.,]", "", m.group()), t)
    # 328M -> 328 millones ; 3.5M -> 3.5 millones
    t = re.sub(r"\b(\d+(?:[.,]\d+)?)\s?M\b", r"\1 millones", t)
    # 3.5 millones -> tres millones y medio
    t = re.sub(r"\b(\d+)[.,]5 millones", lambda m: f"{number_words(int(m.group(1)))} millones y medio", t)
    # decimales restantes: 2.7 -> dos coma siete
    t = re.sub(r"\b(\d+)[.,](\d+)\b", lambda m: f"{number_words(int(m.group(1)))} coma {number_words(int(m.group(2)))}", t)
    t = re.sub(r"\b\d+\b", lambda m: number_words(int(m.group())) if len(m.group()) <= 12 else m.group(), t)
    t = _apocope(t)   # "veintiuno días" -> "veintiún días", "treinta y uno años" -> "treinta y un años", "veintiuno toneladas" -> "veintiuna"
    words = {**DEFAULT, **_load_custom()}
    _hold = []

    def _ph(val):                                                      # protege lo ya convertido
        _hold.append(val)
        return f"QQDIC{len(_hold) - 1}QQ"
    for a, b in sorted(words.items(), key=lambda kv: -len(kv[0])):     # primero las frases largas ("Star Wars")
        b = _ph(b)
        if not re.fullmatch(r"[\w-]+(?: [\w-]+)*", a):                 # símbolos o abreviaturas con punto
            t = t.replace(a, b)
        elif a.isupper() and len(a) <= 2:                              # siglas cortas: solo como palabra suelta
            t = re.sub(rf"(?<![\w]){re.escape(a)}(?![\w])", b, t)
        else:
            t = re.sub(rf"(?<![\w]){re.escape(a)}(?![\w])", b, t)

    t = re.sub(r"QQDIC(\d+)QQ", lambda m: _hold[int(m.group(1))], t)
    # siglas restantes: se deletrean salvo las que se leen como palabra
    def _acr(m):
        w = m.group()
        if w in _SPELL_SPECIAL:
            return _SPELL_SPECIAL[w]
        if w in WORD_ACRONYMS:
            return w.capitalize()
        return " ".join(_LETTERS.get(c, c) for c in w)
    t = re.sub(r"(?<![\w])[A-ZÑ]{2,5}(?![\w])", _acr, t)
    t = t.replace("…", ", ").replace("...", ", ")
    return re.sub(r"\s+", " ", t).strip()


def spoken(text: str) -> str:
    """Como _spoken, pero respeta los tramos [[en:...]] (se dicen en inglés tal cual)."""
    keep = []
    custom = _load_custom()
    def hold(m):
        if m.group(0) in custom:                    # p. ej. «[[en:VRAM]] = vi ram» en pronunciacion.txt: se dice en español
            return " " + custom[m.group(0)] + " "
        keep.append(m.group(0))
        return f" QQEN{len(keep) - 1}QQ "
    t = _spoken(re.sub(r"\[\[en:.*?\]\]", hold, text))
    t = re.sub(r"\s*QQEN(\d+)QQ\s*", lambda m: " " + keep[int(m.group(1))] + " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return re.sub(r"\s+([,.;:?!])", r"\1", t)
