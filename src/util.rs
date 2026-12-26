//! Utilidades comunes: JSON tolerante, fechas, números y procesos con límite de tiempo.
use anyhow::{Context, Result, anyhow};
use chrono::{DateTime, Local, NaiveDate, NaiveDateTime, TimeZone};
use regex::Regex;
use serde_json::Value;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};

/// Expresión regular compilada una sola vez.
#[macro_export]
macro_rules! re {
    ($pat:expr) => {{
        static R: std::sync::LazyLock<regex::Regex> = std::sync::LazyLock::new(|| regex::Regex::new($pat).unwrap());
        &*R
    }};
}

// --- JSON -------------------------------------------------------------------

/// Texto de una clave; vacío si falta, es null, false o 0 (igual que `str(x or "")`).
pub fn gs(v: &Value, k: &str) -> String {
    vs(v.get(k).unwrap_or(&Value::Null))
}

pub fn vs(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Number(n) if n.as_f64() != Some(0.0) => n.to_string(),
        Value::Bool(true) => "true".into(),
        Value::Array(_) | Value::Object(_) => v.to_string(),
        _ => String::new(),
    }
}

/// Texto de una clave con valor por defecto si queda vacío.
pub fn gsd(v: &Value, k: &str, default: &str) -> String {
    let s = gs(v, k);
    if s.is_empty() { default.to_string() } else { s }
}

pub fn num(v: &Value) -> Option<f64> {
    match v {
        Value::Number(n) => n.as_f64(),
        Value::String(s) => s.trim().parse().ok(),
        Value::Bool(b) => Some(*b as i32 as f64),
        _ => None,
    }
}

pub fn gf(v: &Value, k: &str) -> f64 {
    v.get(k).and_then(num).unwrap_or(0.0)
}

pub fn gi(v: &Value, k: &str) -> i64 {
    gf(v, k) as i64
}

/// Verdadero/falso con las reglas de Python (vacío, 0 y null son falsos).
pub fn truthy(v: Option<&Value>) -> bool {
    match v {
        None | Some(Value::Null) => false,
        Some(Value::Bool(b)) => *b,
        Some(Value::Number(n)) => n.as_f64() != Some(0.0),
        Some(Value::String(s)) => !s.is_empty(),
        Some(Value::Array(a)) => !a.is_empty(),
        Some(Value::Object(o)) => !o.is_empty(),
    }
}

pub fn gb(v: &Value, k: &str) -> bool {
    truthy(v.get(k))
}

pub fn arr<'a>(v: &'a Value, k: &str) -> &'a [Value] {
    v.get(k).and_then(Value::as_array).map(Vec::as_slice).unwrap_or(&[])
}

pub fn strs(v: &Value, k: &str) -> Vec<String> {
    arr(v, k).iter().map(vs).collect()
}

pub fn read_json(path: &Path) -> Option<Value> {
    serde_json::from_slice(&std::fs::read(path).ok()?).ok()
}

/// Escribe con archivo temporal y renombre: quien lea nunca ve un archivo a medias.
pub fn write_atomic(path: &Path, data: &[u8]) -> Result<()> {
    write_mode(path, data, 0o644)
}

/// Igual, pero solo el dueño de la Mac puede leer el archivo (claves y accesos).
pub fn write_secret(path: &Path, data: &[u8]) -> Result<()> {
    write_mode(path, data, 0o600)
}

fn write_mode(path: &Path, data: &[u8], mode: u32) -> Result<()> {
    use std::os::unix::fs::OpenOptionsExt;
    static N: AtomicU32 = AtomicU32::new(0);
    if let Some(p) = path.parent() {
        std::fs::create_dir_all(p)?;
    }
    let name = path.file_name().unwrap_or_default().to_string_lossy().to_string();
    let tmp = path.with_file_name(format!(".{name}.{}-{}.tmp", std::process::id(), N.fetch_add(1, Ordering::Relaxed)));
    let res = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(mode)
        .open(&tmp)
        .and_then(|mut f| f.write_all(data))
        .and_then(|_| std::fs::rename(&tmp, path));
    if res.is_err() {
        let _ = std::fs::remove_file(&tmp);
    }
    res.with_context(|| format!("No se pudo guardar {}", path.display()))
}

pub fn write_json(path: &Path, v: &Value) -> Result<()> {
    write_atomic(path, (serde_json::to_string_pretty(v)? + "\n").as_bytes())
}

// --- Texto ------------------------------------------------------------------

/// Primeros `n` caracteres.
pub fn cut(s: &str, n: usize) -> String {
    s.chars().take(n).collect()
}

/// Últimos `n` caracteres.
pub fn tail(s: &str, n: usize) -> String {
    let c = s.chars().count();
    s.chars().skip(c.saturating_sub(n)).collect()
}

/// 12345 -> 12,345
pub fn miles(n: i64) -> String {
    let s = n.abs().to_string();
    let mut out = String::new();
    for (i, c) in s.chars().enumerate() {
        if i > 0 && (s.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    if n < 0 { format!("-{out}") } else { out }
}

pub fn parse_env_text(raw: &str) -> Vec<(String, String)> {
    raw.lines()
        .filter_map(|l| {
            let l = l.trim();
            if l.is_empty() || l.starts_with('#') {
                return None;
            }
            let (k, v) = l.split_once('=')?;
            Some((k.trim().to_string(), v.trim().trim_matches('"').trim_matches('\'').to_string()))
        })
        .collect()
}

pub fn read_lossy(path: &Path) -> Option<String> {
    Some(String::from_utf8_lossy(&std::fs::read(path).ok()?).into_owned())
}

/// Redondeo a `n` decimales igual que `round()` de Python.
pub fn round(x: f64, n: usize) -> f64 {
    format!("{x:.n$}").parse().unwrap_or(x)
}

pub fn re_i(pat: &str) -> Option<Regex> {
    regex::RegexBuilder::new(pat).case_insensitive(true).build().ok()
}

// --- Fechas -----------------------------------------------------------------

pub fn iso(dt: DateTime<Local>) -> String {
    dt.format("%Y-%m-%dT%H:%M:%S").to_string()
}

pub fn now_iso() -> String {
    iso(Local::now())
}

pub fn local(n: NaiveDateTime) -> Option<DateTime<Local>> {
    Local.from_local_datetime(&n).earliest()
}

/// Lee fechas ISO con o sin zona horaria. Sin zona se toma como hora local.
pub fn parse_dt(raw: &str) -> Option<DateTime<Local>> {
    let s = raw.trim();
    if s.is_empty() {
        return None;
    }
    if let Ok(d) = DateTime::parse_from_rfc3339(s) {
        return Some(d.with_timezone(&Local));
    }
    if let Ok(d) = DateTime::parse_from_str(s, "%Y-%m-%dT%H:%M:%S%.f%z") {
        return Some(d.with_timezone(&Local));
    }
    parse_naive(s).and_then(local)
}

pub fn parse_naive(s: &str) -> Option<NaiveDateTime> {
    ["%Y-%m-%dT%H:%M:%S%.f", "%Y-%m-%d %H:%M:%S%.f", "%Y-%m-%dT%H:%M"]
        .iter()
        .find_map(|f| NaiveDateTime::parse_from_str(s, f).ok())
        .or_else(|| NaiveDate::parse_from_str(s, "%Y-%m-%d").ok()?.and_hms_opt(0, 0, 0))
}

pub fn epoch() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default().as_secs_f64()
}

pub fn random<const N: usize>() -> Result<[u8; N]> {
    let mut b = [0u8; N];
    std::fs::File::open("/dev/urandom")?.read_exact(&mut b)?;
    Ok(b)
}

// --- Archivos ---------------------------------------------------------------

pub fn mtime(p: &Path) -> f64 {
    std::fs::metadata(p)
        .and_then(|m| m.modified())
        .ok()
        .and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok())
        .map_or(0.0, |d| d.as_secs_f64())
}

pub fn ls(dir: &Path) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> =
        std::fs::read_dir(dir).map(|r| r.flatten().map(|e| e.path()).collect()).unwrap_or_default();
    v.sort();
    v
}

pub fn fname(p: &Path) -> String {
    p.file_name().unwrap_or_default().to_string_lossy().into_owned()
}

pub fn stem(p: &Path) -> String {
    p.file_stem().unwrap_or_default().to_string_lossy().into_owned()
}

pub fn ext(p: &Path) -> String {
    p.extension().unwrap_or_default().to_string_lossy().to_lowercase()
}

pub fn ps(p: &Path) -> String {
    p.to_string_lossy().into_owned()
}

pub fn rm(p: &Path) {
    let _ = std::fs::remove_file(p);
}

pub fn resolve(p: &Path) -> PathBuf {
    std::fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf())
}

// --- Procesos ---------------------------------------------------------------

pub struct Out {
    pub ok: bool,
    pub stdout: Vec<u8>,
    pub stderr: String,
}

impl Out {
    /// Lo que dijo al fallar.
    pub fn fallo(&self) -> String {
        if self.stderr.is_empty() { self.text() } else { self.stderr.clone() }
    }
    pub fn text(&self) -> String {
        String::from_utf8_lossy(&self.stdout).into_owned()
    }
}

/// Cierra los procesos que abrió `pid` (npx deja a Remotion y a Chrome vivos si solo se cierra npx).
fn cerrar_familia(pid: u32) {
    let hijos = Command::new("/usr/bin/pgrep").args(["-P", &pid.to_string()]).output();
    for h in hijos.iter().flat_map(|o| std::str::from_utf8(&o.stdout).unwrap_or("").split_whitespace()).filter_map(|x| x.parse().ok()) {
        cerrar_familia(h);
        unsafe { libc::kill(h as i32, libc::SIGKILL) };
    }
}

/// Ejecuta un comando, captura su salida y lo detiene si pasa de `secs` segundos.
pub fn run(cmd: &mut Command, input: Option<&str>, secs: u64) -> Result<Out> {
    let name = cmd.get_program().to_string_lossy().into_owned();
    cmd.stdin(if input.is_some() { Stdio::piped() } else { Stdio::null() })
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut child = cmd.spawn().with_context(|| format!("No se pudo ejecutar {name}"))?;
    let writer = input.map(|t| {
        let mut si = child.stdin.take().unwrap();
        let t = t.to_string();
        std::thread::spawn(move || {
            let _ = si.write_all(t.as_bytes());
        })
    });
    let mut so = child.stdout.take().unwrap();
    let mut se = child.stderr.take().unwrap();
    let ho = std::thread::spawn(move || {
        let mut b = Vec::new();
        let _ = so.read_to_end(&mut b);
        b
    });
    let he = std::thread::spawn(move || {
        let mut b = Vec::new();
        let _ = se.read_to_end(&mut b);
        b
    });
    let start = Instant::now();
    let mut nap = 2;
    let status = loop {
        if let Some(s) = child.try_wait()? {
            break s;
        }
        if start.elapsed() > Duration::from_secs(secs) {
            cerrar_familia(child.id());
            let _ = child.kill();
            let _ = child.wait();
            return Err(anyhow!("{} excedió {secs} s", Path::new(&name).file_name().unwrap_or_default().to_string_lossy()));
        }
        std::thread::sleep(Duration::from_millis(nap));
        nap = (nap * 2).min(50);
    };
    if let Some(w) = writer {
        let _ = w.join();
    }
    Ok(Out {
        ok: status.success(),
        stdout: ho.join().unwrap_or_default(),
        stderr: String::from_utf8_lossy(&he.join().unwrap_or_default()).into_owned(),
    })
}

pub fn args(bin: &str, a: &[String]) -> Command {
    let mut c = Command::new(bin);
    c.args(a);
    c
}

/// Lo mismo que `args`, pero en los núcleos de bajo consumo de la Mac (el autor, 26 dic 2026).
/// Para trabajo largo que nadie espera. BAJO_CONSUMO=0 lo apaga; sin taskpolicy (Linux) corre normal.
pub fn args_bajo(bin: &str, a: &[String]) -> Command {
    let apagado = matches!(crate::config::env("BAJO_CONSUMO").to_lowercase().as_str(), "0" | "no" | "false" | "off");
    if apagado || !Path::new(TASKPOLICY).exists() {
        return args(bin, a);
    }
    let mut c = Command::new(TASKPOLICY);
    c.args(["-b", bin]).args(a);
    c
}

const TASKPOLICY: &str = "/usr/sbin/taskpolicy";

/// Lista de argumentos mezclando textos y rutas.
#[macro_export]
macro_rules! sv {
    ($($x:expr),* $(,)?) => { vec![$(($x).to_string()),*] };
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn el_tope_de_tiempo_cierra_tambien_a_los_hijos() {
        let r = run(Command::new("/bin/sh").args(["-c", "(/bin/sleep 98.7531 & wait); true"]), None, 1);
        assert!(r.is_err());
        std::thread::sleep(Duration::from_millis(200));
        let o = Command::new("/usr/bin/pgrep").args(["-f", "sleep 98.7531"]).output().unwrap();
        assert!(o.stdout.is_empty());
    }
    use serde_json::json;

    #[test]
    fn el_bajo_consumo_no_cambia_lo_que_se_ejecuta() {
        let o = run(&mut args_bajo("/bin/echo", &sv!["hola", "a b"]), None, 20).unwrap();
        assert!(o.ok);
        assert_eq!(o.text().trim(), "hola a b");
    }

    #[test]
    fn redondeo_como_python() {
        assert_eq!(round(2.675, 2), 2.67);
        assert_eq!(round(0.5, 0), 0.0);
        assert_eq!(round(16.6349, 2), 16.63);
    }

    #[test]
    fn valores_vacios() {
        let v = json!({"a": null, "b": 0, "c": "x", "d": [], "e": 3});
        assert_eq!((gs(&v, "a"), gs(&v, "b"), gs(&v, "c"), gs(&v, "e")), ("".into(), "".into(), "x".into(), "3".into()));
        assert!(!gb(&v, "d") && gb(&v, "e") && !gb(&v, "zz"));
    }

    #[test]
    fn fechas() {
        assert_eq!(iso(parse_dt("2026-12-25T22:38:41").unwrap()), "2026-12-25T22:38:41");
        assert_eq!(parse_dt("2026-12-25T22:38:41+0000"), parse_dt("2026-12-25T22:38:41Z"));
        assert!(parse_dt("").is_none() && parse_dt("mañana").is_none());
    }

    #[test]
    fn numeros_con_miles() {
        assert_eq!((miles(999), miles(1234567), miles(-1000)), ("999".into(), "1,234,567".into(), "-1,000".into()));
    }
}
