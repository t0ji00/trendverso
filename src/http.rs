//! Cliente HTTP mínimo sobre ureq: nunca convierte un código de error en excepción.
use anyhow::{Result, anyhow};
use serde_json::Value;
use std::time::Duration;
use ureq::tls::{RootCerts, TlsConfig};

pub struct Resp {
    pub code: u16,
    pub body: Vec<u8>,
    pub location: String,
}

impl Resp {
    pub fn json(&self) -> Result<Value> {
        if self.body.is_empty() {
            return Ok(serde_json::json!({}));
        }
        Ok(serde_json::from_slice(&self.body)?)
    }
    pub fn text(&self) -> String {
        String::from_utf8_lossy(&self.body).into_owned()
    }
    pub fn ok(&self) -> bool {
        (200..300).contains(&self.code)
    }
}

/// Quita la dirección del mensaje: puede llevar claves en los parámetros.
fn clean(e: ureq::Error) -> anyhow::Error {
    match e {
        ureq::Error::Timeout(_) => anyhow!("se agotó el tiempo de espera"),
        ureq::Error::HostNotFound => anyhow!("no hay conexión a internet"),
        ureq::Error::BadUri(_) => anyhow!("dirección no válida"),
        e => anyhow!("{e}"),
    }
}

fn agent(secs: u64) -> ureq::Agent {
    ureq::Agent::config_builder()
        .http_status_as_error(false)
        .timeout_global(Some(Duration::from_secs(secs)))
        .timeout_connect(Some(Duration::from_secs(secs.min(30))))
        .tls_config(TlsConfig::builder().root_certs(RootCerts::PlatformVerifier).build())
        .build()
        .into()
}

fn finish(r: Result<ureq::http::Response<ureq::Body>, ureq::Error>) -> Result<Resp> {
    let mut r = r.map_err(clean)?;
    let location = r.headers().get("location").and_then(|v| v.to_str().ok()).unwrap_or("").to_string();
    let body = r.body_mut().with_config().limit(200 << 20).read_to_vec().map_err(clean)?;
    Ok(Resp { code: r.status().as_u16(), body, location })
}

pub fn get(url: &str, headers: &[(&str, &str)], secs: u64) -> Result<Resp> {
    let mut rq = agent(secs).get(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.call())
}

pub fn post(url: &str, headers: &[(&str, &str)], body: &[u8], secs: u64) -> Result<Resp> {
    let mut rq = agent(secs).post(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.send(body))
}

pub fn patch(url: &str, headers: &[(&str, &str)], body: &[u8], secs: u64) -> Result<Resp> {
    let mut rq = agent(secs).patch(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.send(body))
}

pub fn put(url: &str, headers: &[(&str, &str)], body: &[u8], secs: u64) -> Result<Resp> {
    let mut rq = agent(secs).put(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.send(body))
}

pub fn delete(url: &str, headers: &[(&str, &str)], secs: u64) -> Result<Resp> {
    let mut rq = agent(secs).delete(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.call())
}

/// Manda un archivo sin cargarlo en memoria.
pub fn put_file(url: &str, headers: &[(&str, &str)], path: &std::path::Path, secs: u64) -> Result<Resp> {
    let f = std::fs::File::open(path)?;
    let mut rq = agent(secs).put(url);
    for (k, v) in headers {
        rq = rq.header(*k, *v);
    }
    finish(rq.send(f))
}

pub fn post_json(url: &str, headers: &[(&str, &str)], body: &Value, secs: u64) -> Result<Resp> {
    let mut h = vec![("Content-Type", "application/json")];
    h.extend_from_slice(headers);
    post(url, &h, body.to_string().as_bytes(), secs)
}

pub fn quote(s: &str) -> String {
    let mut o = String::new();
    for b in s.bytes() {
        if b.is_ascii_alphanumeric() || b"-_.~".contains(&b) {
            o.push(b as char);
        } else {
            o.push_str(&format!("%{b:02X}"));
        }
    }
    o
}

pub fn unquote(s: &str) -> String {
    let b = s.as_bytes();
    let mut o = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() {
            if let Some(v) = std::str::from_utf8(&b[i + 1..i + 3]).ok().and_then(|h| u8::from_str_radix(h, 16).ok()) {
                o.push(v);
                i += 3;
                continue;
            }
        }
        o.push(b[i]);
        i += 1;
    }
    String::from_utf8_lossy(&o).into_owned()
}

pub fn form(params: &[(&str, &str)]) -> String {
    params.iter().map(|(k, v)| format!("{}={}", quote(k), quote(v))).collect::<Vec<_>>().join("&")
}

/// Parámetros de una dirección (`a=1&b=2`), ya descodificados.
pub fn consulta(q: &str) -> std::collections::HashMap<String, String> {
    q.split('&')
        .filter(|p| !p.is_empty())
        .map(|p| p.split_once('=').unwrap_or((p, "")))
        .map(|(k, v)| (unquote(k), unquote(&v.replace('+', " "))))
        .collect()
}

/// Formulario multipart: campos de texto y archivos (campo, nombre, tipo, contenido).
pub fn multipart(fields: &[(&str, &str)], files: &[(&str, String, &str, Vec<u8>)]) -> (String, Vec<u8>) {
    let b = format!("----hoyclips{}", crate::util::epoch() as u128 * 1000 + std::process::id() as u128);
    let mut o = Vec::new();
    for (k, v) in fields {
        o.extend(format!("--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").bytes());
    }
    for (field, name, ctype, data) in files {
        o.extend(
            format!("--{b}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{name}\"\r\nContent-Type: {ctype}\r\n\r\n")
                .bytes(),
        );
        o.extend_from_slice(data);
        o.extend(b"\r\n");
    }
    o.extend(format!("--{b}--\r\n").bytes());
    (format!("multipart/form-data; boundary={b}"), o)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn codifica_y_descodifica() {
        let s = "clip niño/50% #1.mp4";
        assert_eq!(unquote(&quote(s)), s);
        assert_eq!(unquote("100%"), "100%");
        assert_eq!(unquote("%C3%B1%4"), "ñ%4");
    }
}
