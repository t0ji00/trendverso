//! Límites de duración: ningún video pasa a escenas ni dibujo si la voz grabada no los cumple.
use crate::ia::Pedido;
use crate::media::duration;
use crate::modelos::Ctx;
use crate::textos::dumps;
use crate::util::*;
use crate::{config::*, dato, guion, log, tx, voz};
use anyhow::{Result, bail};
use serde_json::{Value, json};
use std::path::Path;

/// Segundos mínimo y máximo de un video corto; None si ese formato no lleva límite.
pub fn limites(s: &Settings) -> Option<(f64, f64)> {
    let poca_voz = !env("TV_POCA_VOZ").is_empty() && env("TV_RANGO").is_empty();
    if s.is_mock() || s.video_format == "largo" || poca_voz {
        return None;
    }
    let (a, b) = guion::rango();
    Some((a as f64, b as f64))
}

pub fn cumple(d: f64, (lo, hi): (f64, f64)) -> bool {
    (lo..=hi).contains(&d)
}

/// Palabras que hay que sumar (o quitar, si es negativo) para quedar en el medio del rango.
fn faltan(d: f64, (lo, hi): (f64, f64), palabras: usize, hablado: f64) -> i64 {
    let ritmo = (palabras as f64 / hablado.max(1.0)).clamp(1.5, 3.2);
    (((lo + hi) / 2.0 - d) * ritmo).round() as i64
}

fn total(ctx: &Ctx) -> Result<f64> {
    duration(&ctx.dir.join("audio/voz.wav"))
}

/// Mide la voz real y corrige el guion hasta que quede dentro de los límites.
pub fn ajustar(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let Some(r) = limites(s) else { return Ok(()) };
    for ronda in 0..4 {
        let d = total(ctx)?;
        if cumple(d, r) {
            log!("duracion", "Duración con la voz real: {d:.1} s (límite {} a {} s).", r.0, r.1);
            return Ok(());
        }
        if !ls(&ctx.dir.join("video3d/cuadros")).is_empty() || ctx.dir.join("duracion_aprobada.txt").exists() {
            log!("duracion", "La voz dura {d:.1} s, fuera de {} a {} s; no la cambio porque el video ya está dibujado o aprobado.", r.0, r.1);
            return Ok(());
        }
        if ronda == 3 {
            bail!("La voz dura {d:.1} s y debe durar de {} a {} s; no se dibuja.", r.0, r.1);
        }
        log!("duracion", "La voz dura {d:.1} s y debe durar de {} a {} s: corrijo el guion antes de dibujar.", r.0, r.1);
        if let Err(e) = corregir(ctx, s, d, r) {
            log!("duracion", "No pude corregir el guion ({})", cut(&e.to_string(), 160));
            continue;
        }
        crate::crew::marcar_tonos(ctx, s)?;
        voz::generar(ctx, s)?;
        voz::tiempos(ctx, s)?;
    }
    Ok(())
}

fn corregir(ctx: &mut Ctx, s: &Settings, d: f64, r: (f64, f64)) -> Result<()> {
    let st = ctx.story()?;
    let n = |t: &str| t.split_whitespace().count();
    let (mut filas, mut palabras) = (vec![], 0);
    for (i, e) in st.scenes.iter().enumerate() {
        for (j, l) in e.lines.iter().enumerate() {
            palabras += n(l.voz());
            filas.push(json!({"escena": i, "linea": j, "palabras": n(l.voz()), "texto": l.text, "voz": l.say}));
        }
    }
    let t = ctx.json("audio/timing.json").unwrap_or_default();
    let hablado: f64 = arr(&t, "lines").iter().map(|l| gf(l, "end") - gf(l, "start")).sum();
    let k = faltan(d, r, palabras, hablado);
    let inv = ctx.pick.as_ref().map(|p| cut(&p.trend.summary, 5000)).unwrap_or_default();
    let p = tx!("duracion.ajustar.prompt"; format!("{d:.1}"), r.0, r.1, if k > 0 { "Hay que AGREGAR" } else { "Hay que QUITAR" }, k.abs(),
        dumps(&Value::Array(filas)), inv);
    let o = Pedido::new("revisor_guion", tx!("duracion.ajustar.system"), &p, dato!("equipo", "REV_SCHEMA"))
        .model(&env_or("MODEL_REVISOR", "opus"))
        .effort("medium")
        .json(s)?;
    let st = ctx.story.as_mut().unwrap();
    let mut hechos = 0;
    for c in arr(&o, "cambios") {
        let (Some(i), Some(j)) = (c["escena"].as_u64(), c["linea"].as_u64()) else { continue };
        let texto = gs(c, "texto").trim().to_string();
        if (i, j) == (0, 0) || texto.is_empty() {
            continue;
        }
        let Some(l) = st.scenes.get_mut(i as usize).and_then(|e| e.lines.get_mut(j as usize)) else { continue };
        let voz = gsd(c, "voz", &texto).trim().to_string();
        log!("duracion", "[{i}.{j}] «{}» → «{}»", cut(&l.text, 60), cut(&texto, 110));
        (l.text, l.say) = (texto, voz);
        hechos += 1;
    }
    if hechos == 0 {
        bail!("el corrector no propuso cambios");
    }
    ctx.save_story()
}

/// Aviso si el video terminado no cumple; con él, el video queda retenido y no se agenda solo.
pub fn aviso(dir: &Path, s: &Settings) -> Option<String> {
    let r = limites(s)?;
    let d = duration(&dir.join("video.mp4")).ok()?;
    let bien = cumple(d.round(), r) || dir.join("duracion_aprobada.txt").exists();
    (!bien).then(|| format!("Dura {d:.0} s; debe durar de {} a {} s.", r.0, r.1))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn limites_de_duracion() {
        let r = (60.0, 70.0);
        assert!(!cumple(51.6, r) && cumple(60.0, r) && cumple(70.0, r) && !cumple(70.4, r));
        // Como el de la herencia: 125 palabras, 51.6 s
        assert!((30..=36).contains(&faltan(51.6, r, 125, 50.0)));
        assert!(faltan(74.0, r, 150, 70.0) < -15);
    }
}
