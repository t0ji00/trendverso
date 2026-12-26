//! Imágenes por escena para el montaje simple (sin el animador).
use crate::config::*;
use crate::ia::Pedido;
use crate::media::*;
use crate::modelos::Ctx;
use crate::util::*;
use crate::{dato, http, log, sv, tx};
use anyhow::{Result, bail};
use base64::Engine;
use serde_json::json;
use std::path::{Path, PathBuf};
use std::time::Duration;

fn pollinations(s: &Settings, prompt: &str, out: &Path) -> Result<()> {
    let semilla = u32::from_le_bytes(random()?) % 10_000_000 + 1;
    let (w, h) = (s.video_width.to_string(), s.video_height.to_string());
    let q = http::form(&[("width", &w), ("height", &h), ("model", &s.pollinations_model), ("seed", &semilla.to_string()), ("nologo", "true"),
                         ("enhance", "false")]);
    let url = format!("https://image.pollinations.ai/prompt/{}?{q}", http::quote(&cut(prompt, 1500)));
    let auth = format!("Bearer {}", s.pollinations_token);
    let cab: Vec<(&str, &str)> = if s.pollinations_token.is_empty() { vec![] } else { vec![("Authorization", &auth)] };
    for i in 1..=12u64 {
        let espera = match http::get(&url, &cab, 180) {
            Ok(r) if r.code < 400 => {
                let raw = out.with_extension("raw.jpg");
                std::fs::write(&raw, &r.body)?;
                let vf = format!("scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}");
                let r = ff(&sv!["-i", ps(&raw), "-vf", vf, "-frames:v", "1", ps(out)]);
                rm(&raw);
                return r;
            }
            Ok(r) if i == 12 || !matches!(r.code, 402 | 429 | 500 | 502 | 503 | 504) => {
                bail!("Pollinations respondió {}: {}", r.code, cut(&r.text(), 300))
            }
            Err(e) if i == 12 => return Err(e),
            Ok(_) => (10 * i).min(90),
            Err(_) => 15 * i,
        };
        // Sin clave, el servicio deja una imagen cada 48 s
        std::thread::sleep(Duration::from_secs(if s.pollinations_token.is_empty() { espera.max(48) } else { espera }));
    }
    unreachable!()
}

fn svg(s: &Settings, prompt: &str, out: &Path) -> Result<()> {
    let p = format!("Escena a dibujar:\n{prompt}");
    let d = Pedido::new("director_arte", tx!("images.svg_system"), &p, dato!("images", "SVG_SCHEMA")).effort("medium").json(s)?;
    let t = gs(&d, "svg");
    let l = t.to_lowercase();
    if !l.contains("<svg") || l.contains("<script") || l.contains("<image") {
        bail!("El SVG generado no es válido o trae elementos no permitidos.");
    }
    let f = out.with_extension("svg");
    std::fs::write(&f, t)?;
    render_svg(&f, out, s.video_width, s.video_height).map(|_| ())
}

fn una(s: &Settings, prompt: &str, out: &Path) -> Result<()> {
    if s.is_mock() || s.image_provider == "mock" {
        let c = ["0x2A0E5E", "0x5B1E8C", "0x1B3A8C", "0x8C1E5B", "0x0E5E5A", "0x3A1BD6"];
        let i = stem(out).bytes().map(usize::from).sum::<usize>() % c.len();
        let f = format!("color=c={}:s={}x{}", c[i], s.video_width, s.video_height);
        return ff(&sv!["-f", "lavfi", "-i", f, "-frames:v", "1", ps(out)]);
    }
    match s.image_provider.as_str() {
        "pollinations" => pollinations(s, prompt, out),
        "claude_svg" => svg(s, prompt, out),
        "gemini" => {
            let p = format!("{prompt} Vertical 9:16, no text, no letters, no logos, no real people.");
            crate::google::generar_imagen(&p, out, None).map(|_| ()).or_else(|_| pollinations(s, prompt, out))
        }
        "openai" => {
            let b = json!({"model": s.openai_image_model, "prompt": prompt, "size": "1024x1536"});
            let a = format!("Bearer {}", env("OPENAI_API_KEY"));
            let r = http::post_json("https://api.openai.com/v1/images/generations", &[("Authorization", &a)], &b, 300)?;
            if !r.ok() {
                bail!("OpenAI respondió {}: {}", r.code, cut(&r.text(), 300));
            }
            let d = base64::engine::general_purpose::STANDARD.decode(gs(&r.json()?["data"][0], "b64_json"))?;
            Ok(std::fs::write(out, d)?)
        }
        x => bail!("IMAGE_PROVIDER desconocido: {x} (usa pollinations, claude_svg, gemini, openai o mock)"),
    }
}

pub fn crear(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let d: PathBuf = ctx.dir.join("images");
    std::fs::create_dir_all(&d)?;
    let Some(st) = &mut ctx.story else { bail!("No hay historia.") };
    let estilo = st.art_style.clone();
    for e in &mut st.scenes {
        let p = format!(
            "{}. Style: {estilo}. Vertical 9:16 composition, cinematic, no text, no watermark, no logos.",
            e.visual_prompt
        );
        let f = d.join(format!("scene{:02}.png", e.index));
        una(s, &p, &f)?;
        e.image_path = ps(&f);
        log!("image_creator", "Imagen escena {} lista", e.index);
    }
    ctx.save_story()
}
