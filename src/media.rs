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

/// Sitios donde puede ir la marca de agua. En vertical quedan fuera lo que tapan TikTok, Reels y Shorts
/// (210 px arriba, 320 abajo y 120 a la derecha) y la franja de los subtítulos.
fn sitios_marca(w: u32, h: u32, lw: u32) -> Vec<(u32, u32)> {
    if w > h {
        let der = w.saturating_sub(lw + 36);
        return vec![(der, 40), (36, 40), (der, h * 2 / 5), (36, h * 2 / 5)];
    }
    let (e, der) = (|y: u32| y * h / 1920, (w * 960 / 1080).saturating_sub(lw));
    [230, 365, 500, 850].iter().flat_map(|y| [(der, e(*y)), (w * 60 / 1080, e(*y))]).collect()
}

/// Cuánto estorbaría la marca en un sitio de un cuadro gris: bordes, contraste (letras grandes, caras) y un fondo tan
/// claro que no se leería.
fn estorbo(f: &[u8], w: usize, (x, y, bw, bh): (usize, usize, usize, usize)) -> f64 {
    let (mut bordes, mut suma, mut cuad) = (0.0, 0.0, 0.0);
    for j in y..y + bh {
        for i in x..x + bw {
            let p = j * w + i;
            let v = f[p] as f64;
            bordes += f[p].abs_diff(f[p + 1]) as f64 + f[p].abs_diff(f[p + w]) as f64;
            suma += v;
            cuad += v * v;
        }
    }
    let n = (bw * bh) as f64;
    let media = suma / n;
    bordes / n + 0.7 * (cuad / n - media * media).max(0.0).sqrt() + 0.4 * (media - 170.0).max(0.0)
}

/// Cuadros por segundo con los que se mira el video para colocar la marca.
const MIRA: f64 = 4.0;

/// Tramos (cuadro final, sitio). Cambia en un corte de escena entre 5 y 10 s después del cambio anterior, y va al sitio
/// más despejado que no sea el que acaba de dejar.
fn recorrido(notas: &[Vec<f64>], cortes: &[usize]) -> Vec<(usize, usize)> {
    let (n, seg) = (notas.len(), |s: f64| (s * MIRA) as usize);
    let sitios = notas.first().map_or(0, |x| x.len());
    let mut usos = vec![0.0; sitios];
    let mut o: Vec<(usize, usize)> = vec![];
    let mut a = 0;
    while a < n {
        let mut fines: Vec<usize> = cortes.iter().copied().filter(|c| *c >= a + seg(5.0) && *c <= a + seg(10.0) && n - c >= seg(4.0)).collect();
        if fines.is_empty() {
            fines.push(if n - a < seg(12.0) { n } else { a + seg(8.0) });
        }
        let previo = o.last().map(|x| x.1);
        let costo = |b: usize, i: usize| {
            let v = notas[a..b].iter().map(|x| x[i]);
            // El promedio y también el peor momento: un cartel que aparece a mitad del tramo cuenta
            v.clone().sum::<f64>() / (b - a) as f64 + 2.0 * v.fold(0.0, f64::max) + usos[i]
        };
        let (b, i) = fines
            .iter()
            .flat_map(|b| (0..sitios).filter(|i| Some(*i) != previo).map(move |i| (*b, i)))
            .min_by(|x, y| costo(x.0, x.1).total_cmp(&costo(y.0, y.1)))
            .unwrap_or((n, 0));
        usos[i] += 1.0;
        o.push((b, i));
        a = b;
    }
    o
}

/// Marca de agua del canal sobre el video ya montado: cada 5 a 10 segundos se desvanece y aparece en otro sitio.
pub fn watermark(dir: &Path, video: &Path) {
    let art = read_json(&dir.join("art.json")).unwrap_or_default();
    let op = num(&art["watermark"]["opacity"]).unwrap_or(0.8).clamp(0.7, 0.9);
    poner_marca("marca_agua.png", video, op, 1.0, &sv!["-preset", "veryfast", "-crf", "18"]);
}

/// Pone la marca de `marca/logos-y-banners`; `hasta` es la parte de la altura donde puede ir (1.0 = toda). Si falta el archivo o algo falla, el video se queda como estaba.
pub fn poner_marca(logo: &str, video: &Path, op: f64, hasta: f64, calidad: &[String]) {
    let logo = crate::config::root("marca/logos-y-banners").join(logo);
    if !logo.exists() || !video.exists() {
        return;
    }
    match marca_movil(&logo, video, op, hasta, calidad) {
        Ok(n) => log!("lemo", "Marca de agua aplicada: cambia de sitio {} veces ({:.0}%).", n.saturating_sub(1), op * 100.0),
        Err(e) => {
            log!("lemo", "No pude poner la marca de agua: {e}");
            rm(&video.with_file_name("video_wm.mp4"));
        }
    }
}

fn marca_movil(logo: &Path, video: &Path, op: f64, hasta: f64, calidad: &[String]) -> Result<usize> {
    let d = duration(video)?;
    let tam = run(
        Command::new(find_bin("ffprobe").unwrap_or("ffprobe".into()))
            .args(["-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", &ps(video)]),
        None,
        60,
    )?;
    let (w, h) = tam.text().trim().split_once('x').and_then(|(a, b)| Some((a.parse::<u32>().ok()?, b.parse::<u32>().ok()?))).context("sin tamaño")?;
    let (lw0, lh0) = image::image_dimensions(logo)?;
    // Un logo alto (como un castillo) va a la mitad de ancho: ocupa lo mismo que uno alargado
    let ancho = if lh0 * 2 > lw0 { 152 } else { 300 };
    let lw = if h > w { w * ancho / 1080 / 4 * 4 } else { ancho };
    let lh = lw * lh0 / lw0;
    let mut sitios = sitios_marca(w, h, lw);
    sitios.retain(|s| s.1 as f64 <= h as f64 * hasta);
    // El video en gris y a un cuarto, para ver qué queda debajo de cada sitio y dónde cambia la escena
    let (mw, mh) = ((w / 4) as usize, (h / 4) as usize);
    let gris = tempfile::Builder::new().suffix(".gray").tempfile()?;
    ff(&sv!["-i", ps(video), "-vf", format!("fps={MIRA},scale={mw}:{mh},format=gray"), "-f", "rawvideo", ps(gris.path())])?;
    let datos = std::fs::read(gris.path())?;
    let cuadros: Vec<&[u8]> = datos.chunks_exact(mw * mh).collect();
    if cuadros.is_empty() {
        bail!("no se pudo mirar el video");
    }
    let (bw, bh) = (lw as usize / 4, lh as usize / 4);
    let notas: Vec<Vec<f64>> = cuadros
        .iter()
        .map(|f| sitios.iter().map(|(x, y)| estorbo(f, mw, (*x as usize / 4, *y as usize / 4, bw, bh))).collect())
        .collect();
    let cortes: Vec<usize> = (1..cuadros.len())
        .filter(|i| cuadros[*i].iter().zip(cuadros[*i - 1]).map(|(a, b)| a.abs_diff(*b) as u64).sum::<u64>() > 18 * (mw * mh) as u64)
        .collect();
    let ruta = recorrido(&notas, &cortes);
    let n = ruta.len();
    // Un corte se ve en el cuadro siguiente: el cambio cae a mitad de ese intervalo
    let fin = |k: usize| (ruta[k].0 as f64 - 0.5) / MIRA;
    let coord = |f: fn(&(u32, u32)) -> u32| {
        let ult = f(&sitios[ruta[n - 1].1]).to_string();
        (0..n - 1).rev().fold(ult, |o, k| format!("if(lt(t,{:.3}),{},{o})", fin(k), f(&sitios[ruta[k].1])))
    };
    let fundidos: String = (1..n)
        .map(|k| {
            let t = fin(k - 1);
            format!(
                ",fade=t=out:st={:.3}:d=0.35:alpha=1:enable='between(t,{:.3},{t:.3})',fade=t=in:st={t:.3}:d=0.35:alpha=1:enable='between(t,{t:.3},{:.3})'",
                t - 0.35,
                t - 0.35,
                t + 0.35
            )
        })
        .collect();
    let tmp = video.with_file_name("video_wm.mp4");
    let mut a = sv![
        "-i", ps(video), "-loop", "1", "-framerate", "30", "-i", ps(logo), "-filter_complex",
        format!(
            "[1:v]scale={lw}:{lh},format=rgba,colorchannelmixer=aa={op:.2}{fundidos}[w];[0:v][w]overlay=x='{}':y='{}':shortest=1",
            coord(|s| s.0), coord(|s| s.1)
        ),
        "-c:v", "libx264"
    ];
    a.extend_from_slice(calidad);
    a.extend(sv!["-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", ps(&tmp)]);
    ff(&a)?;
    // Si algo recortó el video, se queda el original
    if (duration(&tmp)? - d).abs() > 0.25 {
        bail!("la copia con marca no dura lo mismo");
    }
    std::fs::rename(&tmp, video)?;
    Ok(n)
}

/// Todos los números que siguen a una clave en la salida de un filtro.
pub fn medidas(txt: &str, clave: &str) -> Vec<f64> {
    re!(r"([a-z_]+): ?(-?[\d.]+)").captures_iter(txt).filter(|c| &c[1] == clave).filter_map(|c| c[2].parse().ok()).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn la_marca_cambia_y_no_pisa_botones_ni_subtitulos() {
        let s = sitios_marca(1080, 1920, 300);
        assert!(s.iter().all(|(x, y)| *x >= 60 && x + 300 <= 960 && *y >= 210 && y + 64 <= 1290));
        let r = recorrido(&vec![vec![1.0; s.len()]; 280], &[30, 58, 130]);
        assert!(r.windows(2).all(|p| p[0].1 != p[1].1) && r[0].0 == 30 && r.last().unwrap().0 == 280);
    }

    /// `VIDEO=copia.mp4 cargo test marca_en_video -- --ignored`
    #[test]
    #[ignore]
    fn marca_en_video() {
        let v = PathBuf::from(std::env::var("VIDEO").unwrap());
        println!("{}", marca_movil(Path::new(&std::env::var("LOGO").unwrap()), &v, 0.8, 0.3, &sv!["-crf", "18"]).unwrap());
    }
}
