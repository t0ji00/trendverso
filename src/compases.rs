//! Dónde cae cada compás de una canción y qué partes son tranquilas o fuertes, para cortar la música al ritmo del video.
use crate::sat_musica::{FS, HOP, espectro};
use crate::util::{fname, round};
use crate::wav;
use anyhow::{Result, bail};
use std::path::Path;

pub struct Compases {
    pub bpm: f64,
    /// Segundo del primer compás (puede ser un poco antes de cero).
    pub fase: f64,
    pub quieto: Vec<(i64, i64)>,
    pub fuerte: Vec<(i64, i64)>,
}

/// Lo que crece el sonido en cada paso, entre dos frecuencias.
fn golpes(s: &[Vec<f32>], hz: f64) -> Vec<f64> {
    let k = ((hz * 1024.0 / FS) as usize).max(3);
    let mut o = vec![0.0];
    o.extend(s.windows(2).map(|w| (1..k).map(|i| ((1.0 + 20.0 * w[1][i] as f64).ln() - (1.0 + 20.0 * w[0][i] as f64).ln()).max(0.0)).sum::<f64>()));
    o
}

/// `pista` son los BPM que dice la ficha, si la hay.
pub fn medir(f: &Path, pista: Option<f64>) -> Result<Compases> {
    let y = wav::decodificar(f, FS as u32, 1, 0.0)?;
    let dur = y.len() as f64 / FS;
    if dur < 30.0 {
        bail!("{} dura muy poco", fname(f));
    }
    let s = espectro(&y, 1024, 1);
    let paso = FS / HOP as f64;
    let on = golpes(&s, 900.0);
    let r = paso as usize / 2;
    let on: Vec<f64> = (0..on.len())
        .map(|i| {
            let v = &on[i.saturating_sub(r)..(i + r + 1).min(on.len())];
            (on[i] - v.iter().sum::<f64>() / v.len() as f64).max(0.0)
        })
        .collect();
    let nota = |bpm: f64, f: f64| {
        let p = 60.0 / bpm * paso;
        let n = ((on.len() as f64 - 2.0 - f) / p) as usize;
        (0..n).map(|k| { let i = (f + k as f64 * p).round() as usize; on[i.saturating_sub(1)..(i + 2).min(on.len())].iter().copied().fold(0.0, f64::max) }).sum::<f64>() / n.max(1) as f64
    };
    let buscar = |a: f64, b: f64, d: f64, df: f64| {
        let mut m = (-1.0, a, 0.0);
        let mut x = a;
        while x <= b {
            let mut f = 0.0;
            while f < 60.0 / x * paso {
                let v = nota(x, f);
                if v > m.0 {
                    m = (v, x, f);
                }
                f += df;
            }
            x += d;
        }
        m
    };
    let (a, b) = pista.filter(|p| (60.0..200.0).contains(p)).map_or((76.0, 152.0), |p| (p * 0.985, p * 1.015));
    let g = buscar(a, b, 0.1, 2.0);
    let (_, bpm, f0) = buscar(g.1 - 0.12, g.1 + 0.12, 0.01, 0.5);
    // El primer golpe del compás es el que más bajo trae
    let bajo = golpes(&s, 160.0);
    let p = 60.0 / bpm * paso;
    let fuerza = |j: usize| {
        let v: Vec<f64> = (j..).step_by(4).map(|k| (f0 + k as f64 * p).round() as usize).take_while(|i| i + 1 < bajo.len()).map(|i| bajo[i.saturating_sub(1)..i + 2].iter().copied().fold(0.0, f64::max)).collect();
        v.iter().sum::<f64>() / v.len().max(1) as f64
    };
    let j = (0..4).fold(0, |x, y| if fuerza(y) > fuerza(x) * 1.03 { y } else { x });
    let compas = 240.0 / bpm;
    let mut fase = (f0 + j as f64 * p) / paso;
    if fase > compas - 0.08 {
        fase -= compas;
    }
    let en = |t: f64| ((t.max(0.0) * FS) as usize).min(y.len());
    let db: Vec<f64> = (0..((dur - fase) / compas) as usize)
        .map(|k| {
            let v = &y[en(fase + k as f64 * compas)..en(fase + (k + 1) as f64 * compas)];
            10.0 * (v.iter().map(|x| (*x as f64).powi(2)).sum::<f64>() / v.len().max(1) as f64 + 1e-9).log10()
        })
        .collect();
    let (quieto, fuerte) = partes(&db);
    if fuerte.is_empty() {
        bail!("{} no tiene una parte fuerte de al menos 4 compases", fname(f));
    }
    Ok(Compases { bpm: round(bpm, 2), fase: round(fase, 3), quieto, fuerte })
}

/// Tramos tranquilos y fuertes según el volumen de cada compás.
fn partes(db: &[f64]) -> (Vec<(i64, i64)>, Vec<(i64, i64)>) {
    let mut o = db.to_vec();
    o.sort_by(f64::total_cmp);
    let alto = o[o.len() * 8 / 10];
    let tramos = |si: &dyn Fn(f64) -> bool, min: usize| -> Vec<(i64, i64)> {
        let (mut v, mut a) = (vec![], None);
        for (i, x) in db.iter().copied().chain([f64::NAN]).enumerate() {
            match (si(x), a) {
                (true, None) => a = Some(i),
                (false, Some(k)) => {
                    if i - k >= min {
                        v.push((k as i64, i as i64));
                    }
                    a = None;
                }
                _ => {}
            }
        }
        v
    };
    let fuerte = tramos(&|x| x >= alto - 3.2, 4);
    let mut quieto = tramos(&|x| x < alto - 3.2 && x > alto - 18.0, 3);
    if quieto.is_empty() {
        // Sin parte tranquila: los cuatro compases más suaves
        let n = db.len().saturating_sub(4);
        let s = |i: usize| db[i..i + 4].iter().sum::<f64>();
        let i = (0..n).filter(|i| db[*i..i + 4].iter().all(|x| *x > alto - 18.0)).fold(0, |x, y| if s(y) < s(x) { y } else { x });
        quieto = vec![(i as i64, i as i64 + 4)];
    }
    (quieto, fuerte)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tranquilo_y_fuerte() {
        let mut v = vec![-20.0; 8];
        v.extend([-12.0; 16]);
        v.extend([-50.0; 2]);
        assert_eq!(partes(&v), (vec![(0, 8)], vec![(8, 24)]));
        assert_eq!(partes(&[-12.0; 20]).0.len(), 1);
    }
}
