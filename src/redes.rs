//! Agenda de publicaciones: datos de cada video, hueco libre, cola y publicación en cada red.
//! Todo pasa por aquí para que nada salga dos veces ni en la cuenta de otra marca.
use crate::config::*;
use crate::textos::dumps_in;
use crate::util::*;
use crate::{cuentas, dato, http, instagram, log, media, meta, partes, re, sv, tiktok, tx, youtube};
use anyhow::{Context, Result, anyhow, bail};
use chrono::{DateTime, Duration, FixedOffset, Local, NaiveTime, TimeZone, Utc};
use serde_json::{Map, Value, json};
use std::collections::{BTreeMap, HashSet};
use std::path::{Path, PathBuf};

pub type Fecha = DateTime<FixedOffset>;

/// Hora de República Dominicana (UTC-4 todo el año), esté donde esté la Mac.
pub fn zona() -> FixedOffset {
    FixedOffset::west_opt(4 * 3600).unwrap()
}

pub fn ahora() -> Fecha {
    Utc::now().with_timezone(&zona())
}

/// "2026-12-26T08:00"
pub fn corta(f: Fecha) -> String {
    f.format("%Y-%m-%dT%H:%M").to_string()
}

pub fn fecha(s: &str) -> Option<Fecha> {
    let s = s.trim().replace(' ', "T");
    if let Ok(d) = DateTime::parse_from_rfc3339(&s) {
        return Some(d.with_timezone(&zona()));
    }
    zona().from_local_datetime(&parse_naive(&s)?).single()
}

fn jobs_file() -> PathBuf {
    logs().join("schedule_jobs.json")
}
pub fn calendario_file() -> PathBuf {
    logs().join("calendario.json")
}
fn publicados_file() -> PathBuf {
    logs().join("publicados.json")
}

/// Candado entre procesos (el Studio y el programador de macOS); se suelta al cerrarse.
pub fn candado(nombre: &str, esperar: bool) -> Result<Option<std::fs::File>> {
    use std::os::fd::AsRawFd;
    std::fs::create_dir_all(logs())?;
    let f = std::fs::OpenOptions::new().create(true).truncate(false).write(true).open(logs().join(nombre))?;
    // SAFETY: el descriptor es de `f`, que sigue abierto
    let r = unsafe { libc::flock(f.as_raw_fd(), if esperar { libc::LOCK_EX } else { libc::LOCK_EX | libc::LOCK_NB }) };
    if r != 0 && esperar {
        bail!("No pude tomar el candado {nombre}");
    }
    Ok((r == 0).then_some(f))
}

// --- Ajustes ----------------------------------------------------------------

fn es_hora(s: &str) -> bool {
    re!(r"^\d{2}:\d{2}$").is_match(s) && NaiveTime::parse_from_str(s, "%H:%M").is_ok()
}

fn horas_validas(v: &Value) -> Vec<String> {
    v.as_array().into_iter().flatten().map(|x| vs(x).trim().to_string()).filter(|h| es_hora(h)).collect()
}

fn es_red(r: &str) -> bool {
    dato!("social_scheduler", "VALID_PLATFORMS").as_array().unwrap().iter().any(|x| x == r)
}

pub fn ajustes() -> Value {
    let raw = read_json(&logs().join("scheduler_config.json"));
    let raw = raw.as_ref().filter(|r| r.is_object());
    let si = |k: &str, sin: bool, falta: bool| raw.map_or(sin, |r| r.get(k).map_or(falta, |v| truthy(Some(v))));
    let mut slots = json!({});
    for r in dato!("social_scheduler", "VALID_PLATFORMS").as_array().unwrap() {
        let r = r.as_str().unwrap();
        let h = raw.map(|x| horas_validas(&x["slots"][r])).unwrap_or_default();
        slots[r] = if h.is_empty() { json!(["08:00"]) } else { json!(h) };
    }
    json!({
        "auto_scheduler_enabled": si("auto_scheduler_enabled", true, true),
        "auto_schedule_on_complete": si("auto_schedule_on_complete", true, true),
        "global_dry_run": si("global_dry_run", true, true),
        "slots": slots,
        "one_per_day": si("one_per_day", true, false),
        "respect_legacy_calendar": si("respect_legacy_calendar", true, true),
    })
}

pub fn guardar_ajustes(c: &Value) -> Result<Value> {
    let mut a = ajustes();
    for k in ["auto_scheduler_enabled", "auto_schedule_on_complete", "global_dry_run"] {
        if let Some(v) = c.get(k).filter(|v| !v.is_null()) {
            a[k] = json!(truthy(Some(v)));
        }
    }
    for (r, v) in c["slots"].as_object().into_iter().flatten() {
        let h = horas_validas(v);
        if es_red(r) && !h.is_empty() {
            a["slots"][r] = json!(h);
        }
    }
    write_json(&logs().join("scheduler_config.json"), &a)?;
    Ok(a)
}

// --- Trabajos ---------------------------------------------------------------

pub fn trabajos() -> Vec<Value> {
    match read_json(&jobs_file()) {
        Some(Value::Array(a)) => a,
        _ => vec![],
    }
}

/// Lee, cambia y guarda la agenda sin que otro proceso se meta en medio.
pub fn cambiar_trabajos<T>(f: impl FnOnce(&mut Vec<Value>) -> T) -> Result<T> {
    let _c = candado("jobs.lock", true)?;
    let mut j = match std::fs::read(jobs_file()) {
        Ok(d) => serde_json::from_slice(&d).context("logs/schedule_jobs.json está dañado; no lo toco")?,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => vec![],
        Err(e) => return Err(e.into()),
    };
    let r = f(&mut j);
    write_json(&jobs_file(), &json!(j))?;
    al_calendario(&j)?;
    Ok(r)
}

fn al_calendario(jobs: &[Value]) -> Result<()> {
    let mut cal = match read_json(&calendario_file()) {
        Some(Value::Object(m)) => Value::Object(m),
        Some(Value::Array(a)) => json!({"items": a}),
        _ => json!({}),
    };
    let mut items: Vec<Value> = arr(&cal, "items").iter().filter(|x| x.is_object() && !gb(x, "job_id")).cloned().collect();
    items.extend(jobs.iter().filter(|j| gs(j, "status") != "cancelled").map(|j| {
        let f = gs(j, "scheduled_at");
        let (d, h) = if f.len() >= 16 { (cut(&f, 10), f[11..16].to_string()) } else { (corta(ahora())[..10].into(), "08:00".into()) };
        json!({
            "job_id": j["id"], "run": j["run_name"], "title": j["title"], "platform": j["platform"], "marca": cuentas::marca_de(j, ""),
            "date": d, "time": h, "status": j["status"], "remote_url": j["remote_url"], "dry_run": gb(j, "dry_run"),
        })
    }));
    cal["items"] = json!(items);
    write_json(&calendario_file(), &cal)
}

fn guardar_uno(j: &Value) -> Result<()> {
    cambiar_trabajos(|t| t.iter_mut().filter(|x| x["id"] == j["id"]).for_each(|x| *x = j.clone()))
}

pub fn borrar(id: &str) -> Result<bool> {
    cambiar_trabajos(|t| {
        let n = t.len();
        t.retain(|j| gs(j, "id") != id);
        t.len() != n
    })
}

// --- Qué va a dónde -----------------------------------------------------------

pub fn origen(d: &Path) -> String {
    let v = read_lossy(&d.join("plataforma.txt")).unwrap_or_default().trim().to_lowercase();
    if dato!("social_scheduler", "REDES_PERMITIDAS").get(&v).is_some() || cuentas::cuentas().contains_key(&v) { v } else { String::new() }
}

/// Redes donde se agenda solo, en orden.
pub fn redes_de(origen: &str) -> Vec<String> {
    let fijas = strs(dato!("social_scheduler", "AUTO_AGENDA_POR_ORIGEN"), origen);
    if !fijas.is_empty() {
        return fijas;
    }
    let c = cuentas::cuentas().get(origen).cloned().unwrap_or_default();
    cuentas::REDES.iter().filter(|(_, k)| gb(&c, k)).map(|(r, _)| r.to_string()).collect()
}

pub fn permitida(d: &Path, red: &str) -> bool {
    if read_lossy(&d.join("solo_red.txt")).is_some_and(|t| !t.split_whitespace().any(|r| r == red)) {
        return false;
    }
    let o = origen(d);
    !o.is_empty() && redes_de(&o).iter().any(|r| r == red)
}

// --- Datos del video ------------------------------------------------------------

fn secciones(md: &str) -> Vec<(String, String)> {
    let mut o: Vec<(String, String)> = vec![];
    for l in md.lines() {
        if let Some(m) = re!(r"^##\s+(.+?)\s*$").captures(l) {
            o.push((m[1].trim().to_lowercase(), String::new()));
        } else if let Some(u) = o.last_mut() {
            u.1 += l;
            u.1.push('\n');
        }
    }
    o.iter_mut().for_each(|x| x.1 = x.1.trim().into());
    o
}

/// El video final de la carpeta: los de trabajo y las versiones viejas no cuentan.
pub fn mejor_video(d: &Path) -> Option<PathBuf> {
    let todos: Vec<PathBuf> = ls(d).into_iter().filter(|p| ext(p) == "mp4" && !fname(p).starts_with('.')).collect();
    let viejo = |p: &PathBuf| dato!("social_scheduler", "SKIP_VID").as_array().unwrap().iter().any(|s| fname(p).starts_with(s.as_str().unwrap()));
    let mut v: Vec<PathBuf> = todos.iter().filter(|p| !viejo(p)).cloned().collect();
    if v.is_empty() {
        v = todos;
    }
    let fin: Vec<PathBuf> = v.iter().filter(|p| fname(p) != "video.mp4").cloned().collect();
    (if fin.is_empty() { v } else { fin }).into_iter().max_by(|a, b| mtime(a).total_cmp(&mtime(b)))
}

pub fn mejor_mini(d: &Path, red: &str) -> Option<PathBuf> {
    let r = if red == "facebook_meme" { "facebook" } else { red };
    [
        format!("miniaturas/miniatura_{r}.png"),
        format!("miniaturas/miniatura_{r}.jpg"),
        "miniatura_vertical.png".into(),
        "miniatura.png".into(),
        "miniatura_horizontal.png".into(),
        "portada.png".into(),
    ]
    .iter()
    .map(|n| d.join(n))
    .find(|p| p.exists())
}

fn miniaturas(d: &Path) -> Vec<(String, PathBuf)> {
    let mut v: Vec<(String, PathBuf)> = ls(&d.join("miniaturas"))
        .into_iter()
        .filter(|p| p.is_file() && ["png", "jpg", "jpeg"].contains(&ext(p).as_str()) && !fname(p).starts_with(['_', '.']))
        .map(|p| (format!("miniaturas/{}", fname(&p)), p))
        .collect();
    for n in ["miniatura_vertical.png", "miniatura.png", "miniatura_horizontal.png", "portada.png"] {
        if d.join(n).is_file() {
            v.push((n.into(), d.join(n)));
        }
    }
    v
}

pub fn acortar(t: &str, max: usize) -> String {
    let n = |s: &str| s.chars().count();
    let t = re!(r"\n{3,}").replace_all(t.trim(), "\n\n").into_owned();
    if n(&t) <= max {
        return t;
    }
    let t = re!(r"\n\nCréditos de imágenes:|\n\nMúsica:").splitn(&t, 2).next().unwrap_or("").trim().to_string();
    if n(&t) <= max {
        return t;
    }
    let l: Vec<&str> = t.lines().map(str::trim).filter(|l| !l.is_empty()).collect();
    let mut cola = if l.len() > 1 && l[l.len() - 1].contains(['#', '?']) { l[l.len() - 1] } else { "" };
    let mut cabe = max as i64 - if cola.is_empty() { 0 } else { n(cola) as i64 + 2 } - 1;
    if cabe < 80 {
        cola = "";
        cabe = max as i64 - 1;
    }
    let src = if cola.is_empty() { &l[..] } else { &l[..l.len() - 1] }.join(" ");
    let c = cut(&src, cabe.max(0) as usize);
    let corte = c.rsplit_once(' ').map_or(c.as_str(), |x| x.0).trim_end_matches([' ', ',', ';', ':', '-']);
    let corte = if corte.is_empty() { c.trim_end() } else { corte };
    let r = if cola.is_empty() { format!("{corte}…") } else { format!("{corte}…\n\n{cola}") };
    cut(&r, max).trim().into()
}

/// Miniatura que pese menos del límite de YouTube.
fn preparar_mini(p: &Path) -> Result<(Vec<u8>, &'static str)> {
    let d = std::fs::read(p)?;
    let tipo = if ["jpg", "jpeg"].contains(&ext(p).as_str()) { "image/jpeg" } else { "image/png" };
    if d.len() <= 1_900_000 {
        return Ok((d, tipo));
    }
    let Ok(img) = image::load_from_memory(&d) else { return Ok((d, tipo)) };
    let rgb = img.to_rgb8();
    let mut o = vec![];
    for q in [90, 82, 74] {
        o.clear();
        image::codecs::jpeg::JpegEncoder::new_with_quality(&mut o, q).encode_image(&rgb)?;
        if o.len() <= 1_900_000 {
            break;
        }
    }
    Ok((o, "image/jpeg"))
}

fn consejo(id: &str, label: &str, st: &str, detail: String) -> Value {
    json!({"id": id, "label": label, "status": st, "detail": detail})
}

fn recomendaciones(red: &str, texto: &str, dur: Option<f64>, mini: Option<&Path>, srt: bool, meme: Option<&Path>) -> Vec<Value> {
    let (t, metas) = (texto.trim(), ["facebook", "instagram", "facebook_meme"].contains(&red));
    let n = t.chars().count();
    let mut o = vec![match (metas, n) {
        (true, 0) => consejo("caption_length", "Descripción < 400 chars", "fail", "Falta descripción: toda publicación debe incluir texto.".into()),
        (true, 1..=400) => consejo("caption_length", "Descripción < 400 chars", "ok", format!("{n}/400 caracteres (óptimo según Meta Insights).")),
        (true, _) => consejo("caption_length", "Descripción < 400 chars", "warn", format!("{n}/400 chars: acórtala debajo de 400 para mejorar Content quality y alcance.")),
        (_, 0) => consejo("caption_length", "Descripción presente", "fail", "Falta descripción para YouTube.".into()),
        _ => consejo("caption_length", "Descripción presente", "ok", format!("{n} caracteres listos.")),
    }];
    let cta = re!(r"(?i)\?|etiqueta|comenta|guarda|comparte|like|opinas|tú qué|sigue").is_match(t);
    o.push(consejo("engagement_cta", "Gancho + CTA (Like rate)", if cta { "ok" } else { "warn" }, if cta {
        "Incluye pregunta o llamado a interactuar.".into()
    } else {
        "Agrega una pregunta corta o CTA para impulsar likes y comentarios.".into()
    }));
    if red == "facebook_meme" {
        o.push(match meme {
            Some(m) => consejo("meme_image", "Imagen de meme lista", "ok", format!("Archivo: {}", fname(m))),
            None => consejo("meme_image", "Imagen de meme lista", "fail", "Falta post_meme.jpg / post_facebook.jpg.".into()),
        });
        return o;
    }
    let sweet = "Duración > 60s (+32% vistas)";
    o.push(match (metas, dur) {
        (true, None) => consejo("duration_sweet_spot", sweet, "warn", "No se pudo medir la duración del MP4.".into()),
        (true, Some(d)) if d > 60.0 => consejo("duration_sweet_spot", sweet, "ok", format!("{d:.1}s — dentro del sweet spot (>60s).")),
        (true, Some(d)) => consejo("duration_sweet_spot", sweet, "warn", format!("{d:.1}s — Meta Insights muestra +32% vistas en Reels >60s.")),
        (_, d) => consejo(
            "duration_sweet_spot",
            "Duración Shorts / Video",
            if d.is_some_and(|d| d >= 15.0) { "ok" } else { "warn" },
            d.map_or("Sin video".into(), |d| format!("{d:.1}s")),
        ),
    });
    o.push(consejo("closed_captions", "Subtítulos cerrados (.srt)", if srt { "ok" } else { "warn" }, if srt {
        "subtitles.srt detectado (se adjunta automáticamente en Meta).".into()
    } else {
        "No existe subtitles.srt; los Reels con closed captions rinden mejor.".into()
    }));
    o.push(match mini {
        Some(m) => consejo("thumbnail", "Miniatura del video", "ok", format!("Portada lista: {}", fname(m))),
        None => consejo("thumbnail", "Miniatura del video", "fail", "Falta miniatura generada en miniaturas/ o miniatura.png.".into()),
    });
    o
}

/// `str.title()` de Python.
pub fn titular(s: &str) -> String {
    let mut antes = false;
    s.chars()
        .flat_map(|c| {
            let v: Vec<char> = if antes { c.to_lowercase().collect() } else { c.to_uppercase().collect() };
            antes = c.is_alphabetic();
            v
        })
        .collect()
}

fn o_nulo(p: Option<&PathBuf>) -> Value {
    p.map_or(Value::Null, |p| json!(ps(p)))
}

/// Título, texto, miniatura y avisos de un video para una red.
pub fn datos_del_video(d: &Path, red: &str, fuente: &str) -> Result<Value> {
    let leer = |n: &str| read_json(&d.join(n)).unwrap_or(json!({}));
    let (st, dj, rev) = (leer("story.json"), leer("descripciones.json"), leer("review.json"));
    let sec = secciones(&read_lossy(&d.join("descripciones.md")).unwrap_or_default());
    let s = |k: &str| sec.iter().rev().find(|x| x.0 == k).map(|x| x.1.clone()).unwrap_or_default();
    let mut extra = String::new();
    if let Some(c) = sec.iter().find(|x| x.0.starts_with("créditos") || x.0.starts_with("creditos")).filter(|x| !x.1.is_empty()) {
        extra += &format!("\n\nCréditos de imágenes:\n{}", c.1);
    }
    let mus = read_lossy(&d.join("creditos_musica.txt")).unwrap_or_default().trim().to_string();
    if !mus.is_empty() {
        extra += &format!("\n\nMúsica:\n{mus}");
    }
    // YouTube puede llevar su propia versión, más grande
    let propio = Some(d.join("video_youtube.mp4")).filter(|v| red == "youtube" && v.is_file());
    let (video, mini) = (propio.or_else(|| mejor_video(d)), mejor_mini(d, red));
    let meme = ["post_meme.jpg", "post_facebook.jpg", "post_tarjeta.jpg"].iter().map(|n| d.join(n)).find(|p| p.is_file());
    let srt = Some(d.join("subtitles.srt")).filter(|p| p.is_file());
    let dur = video.as_ref().map(|v| media::dur(v)).filter(|x| *x > 0.0).map(|x| round(x, 2));
    let nombre = fname(d);
    let primero = |v: &[String]| v.iter().find(|x| !x.is_empty()).cloned().unwrap_or_default();
    let base = primero(&[gs(&st, "title"), titular(&nombre.chars().skip(16).collect::<String>().replace('-', " ")), nombre.clone()]).trim().to_string();
    let tags: Vec<String> = strs(&st, "hashtags").iter().filter(|t| !t.trim().is_empty()).map(|t| t.trim_start_matches('#').into()).collect();
    let con_extra = |t: &str| {
        let e = format!("{t}{extra}").trim().to_string();
        (e.chars().count() <= 400).then_some(e)
    };
    let (mut titulo, texto) = match red {
        "youtube" => {
            let (mut t, mut c) = (gs(&dj, "youtube_titulo").trim().to_string(), gs(&dj, "youtube_descripcion").trim().to_string());
            let y = s("youtube shorts");
            if t.is_empty() {
                if let Some(m) = re!(r"\*\*Título:\*\*\s*(.+)").captures(&y) {
                    t = m[1].trim().into();
                    c = re!(r"\*\*Título:\*\*\s*.+\n*").replace(&y, "").trim().into();
                }
            }
            if t.is_empty() {
                t = cut(&format!("{base} #Shorts"), 100);
            }
            t = re!(r"(?i)^(?:Resumen de (?:pel[ií]cula|serie):\s*)+(Resumen de (?:pel[ií]cula|serie):\s*)").replace(&t, "$1").into();
            if c.is_empty() {
                c = gsd(&st, "caption", &base);
                tags.iter().for_each(|h| c += &format!(" #{h}"));
            }
            (t, format!("{c}{extra}").trim().to_string())
        }
        "facebook" => {
            let r = primero(&[gs(&dj, "facebook"), s("facebook"), gs(&st, "caption"), base.clone()]).trim().to_string();
            (base, con_extra(&r).unwrap_or(r))
        }
        "facebook_meme" => {
            let r = primero(&[gs(&dj, "facebook_post"), s("facebook — post aparte"), gs(&dj, "facebook"), s("facebook"), base.clone()]);
            (base, r.trim().to_string())
        }
        "instagram" => {
            let r = primero(&[gs(&dj, "instagram"), s("instagram"), gs(&st, "caption"), base.clone()]).trim().to_string();
            (base, con_extra(&r).unwrap_or_else(|| cut(&r, 2200)))
        }
        "tiktok" => {
            let r = primero(&[gs(&dj, "tiktok"), gs(&st, "caption"), base.clone()]);
            (base, cut(r.trim(), 2200))
        }
        _ => bail!("Plataforma inválida: {red}"),
    };
    titulo = cut(&titulo, 100);
    let url = |rel: &str| format!("/media/{fuente}/{}/{}", http::quote(&nombre), rel.split('/').map(http::quote).collect::<Vec<_>>().join("/"));
    let rel = mini.as_ref().map(|m| ps(m.strip_prefix(d).unwrap_or(m))).unwrap_or_default();
    let recs = recomendaciones(red, &texto, dur, mini.as_deref(), srt.is_some(), meme.as_deref());
    let mut avisos: Vec<String> = recs.iter().filter(|r| gs(r, "status") != "ok").map(|r| gs(r, "detail")).collect();
    if rev.get("approved") == Some(&json!(false)) {
        let n = if rev["quality_score"].is_null() { "?".into() } else { rev["quality_score"].to_string() };
        avisos.insert(0, format!("El revisor rechazó el video (nota {n}/10)."));
    }
    if let Some(t) = read_lossy(&d.join("retener.txt")) {
        avisos.insert(0, format!("Marcado con retener.txt: {}", cut(&t, 140)));
    }
    let minis: Vec<Value> = miniaturas(d)
        .into_iter()
        .map(|(r, p)| json!({"rel": r, "label": stem(&p).replace('_', " "), "path": ps(&p), "url": url(&r)}))
        .collect();
    Ok(json!({
        "platform": red, "title": titulo, "caption": texto, "caption_length": texto.chars().count(),
        "max_recommended_caption": if ["facebook", "instagram", "facebook_meme"].contains(&red) { 400 } else { 5000 },
        "shortened_caption": acortar(&texto, 390), "tags": tags, "video_path": o_nulo(video.as_ref()), "thumb_path": o_nulo(mini.as_ref()),
        "thumb_rel": rel, "thumb_url": if rel.is_empty() { Value::Null } else { json!(url(&rel)) }, "available_thumbs": minis,
        "meme_path": o_nulo(meme.as_ref()), "meme_url": meme.as_ref().map(|m| url(&fname(m))), "srt_path": o_nulo(srt.as_ref()),
        "has_srt": srt.is_some(), "duration_s": dur, "recommendations": recs, "warnings": avisos,
    }))
}

// --- Hueco --------------------------------------------------------------------

/// Días y horas que ya tiene ocupados una cuenta.
fn ocupados(red: &str, marca: &str, jobs: &[Value], viejo_calendario: bool) -> (HashSet<String>, HashSet<String>) {
    let (mut horas, mut dias) = (HashSet::new(), HashSet::new());
    for j in jobs {
        if gs(j, "platform") == red && cuentas::marca_de(j, "") == marca && !["cancelled", "failed"].contains(&gs(j, "status").as_str()) {
            let f = gs(j, "scheduled_at");
            horas.insert(cut(&f, 16));
            dias.insert(cut(&f, 10));
        }
    }
    if viejo_calendario {
        let cal = read_json(&calendario_file()).unwrap_or_default();
        for x in cal.as_array().map(Vec::as_slice).unwrap_or_else(|| arr(&cal, "items")) {
            let uno = |a: &str, b: &str| gsd(x, a, &gs(x, b)).to_lowercase();
            let (mut r, tipo) = (uno("platform", "red"), uno("tipo", "type"));
            if r == "facebook" && tipo == "post" {
                r = "facebook_meme".into();
            }
            if gb(x, "job_id") || r != red || cuentas::marca_de(x, &r) != marca || (r == "instagram" && tipo == "historia") {
                continue;
            }
            let (d, h) = (cut(&uno("date", "fecha"), 10), cut(&uno("time", "hora"), 5));
            if d.len() == 10 {
                if h.len() == 5 {
                    horas.insert(format!("{d}T{h}"));
                }
                dias.insert(d);
            }
        }
    }
    (horas, dias)
}

fn elegir_hueco(desde: Fecha, horas: &[String], tomadas: &HashSet<String>, dias: &HashSet<String>, uno_al_dia: bool) -> Fecha {
    for d in 0..120 {
        let dia = desde.date_naive() + Duration::days(d);
        if uno_al_dia && dias.contains(&dia.to_string()) {
            continue;
        }
        for h in horas {
            let Ok(h) = NaiveTime::parse_from_str(h, "%H:%M") else { continue };
            let Some(c) = zona().from_local_datetime(&dia.and_time(h)).single() else { continue };
            if c >= desde && !tomadas.contains(&corta(c)) {
                return c;
            }
        }
    }
    desde + Duration::days(1)
}

/// Número de un clip corto de canicas: su carpeta termina en `-clip1`, `-clip2`…
fn n_clip(run: &str) -> Option<usize> {
    re!(r"-clip(\d+)$").captures(run)?[1].parse().ok()
}

/// My Marble World en YouTube, canicas y construcciones (el autor, 27 dic 2026): cada día un video completo a las 8:00 y, ese mismo día, sus clips si los tiene (las construcciones ya no llevan).
fn con_clips(red: &str, marca: &str) -> bool {
    red == "youtube" && marca == crate::construye::CUENTA
}

/// Cuándo sale un clip: el día de su video completo, a la hora que le toca. Si esa hora ya pasó, el primer día libre a esa hora.
fn hora_del_clip(run: &str, n: usize, jobs: &[Value], desde: Fecha) -> Result<Fecha> {
    let base = |r: &str| re!(r"^\d{8}-\d{6}-|-clip\d+$").replace_all(r, "").into_owned();
    let mios = |j: &&Value| gs(j, "platform") == "youtube" && !["cancelled", "failed"].contains(&gs(j, "status").as_str());
    let entero = jobs
        .iter()
        .filter(mios)
        .filter(|j| n_clip(&gs(j, "run_name")).is_none() && base(&gs(j, "run_name")) == base(run))
        .filter_map(|j| fecha(&gs(j, "scheduled_at")))
        .max()
        .context("Su video completo todavía no está agendado: este clip se agenda después.")?;
    let h = ["10:00", "12:00", "14:00"][n.saturating_sub(1) % 3];
    let c = fecha(&format!("{}T{h}", entero.date_naive())).context("La fecha no es válida")?;
    if c >= desde {
        return Ok(c);
    }
    let tomadas = jobs.iter().filter(mios).map(|j| cut(&gs(j, "scheduled_at"), 16)).collect();
    Ok(elegir_hueco(desde, &sv![h], &tomadas, &HashSet::new(), false))
}

pub fn hueco(red: &str, despues: Option<Fecha>, marca: &str, run: &str) -> Result<Value> {
    if !es_red(red) {
        bail!("Plataforma inválida: {red}");
    }
    let marca = if marca.is_empty() { gs(dato!("cuentas", "MARCA_LEGADO"), red) } else { marca.into() };
    let a = ajustes();
    let mut h = strs(&a["slots"], red);
    h.sort();
    let mut jobs = trabajos();
    let desde = despues.unwrap_or_else(ahora) + Duration::minutes(20);
    let clip = n_clip(run).filter(|_| con_clips(red, &marca));
    if con_clips(red, &marca) {
        // Un completo atrasado que sale por la tarde no le quita el día al nuevo (28-30 dic 2026)
        let en_turno = |j: &Value| n_clip(&gs(j, "run_name")).is_none() && h.iter().any(|x| gs(j, "scheduled_at").get(11..16) == Some(x));
        jobs.retain(|j| cuentas::marca_de(j, "") == marca && (clip.is_some() || en_turno(j)));
    }
    let c = if let Some(n) = clip {
        hora_del_clip(run, n, &jobs, desde)?
    } else {
        let (tomadas, dias) = ocupados(red, &marca, &jobs, gb(&a, "respect_legacy_calendar"));
        elegir_hueco(desde, &h, &tomadas, &dias, gb(&a, "one_per_day"))
    };
    Ok(json!({
        "platform": red, "scheduled_at": corta(c), "utc_rfc3339": c.with_timezone(&Utc).format("%Y-%m-%dT%H:%M:%SZ").to_string(),
        "unix_ts": c.timestamp(),
    }))
}

// --- Publicar -------------------------------------------------------------------

fn archivo_de(j: &Value, k: &str) -> Option<PathBuf> {
    Some(PathBuf::from(gs(j, k))).filter(|p| p.is_file())
}

fn a_youtube(j: &Value, f: Fecha) -> Result<Value> {
    let yt = youtube::Yt::de(&cuentas::marca_de(j, ""))?;
    let futuro = (f - ahora()).num_seconds() >= 300;
    let utc = f.with_timezone(&Utc).format("%Y-%m-%dT%H:%M:%SZ").to_string();
    let priv_ = cuentas::valor("YOUTUBE_PRIVACY");
    let id = yt.subir(&youtube::Subida {
        video: Path::new(&gs(j, "video_path")),
        titulo: &gsd(j, "title", "Trendverso #Shorts"),
        texto: &gs(j, "caption"),
        tags: strs(j, "tags"),
        privacidad: if priv_.is_empty() { "private" } else { &priv_ },
        fecha: futuro.then(|| utc.clone()),
    })?;
    // Desde aquí el video ya está arriba: un fallo de la portada o los subtítulos no lo invalida
    let mini = archivo_de(j, "thumb_path").is_some_and(|p| {
        preparar_mini(&p)
            .and_then(|(d, t)| yt.miniatura(&id, &d, t))
            .map_err(|e| log!("social", "YouTube subió {id}, pero la miniatura personalizada falló: {}", cut(&e.to_string(), 150)))
            .is_ok()
    });
    let sub = archivo_de(j, "srt_path").filter(|_| yt.completo()).is_some_and(|p| {
        yt.subtitulos(&id, &p).map_err(|e| log!("social", "YouTube subtítulos fallaron ({}); video subido igual.", cut(&e.to_string(), 120))).is_ok()
    });
    let que = if futuro { format!("Programado en YouTube para {utc}") } else { "Publicado en YouTube".into() };
    Ok(json!({
        "status": if futuro { "scheduled_native" } else { "published" }, "remote_id": id, "remote_url": format!("https://youtube.com/shorts/{id}"),
        "thumb_applied": mini, "captions_applied": sub, "detail": que + if mini { " · miniatura OK" } else { "" },
    }))
}

fn a_facebook(j: &Value, f: Fecha, meme: bool) -> Result<Value> {
    let falta = (f - ahora()).num_seconds();
    let futuro = falta >= 15 * 60;
    if falta > 29 * 86400 {
        bail!("Meta solo permite programar hasta 29 días hacia adelante.");
    }
    let (page, tok, _) = cuentas::creds_meta(&cuentas::marca_de(j, ""), "facebook")?;
    let st = if futuro { "scheduled_native" } else { "published" };
    let dia = f.format("%Y-%m-%d %H:%M");
    if meme {
        let (texto, ts) = (gs(j, "caption"), f.timestamp().to_string());
        let mut p = vec![("caption", texto.as_str()), ("published", if futuro { "false" } else { "true" })];
        if futuro {
            p.push(("scheduled_publish_time", &ts));
        }
        let r = meta::publicar_foto(&page, &tok, Path::new(&gs(j, "meme_path")), &p)?;
        let id = gsd(&r, "post_id", &gs(&r, "id"));
        let que = if futuro { format!("Meme programado en Facebook ({dia})") } else { "Meme publicado en Facebook".into() };
        return Ok(json!({"status": st, "remote_id": id, "remote_url": format!("https://www.facebook.com/{id}"), "detail": que}));
    }
    let video = PathBuf::from(gs(j, "video_path"));
    let seg = media::dur(&video);
    let (mini, srt) = (archivo_de(j, "thumb_path"), archivo_de(j, "srt_path"));
    let (id, url, con_mini, con_sub) = meta::Reel {
        page: &page,
        tok: &tok,
        video: &video,
        titulo: &cut(&gs(j, "title"), 100),
        texto: &gs(j, "caption"),
        mini: mini.as_deref(),
        srt: srt.as_deref(),
        segundos: if seg > 0.0 { seg } else { 60.0 },
        cuando: futuro.then(|| f.timestamp()),
    }
    .subir()?;
    let que = match (seg > 90.0, futuro) {
        (true, true) => "Video (>90s) programado en Facebook".into(),
        (true, _) => "Video publicado en Facebook".into(),
        (_, true) => format!("Reel programado nativamente en Facebook ({dia})"),
        _ => "Reel publicado en Facebook".to_string(),
    };
    Ok(json!({
        "status": st, "remote_id": id, "remote_url": url, "thumb_applied": con_mini, "captions_applied": con_sub,
        "detail": que + if con_mini { " · miniatura OK" } else { "" },
    }))
}

fn publicar(j: &Value, prueba: bool) -> Result<Value> {
    let red = gs(j, "platform");
    let f = fecha(&gs(j, "scheduled_at")).context("La fecha no es válida")?;
    let (campo, nombre, casa) = match red.as_str() {
        "youtube" => ("video_path", "YouTube", "https://studio.youtube.com/"),
        "facebook" => ("video_path", "Facebook", "https://www.facebook.com/"),
        "facebook_meme" => ("meme_path", "Facebook", "https://www.facebook.com/"),
        "instagram" => ("video_path", "Instagram", "https://www.instagram.com/"),
        "tiktok" => ("video_path", "TikTok", "https://publish.buffer.com/"),
        _ => bail!("Plataforma no soportada: {red}"),
    };
    if archivo_de(j, campo).is_none() {
        bail!("{} no encontrado para {nombre}: {}", if campo == "meme_path" { "Imagen" } else { "Video" }, gs(j, campo));
    }
    if prueba {
        return Ok(json!({
            "status": "dry_run", "remote_id": format!("dry_{red}"), "remote_url": casa,
            "detail": format!("[Simulación] Publicaría en {nombre} ({})", gs(j, "scheduled_at")),
        }));
    }
    match red.as_str() {
        "youtube" => a_youtube(j, f),
        "instagram" => instagram::publicar(j),
        "tiktok" => tiktok::publicar(j, f),
        _ => a_facebook(j, f, red == "facebook_meme"),
    }
}

fn clave_run(j: &Value) -> String {
    let nada = |k: &str| if j[k].is_null() { "None".into() } else { gs(j, k) };
    format!("{}:{}", nada("source"), nada("run_name"))
}

fn anotar_publicado(j: &Value, r: &Value) -> Result<()> {
    let mut reg = match std::fs::read(publicados_file()) {
        Ok(d) => serde_json::from_slice::<Value>(&d).context("logs/publicados.json está dañado")?,
        Err(_) => json!({}),
    };
    let mut dato = r.clone();
    dato["marca"] = json!(cuentas::marca_de(j, ""));
    dato["fecha"] = json!(now_iso());
    let k = clave_run(j);
    if !reg[&k].is_object() {
        reg[&k] = json!({});
    }
    reg[&k][gs(j, "platform")] = dato;
    write_json(&publicados_file(), &reg)
}

fn buscar(id: &str) -> Result<Value> {
    trabajos().into_iter().find(|j| gs(j, "id") == id).ok_or_else(|| anyhow!("Trabajo no encontrado: {id}"))
}

/// Publica un trabajo. `solo_pendiente`: si otro proceso ya lo atendió mientras esperaba, no lo repite.
pub fn ejecutar(id: &str, prueba: Option<bool>, solo_pendiente: bool) -> Result<Value> {
    let _c = candado("scheduler.lock", true)?;
    let mut j = buscar(id)?;
    if solo_pendiente && gs(&j, "status") != "scheduled_local" {
        return Ok(j);
    }
    let prueba = prueba.unwrap_or(gb(&j, "dry_run"));
    let red = gs(&j, "platform");
    let antes = read_json(&publicados_file()).unwrap_or_default()[clave_run(&j)][&red].clone();
    if !prueba && gb(&json!({"x": antes}), "x") && cuentas::marca_de(&antes, &red) == cuentas::marca_de(&j, "") {
        j["status"] = json!("published");
        j["remote_id"] = antes["remote_id"].clone();
        j["remote_url"] = antes["remote_url"].clone();
        j["detail"] = json!("Ya publicado anteriormente (idempotencia)");
        j["updated_at"] = json!(now_iso());
        guardar_uno(&j)?;
        return Ok(j);
    }
    let intentos = gi(&j, "attempts") + 1;
    j["attempts"] = json!(intentos);
    j["error"] = Value::Null;
    match publicar(&j, prueba) {
        Ok(r) => {
            for k in ["status", "remote_id", "remote_url", "detail"] {
                j[k] = r[k].clone();
            }
            for k in ["thumb_applied", "captions_applied"] {
                j[k] = json!(gb(&r, k));
            }
            j["dry_run"] = json!(prueba);
            if !prueba {
                if let Err(e) = anotar_publicado(&j, &r) {
                    log!("social", "No pude anotar la publicación: {e:#}");
                }
            }
        }
        Err(e) => {
            let e = e.to_string();
            j["status"] = json!(if red == "instagram" && !prueba && intentos < 3 { "scheduled_local" } else { "failed" });
            j["error"] = json!(cut(&e, 400));
            j["detail"] = json!(format!("Error: {}", cut(&e, 200)));
            log!("social", "Fallo ejecutando job {id} ({red}): {e}");
        }
    }
    j["updated_at"] = json!(now_iso());
    guardar_uno(&j)?;
    if red == "instagram" && !prueba && gs(&j, "status") == "published" {
        let d = gs(&j, "detail");
        match instagram::historia(&j) {
            Ok(h) => {
                j["story_id"] = json!(h);
                j["detail"] = json!(format!("{d} · historia OK"));
            }
            Err(e) => {
                j["detail"] = json!(format!("{d} · historia falló: {}", cut(&e.to_string(), 120)));
                log!("social", "Historia de Instagram falló para {id}: {}", cut(&e.to_string(), 200));
            }
        }
        guardar_uno(&j)?;
    }
    Ok(j)
}

#[derive(Default)]
pub struct Pedido<'a> {
    pub fuente: &'a str,
    pub red: &'a str,
    pub fecha: String,
    pub titulo: String,
    pub texto: String,
    pub tags: Option<Vec<String>>,
    pub mini: String,
    pub modo: String,
    pub prueba: Option<bool>,
}

/// Mete un video en la agenda; YouTube, Facebook y TikTok quedan programados allá mismo.
pub fn agendar(d: &Path, p: Pedido) -> Result<Value> {
    let d = resolve(d);
    let red = p.red;
    if !es_red(red) {
        bail!("Plataforma inválida: {red}");
    }
    if !permitida(&d, red) {
        let o = origen(&d);
        let o = if o.is_empty() { "desconocida (falta plataforma.txt)" } else { &o };
        bail!("{}", tx!("social_scheduler.schedule_job.t"; o, red));
    }
    let marca = cuentas::marca_de_run(&d);
    let prueba = p.prueba.unwrap_or(gb(&ajustes(), "global_dry_run"));
    let m = datos_del_video(&d, red, p.fuente)?;
    let texto = if p.texto.is_empty() { gs(&m, "caption") } else { p.texto };
    let texto = texto.trim();
    if texto.is_empty() {
        bail!("Toda publicación debe llevar una descripción.");
    }
    let (mut mini, mut rel) = (m["thumb_path"].clone(), gs(&m, "thumb_rel"));
    if !p.mini.trim().is_empty() {
        let c = resolve(&d.join(p.mini.trim()));
        if !c.starts_with(&d) || !c.is_file() {
            bail!("Miniatura inválida: {}", p.mini);
        }
        (mini, rel) = (json!(ps(&c)), p.mini.trim().into());
    }
    if !prueba && !cuentas::conectada(&marca, red) {
        bail!("La cuenta de {red} de {marca} no está conectada todavía.");
    }
    if !p.fecha.trim().is_empty() && fecha(&p.fecha).is_none() {
        bail!("La fecha no es válida: {}", p.fecha);
    }
    let ruta = |v: &Value| v.as_str().map(PathBuf::from);
    let recs = recomendaciones(red, texto, m["duration_s"].as_f64(), ruta(&mini).as_deref(), gb(&m, "has_srt"), ruta(&m["meme_path"]).as_deref());
    // Instagram no tiene programación propia: la hace esta Mac a su hora
    let modo = if red == "instagram" || p.modo == "local" { "local" } else { "native" };
    let id = format!("{red}-{}-{}", Local::now().format("%Y%m%d%H%M%S"), random::<3>()?.iter().map(|b| format!("{b:02x}")).collect::<String>());
    // Elegir el hueco y apuntarlo va junto: dos videos a la vez no pueden quedarse con el mismo día
    let _h = candado("hueco.lock", true)?;
    let cuando = if p.fecha.trim().is_empty() { gs(&hueco(red, None, &marca, &fname(&d))?, "scheduled_at") } else { p.fecha.trim().to_string() };
    let j = json!({
        "id": id, "run_name": fname(&d), "run_dir": ps(&d), "source": p.fuente, "platform": red, "marca": marca, "mode": modo,
        "scheduled_at": cuando, "title": cut(if p.titulo.is_empty() { m["title"].as_str().unwrap_or("") } else { &p.titulo }, 100),
        "caption": texto, "caption_length": texto.chars().count(), "tags": p.tags.map_or(m["tags"].clone(), |t| json!(t)),
        "video_path": m["video_path"], "thumb_path": mini, "thumb_rel": rel, "meme_path": m["meme_path"], "srt_path": m["srt_path"],
        "duration_s": m["duration_s"], "recommendations": recs, "thumb_applied": false, "captions_applied": false, "dry_run": prueba,
        "status": "scheduled_local", "attempts": 0, "remote_id": null, "remote_url": null, "error": null,
        "detail": if prueba && modo == "local" { format!("[Simulación] Quedaría en cola automática local para {cuando}") } else { format!("En cola local para {cuando}") },
        "created_at": now_iso(), "updated_at": now_iso(),
    });
    // Mientras se sube a la red, el programador no debe tomarlo como pendiente
    let fila = if modo == "native" {
        let mut x = j.clone();
        x["status"] = json!("uploading");
        x
    } else {
        j.clone()
    };
    cambiar_trabajos(|t| t.push(fila))?;
    drop(_h);
    if modo == "native" { ejecutar(&id, Some(prueba), false) } else { Ok(j) }
}

/// Al terminar un video: lo agenda en las redes de su marca que estén conectadas.
pub fn agendar_nuevo(d: &Path) -> Result<Vec<Value>> {
    let n = fname(d);
    if ["0", "false", "no", "off"].contains(&env("TV_AUTO_AGENDAR").to_lowercase().as_str()) {
        log!("social", "Auto-agenda desactivada por TV_AUTO_AGENDAR.");
        return Ok(vec![]);
    }
    let a = ajustes();
    let motivo = if !gb(&a, "auto_schedule_on_complete") {
        "desactivada en scheduler_config.json"
    } else if d.join("retener.txt").exists() {
        "existe retener.txt"
    } else if detenida(d, crate::construye::en_revision()) {
        "las construcciones esperan al autor (logs/construcciones/REVISAR)"
    } else if !d.join("video.mp4").is_file() {
        "falta video.mp4"
    } else if origen(d).is_empty() {
        "falta plataforma.txt, no se sabe a qué red va"
    } else {
        ""
    };
    if !motivo.is_empty() {
        log!("social", "Auto-agenda omitida para {n}: {motivo}.");
        return Ok(vec![]);
    }
    let marca = cuentas::marca_de_run(d);
    let mut o = vec![];
    for red in redes_de(&origen(d)).into_iter().filter(|r| permitida(d, r)) {
        if !cuentas::conectada(&marca, &red) {
            log!("social", "Auto-agenda: {red} de {marca} sin conectar; {n} no se agenda ahí.");
            continue;
        }
        let jobs = trabajos();
        if let Some(j) = ya_agendado(&jobs, &n, &red, &marca) {
            log!("social", "Auto-agenda omitida: {n} ya está agendado en {red} ({}).", gs(j, "scheduled_at"));
            o.push(j.clone());
            continue;
        }
        let r = (|| {
            let cuando = match partes::fecha_minima(d, &red, &jobs) {
                Some(f) => gs(&hueco(&red, Some(f.with_timezone(&zona()).max(ahora())), &marca, &n)?, "scheduled_at"),
                None => String::new(),
            };
            agendar(d, Pedido { fuente: "local", red: &red, fecha: cuando, prueba: Some(gb(&a, "global_dry_run")), ..Default::default() })
        })();
        match r {
            Ok(j) => {
                let st = if gb(&j, "dry_run") { "simulación".into() } else { gs(&j, "status") };
                log!("social", "Auto-agenda lista: {n} → {red} para {} ({st}).", gs(&j, "scheduled_at"));
                o.push(j);
            }
            Err(e) => log!("social", "Auto-agenda falló en {red} para {n} ({}).", cut(&e.to_string(), 200)),
        }
    }
    Ok(o)
}

pub fn ya_agendado<'a>(jobs: &'a [Value], run: &str, red: &str, marca: &str) -> Option<&'a Value> {
    jobs.iter().find(|j| {
        gs(j, "run_name") == run
            && gs(j, "platform") == red
            && cuentas::marca_de(j, "") == marca
            && !["cancelled", "failed"].contains(&gs(j, "status").as_str())
    })
}

/// Las construcciones guardadas se agendan solas en My Marble World cuando el autor quita su `retener.txt`, de la más vieja a la más nueva.
/// Lo que ya tuvo un turno en esa red, aunque se cancelara o fallara, no se toca.
pub fn agendar_guardados() {
    let marca = crate::construye::CUENTA;
    if crate::construye::en_revision() || !crate::construye::conectado() {
        return;
    }
    // El Studio y el programador la llaman: uno a la vez
    let Ok(Some(_c)) = candado("guardados.lock", false) else { return };
    for d in ls(&root("output")).into_iter().filter(|d| es_guardado(d)) {
        let (n, jobs) = (fname(&d), trabajos());
        let falta = redes_de(&origen(&d)).iter().any(|r| permitida(&d, r) && cuentas::conectada(marca, r) && !tuvo_turno(&jobs, &n, r));
        if falta && !redes_de(&origen(&d)).iter().any(|r| cuentas::conectada(marca, r) && cancelado(&jobs, &n, r)) {
            if let Err(e) = agendar_nuevo(&d) {
                log!("social", "No pude agendar {n}: {e}");
            }
        }
    }
}

/// Se escribe al terminar del todo una construcción: antes puede faltarle la marca de agua o la retención.
pub const GUARDADO: &str = "guardado.txt";

/// No se agenda sola: el autor la retuvo o es una construcción y todas esperan su visto bueno.
fn detenida(d: &Path, revision: bool) -> bool {
    d.join("retener.txt").exists() || (revision && fname(d).contains("-builds-"))
}

fn es_guardado(d: &Path) -> bool {
    fname(d).contains("-builds-") && d.join("story.json").is_file() && d.join("video.mp4").is_file() && d.join(GUARDADO).is_file() && !d.join("retener.txt").exists()
}

fn tuvo_turno(jobs: &[Value], run: &str, red: &str) -> bool {
    jobs.iter().any(|j| gs(j, "run_name") == run && gs(j, "platform") == red)
}

/// el autor lo quitó de esa red o falló ahí: agendar el resto lo volvería a poner.
fn cancelado(jobs: &[Value], run: &str, red: &str) -> bool {
    jobs.iter().any(|j| gs(j, "run_name") == run && gs(j, "platform") == red && ["cancelled", "failed"].contains(&gs(j, "status").as_str()))
}

/// Último paso del flujo cuando PUBLISH_DRY_RUN=0: publica ya mismo por la misma vía que la agenda.
pub fn publicar_carpeta(d: &Path, red: &str) -> Result<(String, String)> {
    let j = agendar(d, Pedido { fuente: "local", red, fecha: corta(ahora()), prueba: Some(false), ..Default::default() })?;
    let j = if gs(&j, "status") == "scheduled_local" { ejecutar(&gs(&j, "id"), None, true)? } else { j };
    if gb(&j, "error") {
        bail!("{}", gs(&j, "error"));
    }
    Ok((gs(&j, "remote_url"), gs(&j, "detail")))
}

pub fn aviso_mac(titulo: &str, msg: &str) {
    // Los textos van como argumentos: nada de un título puede ejecutarse
    let s = "on run a\ndisplay notification (item 1 of a) with title (item 2 of a)\nend run";
    let _ = run(&mut args("osascript", &sv!["-e", s, msg, titulo]), None, 5);
}

/// Publica lo que ya llegó a su hora; si no hay nada, adelanta los de Instagram.
pub fn procesar_pendientes() -> Result<Vec<Value>> {
    if !gb(&ajustes(), "auto_scheduler_enabled") {
        return Ok(vec![]);
    }
    let t = ahora();
    let toca: Vec<String> = trabajos()
        .iter()
        .filter(|j| gs(j, "status") == "scheduled_local" && gi(j, "attempts") < 3)
        .filter(|j| fecha(&gs(j, "scheduled_at")).is_some_and(|f| f <= t))
        .map(|j| gs(j, "id"))
        .collect();
    let mut o = vec![];
    for id in &toca {
        match ejecutar(id, None, true) {
            Ok(j) => {
                let n = cut(&gsd(&j, "title", &gs(&j, "run_name")), 50);
                aviso_mac(&format!("Trendverso: {n}"), &format!("{}: {}", gs(&j, "platform"), gs(&j, "status")));
                o.push(j);
            }
            Err(e) => log!("social", "No pude atender {id}: {e:#}"),
        }
    }
    if toca.is_empty() {
        if let Err(e) = instagram::preparar() {
            log!("social", "Instagram: no pude preparar por adelantado ({})", cut(&e.to_string(), 200));
        }
    }
    Ok(o)
}

// --- Estado de las conexiones --------------------------------------------------------

pub fn conexiones(comprobar: bool) -> Value {
    let (sec, tok) = (youtube::client_secret(), cuentas::token_youtube("marvel"));
    let t = tok.as_ref().and_then(|p| read_json(p)).unwrap_or_default();
    let mut yt = json!({
        "configured": sec.is_some() && tok.is_some(), "has_client_secret": sec.is_some(), "has_token": tok.is_some(),
        "token_file": tok.as_ref().map(|p| fname(p)), "connected": gb(&t, "refresh_token") || gb(&t, "token"), "channel_title": null,
        "channel_id": null, "scopes": strs(&t, "scopes"), "error": null,
    });
    if comprobar && tok.is_some() {
        match youtube::Yt::de("marvel").and_then(|y| y.canal()) {
            Ok(c) => {
                yt["connected"] = json!(true);
                yt["channel_title"] = json!(c.as_ref().map_or("Canal autorizado".into(), |c| gs(&c["snippet"], "title")));
                yt["channel_id"] = c.map_or(Value::Null, |c| c["id"].clone());
            }
            Err(e) if e.to_string().contains("insufficient") => yt["channel_title"] = json!("Token válido (solo scope youtube.upload)"),
            Err(e) => {
                yt["connected"] = json!(false);
                yt["error"] = json!(cut(&e.to_string(), 300));
            }
        }
    }
    let v = cuentas::valor;
    let (page, ptok, ig) = (v("META_PAGE_ID"), v("META_PAGE_ACCESS_TOKEN"), v("INSTAGRAM_USER_ID"));
    let nul = |s: &str| if s.is_empty() { Value::Null } else { json!(s) };
    let si = !page.is_empty() && !ptok.is_empty();
    let mut m = json!({
        "configured": si, "has_page_id": !page.is_empty(), "has_page_token": !ptok.is_empty(), "has_instagram_id": !ig.is_empty(),
        "page_id": nul(&page), "page_name": null, "instagram_id": nul(&ig), "instagram_username": null, "connected": si, "error": null,
    });
    if comprobar && si {
        match meta::get(&page, &ptok, &[("fields", "id,name,instagram_business_account{id,username}")]) {
            Ok(r) => {
                m["page_name"] = r["name"].clone();
                let c = &r["instagram_business_account"];
                if gb(c, "id") {
                    m["instagram_id"] = c["id"].clone();
                    m["instagram_username"] = c["username"].clone();
                } else if let Some(r) = Some(&ig).filter(|i| !i.is_empty()).and_then(|i| meta::get(i, &ptok, &[("fields", "id,username")]).ok()) {
                    m["instagram_username"] = r["username"].clone();
                }
            }
            Err(e) => {
                m["connected"] = json!(false);
                m["error"] = json!(cut(&e.to_string(), 300));
            }
        }
    }
    json!({"youtube": yt, "meta": m, "config": ajustes()})
}

// --- Órdenes de Terminal --------------------------------------------------------------

/// `trendverso programador`: lo llama macOS cada 5 minutos.
pub fn main_programador() -> Result<()> {
    crate::construye::soltar_espera();
    agendar_guardados();
    let r = procesar_pendientes()?;
    if r.is_empty() {
        println!("Sin publicaciones locales pendientes por ejecutar ahora.");
    }
    for j in r {
        println!("{} ({}) → {} | {}", gs(&j, "id"), gs(&j, "platform"), gs(&j, "status"), gsd(&j, "remote_url", &gs(&j, "detail")));
    }
    Ok(())
}

/// `trendverso agendar <carpeta>` o `trendverso agendar --todos [--ver]`.
pub fn main_agendar(a: &[String]) -> Result<()> {
    if let Some(c) = a.iter().find(|x| !x.starts_with("--")) {
        for j in agendar_nuevo(&resolve(&ROOT.join(c)))? {
            println!("{} {} {} {} {}", gs(&j, "platform"), gs(&j, "scheduled_at"), gs(&j, "status"), gs(&j, "remote_url"), gs(&j, "error"));
        }
        return Ok(());
    }
    if !a.iter().any(|x| x == "--todos") {
        bail!("Uso: trendverso agendar <carpeta> | --todos [--ver]");
    }
    let ver = a.iter().any(|x| x == "--ver");
    let mut filas: Vec<Value> = read_json(&logs().join("por_agendar.json")).and_then(|v| v.as_array().cloned()).unwrap_or_default();
    let mut en: HashSet<String> = filas.iter().map(|f| fname(Path::new(&gs(f, "carpeta")))).collect();
    for j in trabajos() {
        if gs(&j, "status") == "failed" && ROOT.join(gs(&j, "run_dir")).is_dir() && gb(&j, "run_dir") && en.insert(gs(&j, "run_name")) {
            filas.push(json!({"carpeta": gs(&j, "run_dir"), "fuente": gsd(&j, "source", "local")}));
        }
    }
    for d in ls(&root("output")) {
        if ["-tiny-", "-builds-"].iter().any(|x| fname(&d).contains(x)) && d.join("story.json").is_file() && !detenida(&d, crate::construye::en_revision()) && en.insert(fname(&d)) {
            filas.push(json!({"carpeta": ps(&d)}));
        }
    }
    let mut faltan: BTreeMap<(String, String), usize> = BTreeMap::new();
    for f in filas {
        let d = resolve(&ROOT.join(gs(&f, "carpeta")));
        let n = fname(&d);
        if !d.join("video.mp4").is_file() {
            println!("SIN VIDEO: {n}");
            continue;
        }
        let marca = cuentas::marca_de_run(&d);
        let corto: String = n.chars().skip(16).take(44).collect();
        for red in redes_de(&origen(&d)) {
            if strs(&f, "ya").contains(&red) || !permitida(&d, &red) {
                continue;
            }
            if !cuentas::conectada(&marca, &red) {
                *faltan.entry((marca.clone(), red)).or_default() += 1;
                continue;
            }
            if ya_agendado(&trabajos(), &n, &red, &marca).is_some() {
                continue;
            }
            if ver {
                let v = mejor_video(&d).map(|v| fname(&v)).unwrap_or_default();
                println!("agendaría {marca:9}{red:10}{corto} | video {v} | mini {}", mejor_mini(&d, &red).is_some());
                continue;
            }
            match agendar(&d, Pedido { fuente: &gsd(&f, "fuente", "local"), red: &red, prueba: Some(false), ..Default::default() }) {
                Ok(j) => {
                    cambiar_trabajos(|t| {
                        for v in t.iter_mut().filter(|v| {
                            v["id"] != j["id"] && gs(v, "run_name") == n && gs(v, "platform") == red && cuentas::marca_de(v, "") == marca && gs(v, "status") == "failed"
                        }) {
                            v["status"] = json!("cancelled");
                            v["detail"] = json!(format!("Reintentado: {}", gs(&j, "id")));
                        }
                    })?;
                    println!("{:17}{marca:9}{red:10}{} {} {}", gs(&j, "status"), gs(&j, "scheduled_at"), cut(&gs(&j, "title"), 55), gs(&j, "error"));
                }
                Err(e) => println!("ERROR            {marca:9}{red:10}{corto}: {}", cut(&e.to_string(), 200)),
            }
        }
    }
    for ((m, r), n) in faltan {
        println!("en espera: {n} videos de {m} para {r} (cuenta sin conectar)");
    }
    Ok(())
}

fn retirar_uno(j: &Value) -> Result<bool> {
    let (red, id, marca) = (gs(j, "platform"), gs(j, "remote_id"), cuentas::marca_de(j, ""));
    match red.as_str() {
        "youtube" => match youtube::Yt::de(&marca)?.quitar_fecha(&id)? {
            None => println!("{red} NO SE TOCA: ya no es privado"),
            Some(ok) => {
                println!("{red} {id} privado sin fecha: {ok}");
                return Ok(ok);
            }
        },
        "facebook" => {
            let (_, tok, _) = cuentas::creds_meta(&marca, &red)?;
            let ver = || meta::get(&id, &tok, &[("fields", "id,published,scheduled_publish_time")]);
            if ver()?.get("published") != Some(&json!(false)) {
                println!("{red} NO SE TOCA: ya está publicado");
                return Ok(false);
            }
            meta::post(&id, &tok, &[("unpublished_content_type", "DRAFT")])?;
            std::thread::sleep(std::time::Duration::from_secs(4));
            let v = ver()?;
            let ok = v.get("published") == Some(&json!(false)) && !gb(&v, "scheduled_publish_time");
            println!("{red} {id} borrador: {ok} (publicado: {}, fecha: {})", v["published"], v["scheduled_publish_time"]);
            if !ok {
                println!("Facebook no deja quitarle la fecha a un reel: hay que borrarlo (--borrar-facebook) o quitarlo en Meta Business Suite.");
            }
            return Ok(ok);
        }
        _ => {
            println!("{red} trabajo local cancelado: {}", id.is_empty());
            return Ok(id.is_empty());
        }
    }
    Ok(false)
}

/// `trendverso retirar <video>`: quita la fecha en cada red (no borra nada).
/// `trendverso retirar --youtube|--facebook <marca> <id>`: lo mismo con un video que ya no está en la agenda.
/// `trendverso retirar --borrar-facebook <trabajo>` (o `<marca> <id>` si ya no está en la agenda): borra de Facebook uno programado que aún no salió.
pub fn main_retirar(a: &[String]) -> Result<()> {
    if a.first().is_some_and(|x| x == "--borrar-facebook") {
        let uno = a.get(1).context("Falta el trabajo")?;
        // Con marca e id: una versión anterior que ya no está en la agenda
        let j = match a.get(2) {
            Some(id) if trabajos().iter().any(|j| gs(j, "remote_id") == *id) => bail!("Ese video está en la agenda: bórralo por su trabajo."),
            Some(id) => json!({"id": "", "platform": "facebook", "marca": uno, "remote_id": id}),
            None => buscar(uno)?,
        };
        if gs(&j, "platform") != "facebook" {
            bail!("Ese trabajo no es de Facebook.");
        }
        let (_, tok, _) = cuentas::creds_meta(&cuentas::marca_de(&j, ""), "facebook")?;
        let id = gs(&j, "remote_id");
        if meta::get(&id, &tok, &[("fields", "id,published")])?.get("published") != Some(&json!(false)) {
            bail!("NO SE BORRA: ya está publicado o no se pudo comprobar");
        }
        if gb(&meta::delete(&id, &tok)?, "success") {
            borrar(&gs(&j, "id"))?;
            println!("OK");
        }
        return Ok(());
    }
    if let Some(red) = a.first().and_then(|x| x.strip_prefix("--")).filter(|r| ["youtube", "facebook"].contains(r)) {
        let (Some(marca), Some(id)) = (a.get(1), a.get(2)) else { bail!("Uso: trendverso retirar --{red} <marca> <id del video>") };
        if trabajos().iter().any(|j| gs(j, "remote_id") == *id && gs(j, "status").starts_with("scheduled")) {
            bail!("Ese video está en la agenda: retíralo por su carpeta.");
        }
        if !retirar_uno(&json!({"platform": red, "marca": marca, "remote_id": id}))? {
            bail!("No se le pudo quitar la fecha.");
        }
        return Ok(());
    }
    let run = a.first().context("Uso: trendverso retirar <carpeta del video>")?;
    let mut hechos = vec![];
    for j in trabajos().iter().filter(|j| gs(j, "run_name") == *run && gs(j, "status").starts_with("scheduled")) {
        match retirar_uno(j) {
            Ok(true) => hechos.push(gs(j, "id")),
            Ok(false) => {}
            Err(e) => println!("{} ERROR {}", gs(j, "platform"), cut(&e.to_string(), 250)),
        }
    }
    cambiar_trabajos(|t| {
        for j in t.iter_mut().filter(|j| hechos.contains(&gs(j, "id"))) {
            j["status"] = json!("cancelled");
            j["detail"] = json!("Retirado de la programación");
        }
    })?;
    println!("retirados: {}", hechos.join(", "));
    Ok(())
}

/// `trendverso mover <trabajo> <2026-12-29T08:00>`: cambia la fecha de algo que todavía no salió, en la red y en la agenda.
pub fn main_mover(a: &[String]) -> Result<()> {
    let (Some(id), Some(cuando)) = (a.first(), a.get(1)) else { bail!("Uso: trendverso mover <trabajo> <2026-12-29T08:00>") };
    let _c = candado("scheduler.lock", true)?;
    let mut j = buscar(id)?;
    let f = fecha(cuando).context("La fecha no es válida")?;
    let antes = fecha(&gs(&j, "scheduled_at")).context("El trabajo no tiene fecha")?;
    if (f - ahora()).num_minutes() < 20 || (antes - ahora()).num_minutes() < 20 {
        bail!("Falta muy poco para que salga, o esa fecha ya pasó.");
    }
    match (gs(&j, "status").as_str(), gs(&j, "platform").as_str()) {
        ("scheduled_local", _) => {}
        ("scheduled_native", "youtube") => {
            let utc = f.with_timezone(&Utc).format("%Y-%m-%dT%H:%M:%SZ").to_string();
            youtube::Yt::de(&cuentas::marca_de(&j, ""))?.mover_fecha(&gs(&j, "remote_id"), &utc)?;
            j["detail"] = json!(format!("Programado en YouTube para {utc}"));
        }
        (e, r) => bail!("No sé mover la fecha de un trabajo de {r} en estado {e}."),
    }
    j["scheduled_at"] = json!(corta(f));
    j["updated_at"] = json!(now_iso());
    guardar_uno(&j)?;
    println!("{} → {}", gs(&j, "run_name"), corta(f));
    Ok(())
}

/// `trendverso cambiar-programado <trabajo>`: sube el video de la carpeta en lugar del ya programado en YouTube o Facebook, con la misma
/// fecha y textos. Primero sube el nuevo y después quita la fecha al viejo: si la red no acepta la subida, todo queda como estaba.
pub fn main_cambiar_programado(a: &[String]) -> Result<()> {
    let _c = candado("scheduler.lock", true)?;
    let viejo = buscar(a.first().context("Uso: trendverso cambiar-programado <trabajo>")?)?;
    let cuando = fecha(&gs(&viejo, "scheduled_at")).context("La fecha no es válida")?;
    if gs(&viejo, "status") != "scheduled_native" || (cuando - ahora()).num_minutes() < 30 {
        bail!("Solo se reemplaza lo que está programado en la red y sale en más de 30 minutos.");
    }
    let r = publicar(&viejo, false)?;
    let mut j = viejo.clone();
    for k in ["status", "remote_id", "remote_url", "detail", "thumb_applied", "captions_applied"] {
        j[k] = r[k].clone();
    }
    j["reemplaza"] = viejo["remote_id"].clone();
    j["updated_at"] = json!(now_iso());
    guardar_uno(&j)?;
    anotar_publicado(&j, &r)?;
    println!("nuevo: {} {} {}", gs(&j, "remote_url"), gs(&j, "scheduled_at"), gs(&j, "detail"));
    if !retirar_uno(&viejo)? {
        bail!("El nuevo quedó programado, pero al anterior ({}) no se le pudo quitar la fecha.", gs(&viejo, "remote_id"));
    }
    Ok(())
}

/// `trendverso publicaciones`: lista corta de la agenda por cuenta.
pub fn main_ver() -> Result<()> {
    let t = corta(ahora());
    let mut m: Map<String, Value> = Map::new();
    for j in trabajos().iter().filter(|j| gs(j, "status").starts_with("scheduled") && gs(j, "scheduled_at") > t) {
        let k = format!("{}/{}", cuentas::marca_de(j, ""), gs(j, "platform"));
        let n = m.get(&k).and_then(|x| x[0].as_i64()).unwrap_or(0) + 1;
        let prox = m.get(&k).map(|x| vs(&x[1])).into_iter().chain([gs(j, "scheduled_at")]).min();
        m.insert(k, json!([n, prox]));
    }
    println!("{}", dumps_in(&Value::Object(m), 1));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn solo_se_agenda_lo_guardado_y_terminado() {
        let t = tempfile::tempdir().unwrap();
        let d = t.path().join("20261228-010000-builds-castillo");
        std::fs::create_dir_all(&d).unwrap();
        for n in ["story.json", "video.mp4"] {
            std::fs::write(d.join(n), "{}").unwrap();
        }
        assert!(!es_guardado(&d));
        std::fs::write(d.join(GUARDADO), "").unwrap();
        assert!(es_guardado(&d));
        std::fs::write(d.join("retener.txt"), "").unwrap();
        assert!(!es_guardado(&d));
    }

    #[test]
    fn la_revision_detiene_construcciones_y_no_canicas() {
        let t = tempfile::tempdir().unwrap();
        for (n, espera) in [("20261228-010000-builds-castillo", true), ("20261228-020000-builds-largo", true), ("20261228-030000-tiny-sol", false)] {
            let d = t.path().join(n);
            std::fs::create_dir_all(&d).unwrap();
            assert_eq!(detenida(&d, true), espera);
            assert!(!detenida(&d, false));
            std::fs::write(d.join("retener.txt"), "").unwrap();
            assert!(detenida(&d, false));
        }
    }

    #[test]
    fn lo_quitado_o_fallado_no_vuelve_a_la_agenda() {
        let j = [json!({"run_name": "a", "platform": "youtube", "status": "cancelled"}), json!({"run_name": "b", "platform": "youtube", "status": "published"})];
        assert!(tuvo_turno(&j, "a", "youtube") && cancelado(&j, "a", "youtube"));
        assert!(tuvo_turno(&j, "b", "youtube") && !cancelado(&j, "b", "youtube"));
        assert!(!tuvo_turno(&j, "a", "tiktok"));
    }

    #[test]
    fn clips_el_dia_de_su_video() {
        let j = |n: &str, f: &str| json!({"platform": "youtube", "run_name": n, "scheduled_at": f, "status": "scheduled_native"});
        let jobs = [j("20261227-092207-tiny-sol", "2027-01-01T08:00"), j("20261227-092207-tiny-mar", "2026-12-28T08:00"),
                    j("20261227-092207-tiny-mar-clip1", "2026-12-29T10:00")];
        let de = |r: &str, n, d: &str| hora_del_clip(r, n, &jobs, fecha(d).unwrap()).map(corta);
        assert_eq!(n_clip("20261227-092308-tiny-sol-clip2"), Some(2));
        assert_eq!(n_clip("20261227-092207-tiny-sol"), None);
        assert_eq!(de("20261227-092308-tiny-sol-clip2", 2, "2026-12-28T09:00").unwrap(), "2027-01-01T12:00");
        // Su día ya pasó y el siguiente a esa hora está ocupado
        assert_eq!(de("20261227-092308-tiny-mar-clip1", 1, "2026-12-28T11:00").unwrap(), "2026-12-30T10:00");
        assert!(de("20261227-092308-tiny-luna-clip1", 1, "2026-12-28T11:00").is_err());
    }

    #[test]
    fn fechas() {
        assert_eq!(corta(fecha("2026-12-26 08:00").unwrap()), "2026-12-26T08:00");
        assert_eq!(corta(fecha("2026-12-26T12:00:00Z").unwrap()), "2026-12-26T08:00");
        assert!(fecha("mañana").is_none());
    }

    #[test]
    fn un_video_por_dia() {
        let h = sv!["08:00"];
        let s = |v: &[&str]| v.iter().map(|x| x.to_string()).collect::<HashSet<_>>();
        let d = fecha("2026-12-26T07:00").unwrap();
        assert_eq!(corta(elegir_hueco(d, &h, &s(&[]), &s(&[]), true)), "2026-12-26T08:00");
        assert_eq!(corta(elegir_hueco(d, &h, &s(&[]), &s(&["2026-12-26", "2026-12-27"]), true)), "2026-12-28T08:00");
        assert_eq!(corta(elegir_hueco(fecha("2026-12-26T08:01").unwrap(), &h, &s(&[]), &s(&[]), true)), "2026-12-27T08:00");
        assert_eq!(corta(elegir_hueco(d, &h, &s(&["2026-12-26T08:00"]), &s(&[]), false)), "2026-12-27T08:00");
    }

    #[test]
    fn texto_corto() {
        let t = format!("{}\n\n¿Y tú qué harías? #dinero", "palabra ".repeat(80));
        let c = acortar(&t, 390);
        assert!(c.chars().count() <= 390 && c.ends_with("¿Y tú qué harías? #dinero") && c.contains('…'), "{c}");
        assert_eq!(acortar(" hola ", 390), "hola");
    }

    #[test]
    fn titulos() {
        assert_eq!(titular("te dicen que 3d es fácil"), "Te Dicen Que 3D Es Fácil");
        assert_eq!(secciones("## Facebook \nhola\n\n## Créditos\nx")[0], ("facebook".into(), "hola".into()));
    }
}
