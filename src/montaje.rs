//! Subtítulos y video final: con el animador o, si no se usa, con un montaje simple de imágenes.
use crate::config::*;
use crate::media::*;
use crate::modelos::Ctx;
use crate::util::*;
use crate::{animacion, log, sv, tx};
use anyhow::{Result, bail};
use std::path::{Path, PathBuf};

const Q: &str = "video_editor";

fn con_animador(s: &Settings) -> bool {
    !s.is_mock() && matches!(s.animator.as_str(), "kit" | "lemo" | "libre")
}

pub fn imagenes(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if con_animador(s) {
        log!("image_creator", "Animador Lemo: sin imágenes de IA (todo se dibuja en código).");
        return Ok(());
    }
    crate::imagenes::crear(ctx, s)
}

fn es_limite(t: &str) -> bool {
    let l = t.to_lowercase();
    (l.contains("hit your") && l.contains("limit"))
        || ["límite de uso", "usage limit", "quota reached"].iter().any(|x| l.contains(x))
        || crate::ia::is_quota_error(t)
}

pub fn editar(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    subtitulos(ctx)?;
    let v = if con_animador(s) { Some(animado(ctx, s)?) } else { simple(ctx, s)? };
    if let (Some(v), false) = (&v, s.is_mock()) {
        normalize_loudness(v, -14.0)?;
        log!(Q, "Volumen normalizado a -14 LUFS.");
    }
    ctx.video = v;
    Ok(())
}

const FALLO: &str = "La animación HyperFrames falló dos veces";

/// La marca de un intento anterior que falló no debe dejar sin programar el que sale bien. Las demás marcas se respetan.
fn quitar_marca(dir: &Path) {
    let f = dir.join("retener.txt");
    if read_lossy(&f).is_some_and(|t| t.starts_with(FALLO)) {
        let _ = std::fs::rename(&f, dir.join("retener_resuelto.txt"));
    }
}

fn animado(ctx: &Ctx, s: &Settings) -> Result<PathBuf> {
    quitar_marca(&ctx.dir);
    let e = match animacion::render(ctx, s) {
        Ok(v) => {
            log!(Q, "Video listo (animador libre, {}): {}", animacion::elegida(ctx), ps(&v));
            return Ok(v);
        }
        Err(e) => e.to_string(),
    };
    if es_limite(&e) {
        bail!("Límite del plan alcanzado: el video espera (hit your limit). {}", cut(&e, 200));
    }
    log!(Q, "Animador libre falló ({}); reintento.", cut(&e, 300));
    match animacion::render(ctx, s) {
        Ok(v) => {
            log!(Q, "Video listo (animador libre, reintento): {}", ps(&v));
            Ok(v)
        }
        Err(e) => {
            let e = e.to_string();
            if es_limite(&e) {
                bail!("Límite del plan alcanzado: el video espera (hit your limit). {}", cut(&e, 200));
            }
            let m = format!("{FALLO}; video detenido (sin respaldo kit/lemo): {}", cut(&e, 240));
            log!(Q, "{m}");
            std::fs::write(ctx.dir.join("retener.txt"), &m)?;
            bail!(m)
        }
    }
}

fn simple(ctx: &Ctx, s: &Settings) -> Result<Option<PathBuf>> {
    let st = ctx.story()?;
    if !has_ffmpeg() || st.scenes.iter().any(|e| e.image_path.is_empty()) {
        log!(Q, "No se renderiza el video: falta ffmpeg o las imágenes.");
        return Ok(None);
    }
    let d = resolve(&ctx.dir);
    std::fs::create_dir_all(d.join("clips"))?;
    let (w, h) = (s.video_width, s.video_height);
    let mut lista = String::new();
    for e in &st.scenes {
        let clip = d.join(format!("clips/scene{:02}.mp4", e.index));
        let vf = tx!("visual_creator.videoeditor.run.zoom"; w * 2, h * 2, w * 2, h * 2, ((e.duration * 30.0) as i64).max(1), w, h, 30);
        let mut a = sv!["-loop", "1", "-i", e.image_path];
        a.extend(if e.audio_path.is_empty() { sv!["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"] } else { sv!["-i", e.audio_path] });
        a.extend(sv![
            "-vf", vf, "-t", format!("{:.2}", e.duration), "-c:v", "libx264", "-preset", "medium", "-af", "apad", "-c:a", "aac", "-ar",
            "44100", "-ac", "2", ps(&clip),
        ]);
        ff(&a)?;
        lista += &format!("file 'clips/{}'\n", fname(&clip));
    }
    std::fs::write(d.join("clips.txt"), lista)?;
    let vid = if has_filter("subtitles") {
        // El filtro de subtítulos lee mal las rutas con signos: se trabaja desde la carpeta del video
        sv!["-vf", format!("subtitles=subtitles.srt:force_style='{}'", tx!("visual_creator.videoeditor.run.style")), "-c:v", "libx264", "-crf", "20"]
    } else {
        log!(Q, "{}", tx!("visual_creator.videoeditor.run.t"));
        sv!["-c:v", "copy"]
    };
    let mut a = sv!["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "clips.txt"];
    a.extend(vid);
    a.extend(sv!["-c:a", "aac", "-movflags", "+faststart", "video.mp4"]);
    let o = run(args(&ffmpeg(), &a).current_dir(&d), None, 1800)?;
    if !o.ok {
        bail!("ffmpeg falló: {}", tail(&o.stderr, 400));
    }
    log!(Q, "Video listo: {}", ps(&ctx.dir.join("video.mp4")));
    Ok(Some(ctx.dir.join("video.mp4")))
}

fn subtitulos(ctx: &Ctx) -> Result<()> {
    let t = ctx.json("audio/timing.json").unwrap_or_default();
    let mut l: Vec<(f64, f64, String)> = arr(&t, "lines").iter().map(|l| (gf(l, "start"), gf(l, "end"), gs(l, "text"))).collect();
    if l.is_empty() {
        let mut t = 0.0;
        for e in &ctx.story()?.scenes {
            let n: Vec<f64> = e.lines.iter().map(|l| l.text.split_whitespace().count() as f64).collect();
            let (habla, mut a) = ((e.duration - 0.4).max(0.5), t);
            for (x, n1) in e.lines.iter().zip(&n) {
                let b = a + habla * n1 / n.iter().sum::<f64>().max(1.0);
                l.push((a, b, x.text.clone()));
                a = b;
            }
            t += e.duration;
        }
    }
    let s: Vec<String> =
        l.iter().enumerate().map(|(i, (a, b, x))| format!("{}\n{} --> {}\n{x}\n", i + 1, srt_time(*a), srt_time(*b))).collect();
    Ok(std::fs::write(ctx.dir.join("subtitles.srt"), s.join("\n"))?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn solo_quita_su_marca() {
        let d = std::env::temp_dir().join(format!("tv_marca_{}", std::process::id()));
        std::fs::create_dir_all(&d).unwrap();
        let f = d.join("retener.txt");
        std::fs::write(&f, "Chequeo técnico: negro").unwrap();
        quitar_marca(&d);
        assert!(f.exists());
        std::fs::write(&f, format!("{FALLO}; video detenido")).unwrap();
        quitar_marca(&d);
        assert!(!f.exists() && d.join("retener_resuelto.txt").exists());
    }
}
