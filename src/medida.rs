//! Cuánto tarda cada etapa de un video y cuántos tokens gasta cada agente (el autor, 26 dic 2026: «mediremos el tiempo total»).
use crate::config::*;
use crate::log;
use crate::textos::dumps_in;
use crate::util::*;
use anyhow::Result;
use serde_json::{Map, Value, json};
use std::path::Path;
use std::sync::Mutex;
use std::time::Instant;

static VIDEO: Mutex<String> = Mutex::new(String::new());
/// Segundos que se llevaron las etapas de dentro, para no contarlos dos veces.
static DENTRO: Mutex<Vec<f64>> = Mutex::new(vec![]);

/// Los videos se reconocen por el sello de su carpeta (20261226-083241); el título puede cambiar.
pub fn sello(dir: &Path) -> String {
    cut(&fname(dir), 15)
}

pub fn empezar(id: &str) {
    *VIDEO.lock().unwrap() = id.into();
}

pub fn video() -> String {
    VIDEO.lock().unwrap().clone()
}

/// Trabajo promedio del Mac en el último minuto: por encima de sus núcleos, la etapa esperó a otros programas.
fn carga() -> f64 {
    let o = run(&mut args("/usr/sbin/sysctl", &["-n".into(), "vm.loadavg".into()]), None, 5).map(|o| String::from_utf8_lossy(&o.stdout).into_owned()).unwrap_or_default();
    o.split_whitespace().find_map(|x| x.parse().ok()).unwrap_or(0.0)
}

/// Corre una etapa y anota lo que tardó, aunque falle.
pub fn etapa<T>(dir: &Path, nombre: &str, f: impl FnOnce() -> Result<T>) -> Result<T> {
    let (t, desde, c) = (Instant::now(), chrono::Local::now().format("%Y-%m-%dT%H:%M:%S").to_string(), carga());
    DENTRO.lock().unwrap().push(0.0);
    let r = f();
    let total = t.elapsed().as_secs_f64();
    let mut p = DENTRO.lock().unwrap();
    let dentro = p.pop().unwrap_or(0.0);
    if let Some(x) = p.last_mut() {
        *x += total;
    }
    drop(p);
    let a = dir.join("etapas.json");
    let mut l = read_json(&a).and_then(|v| v.as_array().cloned()).unwrap_or_default();
    l.push(json!({"etapa": nombre, "desde": desde, "segundos": round((total - dentro).max(0.0), 1), "carga": round((c + carga()) / 2.0, 1), "bien": r.is_ok()}));
    let _ = write_atomic(&a, dumps_in(&json!(l), 1).as_bytes());
    r
}

fn tokens(id: &str, registro: &str) -> Map<String, Value> {
    let mut o: Map<String, Value> = Map::new();
    for e in registro.lines().filter(|l| l.contains(id)).filter_map(|l| serde_json::from_str::<Value>(l).ok()).filter(|e| gs(e, "video") == id) {
        let u = &e["usage"];
        let x = o
            .entry(gs(&e, "role"))
            .or_insert_with(|| json!({"modelo": gs(&e, "model"), "llamadas": 0, "segundos": 0.0, "entrada": 0, "memoria": 0, "salida": 0}));
        x["modelo"] = e["model"].clone();
        x["llamadas"] = json!(gi(x, "llamadas") + 1);
        x["segundos"] = json!(round(gf(x, "segundos") + gf(&e, "duration_s"), 1));
        x["entrada"] = json!(gi(x, "entrada") + gi(u, "input_tokens") + gi(u, "cache_creation_input_tokens"));
        x["memoria"] = json!(gi(x, "memoria") + gi(u, "cache_read_input_tokens"));
        x["salida"] = json!(gi(x, "salida") + gi(u, "output_tokens"));
    }
    o
}

/// medicion.json: minutos por etapa y tokens por agente, y un resumen en el registro.
pub fn resumen(dir: &Path, id: &str) {
    let l = read_json(&dir.join("etapas.json")).and_then(|v| v.as_array().cloned()).unwrap_or_default();
    let mut por: Vec<(String, f64)> = vec![];
    for e in &l {
        let n = gs(e, "etapa");
        match por.iter_mut().find(|x| x.0 == n) {
            Some(x) => x.1 += gf(e, "segundos"),
            None => por.push((n, gf(e, "segundos"))),
        }
    }
    let t = tokens(id, &read_lossy(&logs().join("telemetry.jsonl")).unwrap_or_default());
    if por.is_empty() && t.is_empty() {
        return;
    }
    let total: f64 = por.iter().map(|x| x.1).sum();
    let salida: i64 = t.values().map(|x| gi(x, "salida")).sum();
    let min: Vec<Value> = por.iter().map(|(n, s)| json!({"etapa": n, "minutos": round(s / 60.0, 1)})).collect();
    let _ = write_atomic(
        &dir.join("medicion.json"),
        dumps_in(&json!({"video": id, "minutos": round(total / 60.0, 1), "etapas": min, "tokens_de_salida": salida, "agentes": t}), 1).as_bytes(),
    );
    por.sort_by(|a, b| b.1.total_cmp(&a.1));
    let m: Vec<String> = por.iter().filter(|x| x.1 >= 30.0).map(|(n, s)| format!("{n} {:.0} min", s / 60.0)).collect();
    let mut a: Vec<(&String, i64)> = t.iter().map(|(k, x)| (k, gi(x, "salida"))).collect();
    a.sort_by_key(|x| -x.1);
    let a: Vec<String> = a.iter().take(6).map(|(k, n)| format!("{k} {:.0} mil", *n as f64 / 1000.0)).collect();
    log!("medida", "Tiempo de trabajo: {:.0} min ({}). Tokens de salida: {:.0} mil ({}).", total / 60.0, m.join(", "), salida as f64 / 1000.0, a.join(", "));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn etapas_sin_contar_dos_veces() {
        let d = std::env::temp_dir().join(format!("tv-medida-{}", std::process::id()));
        std::fs::create_dir_all(&d).unwrap();
        let espera = || std::thread::sleep(std::time::Duration::from_millis(250));
        let r: Result<()> = etapa(&d, "fuera", || {
            etapa(&d, "dentro", || Ok(espera()))?;
            anyhow::bail!("falla")
        });
        assert!(r.is_err());
        let v = read_json(&d.join("etapas.json")).unwrap();
        assert_eq!((gs(&v[0], "etapa"), gs(&v[1], "etapa")), ("dentro".into(), "fuera".into()));
        assert!(gf(&v[0], "segundos") >= 0.2 && gf(&v[1], "segundos") < 0.25 && !gb(&v[1], "bien"), "{v}");
        let _ = std::fs::remove_dir_all(&d);
    }

    #[test]
    fn tokens_solo_de_este_video() {
        let l = |v: &str, s: i64| json!({"video": v, "role": "toma3d", "model": "m", "duration_s": 2.0, "usage": {"input_tokens": 1, "output_tokens": s}}).to_string();
        let t = tokens("20261226-083241", &[l("20261226-083241", 10), l("otro", 99), l("20261226-083241", 5)].join("\n"));
        assert_eq!((gi(&t["toma3d"], "salida"), gi(&t["toma3d"], "llamadas")), (15, 2));
    }
}
