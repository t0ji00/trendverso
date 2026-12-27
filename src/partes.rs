//! Videos de YouTube en dos partes y estilo de palitos.
use crate::config::*;
use crate::util::*;
use crate::{log, re, sv, tx};
use anyhow::{Context, Result, bail};
use chrono::{DateTime, Local};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

fn j(p: &Path) -> Value {
    read_json(p).unwrap_or_default()
}

pub fn datos(run: &Path) -> Value {
    j(&run.join("parte.json"))
}

pub fn actual() -> u8 {
    match env("TV_PARTE").as_str() {
        _ if env("TV_PLATAFORMA") != "youtube" => 0,
        "1" => 1,
        "2" => 2,
        _ => 0,
    }
}

pub fn iniciar(run: &Path) -> Result<()> {
    if env("TV_PLATAFORMA") != "youtube" || env("TV_PARTE") == "0" {
        return Ok(());
    }
    let nf = env("TV_NICHO_FILE");
    if !nf.is_empty() && read_lossy(Path::new(&nf)).is_some_and(|t| t.contains("VIDEO ÚNICO")) {
        set_env("TV_PARTE", "0");
        return Ok(());
    }
    set_env("TV_PARTE", "1");
    write_atomic(&run.join("parte.json"), br#"{"parte": 1}"#)
}

pub fn retomar(run: &Path) {
    let d = datos(run);
    if !gb(&d, "parte") {
        return set_env("TV_PARTE", "0");
    }
    set_env("TV_PARTE", &gi(&d, "parte").to_string());
    if gb(&d, "de") {
        set_env("TV_PARTE_DE", &ps(&root("output").join(gs(&d, "de"))));
    }
}

pub fn lineas(run: &Path) -> Vec<String> {
    arr(&j(&run.join("story.json")), "scenes")
        .iter()
        .flat_map(|s| arr(s, "lines").iter().map(|l| gs(l, "text")).collect::<Vec<_>>())
        .filter(|t| !t.is_empty())
        .collect()
}

pub fn regla() -> String {
    let comun = tx!("partes.regla.comun");
    match actual() {
        1 => tx!("partes.regla.t"; comun),
        2 => {
            let p1 = PathBuf::from(env("TV_PARTE_DE"));
            let voz = if p1.is_dir() { cut(&lineas(&p1).join(" "), 2600) } else { String::new() };
            let dicho = if voz.is_empty() {
                voz
            } else {
                format!("\nLO QUE SE DIJO EN LA PARTE 1 (título: «{}»): {voz}", gs(&j(&p1.join("story.json")), "title"))
            };
            tx!("partes.regla.t2"; comun, dicho)
        }
        _ => String::new(),
    }
}

pub fn control() -> &'static str {
    match actual() {
        1 => tx!("partes.control.t"),
        2 => tx!("partes.control.t2"),
        _ => "",
    }
}

fn pon(n: u8, t: &str, tope: usize) -> String {
    let t = re!(r"(?i)\s*[-–—|·:]?\s*[\(\[]?\bparte\s*(?:[12]|uno|dos)\b[\)\]]?").replace_all(t, "");
    let t = t.trim();
    let (base, cola) = match re!(r"\s*(#\w+\s*)+$").find(t) {
        Some(m) => (&t[..m.start()], m.as_str().trim()),
        None => (t, ""),
    };
    let mut base = base.trim_end_matches([' ', '.']).to_string();
    let fin = format!(" (Parte {n})") + &if cola.is_empty() { String::new() } else { format!(" {cola}") };
    let nf = fin.chars().count();
    if base.chars().count() + nf > tope {
        let c = cut(&base, tope.saturating_sub(nf + 1));
        base = c.rsplit_once(' ').map_or(c.as_str(), |x| x.0).trim_end_matches([' ', ',', ';', ':', '¿', '¡']).to_string() + "…";
    }
    base + &fin
}

/// Pone "(Parte N)" en el título y las descripciones. Devuelve el título nuevo.
pub fn titular(run: &Path) -> Result<Option<String>> {
    let n = actual();
    if n == 0 {
        return Ok(None);
    }
    let mut nuevo = None;
    let f = run.join("story.json");
    let mut s = j(&f);
    if s.is_object() {
        let t = pon(n, &gs(&s, "title"), 95);
        s["title"] = json!(t);
        write_json(&f, &s)?;
        nuevo = Some(t);
    }
    let f = run.join("descripciones.json");
    let mut d = j(&f);
    if d.is_object() {
        if gb(&d, "youtube_titulo") {
            d["youtube_titulo"] = json!(pon(n, &gs(&d, "youtube_titulo"), 95));
        }
        let ya = re_i(&format!(r"\bparte\s*({n}|{})\b", if n == 1 { "uno" } else { "dos" })).unwrap();
        for k in ["facebook", "instagram", "youtube_descripcion", "tiktok"] {
            let v = gs(&d, k);
            if !v.is_empty() && !ya.is_match(&v) {
                d[k] = json!(format!("Parte {n} de 2. {v}"));
            }
        }
        write_json(&f, &d)?;
    }
    Ok(nuevo)
}

/// minúsculas y guiones
pub fn slug(t: &str, n: usize) -> String {
    cut(&re!(r"[^a-z0-9]+").replace_all(&t.to_lowercase(), "-"), n).trim_matches('-').to_string()
}

/// Archivo y texto del tema de la parte 2.
fn tema_segunda(run: &Path) -> (String, String) {
    let t = gsd(&j(&run.join("story.json")), "title", &fname(run));
    let t = re!(r"\s*\(Parte 1\)").replace_all(&t, "").into_owned();
    let n = format!("000-youtube-{}-parte2.txt", slug(&t, 40));
    (n, format!("[YOUTUBE] TEMA FIJO: {t} (Parte 2).\nPARTE 2 DE: {}\nVOZ: normal\n", fname(run)))
}

/// El tema de la parte 2 si lo que se está dibujando ahora es una parte 1.
pub fn por_venir() -> Option<(String, String)> {
    let r = ls(&root("output")).into_iter().filter(|d| d.is_dir() && fname(d).starts_with('2')).next_back()?;
    let dibuja = r.join("video3d").is_dir() && !r.join("video.mp4").exists();
    (gi(&datos(&r), "parte") == 1 && dibuja && !r.join("parte2.txt").exists()).then(|| tema_segunda(&r))
}

pub fn es_segunda(tema: &str) -> bool {
    tema.contains("PARTE 2 DE:")
}

/// Carpeta de la parte 2 dentro de `base`, sin avisar todavía a la parte 1.
pub fn adelantar(nf: &Path, base: &Path) -> Result<PathBuf> {
    let p1 = primera(nf)?;
    animacion_de(&p1);
    carpeta_segunda(&p1, base)
}

/// La parte 1 sabe cuál es su parte 2.
pub fn anotar_segunda(run: &Path) -> Result<()> {
    let d = datos(run);
    if gi(&d, "parte") != 2 {
        return Ok(());
    }
    write_atomic(&root("output").join(gs(&d, "de")).join("parte2.txt"), (fname(run) + "\n").as_bytes())
}

pub fn crear_segunda(run: &Path) -> Result<()> {
    if gi(&datos(run), "parte") != 1 || run.join("parte2.txt").exists() {
        return Ok(());
    }
    if run.join("retener.txt").exists() {
        log!("partes", "La parte 1 quedó retenida: no pongo la parte 2 en la cola.");
        return Ok(());
    }
    let (n, t) = tema_segunda(run);
    let f = logs().join("temas").join(n);
    write_atomic(&f, t.as_bytes())?;
    log!("partes", "Parte 1 lista. La parte 2 va de primera en la cola: {}", fname(&f));
    Ok(())
}

/// La parte 2 nunca se programa antes que la 1.
pub fn fecha_minima(run: &Path, red: &str, jobs: &[Value]) -> Option<DateTime<Local>> {
    let d = datos(run);
    if gi(&d, "parte") != 2 {
        return None;
    }
    jobs.iter()
        .filter(|x| gs(x, "run_name") == gs(&d, "de") && gs(x, "platform") == red && !matches!(gs(x, "status").as_str(), "cancelled" | "failed"))
        .map(|x| gs(x, "scheduled_at"))
        .max()
        .and_then(|t| parse_dt(&t))
}

fn primera(nf: &Path) -> Result<PathBuf> {
    let txt = read_lossy(nf).context("no encuentro el tema")?;
    let m = re!(r"PARTE 2 DE:\s*(\S.*)").captures(&txt).context("el tema no dice de qué video es la parte 2")?;
    let p1 = root("output").join(m[1].trim());
    if !p1.is_dir() {
        bail!("No encuentro la parte 1: {}", fname(&p1));
    }
    Ok(p1)
}

fn carpeta_segunda(p1: &Path, base: &Path) -> Result<PathBuf> {
    let n = fname(p1);
    let nom = re!(r"^\d{8}-\d{6}-").replace(&n, "");
    let nom = re!(r"-?parte-?1?$").replace(&nom, "");
    let d = base.join(format!("{}-{}-parte-2", Local::now().format("%Y%m%d-%H%M%S"), cut(&nom, 40).trim_matches('-')));
    std::fs::create_dir_all(&d)?;
    for x in ["pick.json", "investigacion.json", "trends.json", "plataforma.txt", "marca.txt"] {
        if p1.join(x).exists() {
            std::fs::copy(p1.join(x), d.join(x))?;
        }
    }
    write_atomic(&d.join("parte.json"), json!({"parte": 2, "de": n}).to_string().as_bytes())?;
    Ok(d)
}

/// La parte 2 se anima igual que la 1.
fn animacion_de(p1: &Path) {
    if p1.join("video3d").is_dir() {
        set_env("TV_3D_COMPLETO", "1");
    } else if let Some(a) = read_lossy(&p1.join("animacion.txt")).filter(|a| a.trim().starts_with("hf:")) {
        set_env("ANIMACION", &a.trim().replace(' ', ""));
    }
}

fn preparar(nf: &Path) -> Result<(PathBuf, &'static str)> {
    let p1 = primera(nf)?;
    let ya = p1.join("parte2.txt");
    if let Some(n) = read_lossy(&ya) {
        let d = root("output").join(n.trim());
        if d.is_dir() && !d.join("video.mp4").exists() {
            let paso = if d.join("adelanto.json").exists() && !d.join("storyboard.json").exists() {
                "voz_lista"
            } else if d.join("audio/mix.wav").exists() && d.join("storyboard.json").exists() {
                "montaje"
            } else if d.join("revision_guion.json").exists() {
                "editor"
            } else {
                "productor"
            };
            return Ok((d, paso));
        }
    }
    let d = carpeta_segunda(&p1, &root("output"))?;
    write_atomic(&ya, (fname(&d) + "\n").as_bytes())?;
    Ok((d, "productor"))
}

/// Deja los diseños de la parte 1 a mano para que la 2 se vea igual.
pub fn referencias(run: &Path, destino: &Path) -> String {
    let d = datos(run);
    if gi(&d, "parte") != 2 {
        return String::new();
    }
    let (p1, out) = (root("output").join(gs(&d, "de")), destino.join("parte1"));
    let _ = std::fs::create_dir_all(&out);
    let mut fs = vec![p1.join("libre_Actual.tsx"), p1.join("hoja_contacto.jpg"), p1.join("video3d/guion.py")];
    fs.extend(ls(&p1.join("libre_src")).into_iter().filter(|f| ext(f).starts_with("ts")));
    for f in fs.iter().filter(|f| f.is_file()) {
        let _ = std::fs::copy(f, out.join(fname(f)));
    }
    tx!("partes.referencias.t"; ps(&out))
}

/// `trendverso partes`: hace la parte 2 a partir de su tema.
pub fn main() -> i32 {
    match preparar(Path::new(&env("TV_NICHO_FILE"))) {
        Err(e) => {
            eprintln!("{e}");
            1
        }
        Ok((d, paso)) => {
            let p1 = root("output").join(gs(&datos(&d), "de"));
            animacion_de(&p1);
            crate::flujo::main(&sv!["--live", "--resume", ps(&d), "--from", paso, "--until", "evaluador"])
        }
    }
}

// --- Palitos 3D --------------------------------------------------------------

pub fn palitos(run: Option<&Path>) -> bool {
    let si = matches!(env("TV_PALITOS").to_lowercase().as_str(), "1" | "si" | "sí");
    if let Some(r) = run {
        let f = r.join("palitos.txt");
        if f.exists() {
            set_env("TV_PALITOS", "1");
            return true;
        }
        if si && r.is_dir() {
            let _ = write_atomic(&f, "ESTILO: PALITOS 3D\n".as_bytes());
        }
    }
    si
}

pub fn regla_palitos() -> String {
    if !palitos(None) {
        return String::new();
    }
    read_lossy(&root("marca/palitos/LEEME.md")).unwrap_or_default().trim().to_string()
}

/// Las miniaturas de las cuatro redes salen de la portada del video.
pub fn miniaturas(run: &Path) -> bool {
    let (base, d) = (run.join("miniatura_palitos.png"), run.join("miniaturas"));
    let base = if base.exists() { base } else { run.join("miniatura.png") };
    if !base.exists() || std::fs::create_dir_all(&d).is_err() {
        return false;
    }
    for k in ["tiktok", "facebook", "instagram"] {
        let _ = std::fs::copy(&base, d.join(format!("miniatura_{k}.png")));
    }
    let _ = crate::media::ff(&sv![
        "-i", ps(&base), "-filter_complex", tx!("palitos.miniaturas.t"), "-frames:v", "1", ps(&d.join("miniatura_youtube.png")),
    ]);
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn titulos() {
        assert_eq!(pon(1, "El robo del siglo - Parte 2 #shorts", 95), "El robo del siglo (Parte 1) #shorts");
        let t = pon(2, &"palabra larga ".repeat(12), 60);
        assert!(t.ends_with("… (Parte 2)") && t.chars().count() <= 60, "{t}");
    }
}
