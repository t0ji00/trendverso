//! Cola de publicación de los videos aprobados y aviso de los descartados.
use crate::config::*;
use crate::textos::dumps_in;
use crate::util::*;
use crate::{log, sv, tx};
use anyhow::Result;
use chrono::{Duration, Local, NaiveDate, NaiveDateTime};
use serde_json::{Value, json};
use std::collections::HashSet;
use std::io::Write;
use std::path::Path;

const Q: &str = "programar";
const F: &str = "%Y-%m-%d %H:%M";

fn hueco(ocupados: &HashSet<String>, desde: NaiveDateTime, horas: &[u32], una_red: bool) -> String {
    let dia = |d: NaiveDate| d.format("%Y-%m-%d").to_string();
    for i in 0..60 {
        let d = desde.date() + Duration::days(i);
        let ya: Vec<i64> =
            ocupados.iter().filter(|k| k.starts_with(&dia(d))).filter_map(|k| k.get(11..13)?.parse().ok()).collect();
        if !una_red && ya.len() >= horas.len() {
            continue;
        }
        for h in horas {
            let t = d.and_hms_opt(*h, 0, 0).unwrap();
            let s = t.format(F).to_string();
            let libre = if una_red { !ocupados.contains(&s) } else { ya.iter().all(|o| (*h as i64 - o).abs() >= 3) };
            if t >= desde && libre {
                return s;
            }
        }
    }
    (desde + Duration::days(30)).format("%Y-%m-%d 12:00").to_string()
}

fn relativa(r: &Path) -> String {
    ps(r.strip_prefix(&*ROOT).unwrap_or(r))
}

pub fn descarte(r: &Path, motivo: &str, nota: Option<i64>, problemas: &[String]) -> Result<()> {
    let c = root("videos/Para revisar");
    std::fs::create_dir_all(&c)?;
    let n = fname(r);
    let titulo = read_json(&r.join("story.json")).map(|s| gs(&s, "title")).filter(|t| !t.is_empty());
    let titulo = titulo.unwrap_or_else(|| n.chars().skip(16).collect::<String>().replace('-', " "));
    let mut t = format!("## {} — {titulo}\n- Motivo: {motivo}", Local::now().format(F));
    if let Some(n) = nota {
        t += &format!(" (nota {n}/10)");
    }
    t += &format!("\n- Carpeta: {}\n", relativa(r));
    for p in problemas.iter().take(6) {
        t += &format!("  - {}\n", cut(p, 300));
    }
    let lista = c.join("LEEME - videos para revisar.md");
    let nuevo = !lista.exists();
    let mut f = std::fs::OpenOptions::new().create(true).append(true).open(lista)?;
    if nuevo {
        writeln!(f, "# Videos rechazados o descartados — para que el autor los revise\n")?;
    }
    writeln!(f, "{t}{}", tx!("programar.avisar_descarte.t"))?;
    let _ = std::os::unix::fs::symlink(r, c.join(&n));
    let m = format!("{} — {}. Está en videos/Para revisar.", cut(&titulo, 60), cut(motivo, 80)).replace(['"', '\\'], "'");
    let m = format!(r#"display notification "{m}" with title "Trendverso: video para revisar" sound name "Glass""#);
    let _ = run(&mut args("osascript", &sv!["-e", m]), None, 10);
    log!(Q, "Aviso al autor: «{}» queda en videos/Para revisar ({}).", cut(&titulo, 60), cut(motivo, 80));
    Ok(())
}

pub fn programar(r: &Path) -> Result<()> {
    if logs().join("no_programar.flag").exists() {
        log!(Q, "Programar: desactivado (logs/no_programar.flag); queda para revisión.");
        return Ok(());
    }
    let r = &resolve(r);
    let Some(rev) = read_json(&r.join("review.json")) else {
        log!(Q, "Programar: no hay revisión; no lo programo.");
        return Ok(());
    };
    if !gb(&rev, "approved") {
        let n = gi(&rev, "quality_score");
        log!(Q, "Programar: el revisor lo rechazó (nota {n}); queda para revisión, no se programa.");
        let p: Vec<String> =
            arr(&rev, "issues").iter().map(|i| format!("[{}] {}: {}", gs(i, "severity"), gs(i, "area"), gs(i, "problem"))).collect();
        return descarte(r, "el revisor lo rechazó", Some(n), &p);
    }
    if let Some(t) = read_lossy(&r.join("retener.txt")) {
        log!(Q, "Programar: retenido para revisión manual ({}).", cut(&t, 120));
        return descarte(r, &format!("retenido para revisión: {}", cut(&t, 120)), None, &[]);
    }
    if !r.join("video.mp4").exists() || !r.join("descripciones.md").exists() {
        log!(Q, "Programar: falta el video o las descripciones; no lo programo.");
        return Ok(());
    }
    let f = logs().join("cola_publicacion.json");
    let mut cola = read_json(&f).and_then(|c| c.as_array().cloned()).unwrap_or_default();
    let carpeta = relativa(r);
    if cola.iter().any(|x| gs(x, "carpeta") == carpeta) {
        return Ok(());
    }
    let desde = Local::now().naive_local() + Duration::hours(2);
    let usados = |red: &str| -> HashSet<String> {
        cola.iter().filter(|x| red.is_empty() || strs(x, "redes").iter().any(|y| y == red)).map(|x| gs(x, "cuando")).collect()
    };
    let red = crate::modelos::red_de(r).to_lowercase();
    let (cuando, redes) = match red.as_str() {
        "youtube" | "instagram" => (hueco(&usados(&red), desde, &[8], true), vec![red]),
        "facebook" => (hueco(&usados(&red), desde, &[9], true), vec![red]),
        _ => (hueco(&usados(""), desde, &[8, 13, 19], false), sv!["youtube", "facebook", "instagram"]),
    };
    log!(Q, "Programado para {cuando} ({}).", redes.join(", "));
    cola.push(json!({"cuando": cuando, "carpeta": carpeta, "redes": redes}));
    cola.sort_by_key(|x| gs(x, "cuando"));
    write_atomic(&f, dumps_in(&Value::Array(cola), 1).as_bytes())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn huecos() {
        let d = NaiveDate::from_ymd_opt(2026, 12, 1).unwrap().and_hms_opt(9, 0, 0).unwrap();
        let o: HashSet<String> = ["2026-12-01 13:00".to_string()].into();
        assert_eq!(hueco(&o, d, &[8, 13, 19], false), "2026-12-01 19:00");
        assert_eq!(hueco(&o, d, &[8], true), "2026-12-02 08:00");
    }
}
