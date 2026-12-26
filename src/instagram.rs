//! Reels e historias de Instagram. Meta a veces tarda horas en procesar un video, así que se preparan antes de su hora.
use crate::config::*;
use crate::util::*;
use crate::{cuentas, log, media, meta, redes, sv};
use anyhow::{Result, bail};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

const HORAS_ANTES: i64 = 10;
const INTENTOS: i64 = 3;
/// Los videos de más de estos segundos van directo en la copia más ligera.
const LARGO: f64 = 100.0;
/// Segundos entre un envío y otro del mismo archivo.
const ESPERA: f64 = 150.0;
const ENVIOS: i64 = 6;

fn dormir(s: u64) {
    std::thread::sleep(std::time::Duration::from_secs(s));
}

fn cortado(e: &anyhow::Error) -> bool {
    e.to_string().contains("ProcessingFailedError")
}

fn codigo(cid: &str, tok: &str) -> Result<String> {
    Ok(gs(&meta::get(cid, tok, &[("fields", "status_code,status")])?, "status_code"))
}

/// Espera a que Meta termine de procesar.
fn estado(cid: &str, tok: &str, segundos: f64, pausa: u64) -> String {
    let (mut code, fin) = ("IN_PROGRESS".to_string(), epoch() + segundos);
    loop {
        match codigo(cid, tok) {
            Ok(c) if !c.is_empty() => code = c,
            Ok(_) => {}
            Err(e) => log!("social", "Instagram: no pude leer el estado ({}).", cut(&e.to_string(), 120)),
        }
        if matches!(code.as_str(), "FINISHED" | "PUBLISHED" | "ERROR" | "EXPIRED") || epoch() >= fin {
            return code;
        }
        dormir(pausa);
    }
}

/// Si no hay ninguna publicación en la próxima hora: el programador hace una cosa a la vez y no debe retrasarla.
fn sin_prisa() -> bool {
    let ahora = redes::ahora();
    !redes::trabajos()
        .iter()
        .filter(|j| gs(j, "status") == "scheduled_local" && !gb(j, "dry_run"))
        .filter_map(|j| redes::fecha(&gs(j, "scheduled_at")))
        .any(|f| (f - ahora).num_seconds() < 3600)
}

fn copia_ligera(video: &Path, a: &Path, ancho: u32, bajo: bool) -> Result<()> {
    let (crf, tasa, bufer) = if ancho <= 720 { ("27", "1800k", "3600k") } else { ("22", "5M", "10M") };
    let v = sv![
        "-i", ps(video), "-c:v", "libx264", "-preset", "medium", "-crf", crf, "-maxrate", tasa, "-bufsize", bufer, "-vf",
        format!("scale={ancho}:-2"), "-pix_fmt", "yuv420p", "-g", "60", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags",
        "+faststart", ps(a)
    ];
    if bajo { media::ff_bajo(&v, 1800) } else { media::ff(&v) }
}

fn url_subida(cid: &str) -> String {
    format!("https://rupload.facebook.com/ig-api-upload/{}/{cid}", meta::VERSION)
}

/// Sube y espera; si Meta no puede con el archivo, prueba con copias más ligeras.
fn subir(ig: &str, tok: &str, p: &[(&str, &str)], video: &Path) -> Result<String> {
    let tmp = tempfile::tempdir()?;
    let mut ultimo = String::new();
    for intento in 1..=3 {
        let mut archivo = video.to_path_buf();
        if intento > 1 {
            archivo = tmp.path().join(format!("ligero{intento}.mp4"));
            copia_ligera(video, &archivo, if intento == 2 { 1080 } else { 720 }, false)?;
        }
        let c = meta::post(&format!("{ig}/media"), tok, p)?;
        let cid = gs(&c, "id");
        let url = gsd(&c, "uri", &url_subida(&cid));
        let code = match meta::subir_binario(&url, tok, &archivo) {
            Ok(()) => estado(&cid, tok, 600.0, 20),
            Err(e) if !cortado(&e) => return Err(e),
            Err(e) => {
                ultimo = cut(&e.to_string(), 300);
                let c = estado(&cid, tok, 60.0, 20);
                if c == "FINISHED" {
                    c
                } else {
                    if let Err(e) = meta::subir_binario(&url, tok, &archivo) {
                        ultimo = cut(&e.to_string(), 300);
                    }
                    estado(&cid, tok, 60.0, 20)
                }
            }
        };
        let mb = std::fs::metadata(&archivo)?.len() as f64 / 1e6;
        log!("social", "Instagram: intento {intento} ({mb:.0} MB) → {code}");
        if code == "FINISHED" {
            return Ok(cid);
        }
        if ultimo.is_empty() {
            ultimo = format!("estado {code}");
        }
    }
    bail!("Instagram no aceptó el video tras 3 intentos: {ultimo}")
}

// --- Preparados -----------------------------------------------------------------------------

fn archivo() -> PathBuf {
    logs().join("ig_preparados.json")
}

fn preparados() -> Value {
    read_json(&archivo()).filter(Value::is_object).unwrap_or(json!({}))
}

fn guardar(k: &str, v: Value) -> Result<()> {
    let mut d = preparados();
    d[k] = v;
    let corte = epoch() - 3.0 * 86400.0;
    d.as_object_mut().unwrap().retain(|_, v| !v.is_object() || gf(v, "creado") > corte);
    write_json(&archivo(), &d)
}

/// Cambia si cambia el video, el texto, la portada o la cuenta.
fn firma(j: &Value, ig: &str) -> String {
    use sha1::{Digest, Sha1};
    let v = gs(j, "video_path");
    let nada = |k: &str| if j[k].is_null() { "None".into() } else { j[k].as_str().unwrap_or("").to_string() };
    let t = format!("{ig}|{}|{v}|{}|{}", nada("caption"), mtime(Path::new(&v)) as i64, nada("thumb_path"));
    Sha1::digest(t.as_bytes()).iter().map(|b| format!("{b:02x}")).collect()
}

fn listo(j: &Value, ig: &str, tok: &str) -> Option<Value> {
    let p = preparados()[gs(j, "id")].clone();
    let vale = gb(&p, "cid") && gs(&p, "firma") == firma(j, ig) && epoch() - gf(&p, "creado") <= 23.0 * 3600.0;
    (vale && estado(&gs(&p, "cid"), tok, 100.0, 20) == "FINISHED").then_some(p)
}

fn archivo_de(j: &Value, ancho: u32) -> Result<PathBuf> {
    let video = PathBuf::from(gs(j, "video_path"));
    if ancho == 0 {
        return Ok(video);
    }
    let d = logs().join("ig_ligeras");
    std::fs::create_dir_all(&d)?;
    ls(&d).iter().filter(|f| ext(f) == "mp4" && epoch() - mtime(f) > 2.0 * 86400.0).for_each(|f| rm(f));
    let out = d.join(format!("{}-{ancho}.mp4", gs(j, "id")));
    if !out.is_file() {
        let tmp = d.join(format!("{}-{ancho}.tmp.mp4", gs(j, "id")));
        copia_ligera(&video, &tmp, ancho, sin_prisa())?;
        std::fs::rename(tmp, &out)?;
    }
    Ok(out)
}

/// Verdadero si Meta lo aceptó entero; falso si cortó a mitad (se vuelve a enviar luego).
fn enviar(cid: &str, tok: &str, f: &Path) -> Result<bool> {
    match meta::subir_binario(&url_subida(cid), tok, f) {
        Ok(()) => Ok(true),
        Err(e) if cortado(&e) => Ok(false),
        Err(e) => Err(e),
    }
}

fn portada(j: &Value, page: &str, tok: &str) -> Option<String> {
    let t = PathBuf::from(gs(j, "thumb_path"));
    if !t.is_file() {
        return None;
    }
    meta::url_temporal(page, tok, &t)
        .map_err(|e| log!("social", "Instagram portada temporal falló ({}); usará fotograma.", cut(&e.to_string().replace(tok, "***"), 120)))
        .ok()
}

fn params<'a>(texto: &'a str, portada: &'a Option<String>) -> Vec<(&'a str, &'a str)> {
    let mut p = vec![("media_type", "REELS"), ("caption", texto), ("share_to_feed", "true"), ("upload_type", "resumable")];
    if let Some(u) = portada {
        p.push(("cover_url", u));
    }
    p
}

fn preparar_uno(j: &Value, intento: i64) -> Result<Value> {
    let (page, tok, ig) = cuentas::creds_meta(&cuentas::marca_de(j, ""), "instagram")?;
    let (texto, por) = (cut(&gs(j, "caption"), 2200), portada(j, &page, &tok));
    let ancho = if intento > 1 || gf(j, "duration_s") > LARGO {
        720
    } else if (std::fs::metadata(gs(j, "video_path"))?.len() as f64) < 40e6 {
        0
    } else {
        1080
    };
    let f = archivo_de(j, ancho)?;
    let cid = gs(&meta::post(&format!("{ig}/media"), &tok, &params(&texto, &por))?, "id");
    enviar(&cid, &tok, &f)?;
    let t = epoch();
    Ok(json!({
        "cid": cid, "firma": firma(j, &ig), "creado": t, "revisado": t, "estado": "procesando", "intento": intento, "envios": 1,
        "ancho": if ancho == 0 { 1080 } else { ancho }, "portada": por.is_some(), "archivo": ps(&f),
    }))
}

/// Un paso de uno de los próximos: Some si hizo algo (en cada vuelta se hace una sola cosa).
fn paso(j: &Value) -> Result<Option<String>> {
    let id = gs(j, "id");
    let titulo = cut(&gs(j, "title"), 40);
    let (_, tok, ig) = cuentas::creds_meta(&cuentas::marca_de(j, ""), "instagram")?;
    let mut p = preparados()[&id].clone();
    let igual = gs(&p, "firma") == firma(j, &ig);
    if igual && gs(&p, "estado") == "listo" {
        return Ok(None);
    }
    if igual && gs(&p, "estado") == "procesando" {
        let f = PathBuf::from(gs(&p, "archivo"));
        if !f.is_file() {
            p["estado"] = json!("falló");
            p["intento"] = json!(0);
        } else {
            if epoch() - gf(&p, "revisado") < ESPERA {
                return Ok(None);
            }
            let code = codigo(&gs(&p, "cid"), &tok)?;
            p["revisado"] = json!(epoch());
            if code == "FINISHED" {
                p["estado"] = json!("listo");
            } else if matches!(code.as_str(), "ERROR" | "EXPIRED") || gi(&p, "envios").max(1) >= ENVIOS {
                p["estado"] = json!("falló");
            } else {
                let ok = enviar(&gs(&p, "cid"), &tok, &f)?;
                let n = gi(&p, "envios").max(1) + 1;
                p["envios"] = json!(n);
                p["revisado"] = json!(epoch());
                guardar(&id, p)?;
                log!("social", "Instagram preparado: reenvié «{titulo}» (envío {n}, {})", if ok { "aceptado" } else { "cortado" });
                return Ok(Some(format!("reenviado {id}")));
            }
            log!("social", "Instagram preparado: «{titulo}» → {} (intento {}, {code})", gs(&p, "estado"), gi(&p, "intento"));
        }
        guardar(&id, p.clone())?;
        if gs(&p, "estado") != "falló" {
            return Ok(None);
        }
    }
    let intento = if igual { gi(&p, "intento") + 1 } else { 1 };
    if intento > INTENTOS {
        return Ok(None);
    }
    let n = preparar_uno(j, intento)?;
    log!("social", "Instagram preparado: subí «{titulo}» (intento {intento}, ancho {})", gi(&n, "ancho"));
    guardar(&id, n)?;
    Ok(Some(format!("subido {id}")))
}

/// Sube a Instagram, sin publicar, los de las próximas horas.
pub fn preparar() -> Result<String> {
    let Some(_c) = redes::candado("ig_preparar.lock", false)? else { return Ok("ocupado".into()) };
    let pausa = "en pausa por el límite de consultas de Meta";
    if epoch() < gf(&preparados(), "pausa_hasta") {
        return Ok(pausa.into());
    }
    let ahora = redes::ahora();
    let mut cola: Vec<(i64, Value)> = redes::trabajos()
        .into_iter()
        .filter(|j| gs(j, "platform") == "instagram" && gs(j, "status") == "scheduled_local" && !gb(j, "dry_run"))
        .filter_map(|j| Some(((redes::fecha(&gs(&j, "scheduled_at"))? - ahora).num_seconds(), j)))
        .filter(|(f, _)| (601..HORAS_ANTES * 3600).contains(f))
        .collect();
    cola.sort_by_key(|x| x.0);
    for (_, j) in cola {
        match paso(&j) {
            Ok(None) => {}
            Ok(Some(q)) => return Ok(q),
            Err(e) => {
                let (id, txt) = (gs(&j, "id"), cut(&e.to_string(), 200));
                log!("social", "Instagram preparado: {id} falló ({txt})");
                if txt.to_lowercase().contains("request limit") || txt.contains("(#4)") {
                    guardar("pausa_hasta", json!(epoch() + 1500.0))?;
                    return Ok(pausa.into());
                }
                let mut p = preparados()[&id].clone();
                if !gb(&p, "cid") || gs(&p, "estado") == "falló" {
                    if !p.is_object() {
                        p = json!({});
                    }
                    let ig = cuentas::creds_meta(&cuentas::marca_de(&j, ""), "instagram").map(|c| c.2).unwrap_or_default();
                    let n = gi(&p, "intento") + 1;
                    for (k, v) in [("estado", json!("falló")), ("intento", json!(n)), ("creado", json!(epoch())), ("firma", json!(firma(&j, &ig))), ("error", json!(txt))] {
                        p[k] = v;
                    }
                    guardar(&id, p)?;
                }
                return Ok("falló".into());
            }
        }
    }
    Ok("al día".into())
}

// --- Publicar -------------------------------------------------------------------------------

pub fn historia(j: &Value) -> Result<String> {
    let (page, tok, ig) = cuentas::creds_meta(&cuentas::marca_de(j, ""), "instagram")?;
    let video = PathBuf::from(gs(j, "video_path"));
    let dir = video.parent().unwrap_or(Path::new("."));
    let img = dir.join("historia.jpg");
    let cid = if img.is_file() {
        let url = meta::url_temporal(&page, &tok, &img)?;
        let cid = gs(&meta::post(&format!("{ig}/media"), &tok, &[("media_type", "STORIES"), ("image_url", &url)])?, "id");
        let code = estado(&cid, &tok, 120.0, 5);
        if code != "FINISHED" {
            bail!("Instagram no procesó la historia: {code}");
        }
        cid
    } else {
        subir(&ig, &tok, &[("media_type", "STORIES"), ("upload_type", "resumable")], &dir.join("video.mp4"))?
    };
    Ok(gs(&meta::post(&format!("{ig}/media_publish"), &tok, &[("creation_id", &cid)])?, "id"))
}

pub fn publicar(j: &Value) -> Result<Value> {
    let (page, tok, ig) = cuentas::creds_meta(&cuentas::marca_de(j, ""), "instagram")?;
    if ig.is_empty() {
        bail!("Falta INSTAGRAM_USER_ID en .env");
    }
    let (cid, con_portada) = match listo(j, &ig, &tok) {
        Some(p) => (gs(&p, "cid"), gb(&p, "portada")),
        None => {
            let (texto, por) = (cut(&gs(j, "caption"), 2200), portada(j, &page, &tok));
            (subir(&ig, &tok, &params(&texto, &por), Path::new(&gs(j, "video_path")))?, por.is_some())
        }
    };
    let casa = "https://www.instagram.com/";
    let pid = match meta::post(&format!("{ig}/media_publish"), &tok, &[("creation_id", &cid)]) {
        Ok(p) => gs(&p, "id"),
        // Meta a veces responde con error aunque sí lo publicó
        Err(e) if estado(&cid, &tok, 30.0, 20) != "PUBLISHED" => return Err(e),
        Err(_) => {
            return Ok(json!({
                "status": "published", "remote_id": cid, "remote_url": casa, "thumb_applied": con_portada,
                "detail": "Publicado en Instagram Reels (confirmado por estado)",
            }));
        }
    };
    let link = meta::get(&pid, &tok, &[("fields", "permalink")]).map(|r| gs(&r, "permalink")).unwrap_or_default();
    Ok(json!({
        "status": "published", "remote_id": pid, "remote_url": if link.is_empty() { casa.into() } else { link },
        "thumb_applied": con_portada,
        "detail": format!("Publicado en Instagram Reels{}", if con_portada { " · portada OK" } else { "" }),
    }))
}
