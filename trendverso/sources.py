"""Fuentes extra de tendencias, sin claves de API.

- X (Twitter): getdaytrends.com y trends24.in publican las tendencias de X por país (se usa la que responda).
- Google Noticias: portada en español por país (RSS).
- Wikipedia en español: artículos más vistos de ayer (API pública de Wikimedia).
Cada función devuelve [] si la fuente falla; nunca tumba el pipeline.
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta

from .models import Trend

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
COUNTRY = {"DO": "dominican-republic", "MX": "mexico", "US": "united-states", "CO": "colombia",
           "ES": "spain", "AR": "argentina", "PR": "puerto-rico", "VE": "venezuela"}
SKIP_WIKI = ("Especial:", "Wikipedia:", "Portal:", "Anexo:", "Archivo:", "Usuario:", "Categoría:", "Ayuda:")


BOT_UA = "TrendversoBot/1.0 (https://github.com/t0ji00/trendverso; trendversotv@gmail.com)"


def _get(url: str, timeout: int = 15) -> str:
    ua = BOT_UA if "wikimedia.org" in url else UA  # Wikimedia exige un User-Agent identificable
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "es-419,es;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _clean(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def parse_getdaytrends(page: str) -> list[tuple[str, str]]:
    """[(tendencia, volumen)] de la tabla principal de getdaytrends."""
    out = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        m = re.search(r'<td class="main"[^>]*>\s*<a[^>]*>(.*?)</a>', row, re.S)
        if not m:
            continue
        vol = re.search(r'<div class="desc"[^>]*>(.*?)</div>', row, re.S)
        out.append((_clean(m.group(1)), _clean(vol.group(1)) if vol else ""))
    return out


def parse_trends24(page: str) -> list[tuple[str, str]]:
    """[(tendencia, volumen)] de la tarjeta más reciente de trends24."""
    lists = re.findall(r'<ol class="trend-card__list"[^>]*>(.*?)</ol>', page, re.S)
    if not lists:
        return []
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", lists[0], re.S):
        name = re.search(r"<a[^>]*>(.*?)</a>", li, re.S)
        cnt = re.search(r'<span class="tweet-count"[^>]*>(.*?)</span>', li, re.S)
        if name:
            out.append((_clean(name.group(1)), _clean(cnt.group(1)) if cnt else ""))
    return out


def x_trends(geo: str, n: int = 20) -> list[Trend]:
    slug = COUNTRY.get(geo)
    if not slug:
        return []
    rows: list[tuple[str, str]] = []
    for url, parser in ((f"https://getdaytrends.com/{slug}/", parse_getdaytrends),
                        (f"https://trends24.in/{slug}/", parse_trends24)):
        try:
            rows = parser(_get(url))
        except Exception:
            rows = []
        if rows:
            break
    return [Trend(title=t, source="x", region=geo, score=1 - i / max(len(rows), 1),
                  summary=f"Tendencia en X ({v})" if v else "Tendencia en X")
            for i, (t, v) in enumerate(rows[:n]) if t]


def google_news(geo: str, n: int = 15) -> list[Trend]:
    root = ET.fromstring(_get(f"https://news.google.com/rss?hl=es-419&gl={geo}&ceid={geo}:es-419"))
    items = root.findall("./channel/item")[:n]
    return [Trend(title=_clean(it.findtext("title", "")), source="google_news", region=geo,
                  url=it.findtext("link", ""), score=1 - i / max(len(items), 1),
                  summary=_clean(it.findtext("source", "") or ""))
            for i, it in enumerate(items)]


def parse_wikipedia(data: dict, n: int = 15) -> list[Trend]:
    arts = data["items"][0]["articles"]
    keep = [a for a in arts if not a["article"].startswith(SKIP_WIKI) and a["article"] != "Wikipedia:Portada"][:n]
    return [Trend(title=a["article"].replace("_", " "), source="wikipedia_es", region="es",
                  url=f"https://es.wikipedia.org/wiki/{a['article']}", score=1 - i / max(len(keep), 1),
                  summary=f"{a['views']:,} visitas ayer en Wikipedia".replace(",", "."))
            for i, a in enumerate(keep)]


def wikipedia_top(n: int = 15) -> list[Trend]:
    d = date.today() - timedelta(days=1)
    url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/es.wikipedia/all-access/{d:%Y/%m/%d}"
    return parse_wikipedia(json.loads(_get(url)), n)


def parse_onthisday(data: dict, n: int = 25) -> list[Trend]:
    """Efemérides de Wikipedia: historias reales que pasaron un día como hoy."""
    out = []
    for kind in ("selected", "events", "births"):
        for e in data.get(kind, [])[:n]:
            text = _clean(e.get("text", ""))
            if not text:
                continue
            year = e.get("year", "")
            page = (e.get("pages") or [{}])[0]
            out.append(Trend(title=f"{year}: {text}"[:200], source=f"efemerides_{kind}",
                             url=page.get("content_urls", {}).get("desktop", {}).get("page", ""),
                             summary=_clean(page.get("extract", ""))[:300], score=0.5))
    return out[:n]


def efemerides(n: int = 25) -> list[Trend]:
    d = date.today()
    url = f"https://api.wikimedia.org/feed/v1/wikipedia/es/onthisday/all/{d:%m}/{d:%d}"
    return parse_onthisday(json.loads(_get(url)), n)
