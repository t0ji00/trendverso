//! ffmpeg, Chrome y audio.
use crate::config::find_bin;
use crate::util::*;
use crate::{log, re, sv, tx};
use anyhow::{Context, Result, anyhow, bail};
use std::path::{Path, PathBuf};
use std::process::Command;

pub fn ffmpeg() -> String {
    find_bin("ffmpeg").unwrap_or("ffmpeg".into())
}

pub fn has_ffmpeg() -> bool {
    find_bin("ffmpeg").is_some() && find_bin("ffprobe").is_some()
}

pub fn has_filter(name: &str) -> bool {
    run(Command::new(ffmpeg()).args(["-hide_banner", "-filters"]), None, 30)
        .is_ok_and(|o| o.text().lines().any(|l| l.split_whitespace().nth(1) == Some(name)))
}

pub fn find_chrome() -> Option<String> {
    ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium"]
        .iter()
        .find(|p| Path::new(p).exists())
        .map(|p| p.to_string())
        .or_else(|| ["google-chrome", "chromium", "chromium-browser"].iter().find_map(|n| find_bin(n)))
}

/// Foto de una página con Chrome sin ventana.
pub fn captura(url: &str, out: &Path, w: u32, h: u32, extra: &[String]) -> Result<()> {
    let chrome = find_chrome().ok_or_else(|| anyhow!("Para convertir SVG a PNG hace falta Google Chrome o Chromium."))?;
    let perfil = tempfile::tempdir()?;
    let mut a = sv![
        "--headless=new", "--disable-gpu", "--hide-scrollbars", format!("--user-data-dir={}", ps(perfil.path())),
        "--force-device-scale-factor=1", format!("--window-size={w},{h}"), format!("--screenshot={}", ps(out)),
    ];
    a.extend_from_slice(extra);
    a.push(url.into());
    run(&mut args(&chrome, &a), None, 120)?;
    Ok(())
}

pub fn file_url(p: &Path) -> String {
    format!("file://{}", crate::http::quote(&ps(&resolve(p))).replace("%2F", "/"))
}

pub fn render_svg(svg: &Path, out: &Path, w: u32, h: u32) -> Result<PathBuf> {
    let page = svg.with_extension("html");
    write_atomic(&page, tx!("media.render_svg.t"; w, h, read_lossy(svg).unwrap_or_default()).as_bytes())?;
    let r = captura(&file_url(&page), out, w, h, &[]);
    rm(&page);
    r?;
    if !out.exists() {
        bail!("Chrome no pudo convertir {} a PNG.", fname(svg));
    }
    Ok(out.into())
}

/// ffmpeg callado; si falla, devuelve el final de su mensaje.
pub fn ff(a: &[String]) -> Result<()> {
    let mut v = sv!["-y", "-hide_banner", "-loglevel", "error"];
    v.extend_from_slice(a);
    let o = run(&mut args(&ffmpeg(), &v), None, 3 * 3600)?;
    if !o.ok {
        bail!("ffmpeg falló: {}", tail(o.stderr.trim(), 800));
    }
    Ok(())
}

/// `ff` en los núcleos de bajo consumo; si falla o tarda más de `secs`, lo repite normal.
pub fn ff_bajo(a: &[String], secs: u64) -> Result<()> {
    let mut v = sv!["-y", "-hide_banner", "-loglevel", "error"];
    v.extend_from_slice(a);
    match run(&mut args_bajo(&ffmpeg(), &v), None, secs) {
        Ok(o) if o.ok => Ok(()),
        _ => ff(a),
    }
}

/// Lo que ffmpeg cuenta por stderr (mediciones).
pub fn ff_info(a: &[String]) -> String {
    let mut v = sv!["-hide_banner", "-nostats"];
    v.extend_from_slice(a);
    run(&mut args(&ffmpeg(), &v), None, 1800).map(|o| o.stderr).unwrap_or_default()
}

pub fn ffprobe(a: &[String]) -> Result<String> {
    let mut v = sv!["-v", "error"];
    v.extend_from_slice(a);
    let o = run(&mut args(&find_bin("ffprobe").unwrap_or("ffprobe".into()), &v), None, 120)?;
    if !o.ok {
        bail!("ffprobe falló: {}", tail(o.stderr.trim(), 300));
    }
    Ok(o.text().trim().to_string())
}

pub fn duration(p: &Path) -> Result<f64> {
    ffprobe(&sv!["-show_entries", "format=duration", "-of", "csv=p=0", ps(p)])?
        .parse()
        .with_context(|| format!("sin duración: {}", ps(p)))
}

pub fn dur(p: &Path) -> f64 {
    duration(p).unwrap_or(0.0)
}

pub fn concat_audio(parts: &[PathBuf], out: &Path, gap: f64) -> Result<PathBuf> {
    let out = out.with_extension("m4a");
    let (mut a, mut f) = (vec![], vec![]);
    for (i, p) in parts.iter().enumerate() {
        a.extend(sv!["-i", ps(p)]);
        f.push(format!("[{i}:a]aresample=44100,apad=pad_dur={gap}[a{i}]"));
    }
    let chain: String = (0..parts.len()).map(|i| format!("[a{i}]")).collect();
    f.push(format!("{chain}concat=n={}:v=0:a=1[out]", parts.len()));
    a.extend(sv!["-filter_complex", f.join(";"), "-map", "[out]", "-c:a", "aac", ps(&out)]);
    ff(&a)?;
    Ok(out)
}

pub fn srt_time(s: f64) -> String {
    let ms = round(s * 1000.0, 0).max(0.0) as u64;
    format!("{:02}:{:02}:{:02},{:03}", ms / 3_600_000, ms / 60_000 % 60, ms / 1000 % 60, ms % 1000)
}

/// Volumen final en dos pasadas (EBU R128).
pub fn normalize_loudness(p: &Path, target: f64) -> Result<()> {
    let t = format!("{target:?}");
    let err = ff_info(&sv!["-i", ps(p), "-af", format!("loudnorm=I={t}:TP=-1.5:LRA=11:print_format=json"), "-f", "null", "-"]);
    let (a, b) = (err.rfind('{'), err.rfind('}'));
    let m: serde_json::Value = match (a, b) {
        (Some(a), Some(b)) if b > a => serde_json::from_str(&err[a..=b])?,
        _ => bail!("no pude medir el volumen de {}", fname(p)),
    };
    let g = |k: &str| gs(&m, k);
    let af = tx!("media.normalize_loudness.af"; t, g("input_i"), g("input_tp"), g("input_lra"), g("input_thresh"), g("target_offset"));
    let tmp = p.with_file_name(format!("{}_norm.{}", stem(p), p.extension().unwrap_or_default().to_string_lossy()));
    ff(&sv!["-i", ps(p), "-c:v", "copy", "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", ps(&tmp)])?;
    std::fs::rename(tmp, p)?;
    Ok(())
}

/// Marca de agua del canal sobre el video ya montado.
pub fn watermark(dir: &Path, video: &Path) {
    let logo = crate::config::root("marca/logos-y-banners/marca_agua.png");
    if !logo.exists() || !video.exists() {
        return;
    }
    let art = read_json(&dir.join("art.json")).unwrap_or_default();
    let wm = &art["watermark"];
    let op = num(&wm["opacity"]).unwrap_or(0.8).clamp(0.7, 0.9);
    let tmp = video.with_file_name("video_wm.mp4");
    let r = ff(&sv![
        "-i", ps(video), "-i", ps(&logo), "-filter_complex",
        format!("[1:v]scale=300:-1,format=rgba,colorchannelmixer=aa={op:.2}[w];[0:v][w]overlay=W-w-36:40"),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", ps(&tmp),
    ])
    .and_then(|_| Ok(std::fs::rename(&tmp, video)?));
    match r {
        Ok(()) => log!("lemo", "Marca de agua aplicada ({}, {:.0}%).", gsd(wm, "corner", "arriba-derecha"), op * 100.0),
        Err(e) => {
            log!("lemo", "No pude poner la marca de agua: {e}");
            rm(&tmp);
        }
    }
}

/// Todos los números que siguen a una clave en la salida de un filtro.
pub fn medidas(txt: &str, clave: &str) -> Vec<f64> {
    re!(r"([a-z_]+): ?(-?[\d.]+)").captures_iter(txt).filter(|c| &c[1] == clave).filter_map(|c| c[2].parse().ok()).collect()
}
