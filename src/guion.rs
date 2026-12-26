//! El guionista.
use crate::config::*;
use crate::crew::{lecciones, ordenes};
use crate::ia::Pedido;
use crate::modelos::{Ctx, Story};
use crate::textos::{dumps, format as fmt};
use crate::util::*;
use crate::{dato, log, re, tx};
use anyhow::{Result, bail};
use serde_json::{Value, json};

/// Palabras por segundo de la voz de ahora, con sus pausas (de 2.4 a 2.9 en siete videos, medido sin huecos el 26 dic 2026)
pub const PPS: f64 = 2.8;
const MAXIMO_S: i64 = 70;

pub fn formato(f: &str) -> String {
    if matches!(f, "explicativo" | "historia" | "largo") {
        return f.into();
    }
    use chrono::Datelike;
    if chrono::Local::now().num_days_from_ce() % 2 == 0 { "explicativo" } else { "historia" }.into()
}

/// Segundos que debe durar: los del encargo, los pedidos a mano o 60-70.
pub fn rango() -> (i64, i64) {
    let par = |r: &regex::Regex, t: &str| r.captures(t).map(|m| (m[1].parse().unwrap_or(60), m[2].parse().unwrap_or(70)));
    let tope = |(a, b): (i64, i64)| if b <= MAXIMO_S { (a, b) } else { (a.min(60), MAXIMO_S) };
    if let Some(r) = par(re!(r"^\s*(\d{2,3})\s*-\s*(\d{2,3})"), &env("TV_RANGO")) {
        return tope(r);
    }
    if !env("TV_POCA_VOZ").is_empty() {
        return (22, 28);
    }
    par(re!(r"\[(\d{2,3})\s*-\s*(\d{2,3})\s*s\]"), &env("TEMA_FIJO")).map_or((60, 70), tope)
}

fn resumir(t: &str, max: usize) -> String {
    let t = t.trim();
    if t.chars().count() <= max {
        return t.into();
    }
    let (mut o, mut n) = (vec![], 0);
    for l in t.split('\n') {
        let k = l.chars().count();
        if n + k > max {
            break;
        }
        o.push(l);
        n += k + 1;
    }
    if o.is_empty() { cut(t, max) } else { o.join("\n") }
}

fn reglas(s: &Settings, extra: &str) -> String {
    let (a, b) = rango();
    let (a, b1, w) = (a.to_string(), b.to_string(), ((b as f64 * PPS) as i64).to_string());
    fmt(tx!("story_writer.common_rules"), &[("smin", &a), ("smax", &b1), ("wmax", &w), ("seconds", &b1), ("language", &s.language)]) + extra
}

fn personalidad() -> String {
    let p = if env("TEMA_FIJO").to_lowercase().contains("camino a doomsday") {
        tx!("story_writer.lecciones_guion.personalidad2")
    } else {
        tx!("story_writer.lecciones_guion.personalidad")
    };
    let l = resumir(&lecciones("Guion"), 3000);
    if l.is_empty() {
        return p.into();
    }
    format!("{p}\nLECCIONES DE VIDEOS ANTERIORES (cúmplelas; este video debe ser mejor que el último):\n{l}")
}

fn palabras(d: &Value) -> i64 {
    arr(d, "scenes").iter().flat_map(|e| arr(e, "lines")).map(|l| gs(l, "text").split_whitespace().count() as i64).sum()
}

fn pedir(s: &Settings, sys: &str, p: &str) -> Result<Value> {
    let mut s = s.clone();
    s.claude_code_timeout = s.claude_code_timeout.max(1500);
    Pedido::new("guionista", sys, p, dato!("story_writer", "STORY_SCHEMA")).effort("medium").model(&s.model_writer).json(&s)
}

/// Escribe la historia; `propias` son las reglas de la red y del plan.
pub fn escribir(ctx: &mut Ctx, s: &Settings, propias: &str) -> Result<()> {
    let Some(pick) = &ctx.pick else { bail!("No hay tendencia elegida.") };
    let f = if s.is_mock() { "historia".into() } else { formato(&s.video_format) };
    let mut d = if s.is_mock() {
        dato!("story_writer", "MOCK_STORY").clone()
    } else {
        let resumen = &pick.trend.summary;
        let extra = if f == "largo" {
            let (a, b) = LONG_MINUTES;
            let w = ((a + b) as f64 / 2.0 * 60.0 * 2.3) as i64;
            let l = fmt(tx!("story_writer.long_rules"), &[("min_m", &a.to_string()), ("max_m", &b.to_string()), ("words", &w.to_string())]);
            format!("{}{l}", tx!("story_writer.explainer_rules"))
        } else {
            let (fv, est) = re!(r"Formato del video viral a replicar: (.*?) — estructura: (.*)")
                .captures(resumen)
                .map(|m| (m[1].trim().to_string(), m[2].trim().to_string()))
                .unwrap_or_default();
            let l = fv.to_lowercase();
            if !fv.is_empty() && !l.starts_with("historia") && !l.starts_with("explicativo") {
                log!("agents.story_writer", "Guion: formato viral «{}».", cut(&fv, 60));
                fmt(tx!("story_writer.viral_rules"), &[("formato", &cut(&fv, 120)), ("estructura", &cut(&est, 600))])
            } else if l.starts_with("explicativo") || (fv.is_empty() && f == "explicativo") {
                tx!("story_writer.explainer_rules").into()
            } else {
                tx!("story_writer.story_rules").into()
            }
        };
        let base = reglas(s, propias) + &extra;
        let tema = env("TEMA_FIJO").replace("(reintento)", "");
        let tema = if tema.trim().is_empty() {
            String::new()
        } else {
            format!("\nENCARGO DEL AUTOR (manda sobre todo lo demás): {}", tema.trim())
        };
        let cierre = match env("CIERRE_FIJO") {
            c if c.is_empty() => c,
            c => format!("\nCIERRE OBLIGATORIO: la última línea del video debe ser la pregunta «{c}» (puedes ajustar mínimamente para que suene natural con los nombres del tema; sin añadir nada después)."),
        };
        let titulo = cut(pick.trend.title.split(" + ").next().unwrap_or_default(), 200);
        let p = tx!("story_writer.storywriter.run.prompt"; titulo, resumir(resumen, 2800), pick.angle, pick.audience, tema, cierre);
        let mut d = pedir(s, &format!("{base}{}\n{}", personalidad(), ordenes(&["Guionista"])), &p)?;
        if f != "largo" {
            let (a, b) = rango();
            let (lo, hi) = (a as f64 * PPS, b as f64 * PPS);
            for _ in 0..2 {
                let n = palabras(&d);
                if n as f64 >= lo {
                    break;
                }
                log!("story_writer", "Guion corto ({n} palabras, < {a} s): pido que lo alargue.");
                d = pedir(s, &base, &tx!("story_writer.storywriter.run.prompt2"; a, b, lo as i64, hi as i64, dumps(&d)))?;
            }
            for _ in 0..2 {
                let n = palabras(&d);
                if n as f64 <= hi {
                    break;
                }
                log!("story_writer", "Guion largo ({n} palabras, > {b} s): pido que lo recorte.");
                d = pedir(s, &base, &tx!("story_writer.storywriter.run.prompt3"; a, b, hi as i64, dumps(&d)))?;
            }
        }
        d
    };
    d["source_trend"] = json!(pick.trend.title);
    d["format"] = json!(f);
    let mut st = Story::from_value(&d)?;
    let quien: Vec<String> = st.characters.iter().map(|c| c.name.clone()).collect();
    for l in st.scenes.iter_mut().flat_map(|e| &mut e.lines).filter(|l| !quien.contains(&l.speaker)) {
        l.speaker = "Narrador".into();
    }
    if st.scenes.is_empty() {
        bail!("La historia no tiene escenas.");
    }
    log!("story_writer", "Historia: {} ({} escenas)", st.title, st.scenes.len());
    ctx.story = Some(st);
    ctx.save_story()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resumen_por_lineas() {
        assert_eq!(resumir("uno\ndos\ntres", 8), "uno\ndos");
        assert_eq!(resumir("abcdefghij", 4), "abcd");
        assert_eq!(formato("largo"), "largo");
    }
}
