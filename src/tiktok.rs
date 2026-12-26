//! TikTok por Buffer (api.buffer.com).
use crate::util::*;
use crate::{cuentas, http, media, sv, tx};
use anyhow::{Result, anyhow, bail};
use base64::Engine;
use chrono::{DateTime, Duration, FixedOffset, Utc};
use serde_json::{Value, json};
use std::path::Path;

const TOPE: u64 = 95_000_000;

fn leer(r: http::Resp) -> Result<Value> {
    if !r.ok() {
        bail!("Buffer respondió {}: {}", r.code, cut(&r.text(), 250));
    }
    r.json()
}

fn gql(clave: &str, query: &str, vars: Value) -> Result<Value> {
    let auth = format!("Bearer {clave}");
    let r = leer(http::post_json(
        "https://api.buffer.com",
        &[("Authorization", &auth), ("User-Agent", "Trendverso/1.0")],
        &json!({"query": query, "variables": vars}),
        60,
    )?)?;
    if gb(&r, "errors") {
        let m: Vec<String> = arr(&r, "errors").iter().map(|e| gs(e, "message")).collect();
        bail!("Buffer: {}", cut(&m.join("; "), 250));
    }
    Ok(r["data"].clone())
}

/// (organización, canal, nombre) de la cuenta de TikTok.
pub fn canal(clave: &str, usuario: &str) -> Result<(String, String, String)> {
    let mut hay = vec![];
    let r = gql(clave, "query { account { organizations { id } } }", json!({}))?;
    for o in arr(&r["account"], "organizations") {
        let q = "query C($i: ChannelsInput!) { channels(input: $i) { id name service } }";
        for c in arr(&gql(clave, q, json!({"i": {"organizationId": o["id"]}}))?, "channels") {
            if gs(c, "service").to_lowercase() == "tiktok" {
                hay.push((gs(o, "id"), gs(c, "id"), gs(c, "name")));
            }
        }
    }
    let u = usuario.to_lowercase();
    if let Some(h) = hay.iter().find(|h| !u.is_empty() && h.2.to_lowercase().trim_start_matches('@') == u) {
        return Ok(h.clone());
    }
    match hay.len() {
        1 => Ok(hay.remove(0)),
        0 => bail!("En Buffer no hay ninguna cuenta de TikTok conectada."),
        n => bail!("En Buffer hay {n} cuentas de TikTok y ninguna se llama «{usuario}»."),
    }
}

fn subir(clave: &str, org: &str, video: &Path) -> Result<String> {
    let b = |s: &str| base64::engine::general_purpose::STANDARD.encode(s);
    let datos = std::fs::read(video)?;
    let (auth, largo) = (format!("Bearer {clave}"), datos.len().to_string());
    let info = format!("filename {},organizationId {}", b("video.mp4"), b(org));
    let h = [
        ("Authorization", auth.as_str()),
        ("Tus-Resumable", "1.0.0"),
        ("Content-Type", "application/offset+octet-stream"),
        ("User-Agent", "Trendverso/1.0"),
        ("Upload-Length", &largo),
        ("Upload-Metadata", &info),
    ];
    let r = leer(http::post("https://uploads.buffer.com/uploads", &h, &datos, 900)?)?;
    if !gb(&r, "id") || gs(&r, "status") == "failed" {
        bail!("Buffer no aceptó el video.");
    }
    Ok(gs(&r, "id"))
}

pub fn publicar(job: &Value, cuando: DateTime<FixedOffset>) -> Result<Value> {
    let clave = cuentas::valor("BUFFER_API_KEY");
    if clave.is_empty() {
        bail!("Falta BUFFER_API_KEY en .env.");
    }
    let video = Path::new(&gs(job, "video_path")).to_path_buf();
    let todas = cuentas::cuentas();
    let usuario = todas.get(&cuentas::marca_de(job, "")).map(|c| gs(c, "tiktok")).unwrap_or_default();
    let (org, cid, _) = canal(&clave, &usuario)?;
    let tmp = tempfile::tempdir()?;
    let archivo = if std::fs::metadata(&video)?.len() > TOPE {
        let chico = tmp.path().join("video.mp4");
        media::ff(&sv![
            "-i", ps(&video), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M", "-c:a",
            "copy", "-movflags", "+faststart", ps(&chico)
        ])?;
        chico
    } else {
        video
    };
    let asset = subir(&clave, &org, &archivo)?;
    let futuro = cuando.with_timezone(&Utc) - Utc::now() > Duration::minutes(5);
    let mut en = json!({
        "channelId": cid, "text": cut(&gs(job, "caption"), 2200), "schedulingType": "automatic", "assets": [{"video": {"id": asset}}],
        "mode": if futuro { "customScheduled" } else { "shareNow" },
    });
    if futuro {
        en["dueAt"] = json!(cuando.with_timezone(&Utc).format("%Y-%m-%dT%H:%M:%S.000Z").to_string());
    }
    let r = gql(&clave, tx!("tiktok_buffer.publicar.r"), json!({"i": en}))?["createPost"].clone();
    let id = Some(gs(&r["post"], "id")).filter(|x| !x.is_empty()).ok_or_else(|| anyhow!("Buffer no programó el video: {}", gs(&r, "message")))?;
    Ok(json!({
        "status": if futuro { "scheduled_native" } else { "published" }, "remote_id": id, "remote_url": "https://publish.buffer.com/",
        "detail": if futuro { "Programado en TikTok por Buffer" } else { "Publicado en TikTok por Buffer" },
    }))
}
