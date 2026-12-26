//! Texto de las publicaciones y último paso del flujo.
use crate::config::*;
use crate::log;
use crate::modelos::{Ctx, Published, Story};
use anyhow::Result;

pub fn texto(st: &Story) -> String {
    let t: Vec<String> = st.hashtags.iter().map(|t| format!("#{}", t.trim_start_matches('#'))).collect();
    format!("{}\n\n{}", st.caption, t.join(" ")).trim().to_string()
}

pub fn paso(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let titulo = ctx.story()?.title.clone();
    let prueba = s.publish_dry_run || s.is_mock() || ctx.video.is_none();
    let rechazado = ctx.review.as_ref().is_some_and(|r| !r.approved);
    if rechazado {
        log!("publisher", "El revisor rechazó el video; no se publica. Mira review.json.");
    }
    for p in &s.platforms {
        let (ok, url, detail) = if rechazado {
            (false, String::new(), "bloqueado por el revisor".to_string())
        } else if prueba {
            (true, String::new(), format!("[prueba] publicaría: {titulo}"))
        } else {
            match crate::redes::publicar_carpeta(&ctx.dir, p) {
                Ok((u, d)) => (true, u, d),
                Err(e) => (false, String::new(), e.to_string()),
            }
        };
        log!("publisher", "{p}: {} {}", if ok { "ok" } else { "ERROR" }, if url.is_empty() { &detail } else { &url });
        ctx.published.push(Published { platform: p.clone(), ok, dry_run: prueba || rechazado, url, detail });
    }
    ctx.save("publish.json", &ctx.published)
}
