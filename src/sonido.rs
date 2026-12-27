//! Mezcla final: voz, música (biblioteca o sintetizada) y efectos, con la música bajo la voz.
use crate::config::*;
use crate::textos::dumps;
use crate::util::*;
use crate::wav::{self, Wav, decodificar};
use crate::{dato, log};
use anyhow::{Result, anyhow, bail};
use serde_json::{Value, json};
use sha1::{Digest, Sha1};
use std::collections::HashMap;
use std::f64::consts::PI;
use std::path::{Path, PathBuf};

const SR: usize = 48000;
const S: f64 = 48000.0;
const TAU: f64 = 2.0 * PI;
type Mono = Vec<f64>;

/// Azar repetible para cada video.
struct Azar(u64);

impl Azar {
    fn new(semilla: &str) -> Self {
        let h = Sha1::digest(semilla.as_bytes());
        Azar(u64::from_le_bytes(h[..8].try_into().unwrap()))
    }
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        z ^ (z >> 31)
    }
    fn uno(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn elige<'a, T>(&mut self, v: &'a [T]) -> &'a T {
        &v[(self.next() % v.len() as u64) as usize]
    }
    fn lado(&mut self) -> f64 {
        self.uno() * 0.6 - 0.3
    }
    fn ruido(&mut self, d: f64) -> Mono {
        (0..(d * S) as usize).map(|_| (-2.0 * (1.0 - self.uno()).ln()).sqrt() * (TAU * self.uno()).cos()).collect()
    }
}

// --- Filtros (Butterworth de orden 2) ----------------------------------------------------

fn biquad(x: &[f64], b: [f64; 3], a: [f64; 2]) -> Mono {
    let (mut z1, mut z2) = (0.0, 0.0);
    x.iter()
        .map(|&v| {
            let y = b[0] * v + z1;
            z1 = b[1] * v - a[0] * y + z2;
            z2 = b[2] * v - a[1] * y;
            y
        })
        .collect()
}

fn lp(x: &[f64], f: f64) -> Mono {
    let k = (PI * f.min(S / 2.0 - 100.0) / S).tan();
    let n = 1.0 / (1.0 + 2f64.sqrt() * k + k * k);
    let b = k * k * n;
    biquad(x, [b, 2.0 * b, b], [2.0 * (k * k - 1.0) * n, (1.0 - 2f64.sqrt() * k + k * k) * n])
}

fn hp(x: &[f64], f: f64) -> Mono {
    let k = (PI * f / S).tan();
    let n = 1.0 / (1.0 + 2f64.sqrt() * k + k * k);
    biquad(x, [n, -2.0 * n, n], [2.0 * (k * k - 1.0) * n, (1.0 - 2f64.sqrt() * k + k * k) * n])
}

fn bp(x: &[f64], lo: f64, hi: f64) -> Mono {
    lp(&hp(x, lo), hi)
}

/// Media móvil centrada (repite los bordes).
fn suave(x: &[f64], n: usize) -> Mono {
    let n = n.max(1);
    let (l, i0) = (x.len() as isize, (n / 2) as isize);
    let at = |i: isize| x[i.clamp(0, l - 1) as usize];
    let mut s: f64 = (-i0..n as isize - i0).map(at).sum();
    (0..l)
        .map(|i| {
            let r = s / n as f64;
            s += at(i + n as isize - i0) - at(i - i0);
            r
        })
        .collect()
}

/// Máximo móvil centrado.
fn maximo(x: &[f64], n: usize) -> Mono {
    let (l, h) = (x.len(), n / 2);
    let mut q: std::collections::VecDeque<usize> = Default::default();
    let mut o = Vec::with_capacity(l);
    let mut j = 0;
    for i in 0..l {
        while j < l && j < i + n - h {
            while q.back().is_some_and(|&b| x[b] <= x[j]) {
                q.pop_back();
            }
            q.push_back(j);
            j += 1;
        }
        while q.front().is_some_and(|&f| f + h < i) {
            q.pop_front();
        }
        o.push(x[q[0]]);
    }
    o
}

// --- Instrumentos ------------------------------------------------------------------------

fn hz(m: f64) -> f64 {
    440.0 * 2f64.powf((m - 69.0) / 12.0)
}

fn onda(d: f64, f: impl Fn(f64) -> f64) -> Mono {
    (0..(d * S) as usize).map(|i| f(i as f64 / S)).collect()
}

fn por(x: Mono, f: impl Fn(f64) -> f64) -> Mono {
    x.into_iter().enumerate().map(|(i, v)| v * f(i as f64 / S)).collect()
}

fn mas(mut a: Mono, b: &[f64], g: f64) -> Mono {
    a.iter_mut().zip(b).for_each(|(x, y)| *x += y * g);
    a
}

fn barrido(d: f64, f: impl Fn(f64) -> f64) -> Mono {
    let mut c = 0.0;
    onda(d, f)
        .into_iter()
        .map(|v| {
            c += v;
            (TAU * c / S).sin()
        })
        .collect()
}

struct Banda(Azar);

impl Banda {
    fn kick(&mut self, g: f64) -> Mono {
        let x = por(barrido(0.35, |t| 46.0 + 120.0 * (-t * 36.0).exp()), |t| (-t * 8.0).exp());
        let n = por(lp(&self.0.ruido(0.35), 2500.0), |t| (-t * 140.0).exp());
        mas(x, &n, 0.3).into_iter().map(|v| (1.5 * v).tanh() * g).collect()
    }
    fn snare(&mut self) -> Mono {
        let n = por(bp(&self.0.ruido(0.22), 1200.0, 7000.0), |t| (-t * 20.0).exp() * 0.8);
        mas(n, &onda(0.22, |t| (TAU * 185.0 * t).sin() * (-t * 30.0).exp()), 0.4)
    }
    fn clap(&mut self) -> Mono {
        por(bp(&self.0.ruido(0.2), 900.0, 5200.0), |t| {
            let g: f64 = [0.0, 0.012, 0.024].iter().filter(|k| t >= **k).map(|k| (-(t - k) * 150.0).exp() * 0.6).sum();
            ((-t * 26.0).exp() + g) * 0.5
        })
    }
    fn hat(&mut self, abierto: bool) -> Mono {
        let (d, k) = if abierto { (0.2, 15.0) } else { (0.045, 95.0) };
        por(hp(&self.0.ruido(d), 7500.0), |t| (-t * k).exp() * 0.32)
    }
    fn tom(&mut self, f: f64) -> Mono {
        let x = por(barrido(0.6, |t| f + 60.0 * (-t * 18.0).exp()), |t| (-t * 5.0).exp());
        let x = x.into_iter().map(|v| (2.0 * v).tanh() * 0.9).collect();
        mas(x, &por(lp(&self.0.ruido(0.6), 900.0), |t| (-t * 9.0).exp()), 0.3)
    }
    fn riser(&mut self, d: f64) -> Mono {
        let x = por(hp(&self.0.ruido(d), 1200.0), |t| (t / d).powi(2) * 0.35);
        mas(x, &por(barrido(d, |t| 300.0 + 900.0 * (t / d).powi(2)), |t| (t / d).powi(3)), 0.08)
    }
    fn impact(&mut self) -> Mono {
        let mut x: Mono = self.kick(1.0).into_iter().map(|v| (2.0 * v).tanh() * 0.6).collect();
        x.resize((0.9 * S) as usize, 0.0);
        mas(x, &por(lp(&self.0.ruido(0.9), 700.0), |t| (-t * 6.0).exp()), 0.5)
    }
    fn whoosh(&mut self, d: f64, sube: bool) -> Mono {
        let n = self.0.ruido(d);
        let l = n.len() as f64;
        let mut x = vec![];
        for (k, c) in n.chunks(2400).enumerate() {
            let p = (k * 2400) as f64 / l;
            let f = if sube { 400.0 + 3100.0 * p } else { 3500.0 - 3100.0 * p };
            x.extend(bp(c, (f * 0.6).max(100.0), (f * 1.6).min(S / 2.0 - 200.0)));
        }
        por(x, |t| (PI * t / d).sin().powi(2) * 0.9)
    }
    fn click(&mut self) -> Mono {
        let x = onda(0.05, |t| (TAU * 2400.0 * t).sin() * 0.6);
        por(mas(x, &bp(&self.0.ruido(0.05), 2000.0, 8000.0), 0.4), |t| (-t * 90.0).exp())
    }
    fn efecto(&mut self, k: &str) -> Mono {
        match k {
            "whoosh" => self.whoosh(0.35, true),
            "swipe" | "scratch" => self.whoosh(0.22, false),
            "pop" | "boing" => por(barrido(0.12, |t| 900.0 - 500.0 * t / 0.12), |t| (-t * 40.0).exp() * 0.8),
            "tick" => onda(0.04, |t| (TAU * 3200.0 * t).sin() * (-t * 120.0).exp() * 0.6),
            "riser" => self.riser(0.9),
            "impact" | "boom" => self.impact(),
            "shimmer" | "cash" | "ding" => brillo(),
            _ => self.click(),
        }
    }
}

fn brillo() -> Mono {
    onda(0.8, |t| [2093.0, 2637.0, 3136.0].iter().map(|f| (TAU * f * t).sin()).sum::<f64>() * (-t * 4.0).exp() * 0.12)
}

fn bajo(f: f64, d: f64) -> Mono {
    onda(d, |t| (1.3 * ((TAU * f * t).sin() + 0.22 * (2.0 * TAU * f * t).sin()) * (t / 0.005).min(1.0) * (-t * 3.2).exp()).tanh())
}

fn pluck(f: f64, d: f64, brillo: f64) -> Mono {
    let x = onda(d, |t| (1..9).map(|k| (TAU * f * k as f64 * t).sin() / k as f64).sum::<f64>() * (t / 0.003).min(1.0) * (-t * 8.0).exp() * 0.5);
    lp(&x, brillo)
}

fn cuerdas(f: f64, d: f64) -> Mono {
    let x = onda(d, |t| {
        let v = 0.2 * (TAU * 5.5 * t).sin();
        (1..7).map(|k| (TAU * f * k as f64 * t + v).sin() / k as f64).sum::<f64>() * (t / 0.02).min(1.0) * (-t * 2.5).exp() * 0.35
    });
    lp(&x, 2600.0)
}

fn pad(fs: &[f64], d: f64) -> Mono {
    let x = onda(d, |t| {
        let v: f64 = fs.iter().map(|f| (TAU * f * t + 0.3 * (TAU * 0.2 * t).sin()).sin() + 0.5 * (TAU * f * 1.003 * t).sin()).sum();
        v * (t / 0.6).min(1.0) * ((d - t) / 0.6).min(1.0) * 0.12
    });
    lp(&x, 1800.0)
}

/// Pista estéreo donde se van sumando sonidos.
#[derive(Clone)]
struct Pista(Vec<[f64; 2]>);

impl Pista {
    fn add(&mut self, x: &[f64], t: f64, g: f64, pan: f64) {
        let s = (t * S) as isize;
        let a = (pan + 1.0) * PI / 4.0;
        let (l, r) = (a.cos() * 1.414 * g, a.sin() * 1.414 * g);
        for (i, v) in x.iter().enumerate().skip((-s).max(0) as usize) {
            let Some(p) = self.0.get_mut((s + i as isize) as usize) else { break };
            p[0] += v * l;
            p[1] += v * r;
        }
    }
    fn normal(&mut self) {
        let m = self.0.iter().flatten().fold(0.0f64, |a, b| a.max(b.abs())) + 1e-9;
        self.0.iter_mut().flatten().for_each(|v| *v /= m);
    }
    fn escala(&mut self, a: usize, b: usize, f: impl Fn(f64) -> f64) {
        let b = b.min(self.0.len());
        let n = b.saturating_sub(a + 1).max(1) as f64;
        for (i, p) in self.0[a.min(b)..b].iter_mut().enumerate() {
            let g = f(i as f64 / n);
            p[0] *= g;
            p[1] *= g;
        }
    }
    fn rms(&self, a: usize, b: usize) -> f64 {
        let x = &self.0[a.min(self.0.len())..b.min(self.0.len())];
        (x.iter().flatten().map(|v| v * v).sum::<f64>() / (x.len() * 2).max(1) as f64).sqrt() + 1e-9
    }
}

fn cargar(p: &Path, desde: f64) -> Result<Pista> {
    let x = decodificar(p, SR as u32, 2, desde)?;
    Ok(Pista(x.chunks_exact(2).map(|c| [c[0] as f64, c[1] as f64]).collect()))
}

fn mp3s(dir: &Path) -> Vec<PathBuf> {
    ls(dir).into_iter().filter(|p| ext(p) == "mp3" && !fname(p).starts_with('.')).collect()
}

/// Música hecha en código, por si la biblioteca no tiene nada de ese ánimo.
fn sintetizar(b: &mut Banda, dur: f64, n: usize, energia: &str, genero: &str, epica: bool, bpm: f64) -> Pista {
    let synthy = ["synth", "retro", "80", "electr"].iter().any(|k| genero.contains(k));
    let (beat, step) = (60.0 / bpm, 15.0 / bpm);
    let bar = 4.0 * beat;
    let (r, c): ([i32; 4], [[i32; 3]; 4]) = if energia == "suspenso" {
        ([45, 41, 38, 40], [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]])
    } else if energia == "inspirador" {
        ([48, 43, 45, 41], [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]])
    } else if epica {
        ([45, 41, 36, 43], [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]])
    } else {
        ([45, 41, if energia == "tranquila" { 36 } else { 48 }, 43], [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]])
    };
    let sh = *b.0.elige(&[-3, -2, 0, 2, 3, 5]);
    let orden = *b.0.elige(&[[0, 1, 2, 3], [0, 2, 1, 3], [0, 3, 1, 2], [0, 1, 3, 2]]);
    let mut m = Pista(vec![[0.0; 2]; n]);
    let (k, k6, s, cl, h, ho) = (b.kick(1.0), b.kick(0.6), b.snare(), b.clap(), b.hat(false), b.hat(true));
    for i in 0..(dur / bar) as usize + 2 {
        let t0 = i as f64 * bar;
        if t0 >= dur {
            break;
        }
        let root = (r[orden[i % 4]] + sh) as f64;
        let ch = c[orden[i % 4]].map(|x| (x + sh) as f64);
        let lento = matches!(energia, "tranquila" | "suspenso");
        m.add(&pad(&ch.map(hz), bar + 0.3), t0, if lento { 0.9 } else { 0.55 }, 0.0);
        for st in 0..16usize {
            let t = t0 + st as f64 * step;
            if t >= dur {
                break;
            }
            let par = st % 2 == 0;
            let nota = ch[(st / 2) % 3];
            let acorde = |m: &mut Pista, d: f64, br: f64, g: f64| {
                for (q, x) in ch.iter().enumerate() {
                    m.add(&pluck(hz(*x), d, br), t, g, -0.3 + 0.3 * q as f64);
                }
            };
            if epica {
                if matches!(st, 0 | 6 | 10) || (i % 2 == 1 && matches!(st, 12 | 14)) {
                    let x = b.tom(if st == 0 { 62.0 } else { 80.0 });
                    m.add(&x, t, 0.6, if st % 4 != 0 { -0.2 } else { 0.2 });
                }
                if par {
                    m.add(&cuerdas(hz(nota), step * 1.8), t, 0.18, -0.35 + 0.35 * ((st / 2) % 3) as f64);
                }
                if st == 0 {
                    m.add(&bajo(hz(root - 12.0), bar * 0.9), t, 0.45, 0.0);
                }
                continue;
            }
            match energia {
                "alta" => {
                    if st % 4 == 0 {
                        m.add(&k, t, 0.95, 0.0);
                    }
                    if matches!(st, 3 | 6 | 11 | 14) {
                        m.add(&s, t, 0.5, 0.05);
                    }
                    if matches!(st, 4 | 12) && i % 2 == 1 {
                        m.add(&cl, t, 0.45, 0.0);
                    }
                    let ab = st % 4 == 2;
                    m.add(if ab { &ho } else { &h }, t, if ab { 0.45 } else { 0.25 }, if par { -0.25 } else { 0.3 });
                    if matches!(st, 0 | 3 | 6 | 8 | 11 | 14) {
                        m.add(&bajo(hz(root - 12.0), step * 2.5), t, 0.5, 0.0);
                    }
                    if ab {
                        acorde(&mut m, 0.22, if synthy { 4200.0 } else { 3000.0 }, 0.2);
                    }
                    if synthy && !par && i % 2 == 0 {
                        m.add(&pluck(hz(nota + 12.0), 0.12, 5000.0), t, 0.1, 0.4);
                    }
                }
                "media" => {
                    if matches!(st, 0 | 7 | 10) {
                        m.add(&k, t, 0.85, 0.0);
                    }
                    if matches!(st, 4 | 12) {
                        m.add(&s, t, 0.45, 0.0);
                    }
                    if par {
                        m.add(&h, t, 0.22, 0.2);
                    }
                    if matches!(st, 0 | 6 | 10) {
                        m.add(&bajo(hz(root - 12.0), step * 3.0), t, 0.45, 0.0);
                    }
                    if st % 8 == 0 {
                        acorde(&mut m, 0.6, 2400.0, 0.18);
                    }
                    if synthy && st % 4 == 2 {
                        m.add(&pluck(hz(ch[st % 3] + 12.0), 0.15, 4500.0), t, 0.08, 0.3);
                    }
                }
                "suspenso" => {
                    if matches!(st, 0 | 3) {
                        m.add(&k6, t, if st == 0 { 0.55 } else { 0.35 }, 0.0);
                    }
                    if st % 4 == 0 {
                        m.add(&h, t, 0.35, if st % 8 != 0 { 0.3 } else { -0.3 });
                    }
                    if st == 0 {
                        m.add(&bajo(hz(root - 24.0), bar * 0.95), t, 0.4, 0.0);
                    }
                    if par {
                        let o = if i % 4 == 3 { 12.0 } else { 0.0 };
                        m.add(&pluck(hz(nota + o), 0.25, 1600.0), t, 0.12, if st % 4 != 0 { 0.35 } else { -0.35 });
                    }
                }
                "inspirador" => {
                    let g = (0.35 + i as f64 * 0.08).min(1.0);
                    if st % 8 == 0 {
                        m.add(&k6, t, 0.5 * g, 0.0);
                        m.add(&bajo(hz(root - 12.0), beat * 1.8), t, 0.35, 0.0);
                    }
                    if matches!(st, 4 | 12) && i >= 4 {
                        m.add(&cl, t, 0.25 * g, 0.0);
                    }
                    if par {
                        m.add(&pluck(hz(nota + 12.0), 0.5, 3200.0), t, 0.15 * g, -0.3 + 0.2 * (st % 4) as f64);
                    }
                    if i >= 2 && st == 0 {
                        m.add(&pad(&ch.map(|x| hz(x + 12.0)), bar), t, 0.35 * g, 0.0);
                    }
                }
                _ => {
                    if st == 0 {
                        m.add(&k, t, 0.49, 0.0);
                    }
                    if st == 8 && i % 2 == 1 {
                        m.add(&k, t, 0.25, 0.0);
                    }
                    if st % 4 == 0 {
                        m.add(&bajo(hz(root - 12.0), beat * 0.9), t, 0.35, 0.0);
                    }
                    if par {
                        m.add(&pluck(hz(nota + 12.0), 0.35, 2200.0), t, 0.1, if st % 4 != 0 { 0.4 } else { -0.4 });
                    }
                }
            }
        }
    }
    m.normal();
    m
}

/// Elige la pista de la biblioteca para ese ánimo y género, sin repetir las últimas.
fn elegir(az: &mut Azar, lib: &Path, estado: &str, genero: &str, rec: &[String], fija: Option<&str>) -> Option<PathBuf> {
    let pistas = mp3s(&lib.join(estado));
    if pistas.is_empty() {
        return None;
    }
    let sin = |v: Vec<PathBuf>, n: usize| {
        let u = &rec[rec.len().saturating_sub(n)..];
        let f: Vec<PathBuf> = v.iter().filter(|p| !u.contains(&fname(p))).cloned().collect();
        if f.is_empty() { v } else { f }
    };
    let filtra = |v: &[PathBuf], f: &dyn Fn(&str) -> bool| v.iter().filter(|p| f(&stem(p))).cloned().collect::<Vec<_>>();
    let pista_genero = |s: &str, salta: usize| s.split('-').skip(salta).any(|w| w.chars().count() > 3 && genero.contains(w));
    let nuevas = dato!("sonido", "NUEVAS");
    let nueva = |s: &str| nuevas.as_array().is_some_and(|a| a.iter().any(|x| x == s));
    let c = sin(pistas, 6);
    let hint = filtra(&c, &|s| pista_genero(s, 0));
    let base = if hint.is_empty() { c.clone() } else { hint };
    let mut pool = [filtra(&base, &nueva), filtra(&c, &nueva), filtra(&base, &|s| s.starts_with("eleven-")), base]
        .into_iter()
        .find(|v| !v.is_empty())?;
    let latina = ["reggaeton", "romant", "dembow", "pareja", "amor", "humor", "meme", "fiesta", "bailable", "house", "navide"];
    let todas: Vec<PathBuf> = ls(lib).iter().filter(|d| d.is_dir()).flat_map(|d| mp3s(d)).collect();
    if !latina.iter().any(|w| genero.contains(w)) {
        let gem = |s: &str| s.starts_with("cine-gem-");
        let aqui = sin(filtra(&mp3s(&lib.join(estado)), &gem), 2);
        let gems = sin(filtra(&todas, &gem), 2);
        let cine = sin(filtra(&todas, &|s| s.starts_with("cine-")), 2);
        let pref = filtra(&cine, &|s| pista_genero(s, 1));
        pool = [aqui, gems, pref, cine, pool].into_iter().find(|v| !v.is_empty())?;
    }
    let sel = az.elige(&pool).clone();
    Some(fija.and_then(|f| todas.into_iter().find(|p| stem(p) == f)).unwrap_or(sel))
}

/// Repite la pista con un cruce de 2 s hasta cubrir n muestras.
fn repetir(x: Pista, n: usize) -> Pista {
    let xf = 2 * SR;
    let mut o = Pista(vec![[0.0; 2]; n]);
    let mut pos = 0;
    while pos < n && !x.0.is_empty() {
        let cruza = pos >= xf && x.0.len() > 2 * xf;
        if cruza {
            pos -= xf;
            o.escala(pos, pos + xf, |p| 1.0 - p);
        }
        for (i, p) in x.0.iter().enumerate().take(n - pos) {
            let g = if cruza && i < xf { i as f64 / xf as f64 } else { 1.0 };
            o.0[pos + i][0] += p[0] * g;
            o.0[pos + i][1] += p[1] * g;
        }
        pos += x.0.len();
    }
    o.normal();
    o
}

pub fn mezclar(dir: &Path, musica: &Value, fija: Option<&str>) -> Result<()> {
    let aud = dir.join("audio");
    let mut voz: Mono = decodificar(&aud.join("voz.wav"), SR as u32, 1, 0.0)?.into_iter().map(f64::from).collect();
    let pico = voz.iter().fold(0.0f64, |a, b| a.max(b.abs())) + 1e-9;
    voz.iter_mut().for_each(|v| *v *= 0.9 / pico);
    let t = read_json(&aud.join("timing.json")).ok_or_else(|| anyhow!("falta audio/timing.json"))?;
    let board = read_json(&dir.join("storyboard.json")).unwrap_or_default();
    let dur = (voz.len() as f64 / S).max(gf(&t, "duration"));
    let n = (dur * S) as usize;
    if n < SR {
        bail!("la voz dura menos de un segundo");
    }
    voz.resize(n, 0.0);
    let palabras: Vec<(usize, usize)> = arr(&t, "words").iter().map(|w| ((gf(w, "t0") * S) as usize, (gf(w, "t1") * S) as usize)).collect();
    chasquidos(&mut voz, &palabras);
    let nivel = suave(&maximo(&voz.iter().map(|v| v.abs()).collect::<Mono>(), SR / 20), SR * 8 / 100);
    let mut habla: Vec<bool> = nivel.iter().map(|v| *v > 0.04).collect();
    let primera = habla.iter().position(|b| *b).unwrap_or(0) as f64 / S;
    let words = arr(&t, "words");
    for w in words {
        let (a, b) = ((gf(w, "t0") * S) as usize, (gf(w, "t1") * S) as usize);
        habla[a.min(n)..b.clamp(a.min(n), n)].fill(true);
    }
    // Para preguntar «¿hay voz aquí?» sin recorrer cada vez
    let mut cuenta = vec![0u32; n + 1];
    for i in 0..n {
        cuenta[i + 1] = cuenta[i] + habla[i] as u32;
    }
    let hay_voz = |t: f64, m: f64| {
        let i = |x: f64| ((x * S).max(0.0) as usize).min(n);
        cuenta[i(t + m)] > cuenta[i(t - m)]
    };
    let hueco = |t: f64, r: f64| {
        (0..(r / 0.02) as usize)
            .flat_map(|k| [t - k as f64 * 0.02, t + k as f64 * 0.02])
            .find(|c| (0.0..dur).contains(c) && !hay_voz(*c, 0.09))
    };

    let genero = gs(musica, "genre").to_lowercase();
    let energia = match gsd(musica, "energy", "media").as_str() {
        "suspense" => "suspenso".into(),
        "inspiradora" | "épica" | "epica" => "inspirador".into(),
        e => e.to_string(),
    };
    let base = match energia.as_str() { "alta" => 118, "tranquila" => 80, "suspenso" => 76, "inspirador" => 92, _ => 98 };
    let bpm = Some(gi(musica, "bpm")).filter(|b| *b > 0).unwrap_or(base).clamp(70, 128);
    let epica = ["orquest", "orchestr", "cinemat", "épic", "epic", "trailer", "heroic"].iter().any(|k| genero.contains(k));
    let mut b = Banda(Azar::new(&ps(dir)));
    let lib = root("musica");
    let estado = if epica { "epica" } else { &energia };
    let rf = lib.join(".recientes.json");
    let mut rec: Vec<String> = read_json(&rf).and_then(|v| serde_json::from_value(v).ok()).unwrap_or_default();
    let fija_env = env_or("TV_PISTA", fija.unwrap_or_default());
    let sel = if env("TV_MUSICA_SINTE").is_empty() {
        elegir(&mut b.0, &lib, estado, &genero, &rec, Some(fija_env.as_str()).filter(|f| !f.is_empty()))
    } else {
        None
    };
    let mut mom: Vec<(f64, String)> = arr(&board, "music").iter().map(|m| (gf(m, "t"), gs(m, "type"))).collect();
    mom.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (mut nombre, mut cambios, mut fin_intro, mut trailer) = (String::from("sintetizada"), vec![], -1.0, None);
    let mut mus = None;
    if let Some(sel) = sel {
        match cargar(&sel, 0.0) {
            Ok(x) => {
                let mut m = repetir(x, n);
                nombre = format!("{estado}/{}", stem(&sel));
                rec.push(fname(&sel));
                let _ = std::fs::write(&rf, dumps(&json!(rec[rec.len().saturating_sub(20)..])));
                let mut usadas = vec![stem(&sel)];
                if env("TV_UNA_PISTA").is_empty() {
                    if let Err(e) = varias(&mut b.0, &lib, &mut m, &mom, dur, &mut usadas, &mut cambios) {
                        log!("sonido", "No pude cambiar de pista a mitad del video: {e}");
                    }
                    if usadas.len() > 1 {
                        nombre += &format!(" + {}", usadas[1..].join(" + "));
                    }
                }
                if env("TV_SIN_INTRO_EPICA").is_empty() {
                    match intro_epica(&mut b.0, &lib, &mut m, words, &t, &usadas) {
                        Ok(Some((p, ti, sube))) => {
                            fin_intro = ti;
                            mom.retain(|(t, k)| !(matches!(k.as_str(), "soft" | "stop" | "drop" | "dip") && *t < ti - 0.5));
                            if !mom.iter().any(|(t, k)| k == "drop" && (t - ti).abs() < 1.0) {
                                mom.push((round(ti, 2), "drop".into()));
                            }
                            if let Some(s) = sube.filter(|s| ti - s > 0.8) {
                                mom.push((round(s, 2), "swell".into()));
                                trailer = Some((s, ti));
                            }
                            nombre = format!("intro épica {p} → {nombre}");
                        }
                        Ok(None) => {}
                        Err(e) => log!("sonido", "Sin introducción épica: {e}"),
                    }
                }
                mus = Some(m);
            }
            Err(e) => log!("sonido", "música real no disponible: {e}"),
        }
    }
    let mut mus = mus.unwrap_or_else(|| sintetizar(&mut b, dur, n, &energia, &genero, epica, bpm as f64));

    // Momentos de la música
    let mut mg = vec![1.0f64; n];
    let mut fx = Pista(vec![[0.0; 2]; n]);
    for (t, k) in &mom {
        let t = *t;
        if !(0.0..dur).contains(&t) {
            continue;
        }
        let i = |x: f64| ((x.max(0.0) * S) as usize).min(n);
        let mut baja = |a: usize, b: usize, g: f64| mg[a..b].iter_mut().for_each(|v| *v = v.min(g));
        match k.as_str() {
            "build" => {
                let x = b.riser(1.2);
                fx.add(&x, (t - 1.2).max(0.0), 0.5, 0.0);
            }
            "drop" => {
                let x = b.impact();
                fx.add(&x, t, 0.45, 0.0);
            }
            "stop" => baja(i(t - 0.2), i(t + 0.3), 0.35),
            "soft" => baja(i(t), i(t + 4.0), 0.5),
            "dip" => baja(i(t), i(t + 2.0), 0.4),
            "swell" => match trailer.filter(|x| (t - x.0).abs() < 0.05) {
                Some((_, fin)) => {
                    let (a, z) = (i(t), i(fin));
                    let l = (z - a).max(2) as f64 - 1.0;
                    for (q, v) in mg[a..z].iter_mut().enumerate() {
                        *v = v.max(2.8f64.powf((q as f64 / l / 0.15).min(1.0)));
                    }
                }
                None => mg[i(t)..i(t + 3.0)].iter_mut().for_each(|v| *v = v.max(1.6)),
            },
            _ => {}
        }
    }
    let mg = suave(&mg, SR * 6 / 100);

    // Efectos
    let sfx = root("marca/eleven/sfx");
    let gan = dato!("sonido", "GAIN");
    let archivos = mp3s(&sfx);
    let mut reales: HashMap<String, Vec<Mono>> = HashMap::new();
    let toma = |p: &Path| -> Option<Mono> {
        let x: Mono = decodificar(p, SR as u32, 1, 0.0).ok()?.into_iter().map(f64::from).collect();
        let m = x.iter().fold(0.0f64, |a, b| a.max(b.abs())) + 1e-9;
        Some(x.into_iter().map(|v| v / m * 0.8).collect())
    };
    for k in gan.as_object().into_iter().flat_map(|o| o.keys()) {
        let v: Vec<Mono> = archivos.iter().filter(|p| crate::crew::cap(&format!("^({k})_\\d"), &stem(p)).is_some()).filter_map(|p| toma(p)).collect();
        if !v.is_empty() {
            reales.insert(k.clone(), v);
        }
    }
    let efecto = |b: &mut Banda, k: &str| match reales.get(k) {
        Some(v) => b.0.elige(v).clone(),
        None => b.efecto(k),
    };
    let tonales: Vec<&PathBuf> = archivos.iter().filter(|p| stem(p).starts_with("riser_tonal_")).collect();
    let tonal = if tonales.is_empty() { None } else { toma(b.0.elige(&tonales)) };
    let mut cues: Vec<(f64, String)> = arr(&board, "sfx").iter().map(|c| (gf(c, "t"), gs(c, "type"))).collect();
    cues.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (mut movidos, mut puestos, mut ult) = (0, 0, -9.0);
    let mut ev: Vec<(f64, String)> = vec![];
    let mut golpes: Vec<f64> = vec![];
    let mut cnt: HashMap<String, usize> = HashMap::new();
    const DRAMA: [&str; 9] = ["boom", "heartbeat", "riser", "gasp", "scratch", "crickets", "fail", "buzzer", "impact"];
    for (mut t, k) in cues {
        let k = match k.as_str() {
            "slide" => "swipe",
            "shutter" => "click",
            "buzzer" => "glitch",
            "crickets" => "tick",
            "fail" => "boom",
            "gasp" => "whoosh",
            "heartbeat" => "impact",
            "riser_tonal" => "riser",
            "boing" => "pop",
            x => x,
        };
        let intro = t < fin_intro;
        let Some(mut g) = num(&gan[k]) else { continue };
        if !(0.0..dur).contains(&t) || t - ult < if intro { 0.5 } else { 3.0 } || (puestos >= 8 && !intro) {
            continue;
        }
        *cnt.entry(k.into()).or_default() += 1;
        if matches!(k, "pop" | "whoosh" | "swipe" | "click") && cnt[k] > if intro { 8 } else { 3 } {
            continue;
        }
        if DRAMA.contains(&k) && DRAMA.iter().filter_map(|d| cnt.get(*d)).sum::<usize>() > 1 {
            continue;
        }
        let libre = if hay_voz(t, 0.06) { hueco(t, 0.8) } else { Some(t) };
        if let Some(tg) = libre.filter(|_| matches!(k, "boom" | "impact" | "scratch")) {
            t = tg;
            let x = tonal.clone().unwrap_or_else(|| efecto(&mut b, "riser"));
            fx.add(&x, (t - 2.4).max(0.0), gf(gan, "riser") * 0.9, 0.0);
            if !intro && t >= 10.0 {
                golpes.push(t);
            }
            let (x, p) = (efecto(&mut b, k), b.0.lado());
            fx.add(&x, t, g, p);
            ev.push((round((t - 2.4).max(0.0), 2), "subida_tonal".into()));
            ev.push((round(t, 2), format!("golpe_{k}")));
        } else {
            let x = efecto(&mut b, k);
            if k == "riser" {
                let t0 = (t - 0.9).max(0.0);
                fx.add(&x, t0, if hay_voz(t0 + 0.45, 0.45) { g * 0.5 } else { g }, 0.0);
            } else {
                if hay_voz(t, 0.06) {
                    match hueco(t, 0.4) {
                        Some(h) => {
                            t = h;
                            movidos += 1;
                        }
                        None => g *= 0.32,
                    }
                }
                let p = b.0.lado();
                fx.add(&x, t, g, p);
            }
            ev.push((round(t, 2), k.into()));
        }
        puestos += 1;
        ult = t;
    }
    fx.add(&brillo(), 0.05, 0.25, 0.0);
    if primera > 1.2 {
        let x = efecto(&mut b, "whoosh");
        fx.add(&x, 0.05, 0.3, 0.0);
    }

    // Niveles: la música sigue a la voz y se aparta cuando alguien habla
    let rms = |i: &mut dyn Iterator<Item = f64>| {
        let (s, c) = i.fold((0.0, 0usize), |a, v| (a.0 + v * v, a.1 + 1));
        (s / c.max(1) as f64).sqrt() + 1e-9
    };
    let algo = habla.iter().any(|h| *h);
    let vr = rms(&mut voz.iter().zip(&habla).filter(|x| *x.1 || !algo).map(|x| *x.0));
    let mr = rms(&mut mus.0.iter().map(|p| (p[0] + p[1]) / 2.0).filter(|v| *v != 0.0));
    mus.0.iter_mut().flatten().for_each(|v| *v *= vr / mr);
    let h: Mono = habla.iter().map(|b| *b as u8 as f64).collect();
    let hablando = suave(&maximo(&h, SR * 9 / 10), SR / 2);
    let cerca = suave(&h, SR / 20);
    let (hi, lo) = if nombre.contains("cine-") { (-9.0, -17.0) } else { (-12.0, -23.0) };
    let (hi, lo) = (10f64.powf(hi / 20.0), 10f64.powf(lo / 20.0));
    let mut calla = vec![1.0f64; n];
    let mut calla_fx = vec![1.0f64; n];
    for g in &golpes {
        let (a, z) = (((g - 0.45).max(0.0) * S) as usize, ((g * S) as usize).min(n));
        let k = (SR / 25).min((z - a) / 2).max(1);
        for i in a..z {
            let v = if i - a < k { 1.0 - 0.97 * (i - a) as f64 / k as f64 } else { 0.03 };
            calla[i] = calla[i].min(v);
            calla_fx[i] = calla[i];
        }
    }
    for g in &golpes {
        let a = ((g * S) as usize).min(n);
        calla_fx[a..(a + SR * 3 / 2).min(n)].fill(1.0);
    }
    let ini = habla.iter().position(|b| *b).unwrap_or(0) as f64 / S;
    let mut x = Vec::with_capacity(n * 2);
    for i in 0..n {
        let t = i as f64 / S;
        let duck = hi - (hi - lo) * (hablando[i] * 1.6).clamp(0.0, 1.0);
        let intro = ((ini - 0.1 - t) / 0.6).clamp(0.0, 1.0);
        let fade = (t / 0.4).min(1.0) * ((n - i) as f64 / (1.2 * S)).min(1.0);
        let gm = (1.0 + 0.6 * intro) * mg[i] * duck * fade * calla[i];
        let gf = (1.0 - 0.4 * cerca[i]) * calla_fx[i];
        for c in 0..2 {
            x.push((((voz[i] + mus.0[i][c] * gm + fx.0[i][c] * gf) * 1.05).tanh() * 0.95) as f32);
        }
    }
    wav::escribir(&aud.join("mix.wav"), &Wav { sr: SR as u32, ch: 2, x })?;
    creditos(dir, &lib, &nombre);
    let musica_n = mom.len();
    ev.extend(mom.into_iter().filter(|m| (0.0..dur).contains(&m.0)).map(|(t, k)| (round(t, 2), format!("musica_{k}"))));
    ev.extend(cambios.iter().map(|t| (round(*t, 2), "cambio_de_pista".into())));
    ev.sort_by(|a, b| a.0.total_cmp(&b.0));
    write_json(&aud.join("sound_report.json"), &json!({
        "genre": gs(musica, "genre"), "track": nombre, "energy": energia, "bpm": bpm, "duration": round(dur, 2),
        "eventos": ev.iter().map(|(t, k)| json!({"t": t, "tipo": k})).collect::<Vec<_>>(),
        "sfx": puestos, "sfx_reales": reales.len(), "golpes_con_silencio": golpes.len(), "riser_tonal": tonal.is_some(),
        "moved": movidos, "music_moments": musica_n,
    }))
}

/// Silencia ruiditos sueltos: menos de 0,25 s de sonido con silencio a los dos lados.
/// Una palabra corta dicha bajito entre dos pausas también es así («muere», Flash, 27 dic 2026): lo que el oído reconoció no se toca.
fn chasquidos(v: &mut [f64], palabras: &[(usize, usize)]) {
    let e = suave(&v.iter().map(|x| x.abs()).collect::<Mono>(), SR / 100);
    let mut segs: Vec<(usize, usize)> = vec![];
    let mut ini = None;
    for i in 0..=v.len() {
        match (i < v.len() && e[i] > 0.02, ini) {
            (true, None) => ini = Some(i),
            (false, Some(a)) => {
                match segs.last_mut() {
                    Some(u) if a - u.1 < SR * 8 / 100 => u.1 = i,
                    _ => segs.push((a, i)),
                }
                ini = None;
            }
            _ => {}
        }
    }
    for (i, &(a, b)) in segs.iter().enumerate() {
        let antes = a - if i > 0 { segs[i - 1].1 } else { 0 };
        let despues = segs.get(i + 1).map_or(v.len(), |s| s.0) - b;
        let dicho: usize = palabras.iter().map(|p| b.min(p.1).saturating_sub(a.max(p.0))).sum();
        if dicho * 2 < b - a && b - a < SR / 4 && antes > SR * 3 / 10 && despues > SR * 3 / 10 {
            let fin = (b + SR / 50).min(v.len());
            v[a.saturating_sub(SR / 100)..fin].fill(0.0);
        }
    }
}

/// Cambia de pista en los giros (silencio seguido de golpe), dos veces como mucho.
fn varias(az: &mut Azar, lib: &Path, m: &mut Pista, mom: &[(f64, String)], dur: f64, usadas: &mut Vec<String>, cambios: &mut Vec<f64>) -> Result<()> {
    for w in mom.windows(2) {
        let t = w[1].0;
        if w[1].1 == "drop" && w[0].1 == "stop" && t > 6.0 && t < dur - 8.0 && cambios.last().is_none_or(|u| t - u >= 15.0) && cambios.len() < 2 {
            cambios.push(t);
        }
    }
    let forz: Vec<String> = env("TV_PISTAS").split(',').filter(|x| !x.is_empty()).map(String::from).collect();
    let todas: Vec<PathBuf> = ls(lib).iter().filter(|d| d.is_dir()).flat_map(|d| mp3s(d)).collect();
    for (k, &t) in cambios.iter().enumerate() {
        let p = forz.get(k + 1).and_then(|f| todas.iter().find(|p| stem(p) == *f)).cloned();
        let de = |pre: &str| todas.iter().filter(|p| stem(p).starts_with(pre) && !usadas.contains(&stem(p))).cloned().collect::<Vec<_>>();
        let c = [de("cine-gem-"), de("cine-")].into_iter().find(|v| !v.is_empty());
        let Some(p) = p.or_else(|| c.map(|c| az.elige(&c).clone())) else { break };
        usadas.push(stem(&p));
        let mut y = cargar(&p, 6.0)?;
        let a = (t * S) as usize;
        let falta = m.0.len() - a;
        while y.0.len() < falta {
            y.0.extend_from_within(..);
        }
        y.0.truncate(falta);
        y.normal();
        let g = (m.rms(a.saturating_sub(8 * SR), a) / y.rms(0, 8 * SR)).min(3.0);
        y.escala(0, falta, |_| g);
        y.escala(0, SR / 25, |p| p);
        m.0[a..].copy_from_slice(&y.0);
    }
    Ok(())
}

/// Primeros segundos con una pista épica. Devuelve (pista, dónde termina, dónde sube).
fn intro_epica(az: &mut Azar, lib: &Path, m: &mut Pista, words: &[Value], t: &Value, usadas: &[String]) -> Result<Option<(String, f64, Option<f64>)>> {
    let mut ep = mp3s(&lib.join("epica"));
    ep.retain(|p| !usadas.contains(&stem(p)) && !stem(p).contains("piano-pop"));
    ep.extend(ls(lib).iter().map(|d| d.join("cine-trap-epico-ascenso.mp3")).filter(|p| p.exists() && !usadas.contains(&stem(p))));
    let gem: Vec<PathBuf> = ep.iter().filter(|p| stem(p).starts_with("cine-gem-")).cloned().collect();
    let ep = if gem.is_empty() { ep } else { gem };
    let (mut ti, mut sube) = (None, None);
    if let Some(k) = words.iter().position(|w| gf(w, "t1") >= 2.5 && gs(w, "w").trim_end().ends_with(['.', '?', '!'])) {
        let fin = gf(&words[k], "t1");
        ti = Some(fin + 0.12);
        if let Some(nx) = words.get(k + 1).map(|w| gf(w, "t0")).filter(|nx| nx - fin >= 1.0) {
            (sube, ti) = (Some(fin + 0.05), Some(nx - 0.15));
        }
    }
    let Some(ti) = ti.or(arr(t, "lines").first().map(|l| gf(l, "end"))).filter(|t| *t > 0.0 && !ep.is_empty()) else { return Ok(None) };
    let ti = ti.clamp(3.0, 10.0);
    let p = az.elige(&ep).clone();
    let mut e = cargar(&p, 3.0)?;
    let a = ((ti * S) as usize).min(m.0.len());
    if e.0.len() < a {
        return Ok(None);
    }
    e.0.truncate(a);
    e.normal();
    let g = (1.6 * m.rms(0, 8 * SR) / e.rms(0, a)).min(3.5);
    e.escala(0, a, |_| g);
    e.escala(0, SR / 20, |p| p);
    e.escala(a - SR * 35 / 100, a, |p| 1.0 - 0.97 * p);
    m.0[..a].copy_from_slice(&e.0);
    m.escala(a, a + SR / 25, |p| p);
    Ok(Some((stem(&p), ti, sube)))
}

fn creditos(dir: &Path, lib: &Path, nombre: &str) {
    let cr = read_json(&lib.join("openverse/creditos.json")).unwrap_or_default();
    let c: Vec<String> = cr
        .as_object()
        .into_iter()
        .flatten()
        .filter(|(k, _)| nombre.contains(k.rsplit_once('.').map_or(k.as_str(), |x| x.0)))
        .map(|(_, v)| format!("«{}» de {} ({}, vía Openverse)", gs(v, "titulo"), gs(v, "autor"), gs(v, "licencia")))
        .collect();
    if !c.is_empty() {
        let _ = std::fs::write(dir.join("creditos_musica.txt"), format!("Música: {}\n", c.join("; ")));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn filtros_moviles() {
        let mut x = vec![0.0; 21];
        x[10] = 1.0;
        assert_eq!(maximo(&x, 5).iter().filter(|v| **v == 1.0).count(), 5);
        let s = suave(&x, 5);
        assert!((s.iter().sum::<f64>() - 1.0).abs() < 1e-9 && s[8] > 0.0 && s[12] > 0.0 && s[7] < 1e-12);
    }

    #[test]
    fn paso_bajo() {
        let (g, a) = (onda(0.5, |t| (TAU * 100.0 * t).sin()), onda(0.5, |t| (TAU * 8000.0 * t).sin()));
        let p = |x: Mono| (x[12000..].iter().map(|v| v * v).sum::<f64>() * 2.0 / (x.len() - 12000) as f64).sqrt();
        assert!(p(lp(&g, 1000.0)) > 0.95 && p(lp(&a, 1000.0)) < 0.03);
        assert!(p(hp(&a, 1000.0)) > 0.95 && p(hp(&g, 1000.0)) < 0.03);
    }

    #[test]
    fn quita_chasquidos() {
        let mut v = vec![0.0; 3 * SR];
        v[SR..SR + 2000].fill(0.5);
        let mut dicho = v.clone();
        chasquidos(&mut v, &[(0, SR / 2)]);
        assert!(v.iter().all(|x| *x == 0.0));
        // El mismo sonido dentro de una palabra del guion se queda
        chasquidos(&mut dicho, &[(SR - 500, SR + 3000)]);
        assert!(dicho[SR + 1000] == 0.5);
    }
}
