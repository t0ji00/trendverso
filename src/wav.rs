//! Audio en memoria: leer con ffmpeg, leer y escribir WAV de 16 bits.
use crate::media::ffmpeg;
use crate::util::*;
use anyhow::{Result, bail};
use std::path::Path;
use std::process::Command;

pub struct Wav {
    pub sr: u32,
    pub ch: usize,
    pub x: Vec<f32>,
}

pub fn leer(p: &Path) -> Result<Wav> {
    let b = std::fs::read(p)?;
    if b.len() < 44 || &b[..4] != b"RIFF" || &b[8..12] != b"WAVE" {
        bail!("{} no es un WAV", fname(p));
    }
    let u16_ = |i: usize| u16::from_le_bytes([b[i], b[i + 1]]);
    let u32_ = |i: usize| u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]]);
    let (mut i, mut f) = (12, None);
    while i + 8 <= b.len() {
        let n = u32_(i + 4) as usize;
        if &b[i..i + 4] == b"fmt " && i + 24 <= b.len() {
            f = Some((u16_(i + 10) as usize, u32_(i + 12), u16_(i + 22)));
        } else if &b[i..i + 4] == b"data" {
            let Some((ch, sr, 16)) = f else { bail!("{}: solo leo WAV de 16 bits", fname(p)) };
            let d = &b[i + 8..(i + 8 + n).min(b.len())];
            let x = d.chunks_exact(2).map(|c| i16::from_le_bytes([c[0], c[1]]) as f32 / 32768.0).collect();
            return Ok(Wav { sr, ch: ch.max(1), x });
        }
        i += 8 + n + (n & 1);
    }
    bail!("{}: WAV sin audio", fname(p))
}

pub fn escribir(p: &Path, w: &Wav) -> Result<()> {
    let n = (w.x.len() * 2) as u32;
    let mut b = Vec::with_capacity(44 + n as usize);
    b.extend(b"RIFF");
    b.extend((36 + n).to_le_bytes());
    b.extend(b"WAVEfmt ");
    b.extend(16u32.to_le_bytes());
    b.extend(1u16.to_le_bytes());
    b.extend((w.ch as u16).to_le_bytes());
    b.extend(w.sr.to_le_bytes());
    b.extend((w.sr * w.ch as u32 * 2).to_le_bytes());
    b.extend((w.ch as u16 * 2).to_le_bytes());
    b.extend(16u16.to_le_bytes());
    b.extend(b"data");
    b.extend(n.to_le_bytes());
    for s in &w.x {
        b.extend(((s * 32767.0).round().clamp(-32768.0, 32767.0) as i16).to_le_bytes());
    }
    write_atomic(p, &b)
}

/// Decodifica cualquier audio a la frecuencia y canales pedidos.
pub fn decodificar(p: &Path, sr: u32, ch: usize, desde: f64) -> Result<Vec<f32>> {
    let mut c = Command::new(ffmpeg());
    c.args(["-v", "error"]);
    if desde > 0.0 {
        c.args(["-ss", &desde.to_string()]);
    }
    c.arg("-i").arg(p).args(["-f", "f32le", "-ac", &ch.to_string(), "-ar", &sr.to_string(), "pipe:1"]);
    let o = run(&mut c, None, 300)?;
    if !o.ok || o.stdout.is_empty() {
        bail!("no pude leer {}: {}", fname(p), tail(&o.stderr, 200));
    }
    Ok(o.stdout.chunks_exact(4).map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]])).collect())
}

/// Silencio de n segundos (voz simulada).
pub fn silencio(p: &Path, secs: f64) -> Result<()> {
    escribir(p, &Wav { sr: 16000, ch: 1, x: vec![0.0; (16000.0 * secs) as usize] })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ida_y_vuelta() {
        let p = std::env::temp_dir().join(format!("tv-wav-{}.wav", std::process::id()));
        escribir(&p, &Wav { sr: 48000, ch: 2, x: vec![0.0, 0.5, -0.5, 1.0] }).unwrap();
        let w = leer(&p).unwrap();
        assert_eq!((w.sr, w.ch, w.x.len()), (48000, 2, 4));
        assert!((w.x[1] - 0.5).abs() < 1e-3 && (w.x[2] + 0.5).abs() < 1e-3);
        rm(&p);
    }
}
