//! Facebook e Instagram (Meta Graph). Nunca muestra las claves.
use crate::util::*;
use crate::{http, log, sv};
use anyhow::{Context, Result, bail};
use serde_json::{Value, json};
use std::path::Path;

pub const VERSION: &str = "v27.0";
const GRAPH: &str = "https://graph.facebook.com";
const VIDEO: &str = "https://graph-video.facebook.com";

fn check(r: http::Resp) -> Result<Value> {
    let j = r.json();
    if r.ok() {
        let j = j?;
        if gb(&j, "error") {
            bail!("Meta error: {}", cut(&gsd(&j["error"], "message", &j["error"].to_string()), 400));
        }
        return Ok(j);
    }
    let msg = j.ok().map(|j| gs(&j["error"], "message")).filter(|m| !m.is_empty()).unwrap_or_else(|| r.text());
    bail!("Meta HTTP {}: {}", r.code, cut(&msg, 400))
}

fn con_clave(p: &[(&str, &str)], tok: &str) -> String {
    let mut p = p.to_vec();
    p.push(("access_token", tok));
    http::form(&p)
}

pub fn get(path: &str, tok: &str, p: &[(&str, &str)]) -> Result<Value> {
    check(http::get(&format!("{GRAPH}/{VERSION}/{path}?{}", con_clave(p, tok)), &[], 120)?)
}

fn post_url(url: &str, tok: &str, p: &[(&str, &str)]) -> Result<Value> {
    check(http::post(url, &[("Content-Type", "application/x-www-form-urlencoded")], con_clave(p, tok).as_bytes(), 120)?)
}

pub fn post(path: &str, tok: &str, p: &[(&str, &str)]) -> Result<Value> {
    post_url(&format!("{GRAPH}/{VERSION}/{path}"), tok, p)
}

pub fn delete(path: &str, tok: &str) -> Result<Value> {
    check(http::delete(&format!("{GRAPH}/{VERSION}/{path}?{}", con_clave(&[], tok)), &[], 120)?)
}

/// Clave corta a clave de larga duración.
pub fn clave_larga(app: &str, secreto: &str, corta: &str) -> Result<String> {
    let q = http::form(&[("grant_type", "fb_exchange_token"), ("client_id", app), ("client_secret", secreto), ("fb_exchange_token", corta)]);
    Ok(gs(&check(http::get(&format!("{GRAPH}/{VERSION}/oauth/access_token?{q}"), &[], 120)?)?, "access_token"))
}

/// Datos de una clave: permisos y vencimiento.
pub fn revisar_clave(tok: &str, con: &str) -> Result<Value> {
    Ok(get("debug_token", con, &[("input_token", tok)])?["data"].clone())
}

fn con_archivo(url: &str, tok: &str, p: &[(&str, &str)], campo: &str, nombre: String, tipo: &str, datos: Vec<u8>) -> Result<Value> {
    let mut p = p.to_vec();
    p.push(("access_token", tok));
    let (ct, body) = http::multipart(&p, &[(campo, nombre, tipo, datos)]);
    check(http::post(url, &[("Content-Type", &ct)], &body, 1200)?)
}

fn mime(p: &Path) -> &'static str {
    if ["jpg", "jpeg"].contains(&ext(p).as_str()) { "image/jpeg" } else { "image/png" }
}

/// Sube con curl; la clave va por la entrada estándar para que no salga en la lista de procesos.
pub fn subir_binario(url: &str, tok: &str, video: &Path) -> Result<()> {
    let size = std::fs::metadata(video)?.len();
    let cfg = format!("header = \"Authorization: OAuth {tok}\"\nheader = \"offset: 0\"\nheader = \"file_size: {size}\"\n");
    let a = sv!["-s", "-K", "-", "-X", "POST", url, "--data-binary", format!("@{}", ps(video))];
    let o = run(&mut args("curl", &a), Some(&cfg), 1200)?;
    let r: Value = serde_json::from_slice(&o.stdout).unwrap_or_default();
    if !gb(&r, "success") && !gb(&r, "id") {
        let m = if o.stdout.is_empty() { o.stderr.clone() } else { o.text() };
        bail!("Meta subida rechazada: {}", cut(&m, 300));
    }
    Ok(())
}

/// Video largo por partes.
fn subir_por_partes(page: &str, tok: &str, video: &Path, fin: &[(&str, &str)]) -> Result<String> {
    use std::io::{Read, Seek, SeekFrom};
    let url = format!("{VIDEO}/{VERSION}/{page}/videos");
    let size = std::fs::metadata(video)?.len().to_string();
    let st = post_url(&url, tok, &[("upload_phase", "start"), ("file_size", &size)])?;
    let (ses, vid) = (gs(&st, "upload_session_id"), gs(&st, "video_id"));
    if ses.is_empty() || vid.is_empty() {
        bail!("Meta no abrió la subida.");
    }
    let (mut a, mut b) = (gi(&st, "start_offset"), gi(&st, "end_offset"));
    let mut f = std::fs::File::open(video)?;
    while a < b {
        f.seek(SeekFrom::Start(a as u64))?;
        let mut trozo = vec![];
        (&mut f).take((b - a) as u64).read_to_end(&mut trozo)?;
        let desde = a.to_string();
        let p = [("upload_phase", "transfer"), ("upload_session_id", ses.as_str()), ("start_offset", desde.as_str())];
        let r = con_archivo(&url, tok, &p, "video_file_chunk", "chunk.mp4".into(), "video/mp4", trozo)?;
        let (na, nb) = (gi(&r, "start_offset"), gi(&r, "end_offset"));
        if (na, nb) == (a, b) {
            bail!("Meta no avanzó con la subida.");
        }
        (a, b) = (na, nb);
    }
    let mut p = vec![("upload_phase", "finish"), ("upload_session_id", ses.as_str())];
    p.extend_from_slice(fin);
    let r = post_url(&url, tok, &p)?;
    if r.get("success") == Some(&json!(false)) {
        bail!("Meta finish falló: {r}");
    }
    Ok(vid)
}

fn poner_portada(vid: &str, tok: &str, mini: Option<&Path>) -> bool {
    let Some(m) = mini else { return false };
    let r = std::fs::read(m).map_err(anyhow::Error::from).and_then(|d| {
        con_archivo(&format!("{GRAPH}/{VERSION}/{vid}/thumbnails"), tok, &[("is_preferred", "true")], "source", fname(m), mime(m), d)
    });
    if let Err(e) = &r {
        log!("social", "Facebook portada falló ({}); sigue sin portada custom.", cut(&e.to_string(), 120));
    }
    r.is_ok()
}

fn poner_subtitulos(vid: &str, tok: &str, srt: Option<&Path>) -> bool {
    let Some(s) = srt else { return false };
    let r = std::fs::read(s).map_err(anyhow::Error::from).and_then(|d| {
        let url = format!("{GRAPH}/{VERSION}/{vid}/captions");
        con_archivo(&url, tok, &[("default_locale", "es_LA")], "captions_file", "subtitles.es_LA.srt".into(), "application/octet-stream", d)
    });
    if let Err(e) = &r {
        log!("social", "Facebook subtítulos .srt fallaron ({}); sigue sin subtítulos adjuntos.", cut(&e.to_string(), 120));
    }
    r.is_ok()
}

pub struct Reel<'a> {
    pub page: &'a str,
    pub tok: &'a str,
    pub video: &'a Path,
    pub titulo: &'a str,
    pub texto: &'a str,
    pub mini: Option<&'a Path>,
    pub srt: Option<&'a Path>,
    pub segundos: f64,
    /// Fecha en segundos si va programado
    pub cuando: Option<i64>,
}

impl Reel<'_> {
    /// Publica o programa. Devuelve (id, dirección, portada puesta, subtítulos puestos).
    pub fn subir(&self) -> Result<(String, String, bool, bool)> {
        let ts = self.cuando.map(|t| t.to_string());
        let vid = if self.segundos > 90.0 {
            let mut p = vec![("description", self.texto), ("title", self.titulo)];
            match &ts {
                Some(t) => p.extend([("published", "false"), ("scheduled_publish_time", t.as_str())]),
                None => p.push(("published", "true")),
            }
            let v = subir_por_partes(self.page, self.tok, self.video, &p)?;
            let mini = poner_portada(&v, self.tok, self.mini);
            let sub = poner_subtitulos(&v, self.tok, self.srt);
            return Ok((v.clone(), format!("https://www.facebook.com/{v}"), mini, sub));
        } else {
            let reels = format!("{}/video_reels", self.page);
            let ini = post(&reels, self.tok, &[("upload_phase", "start")])?;
            let v = gs(&ini, "video_id");
            if v.is_empty() {
                bail!("Facebook no abrió la subida.");
            }
            subir_binario(&gsd(&ini, "upload_url", &format!("https://rupload.facebook.com/video-upload/{VERSION}/{v}")), self.tok, self.video)?;
            v
        };
        let mini = poner_portada(&vid, self.tok, self.mini);
        let mut p = vec![("upload_phase", "finish"), ("video_id", vid.as_str()), ("description", self.texto)];
        match &ts {
            Some(t) => p.extend([("video_state", "SCHEDULED"), ("scheduled_publish_time", t.as_str())]),
            None => p.push(("video_state", "PUBLISHED")),
        }
        post(&format!("{}/video_reels", self.page), self.tok, &p)?;
        let sub = poner_subtitulos(&vid, self.tok, self.srt);
        Ok((vid.clone(), format!("https://www.facebook.com/reel/{vid}"), mini, sub))
    }
}

/// Imagen con texto en la página.
pub fn publicar_foto(page: &str, tok: &str, img: &Path, p: &[(&str, &str)]) -> Result<Value> {
    con_archivo(&format!("{GRAPH}/{VERSION}/{page}/photos"), tok, p, "source", fname(img), mime(img), std::fs::read(img)?)
}

/// Sube una imagen sin publicarla y devuelve su dirección (Instagram la pide así para la portada).
pub fn url_temporal(page: &str, tok: &str, img: &Path) -> Result<String> {
    let f = publicar_foto(page, tok, img, &[("published", "false"), ("temporary", "true")])?;
    let r = get(&gs(&f, "id"), tok, &[("fields", "images")])?;
    arr(&r, "images")
        .iter()
        .max_by_key(|i| gi(i, "width"))
        .map(|i| gs(i, "source"))
        .filter(|s| !s.is_empty())
        .context("No obtuve URL pública temporal de la portada.")
}
