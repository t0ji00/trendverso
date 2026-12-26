//! De dónde salen los temas: Google Trends, YouTube, X, Google News, Wikipedia y efemérides.
use crate::config::Settings;
use crate::http;
use crate::modelos::*;
use crate::util::*;
use crate::{log, re, tx};
use anyhow::{Result, bail};
use serde_json::Value;

const BOT_UA: &str = "TrendversoBot/1.0 (https://github.com/t0ji00/trendverso)";

fn pais(geo: &str) -> Option<&'static str> {
    Some(match geo {
        "DO" => "dominican-republic",
        "MX" => "mexico",
        "US" => "united-states",
        "CO" => "colombia",
        "ES" => "spain",
        "AR" => "argentina",
        "PR" => "puerto-rico",
        "VE" => "venezuela",
        _ => return None,
    })
}

fn bajar(url: &str) -> Result<String> {
    let ua = if url.contains("wikimedia.org") { BOT_UA } else { tx!("sources.ua") };
    let r = http::get(url, &[("User-Agent", ua), ("Accept-Language", "es-419,es;q=0.9")], 15)?;
    if !r.ok() {
        bail!("HTTP {}", r.code);
    }
    Ok(r.text())
}

pub fn unescape(s: &str) -> String {
    re!(r"&(#x?[0-9a-fA-F]+|\w+);")
        .replace_all(s, |m: &regex::Captures| {
            let e = &m[1];
            let c = match e.strip_prefix('#') {
                Some(n) => match n.strip_prefix(['x', 'X']) {
                    Some(h) => u32::from_str_radix(h, 16).ok(),
                    None => n.parse().ok(),
                }
                .and_then(char::from_u32)
                .map(String::from),
                None => Some(match e {
                    "amp" => "&".into(),
                    "lt" => "<".into(),
                    "gt" => ">".into(),
                    "quot" => "\"".into(),
                    "apos" => "'".into(),
                    "nbsp" => "\u{a0}".into(),
                    "aacute" => "á".into(),
                    "eacute" => "é".into(),
                    "iacute" => "í".into(),
                    "oacute" => "ó".into(),
                    "uacute" => "ú".into(),
                    "ntilde" => "ñ".into(),
                    _ => m[0].to_string(),
                }),
            };
            c.unwrap_or_else(|| m[0].to_string())
        })
        .into_owned()
}

fn limpio(s: &str) -> String {
    unescape(&re!(r"<[^>]+>").replace_all(s, "")).trim().to_string()
}

fn cap(r: &regex::Regex, s: &str) -> Option<String> {
    r.captures(s).map(|c| c[1].to_string())
}

/// Texto de una etiqueta de un RSS, con o sin CDATA.
fn etiqueta(x: &str, tag: &str) -> String {
    let Some(a) = x.find(&format!("<{tag}")) else { return String::new() };
    let Some(i) = x[a..].find('>').map(|i| a + i + 1) else { return String::new() };
    let Some(f) = x[i..].find(&format!("</{tag}>")) else { return String::new() };
    let t = x[i..i + f].trim();
    match t.strip_prefix("<![CDATA[").and_then(|t| t.strip_suffix("]]>")) {
        Some(c) => c.trim().into(),
        None => unescape(t),
    }
}

fn rss(x: &str) -> Vec<String> {
    re!(r"(?s)<item[^>]*>(.*?)</item>").captures_iter(x).map(|c| c[1].to_string()).collect()
}

fn puesto(i: usize, n: usize) -> f64 {
    1.0 - i as f64 / n.max(1) as f64
}

pub fn parse_getdaytrends(p: &str) -> Vec<(String, String)> {
    re!(r"(?s)<tr[^>]*>(.*?)</tr>")
        .captures_iter(p)
        .filter_map(|r| {
            let n = cap(re!(r#"(?s)<td class="main"[^>]*>\s*<a[^>]*>(.*?)</a>"#), &r[1])?;
            Some((limpio(&n), limpio(&cap(re!(r#"(?s)<div class="desc"[^>]*>(.*?)</div>"#), &r[1]).unwrap_or_default())))
        })
        .collect()
}

pub fn parse_trends24(p: &str) -> Vec<(String, String)> {
    let Some(l) = cap(re!(r#"(?s)<ol class="trend-card__list"[^>]*>(.*?)</ol>"#), p) else { return vec![] };
    re!(r"(?s)<li[^>]*>(.*?)</li>")
        .captures_iter(&l)
        .filter_map(|r| {
            let n = cap(re!(r"(?s)<a[^>]*>(.*?)</a>"), &r[1])?;
            Some((limpio(&n), limpio(&cap(re!(r#"(?s)<span class="tweet-count"[^>]*>(.*?)</span>"#), &r[1]).unwrap_or_default())))
        })
        .collect()
}

fn x_trends(geo: &str) -> Result<Vec<Trend>> {
    let Some(p) = pais(geo) else { return Ok(vec![]) };
    let mut rows = bajar(&format!("https://getdaytrends.com/{p}/")).map(|t| parse_getdaytrends(&t)).unwrap_or_default();
    if rows.is_empty() {
        rows = bajar(&format!("https://trends24.in/{p}/")).map(|t| parse_trends24(&t)).unwrap_or_default();
    }
    let n = rows.len();
    Ok(rows
        .into_iter()
        .take(20)
        .enumerate()
        .filter(|(_, r)| !r.0.is_empty())
        .map(|(i, (title, v))| Trend {
            title,
            source: "x".into(),
            region: geo.into(),
            score: puesto(i, n),
            summary: if v.is_empty() { "Tendencia en X".into() } else { format!("Tendencia en X ({v})") },
            ..Default::default()
        })
        .collect())
}

fn google_news(geo: &str) -> Result<Vec<Trend>> {
    let it = rss(&bajar(&format!("https://news.google.com/rss?hl=es-419&gl={geo}&ceid={geo}:es-419"))?);
    let n = it.len().min(15);
    Ok(it
        .iter()
        .take(15)
        .enumerate()
        .map(|(i, x)| Trend {
            title: limpio(&etiqueta(x, "title")),
            source: "google_news".into(),
            url: etiqueta(x, "link"),
            region: geo.into(),
            score: puesto(i, n),
            summary: limpio(&etiqueta(x, "source")),
        })
        .collect())
}

pub fn google_trends(geo: &str) -> Result<Vec<Trend>> {
    let it = rss(&bajar(&format!("https://trends.google.com/trending/rss?geo={}", http::quote(geo)))?);
    let n = it.len();
    Ok(it
        .iter()
        .take(20)
        .enumerate()
        .map(|(i, x)| Trend {
            title: etiqueta(x, "title"),
            source: "google_trends".into(),
            url: etiqueta(x, "ht:news_item_url"),
            region: geo.into(),
            score: puesto(i, n),
            summary: etiqueta(x, "ht:news_item_title"),
        })
        .collect())
}

pub fn parse_wikipedia(d: &Value) -> Vec<Trend> {
    const NO: [&str; 8] = ["Especial:", "Wikipedia:", "Portal:", "Anexo:", "Archivo:", "Usuario:", "Categoría:", "Ayuda:"];
    let k: Vec<&Value> =
        arr(&d["items"][0], "articles").iter().filter(|a| !NO.iter().any(|p| gs(a, "article").starts_with(p))).take(15).collect();
    k.iter()
        .enumerate()
        .map(|(i, a)| Trend {
            title: gs(a, "article").replace('_', " "),
            source: "wikipedia_es".into(),
            region: "es".into(),
            url: format!("https://es.wikipedia.org/wiki/{}", gs(a, "article")),
            score: puesto(i, k.len()),
            summary: format!("{} visitas ayer en Wikipedia", miles(gi(a, "views")).replace(',', ".")),
        })
        .collect()
}

pub fn parse_onthisday(d: &Value) -> Vec<Trend> {
    let mut o = vec![];
    for kind in ["selected", "events", "births"] {
        for e in arr(d, kind).iter().take(25) {
            let t = limpio(&gs(e, "text"));
            if t.is_empty() {
                continue;
            }
            let p = &e["pages"][0];
            o.push(Trend {
                title: cut(&format!("{}: {t}", gs(e, "year")), 200),
                source: format!("efemerides_{kind}"),
                url: gs(&p["content_urls"]["desktop"], "page"),
                summary: cut(&limpio(&gs(p, "extract")), 300),
                score: 0.5,
                ..Default::default()
            });
        }
    }
    o.truncate(25);
    o
}

fn yt(s: &Settings, que: &str, p: &[(&str, &str)]) -> Result<Value> {
    let mut p = p.to_vec();
    p.push(("key", &s.youtube_api_key));
    Ok(serde_json::from_str(&bajar(&format!("https://www.googleapis.com/youtube/v3/{que}?{}", http::form(&p)))?)?)
}

fn vistas(v: &Value) -> i64 {
    gs(&v["statistics"], "viewCount").parse().unwrap_or(0)
}

fn youtube_popular(s: &Settings, geo: &str) -> Result<Vec<Trend>> {
    let d = yt(s, "videos", &[("part", "snippet,statistics"), ("chart", "mostPopular"), ("regionCode", geo), ("maxResults", "20")])?;
    let top = arr(&d, "items").iter().map(vistas).max().unwrap_or(1).max(1) as f64;
    Ok(arr(&d, "items")
        .iter()
        .map(|v| Trend {
            title: gs(&v["snippet"], "title"),
            source: "youtube".into(),
            url: format!("https://www.youtube.com/watch?v={}", gs(v, "id")),
            region: geo.into(),
            score: vistas(v) as f64 / top,
            summary: cut(&gs(&v["snippet"], "description"), 280),
        })
        .collect())
}

fn shorts_virales(s: &Settings, geo: &str) -> Result<Vec<Trend>> {
    let desde = (chrono::Utc::now() - chrono::Duration::days(7)).format("%Y-%m-%dT%H:%M:%SZ").to_string();
    let d = yt(
        s,
        "search",
        &[
            ("part", "snippet"), ("type", "video"), ("videoDuration", "short"), ("order", "viewCount"), ("publishedAfter", &desde),
            ("regionCode", geo), ("relevanceLanguage", "es"), ("maxResults", "25"), ("safeSearch", "strict"),
        ],
    )?;
    let ids: Vec<String> = arr(&d, "items").iter().map(|i| gs(&i["id"], "videoId")).filter(|x| !x.is_empty()).collect();
    if ids.is_empty() {
        return Ok(vec![]);
    }
    let d = yt(s, "videos", &[("part", "snippet,statistics"), ("id", &ids.join(","))])?;
    let top = arr(&d, "items").iter().map(vistas).max().unwrap_or(1).max(1) as f64;
    Ok(arr(&d, "items")
        .iter()
        .map(|v| Trend {
            title: gs(&v["snippet"], "title"),
            source: "shorts_virales".into(),
            url: format!("https://www.youtube.com/shorts/{}", gs(v, "id")),
            region: geo.into(),
            score: vistas(v) as f64 / top,
            summary: format!("{} vistas · {}", miles(vistas(v)), gs(&v["snippet"], "channelTitle")),
        })
        .collect())
}

pub fn collect(s: &Settings) -> Vec<Trend> {
    type F<'a> = Box<dyn Fn() -> Result<Vec<Trend>> + 'a>;
    let mut jobs: Vec<(String, F)> = vec![];
    let geos = &s.trend_geos;
    let hay = !s.youtube_api_key.is_empty();
    jobs.extend(geos.iter().map(|g| (format!("google_trends:{g}"), Box::new(move || google_trends(g)) as F)));
    jobs.extend(geos.iter().map(|g| (format!("youtube:{g}"), Box::new(move || if hay { youtube_popular(s, g) } else { Ok(vec![]) }) as F)));
    jobs.extend(geos.iter().map(|g| (format!("shorts_virales:{g}"), Box::new(move || if hay { shorts_virales(s, g) } else { Ok(vec![]) }) as F)));
    jobs.extend(geos.iter().map(|g| (format!("x:{g}"), Box::new(move || x_trends(g)) as F)));
    jobs.extend(geos.iter().map(|g| (format!("google_news:{g}"), Box::new(move || google_news(g)) as F)));
    let hoy = chrono::Local::now().date_naive();
    jobs.push((
        "wikipedia_es".into(),
        Box::new(move || {
            let d = (hoy - chrono::Duration::days(1)).format("%Y/%m/%d");
            let u = format!("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/es.wikipedia/all-access/{d}");
            Ok(parse_wikipedia(&serde_json::from_str(&bajar(&u)?)?))
        }),
    ));
    jobs.push((
        "efemerides".into(),
        Box::new(move || {
            let u = format!("https://api.wikimedia.org/feed/v1/wikipedia/es/onthisday/all/{}", hoy.format("%m/%d"));
            Ok(parse_onthisday(&serde_json::from_str(&bajar(&u)?)?))
        }),
    ));
    let mut all = vec![];
    for (l, f) in jobs {
        match f() {
            Ok(v) => {
                log!("trend_hunter", "{l}: {} tendencias", v.len());
                all.extend(v);
            }
            Err(e) => log!("trend_hunter", "{l} falló: {e}"),
        }
    }
    all.sort_by(|a, b| b.score.total_cmp(&a.score));
    let mut vistos = std::collections::HashSet::new();
    all.retain(|t| {
        let k = t.title.to_lowercase().trim().to_string();
        !k.is_empty() && vistos.insert(k)
    });
    all
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn paginas() {
        let p = r#"<table><tr><td class="main"><a href="x">#Merengue &amp; m&#225;s</a><div class="desc">Under 10K</div></td></tr><tr><th>x</th></tr></table>"#;
        assert_eq!(parse_getdaytrends(p), [("#Merengue & más".to_string(), "Under 10K".to_string())]);
        let p = r#"<ol class="trend-card__list"><li><span><a href="">Uno</a></span><span class="tweet-count" data-count="5">5K</span></li><li><a>Dos</a></li></ol><ol class="trend-card__list"><li><a>No</a></li></ol>"#;
        assert_eq!(parse_trends24(p), [("Uno".into(), "5K".into()), ("Dos".into(), String::new())]);
        assert_eq!(etiqueta("<title><![CDATA[A & B]]></title>", "title"), "A & B");
    }

    #[test]
    fn wiki() {
        let d = json!({"items": [{"articles": [{"article": "Wikipedia:Portada", "views": 9}, {"article": "Santo_Domingo", "views": 12345}]}]});
        let t = parse_wikipedia(&d);
        assert_eq!((t.len(), t[0].title.as_str(), t[0].summary.as_str()), (1, "Santo Domingo", "12.345 visitas ayer en Wikipedia"));
    }
}
