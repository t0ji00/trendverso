"""Agente 1: busca tendencias y videos virales, y elige la mejor para una historia."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from ..llm import ask_json
from ..models import RunContext, Trend, TrendPick
from .base import Agent

USER_AGENT = "trendverso-bot/0.1"

PICK_SCHEMA = {
    "type": "object",
    "properties": {
        "index": {"type": "integer", "description": "Posición de la tendencia elegida en la lista"},
        "angle": {"type": "string"},
        "why_it_works": {"type": "string"},
        "audience": {"type": "string"},
    },
    "required": ["index", "angle", "why_it_works", "audience"],
    "additionalProperties": False,
}

PICK_SYSTEM = """Eres el editor de tendencias de Trendverso, un canal que convierte lo viral en
historias cortas animadas (videos verticales de 30-60 s) para TikTok, Reels y Shorts.
Eliges la tendencia con más potencial para una historia original, entretenida y apta para todo
público. Descarta tragedias, muertes, temas médicos, política partidista, menores de edad y
cualquier tema donde una historia ficticia pueda dañar o difamar a una persona real."""


def _get(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


class TrendHunter(Agent):
    name = "trend_hunter"

    # --- fuentes -----------------------------------------------------------
    def google_trends(self, geo: str) -> list[Trend]:
        xml = _get(f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}")
        root = ET.fromstring(xml)
        ns = {"ht": "https://trends.google.com/trending/rss"}
        items = root.findall("./channel/item")
        trends = []
        for i, item in enumerate(items[:20]):
            news = item.find("ht:news_item/ht:news_item_title", ns)
            trends.append(Trend(
                title=item.findtext("title", "").strip(),
                source="google_trends",
                url=item.findtext("ht:news_item/ht:news_item_url", "", ns),
                region=geo,
                score=1 - i / max(len(items), 1),
                summary=news.text.strip() if news is not None and news.text else "",
            ))
        return trends

    def youtube_popular(self, geo: str) -> list[Trend]:
        if not self.settings.youtube_api_key:
            return []
        params = urllib.parse.urlencode({
            "part": "snippet,statistics", "chart": "mostPopular", "regionCode": geo,
            "maxResults": 20, "key": self.settings.youtube_api_key,
        })
        data = json.loads(_get(f"https://www.googleapis.com/youtube/v3/videos?{params}"))
        items = data.get("items", [])
        top_views = max((int(v["statistics"].get("viewCount", 0)) for v in items), default=1) or 1
        return [
            Trend(
                title=v["snippet"]["title"],
                source="youtube",
                url=f"https://www.youtube.com/watch?v={v['id']}",
                region=geo,
                score=int(v["statistics"].get("viewCount", 0)) / top_views,
                summary=v["snippet"].get("description", "")[:280],
            )
            for v in items
        ]

    def shorts_virales(self, geo: str) -> list[Trend]:
        """Shorts con más vistas de los últimos 7 días en la región (YouTube Data API, ~100 unidades por región)."""
        if not self.settings.youtube_api_key:
            return []
        from datetime import datetime, timedelta, timezone
        desde = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params = urllib.parse.urlencode({
            "part": "snippet", "type": "video", "videoDuration": "short", "order": "viewCount",
            "publishedAfter": desde, "regionCode": geo, "relevanceLanguage": "es", "maxResults": 25,
            "safeSearch": "strict", "key": self.settings.youtube_api_key,
        })
        items = json.loads(_get(f"https://www.googleapis.com/youtube/v3/search?{params}")).get("items", [])
        ids = ",".join(i["id"]["videoId"] for i in items if i.get("id", {}).get("videoId"))
        if not ids:
            return []
        stats = json.loads(_get("https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(
            {"part": "snippet,statistics", "id": ids, "key": self.settings.youtube_api_key}))).get("items", [])
        top = max((int(v["statistics"].get("viewCount", 0)) for v in stats), default=1) or 1
        return [Trend(title=v["snippet"]["title"], source="shorts_virales",
                      url=f"https://www.youtube.com/shorts/{v['id']}", region=geo,
                      score=int(v["statistics"].get("viewCount", 0)) / top,
                      summary=f"{int(v['statistics'].get('viewCount', 0)):,} vistas · {v['snippet'].get('channelTitle', '')}")
                for v in stats]

    def reddit_popular(self) -> list[Trend]:
        """Reddit /r/popular. Con REDDIT_CLIENT_ID y REDDIT_CLIENT_SECRET usa la API oficial (OAuth,
        solo lectura); sin claves usa el feed RSS público, que Reddit bloquea menos que el JSON."""
        if not self.settings.enable_reddit:
            return []
        import base64
        import os
        cid, secret = os.getenv("REDDIT_CLIENT_ID", "").strip(), os.getenv("REDDIT_CLIENT_SECRET", "").strip()
        ua = "macos:trendverso:1.0 (by /u/" + (os.getenv("REDDIT_USERNAME", "").strip() or "trendverso") + ")"
        if cid and secret:
            auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
            req = urllib.request.Request("https://www.reddit.com/api/v1/access_token",
                                         data=b"grant_type=client_credentials",
                                         headers={"Authorization": f"Basic {auth}", "User-Agent": ua})
            with urllib.request.urlopen(req, timeout=15) as r:
                token = json.loads(r.read())["access_token"]
            req = urllib.request.Request("https://oauth.reddit.com/r/popular/hot?limit=40",
                                         headers={"Authorization": f"Bearer {token}", "User-Agent": ua})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read())
            posts = [p["data"] for p in data["data"]["children"] if not p["data"].get("over_18")]
            top = max((p.get("ups", 0) for p in posts), default=1) or 1
            return [Trend(title=p["title"], source="reddit", url=f"https://www.reddit.com{p['permalink']}",
                          score=p.get("ups", 0) / top, summary=p.get("subreddit_name_prefixed", ""))
                    for p in posts]
        # sin claves: feed Atom público
        req = urllib.request.Request("https://www.reddit.com/r/popular/.rss?limit=40",
                                     headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) " + ua,
                                              "Accept": "application/atom+xml"})
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
        ns = {"a": "http://www.w3.org/2005/Atom"}
        entries = root.findall("a:entry", ns)
        out = []
        for i, e in enumerate(entries):
            cat = e.find("a:category", ns)
            link = e.find("a:link", ns)
            out.append(Trend(title=(e.findtext("a:title", "", ns) or "").strip(), source="reddit",
                             url=link.get("href", "") if link is not None else "",
                             score=1 - i / max(len(entries), 1),
                             summary=("r/" + cat.get("term", "")) if cat is not None else ""))
        return [t for t in out if t.title]

    def collect(self) -> list[Trend]:
        trends: list[Trend] = []
        jobs = [(f"google_trends:{g}", lambda g=g: self.google_trends(g)) for g in self.settings.trend_geos]
        jobs += [(f"youtube:{g}", lambda g=g: self.youtube_popular(g)) for g in self.settings.trend_geos]
        jobs += [(f"shorts_virales:{g}", lambda g=g: self.shorts_virales(g)) for g in self.settings.trend_geos]
        jobs.append(("reddit", self.reddit_popular))
        from .. import sources
        jobs += [(f"x:{g}", lambda g=g: sources.x_trends(g)) for g in self.settings.trend_geos]
        jobs += [(f"google_news:{g}", lambda g=g: sources.google_news(g)) for g in self.settings.trend_geos]
        jobs.append(("wikipedia_es", sources.wikipedia_top))
        jobs.append(("efemerides", sources.efemerides))
        for label, job in jobs:
            try:
                found = job()
                self.log.info("%s: %d tendencias", label, len(found))
                trends.extend(found)
            except Exception as e:  # una fuente caída no debe tumbar el pipeline
                self.log.warning("%s falló: %s", label, e)
        # quitar duplicados por título
        seen, unique = set(), []
        for t in sorted(trends, key=lambda t: t.score, reverse=True):
            key = t.title.lower().strip()
            if key and key not in seen:
                seen.add(key)
                unique.append(t)
        return unique

    # --- selección ---------------------------------------------------------
    def pick(self, trends: list[Trend]) -> TrendPick:
        listing = "\n".join(
            f"{i}. [{t.source}/{t.region or 'global'}] {t.title} — {t.summary[:160]}"
            for i, t in enumerate(trends[:60])
        )
        result = ask_json(
            self.settings,
            system=PICK_SYSTEM,
            prompt=(
                f"Tendencias de hoy:\n{listing}\n\n"
                f"Elige UNA para una historia en {self.settings.language}. Devuelve su índice, "
                "el ángulo creativo (qué historia contar, no la noticia), por qué puede volverse "
                "viral y para qué público es."
            ),
            schema=PICK_SCHEMA,
            effort="low",
            max_tokens=4000,
        )
        index = min(max(result["index"], 0), len(trends) - 1)
        return TrendPick(trend=trends[index], angle=result["angle"],
                         why_it_works=result["why_it_works"], audience=result["audience"])

    def _recent(self) -> list[str]:
        """Títulos de los últimos videos, para no repetir temas."""
        import json as _json
        out = []
        videos = self.settings.output_dir.parent / "videos"   # los videos terminados se archivan en videos/<serie>/<video>/_trabajo
        archivos = list(self.settings.output_dir.glob("*/story.json")) + list(videos.rglob("story.json"))
        for d in sorted(archivos, key=lambda f: f.stat().st_mtime)[-12:]:
            try:
                out.append(_json.loads(d.read_text(encoding="utf-8"))["title"])
            except Exception:
                pass
        return out

    def run(self, ctx: RunContext) -> None:
        if self.settings.is_mock:
            ctx.trends = MOCK_TRENDS
            ctx.pick = TrendPick(
                trend=MOCK_TRENDS[0],
                angle="Un gato que se cree influencer intenta hacerse viral bailando y todo sale al revés.",
                why_it_works="Mascotas + humor + reto de baile: formato probado y apto para todo público.",
                audience="Jóvenes 16-30 que consumen retos de baile",
            )
        else:
            ctx.trends = self.collect()
            if self.settings.research_debate:
                from .researchers import debate
                self.log.info("Debate de investigadores (A: tendencia / B: retención)…")
                try:
                    ctx.pick = debate(self.settings, ctx, ctx.trends, self.settings.video_format, self._recent())
                except Exception as e:
                    if not ctx.trends:
                        raise
                    self.log.warning("El debate falló (%s); elijo de la lista.", str(e)[:200])
                    ctx.pick = self.pick(ctx.trends)
            else:
                if not ctx.trends:
                    raise RuntimeError("Ninguna fuente devolvió tendencias.")
                ctx.pick = self.pick(ctx.trends)
        ctx.save("trends.json", ctx.trends)
        ctx.save("pick.json", ctx.pick)
        self.log.info("Elegida: %s", ctx.pick.trend.title)


MOCK_TRENDS = [
    Trend(title="Reto de baile de mascotas", source="mock", region="DO", score=1.0,
          summary="Miles de videos de perros y gatos 'bailando' al ritmo de un remix."),
    Trend(title="Lluvia de meteoros esta noche", source="mock", region="US", score=0.8,
          summary="Astrónomos recomiendan verla después de medianoche."),
]
