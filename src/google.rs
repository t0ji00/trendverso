//! Google (video, imagen y música) con topes diarios, y las tomas de video de IA sobre las de Blender.
use crate::config::*;
use crate::http;
use crate::ia::{Pedido, Tele, telemetria};
use crate::media::*;
use crate::modelos::Ctx;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, log, sv, tx};
use anyhow::{Result, anyhow, bail};
use base64::Engine;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

const API: &str = "https://generativelanguage.googleapis.com/v1beta";
const B64: base64::engine::GeneralPurpose = base64::engine::general_purpose::STANDARD;

fn def(tipo: &str) -> &'static Value {
    &dato!("google_media", "DEFECTOS")[tipo]
}

fn ajuste(tipo: &str, k: &str) -> (String, &'static Value) {
    let d = &def(tipo)[k];
    (vs(&d[0]), &d[1])
}

pub fn tiene_clave() -> bool {
    !env("GEMINI_API_KEY").is_empty()
}

pub fn modo(tipo: &str) -> String {
    let k = gs(def(tipo), "modo");
    let m = env_or(&k, "manual").to_lowercase();
    if m == "auto" && !tiene_clave() {
        log!("google", "{k}=auto pero no hay GEMINI_API_KEY en .env: queda en manual.");
        return "manual".into();
    }
    if matches!(m.as_str(), "auto" | "off") { m } else { "manual".into() }
}

pub fn modelo(tipo: &str) -> String {
    let (k, d) = ajuste(tipo, "modelo");
    env_or(&k, &vs(d))
}

fn tope(tipo: &str) -> i64 {
    let (k, d) = ajuste(tipo, "max");
    env_num(&k, num(d).unwrap_or(0.0) as i64)
}

fn costo(tipo: &str) -> f64 {
    let (k, d) = ajuste(tipo, "costo");
    env_num(&k, num(d).unwrap_or(0.0))
}

fn archivo() -> PathBuf {
    logs().join("gasto_google.json")
}

fn dia() -> String {
    chrono::Local::now().format("%Y-%m-%d").to_string()
}

fn hoy() -> Value {
    read_json(&archivo()).map(|g| g[dia()].clone()).filter(Value::is_object).unwrap_or(json!({}))
}

pub fn quedan_hoy(tipo: &str) -> i64 {
    (tope(tipo) - gi(&hoy()[tipo], "n")).max(0)
}

fn max_usd() -> f64 {
    env_num("GOOGLE_MAX_USD_DIA", 3.0)
}

pub fn gasto_hoy() -> f64 {
    round(hoy().as_object().into_iter().flat_map(|o| o.values()).map(|v| gf(v, "usd")).sum(), 2)
}

pub fn resumen_gasto() -> Value {
    let tipos = || dato!("google_media", "DEFECTOS").as_object().unwrap().keys();
    json!({
        "has_api_key": tiene_clave(), "date": dia(), "usd_today": gasto_hoy(), "max_usd_day": max_usd(),
        "modes": tipos().map(|t| (t.clone(), json!(modo(t)))).collect::<serde_json::Map<_, _>>(),
        "remaining_today": tipos().map(|t| (t.clone(), json!(quedan_hoy(t)))).collect::<serde_json::Map<_, _>>(),
        "detail": hoy(),
    })
}

fn anotar(tipo: &str, secs: f64, error: &str) {
    let mut g = read_json(&archivo()).filter(Value::is_object).unwrap_or(json!({}));
    let t = &mut g[dia()][tipo];
    let ok = error.is_empty();
    let c = if ok { costo(tipo) } else { 0.0 };
    *t = json!({"n": gi(t, "n") + 1, "usd": round(gf(t, "usd") + c, 2), "fallos": gi(t, "fallos") + !ok as i64});
    let _ = write_json(&archivo(), &g);
    telemetria(Tele {
        role: &format!("google_{tipo}"),
        provider: "gemini_api",
        model: &modelo(tipo),
        secs,
        status: if ok { "ok" } else { "error" },
        kind: "media",
        fallback_from: String::new(),
        usage: json!({"usd_estimado": c}),
        error,
    });
}

fn post(path: &str, body: &Value, secs: u64) -> Result<Value> {
    let r = http::post_json(&format!("{API}/{path}"), &[("x-goog-api-key", &env("GEMINI_API_KEY"))], body, secs)?;
    if r.code >= 400 {
        bail!("HTTP {}: {}", r.code, cut(&r.text(), 400));
    }
    r.json()
}

/// Busca el archivo dentro de la respuesta, venga como venga.
fn buscar(v: &Value, tipo: &str) -> Result<Option<Vec<u8>>> {
    let bajar = |u: String| -> Result<Vec<u8>> {
        // La clave solo viaja a Google
        if !crate::re!(r"^https://([a-z0-9-]+\.)*(googleapis|google)\.com/").is_match(&u) {
            bail!("dirección de descarga desconocida");
        }
        let r = http::get(&u, &[("x-goog-api-key", &env("GEMINI_API_KEY"))], 600)?;
        if r.code >= 400 { bail!("descarga HTTP {}: {}", r.code, cut(&r.text(), 200)) } else { Ok(r.body) }
    };
    match v {
        Value::Object(o) => {
            let g = |k: &[&str]| k.iter().map(|k| gs(v, k)).find(|s| !s.is_empty()).unwrap_or_default();
            let mime = g(&["mime_type", "mimeType"]);
            if gs(v, "type") == tipo || mime.starts_with(&format!("{tipo}/")) {
                let (d, u) = (g(&["data"]), g(&["uri", "fileUri"]));
                if !d.is_empty() {
                    return Ok(Some(B64.decode(d)?));
                }
                if !u.is_empty() {
                    return bajar(u).map(Some);
                }
            }
            for x in o.values() {
                if let Some(b) = buscar(x, tipo)? {
                    return Ok(Some(b));
                }
            }
            Ok(None)
        }
        Value::Array(a) => {
            for x in a {
                if let Some(b) = buscar(x, tipo)? {
                    return Ok(Some(b));
                }
            }
            Ok(None)
        }
        _ => Ok(None),
    }
}

fn foto(p: &Path) -> Result<(String, &'static str)> {
    Ok((B64.encode(std::fs::read(p)?), if ext(p) == "png" { "image/png" } else { "image/jpeg" }))
}

fn llamar(tipo: &str, a: Value, b: Option<Value>, que: &str, out: &Path, secs: u64) -> Result<PathBuf> {
    if modo(tipo) != "auto" {
        bail!("{} no está en auto", gs(def(tipo), "modo"));
    }
    if quedan_hoy(tipo) <= 0 {
        bail!("se alcanzó el tope diario de {tipo} ({})", tope(tipo));
    }
    let max = max_usd();
    if max > 0.0 && gasto_hoy() + costo(tipo) > max {
        bail!("se alcanzó el tope diario de gasto en Google (${:.2} / ${max:.2} USD)", gasto_hoy());
    }
    let t0 = std::time::Instant::now();
    let r = (|| {
        let r = match (post("interactions", &a, secs), b) {
            (Err(e), Some(b)) if ["HTTP 404", "HTTP 400"].iter().any(|k| e.to_string().contains(k)) => {
                post(&format!("models/{}:generateContent", modelo(tipo)), &b, secs)?
            }
            (r, _) => r?,
        };
        let d = buscar(&r, que)?.ok_or_else(|| anyhow!("la respuesta no trajo el archivo"))?;
        std::fs::create_dir_all(out.parent().unwrap_or(Path::new(".")))?;
        write_atomic(out, &d)?;
        Ok(out.to_path_buf())
    })();
    anotar(tipo, t0.elapsed().as_secs_f64(), &r.as_ref().err().map(|e: &anyhow::Error| e.to_string()).unwrap_or_default());
    r
}

pub fn generar_video(img: &Path, prompt: &str, out: &Path) -> Result<PathBuf> {
    let (d, m) = foto(img)?;
    let b = json!({
        "model": modelo("veo"),
        "input": [{"type": "image", "data": d, "mime_type": m},
                  {"type": "text", "text": format!("{prompt} No dialogue. No music. No sound effects.")}],
        "response_format": {"type": "video", "aspect_ratio": "9:16", "resolution": env_or("VEO_RESOLUCION", "720p")},
        "generation_config": {"video_config": {"task": "image_to_video"}},
    });
    llamar("veo", b, None, "video", out, env_num("VEO_TIMEOUT", 900))
}

pub fn generar_imagen(prompt: &str, out: &Path, referencia: Option<&Path>) -> Result<PathBuf> {
    let mut a = vec![json!({"type": "text", "text": prompt})];
    let mut p = vec![json!({"text": prompt})];
    if let Some(r) = referencia.filter(|r| r.exists()) {
        let (d, m) = foto(r)?;
        a.push(json!({"type": "image", "data": d, "mime_type": m}));
        p.push(json!({"inlineData": {"mimeType": m, "data": d}}));
    }
    let i = json!({"model": modelo("imagen"), "input": a, "response_format": {"type": "image", "aspect_ratio": "9:16", "image_size": "2K"}});
    let g = json!({"contents": [{"parts": p}],
                   "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}});
    llamar("imagen", i, Some(g), "image", out, 300)
}

pub fn generar_musica(prompt: &str, out: &Path) -> Result<PathBuf> {
    let i = json!({"model": modelo("musica"), "input": prompt, "response_format": {"type": "audio"}});
    llamar("musica", i, Some(json!({"contents": [{"parts": [{"text": prompt}]}]})), "audio", out, 600)
}

/// Escribe el pedido de música y, si está en automático, crea la pista. Devuelve su nombre.
pub fn preparar_musica(ctx: &Ctx, m: &Value) -> Option<String> {
    let modo = modo("musica");
    if modo == "off" {
        return None;
    }
    let en = dato!("musica_gemini", "ENERGIA_EN");
    let e = gsd(m, "energy", "media");
    let d = ctx.json("audio/timing.json").map(|t| gf(&t, "duration")).filter(|d| *d > 0.0).unwrap_or(60.0);
    let plan = ctx.json("plan.json").map(|p| gs(&p, "musica")).unwrap_or_default();
    let bpm = Some(gi(m, "bpm")).filter(|b| *b > 0).unwrap_or(100);
    let p = tx!("musica_gemini.prompt_para.t"; d.round() as i64 + 6, gsd(en, &e, &gs(en, "media")), bpm, cut(&plan, 300));
    let _ = std::fs::write(ctx.dir.join("musica_prompt.txt"), format!("{p}\n"));
    if modo != "auto" {
        return None;
    }
    let n = ctx.nombre();
    let s = crate::partes::slug(&n.chars().skip(16).collect::<String>(), 28);
    let n = format!("cine-gem-{}-{s}", chrono::Local::now().format("%Y%m%d"));
    let out = root("musica").join(&e).join(format!("{n}.mp3"));
    let r = generar_musica(&p, &out).and_then(|_| {
        let d = duration(&out)?;
        if d < 20.0 { bail!("la pista dura {d:.0} s") } else { Ok(d) }
    });
    match r {
        Ok(d) => {
            log!("musica", "Música propia con Lyria: {n}.mp3 ({d:.0} s).");
            Some(n)
        }
        Err(e) => {
            log!("musica", "Música con Lyria falló ({}); uso la biblioteca.", cut(&e.to_string(), 200));
            if std::fs::metadata(&out).is_ok_and(|m| m.len() < 50_000) {
                let _ = std::fs::rename(&out, out.with_extension("mp3.fallida"));
            }
            None
        }
    }
}

// --- Tomas de video de IA -------------------------------------------------------------

/// Ajusta un clip a la duración y tamaño de la toma.
pub fn adaptar(clip: &Path, out: &Path, d: f64) -> Result<()> {
    let mut vf = tx!("veo.adaptar.vf"; 30, 1080, 1920, 1080, 1920);
    let dc = dur(clip);
    if dc > 0.0 && dc < d {
        vf += &format!(",tpad=stop_mode=clone:stop_duration={:.2}", d - dc + 0.1);
    }
    ff(&sv![
        "-i", ps(clip), "-t", format!("{d:.3}"), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt",
        "yuv420p", "-movflags", "+faststart", ps(out),
    ])
}

fn revisar(s: &Settings, clip: &Path, refe: &Path, que: &str) -> (bool, String) {
    let hoja = clip.with_extension("hoja.jpg");
    let r = ff(&sv![
        "-i", ps(clip), "-vf", format!("fps=6/{:.2},scale=270:480,tile=6x1", dur(clip).max(1.0)), "-frames:v", "1", ps(&hoja),
    ])
    .and_then(|_| {
        let sys = "Eres el control de calidad de Trendverso. Revisas clips generados por IA antes de usarlos.";
        let p = tx!("veo.revisar.prompt"; ps(refe), ps(&hoja), que);
        Pedido::new("revisor_visual", sys, &p, dato!("veo", "REVISION")).effort("medium").tools("Read").json(s)
    });
    match r {
        Ok(r) => (gb(&r, "ok"), cut(&gs(&r, "problemas"), 300)),
        Err(e) => (false, format!("no se pudo revisar: {}", cut(&e.to_string(), 150))),
    }
}

fn prompts(ctx: &Ctx, s: &Settings, hechas: &[Value], extra: bool) -> Result<Value> {
    let t = ctx.json("audio/timing.json").unwrap_or_default();
    let esc: Vec<Value> = arr(&t, "scenes")
        .iter()
        .zip(ctx.story.iter().flat_map(|s| &s.scenes))
        .map(|(a, e)| json!({"escena": a["index"], "inicio": a["start"], "fin": a["end"], "voz": cut(&crate::crew::textos(e).join(" "), 240)}))
        .collect();
    let tomas: Vec<Value> = hechas
        .iter()
        .enumerate()
        .map(|(i, h)| json!({"toma": i + 1, "escena": h["escena"], "t0": h["t0"], "t1": h["t1"], "descripcion": h["descripcion"]}))
        .collect();
    let p2 = if extra { tx!("veo.toma_extra") } else { " 2) No propongas toma extra: extra.usar=false.".into() };
    let p = dumps(&json!({
        "tarea": tx!("veo.prompts.prompt"; tx!("veo.reglas_prompt"), p2),
        "titulo": ctx.story.as_ref().map(|s| s.title.as_str()).unwrap_or_default(), "tomas_3d": tomas, "escenas": esc,
    }));
    Pedido::new("veo_director", &tx!("veo.prompts.system"), &p, dato!("veo", "ESQUEMA")).effort("medium").json(s)
}

pub fn integrar(ctx: &Ctx, s: &Settings, slug: &str, public: &Path, mut hechas: Vec<Value>) -> Result<Vec<Value>> {
    let m = modo("veo");
    if m == "off" || hechas.is_empty() {
        return Ok(hechas);
    }
    let d = ctx.dir.join("veo");
    std::fs::create_dir_all(&d)?;
    let auto = m == "auto";
    let extra = auto && modo("imagen") == "auto" && !matches!(env_or("VEO_TOMA_EXTRA", "1").as_str(), "0" | "no");
    let archivo = |h: &Value| public.join(fname(Path::new(&gs(h, "src"))));
    for (i, h) in hechas.iter().enumerate() {
        if archivo(h).exists() {
            ff(&sv!["-i", ps(&archivo(h)), "-frames:v", "1", ps(&d.join(format!("referencia_{}.png", i + 1)))])?;
        }
    }
    let plan = match prompts(ctx, s, &hechas, extra) {
        Ok(p) => p,
        Err(e) => {
            log!("veo", "Veo: no pude escribir los prompts ({}); sigo con las tomas de Blender.", cut(&e.to_string(), 200));
            return Ok(hechas);
        }
    };
    let mut md = format!(
        "# Tomas para Veo: {}\n\nFlow o app de Gemini → Video, formato 9:16, adjunta la referencia y pega el prompt.\n\
         Después sube el clip en el Studio (Videos → Subir clip Veo) o usa `trendverso veo-montar`.\n\n",
        ctx.nombre()
    );
    let mut pend = vec![];
    for (i, h) in hechas.iter().enumerate() {
        let Some(p) = arr(&plan, "tomas").iter().find(|p| gi(p, "toma") == i as i64 + 1) else { continue };
        let (n, a, b) = (i + 1, gf(h, "t0"), gf(h, "t1"));
        md += &format!(
            "## Toma {n} · escena {} · {a:.1}–{b:.1} s ({:.1} s)\n\nImagen: `referencia_{n}.png`  ·  Qué debe pasar: {}\n\n```\n{}\n```\n\n",
            gs(h, "escena"), b - a, gs(p, "accion_es"), gs(p, "prompt")
        );
        pend.push(json!({"toma": n, "referencia": format!("referencia_{n}.png"), "prompt": p["prompt"], "accion": p["accion_es"],
                         "t0": a, "t1": b, "estado": "pendiente"}));
    }
    std::fs::write(d.join("prompts.md"), md)?;
    let guarda = |p: &[Value]| std::fs::write(d.join("pendientes.json"), dumps_in(&json!(p), 1));
    if !auto {
        guarda(&pend)?;
        log!("veo", "Veo (manual): {} referencias y prompts listos en veo/prompts.md.", pend.len());
        return Ok(hechas);
    }
    for it in pend.iter_mut().take(env_num("VEO_MAX_TOMAS", 2)) {
        let i = gi(it, "toma") as usize;
        if quedan_hoy("veo") <= 0 {
            it["estado"] = json!("tope diario");
            break;
        }
        let (clip, refe) = (d.join(format!("veo_toma{i}.mp4")), d.join(gs(it, "referencia")));
        let h = &mut hechas[i - 1];
        let dst = archivo(h);
        let r = generar_video(&refe, &gs(it, "prompt"), &clip).and_then(|_| {
            let (ok, prob) = revisar(s, &clip, &refe, &gs(it, "accion"));
            if !ok {
                return Ok(Some(prob));
            }
            let resp = dst.with_extension("blender.mp4");
            if !resp.exists() {
                std::fs::copy(&dst, resp)?;
            }
            adaptar(&clip, &dst, gf(h, "t1") - gf(h, "t0"))?;
            if ctx.dir.join("toma3d").is_dir() {
                std::fs::copy(&dst, ctx.dir.join("toma3d").join(fname(&dst)))?;
            }
            Ok(None)
        });
        it["estado"] = json!(match r {
            Ok(None) => {
                h["descripcion"] = json!(format!("{} [clip de video IA en lugar de Blender]", gs(h, "descripcion")).trim());
                log!("veo", "Veo: toma {i} reemplazada por el clip de Google.");
                "usado".to_string()
            }
            Ok(Some(p)) => {
                log!("veo", "Veo: toma {i} rechazada por el revisor ({p}); queda la de Blender.");
                format!("rechazado: {p}")
            }
            Err(e) => {
                log!("veo", "Veo: toma {i} falló ({}); queda la de Blender.", cut(&e.to_string(), 200));
                format!("error: {}", cut(&e.to_string(), 150))
            }
        });
    }
    let ex = &plan["extra"];
    if extra && gb(ex, "usar") && !gs(ex, "imagen_prompt").is_empty() && !gs(ex, "video_prompt").is_empty() {
        let (a, b) = (gf(ex, "t0"), gf(ex, "t1"));
        let r = (|| -> Result<Option<String>> {
            if !(3.5..=8.5).contains(&(b - a)) {
                bail!("duración fuera de rango ({:.1} s)", b - a);
            }
            if hechas.iter().any(|h| b > gf(h, "t0") && a < gf(h, "t1")) {
                bail!("se cruza con una toma 3D");
            }
            let img = generar_imagen(&gs(ex, "imagen_prompt"), &d.join("extra_inicio.png"), Some(&d.join("referencia_1.png")))?;
            let clip = generar_video(&img, &gs(ex, "video_prompt"), &d.join("veo_extra.mp4"))?;
            let (ok, prob) = revisar(s, &clip, &img, &gs(ex, "descripcion"));
            if !ok {
                return Ok(Some(prob));
            }
            adaptar(&clip, &public.join("tomaia_1.mp4"), b - a)?;
            Ok(None)
        })();
        let est = match r {
            Ok(None) => {
                hechas.push(json!({"src": format!("runs/{slug}/tomaia_1.mp4"), "t0": a, "t1": b, "escena": ex["escena"],
                                   "descripcion": format!("Toma de video IA: {}", gs(ex, "descripcion"))}));
                log!("veo", "Veo: toma extra de {a:.1} a {b:.1} s lista.");
                "usado".into()
            }
            Ok(Some(p)) => format!("rechazado: {p}"),
            Err(e) => {
                log!("veo", "Veo: la toma extra falló ({}).", cut(&e.to_string(), 200));
                format!("error: {}", cut(&e.to_string(), 150))
            }
        };
        pend.push(json!({"toma": "extra", "estado": est, "t0": a, "t1": b}));
    }
    guarda(&pend)?;
    Ok(hechas)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encuentra_el_archivo() {
        let r = json!({"candidates": [{"content": {"parts": [{"text": "x"}, {"inlineData": {"mimeType": "image/png", "data": "aG9sYQ=="}}]}}]});
        assert_eq!(buscar(&r, "image").unwrap().unwrap(), b"hola");
        assert!(buscar(&r, "video").unwrap().is_none());
        assert!(buscar(&json!({"type": "video", "uri": "https://otro.example/x"}), "video").is_err());
    }
}
