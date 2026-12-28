//! Música de los videos de canicas: escucha una canción (compás y notas) o toca una melodía clásica con su propio sintetizador.
use crate::util::*;
use crate::{dato, wav};
use anyhow::Result;
use std::collections::HashMap;
use std::f64::consts::PI;
use std::path::Path;

const SR: f64 = 48000.0;

/// Lo que necesita el motor de dibujo, en segundos.
pub struct Partitura {
    /// Principio y fin de cada etapa.
    pub etapas: Vec<(f64, f64)>,
    /// Segundo, nota, fuerza y zona (0 melodía, 1 bajo).
    pub notas: Vec<(f64, i64, f64, u8)>,
    pub fin: f64,
    /// Dónde empieza el video dentro de la canción.
    pub ini: f64,
    golpes: Vec<Golpe>,
}

struct Golpe {
    ins: &'static str,
    t: f64,
    m: i64,
    v: f64,
    largo: f64,
}

impl Partitura {
    pub fn total(&self) -> f64 {
        self.etapas.last().map_or(0.0, |e| e.1)
    }

    pub fn texto(&self) -> String {
        let s: String = self.etapas.iter().map(|e| format!("S {:.4}\n", e.0)).collect();
        let n: String = self.notas.iter().map(|(t, m, v, z)| format!("N {t:.4} {m} {v:.2} {z}\n")).collect();
        format!("{s}{n}F {:.4}\n", self.fin)
    }
}

// --- Transformada de Fourier -------------------------------------------------

/// FFT compleja en el sitio (largo potencia de 2). Los giros se calculan una vez por largo.
struct Fft {
    giros: Vec<(f64, f64)>,
}

impl Fft {
    fn new(n: usize) -> Self {
        Fft { giros: (0..n / 2).map(|i| (-2.0 * PI * i as f64 / n as f64).sin_cos()).map(|(s, c)| (c, s)).collect() }
    }

    fn hacer(&self, re: &mut [f64], im: &mut [f64]) {
        let n = re.len();
        let mut j = 0;
        for i in 1..n {
            let mut b = n >> 1;
            while j & b != 0 {
                j ^= b;
                b >>= 1;
            }
            j |= b;
            if i < j {
                re.swap(i, j);
                im.swap(i, j);
            }
        }
        let mut l = 2;
        while l <= n {
            let (h, paso) = (l / 2, n / l);
            for b in (0..n).step_by(l) {
                for k in 0..h {
                    let (c, s) = self.giros[k * paso];
                    let (p, q) = (b + k, b + k + h);
                    let (x, y) = (re[q] * c - im[q] * s, re[q] * s + im[q] * c);
                    (re[q], im[q]) = (re[p] - x, im[p] - y);
                    re[p] += x;
                    im[p] += y;
                }
            }
            l *= 2;
        }
    }
}

pub const FS: f64 = 22050.0;
pub const HOP: usize = 256;

/// Espectro por cuadros: `[cuadro][frecuencia]`. Dos cuadros reales por transformada.
pub fn espectro(y: &[f32], n: usize, rellena: usize) -> Vec<Vec<f32>> {
    let largo = n * rellena;
    let f = Fft::new(largo);
    let w: Vec<f64> = (0..n).map(|i| 0.5 - 0.5 * (2.0 * PI * i as f64 / (n - 1) as f64).cos()).collect();
    let cuadros = 1 + y.len() / HOP;
    let en = |c: usize, i: usize| (c * HOP + i).checked_sub(n / 2).and_then(|p| y.get(p)).map_or(0.0, |v| *v as f64 * w[i]);
    let mut o = Vec::with_capacity(cuadros + 1);
    for c in (0..cuadros).step_by(2) {
        let (mut re, mut im) = (vec![0.0; largo], vec![0.0; largo]);
        for i in 0..n {
            re[i] = en(c, i);
            im[i] = en(c + 1, i);
        }
        f.hacer(&mut re, &mut im);
        let (mut a, mut b) = (Vec::with_capacity(largo / 2 + 1), Vec::with_capacity(largo / 2 + 1));
        for k in 0..=largo / 2 {
            let z = (largo - k) % largo;
            a.push((0.5 * (re[k] + re[z]).hypot(im[k] - im[z])) as f32);
            b.push((0.5 * (im[k] + im[z]).hypot(re[k] - re[z])) as f32);
        }
        o.push(a);
        o.push(b);
    }
    o.truncate(cuadros);
    o
}

/// Percentil con interpolación lineal, como numpy.
fn percentil(v: &[f64], q: f64) -> f64 {
    if v.is_empty() {
        return 0.0;
    }
    let p = (v.len() - 1) as f64 * q / 100.0;
    let i = p.floor() as usize;
    let mut v = v.to_vec();
    let (_, a, resto) = v.select_nth_unstable_by(i, f64::total_cmp);
    let (a, b) = (*a, resto.iter().copied().fold(f64::INFINITY, f64::min));
    if b.is_finite() { a + (b - a) * (p - i as f64) } else { a }
}

fn geo(a: f64, b: f64, n: usize) -> Vec<f64> {
    (0..n).map(|i| a * (b / a).powf(i as f64 / (n - 1) as f64)).collect()
}

// --- Escuchar ------------------------------------------------------------------

pub struct Oido {
    pub bpm: f64,
    t0: f64,
    compas: f64,
    compases: usize,
    novedad: Vec<f64>,
    fin: f64,
    dur: f64,
    /// Segundo, nota, fuerza y casilla de semicorchea.
    pub notas: Vec<(f64, i64, f64, i64)>,
}

/// Encuentra el pulso y las notas de una canción.
pub fn escuchar(f: &Path) -> Result<Oido> {
    let y = wav::decodificar(f, FS as u32, 1, 0.0)?;
    let dur = y.len() as f64 / FS;
    let s = espectro(&y, 1024, 1);
    let suma = |c: &[f32], a: f64, b: f64| -> Option<f64> {
        let (i, j) = ((a * 1024.0 / FS).ceil() as usize, (b * 1024.0 / FS).ceil() as usize);
        (i < j).then(|| c[i.min(c.len())..j.min(c.len())].iter().map(|x| *x as f64).sum())
    };
    let bordes = geo(300.0, 6000.0, 41);
    let mut bandas: Vec<Vec<f64>> = s
        .iter()
        .map(|c| bordes.windows(2).map(|w| suma(c, w[0], w[1]).unwrap_or_else(|| c[(w[0] * 1024.0 / FS).round() as usize] as f64)).collect())
        .collect();
    let piso = 1e-3 * bandas.iter().flatten().copied().fold(0.0, f64::max);
    bandas.iter_mut().flatten().for_each(|x| *x = 20.0 * x.max(piso).max(1e-30).log10());
    let on: Vec<f64> = (0..bandas.len())
        .map(|t| if t < 2 { 0.0 } else { bandas[t].iter().zip(&bandas[t - 2]).map(|(a, b)| (a - b).max(0.0)).sum::<f64>() / 40.0 })
        .collect();
    let pre: Vec<f64> = (0..on.len())
        .map(|i| (on[i] - on[i.saturating_sub(20)..(i + 21).min(on.len())].iter().sum::<f64>() / 41.0).max(0.0))
        .collect();
    let en = |t: f64| {
        let p = t * FS / HOP as f64;
        let i = p as usize;
        if i + 1 >= pre.len() { *pre.last().unwrap_or(&0.0) } else { pre[i] + (pre[i + 1] - pre[i]) * (p - i as f64) }
    };
    let mut mejor = (-1.0, 100.0, 0.0);
    for i in 0..1440 {
        let b = 72.0 + i as f64 * 0.05;
        let p = 60.0 / b / 2.0;
        for j in 0..(p / 0.012).ceil() as usize {
            let f = j as f64 * 0.012;
            let n = ((dur - f) / p).ceil().max(1.0) as usize;
            let v = (0..n).map(|k| en(f + k as f64 * p)).sum::<f64>() / n as f64;
            if v > mejor.0 {
                mejor = (v, b, f);
            }
        }
    }
    let (_, bpm, f0) = mejor;
    let paso = 60.0 / bpm / 4.0;
    // Qué nota suena en cada golpe: la que más crece, con sus armónicos
    let z = espectro(&y, 4096, 2);
    let pico = |c: &[f32], hz: f64| {
        let i = ((hz * 8192.0 / FS).round_ties_even() as usize).clamp(2, c.len() - 3);
        c[i - 2..=i + 2].iter().copied().fold(0.0, f32::max).sqrt() as f64
    };
    let tonos: Vec<f64> = (48..101).map(|m| hz(m as f64)).collect();
    let sal: Vec<Vec<f64>> = z
        .iter()
        .map(|c| {
            tonos
                .iter()
                .enumerate()
                .map(|(i, h)| {
                    let x = pico(c, *h) + 0.35 * pico(c, h * 2.0) + 0.15 * pico(c, h * 3.0) - 0.45 * pico(c, h * 0.5);
                    x * (0.85 + 0.27 * i as f64 / 52.0)
                })
                .collect()
        })
        .collect();
    let umbral = percentil(&on, 72.0);
    let media = |a: usize, b: usize, k: usize| sal[a..b].iter().map(|c| c[k]).sum::<f64>() / (b - a) as f64;
    let mut notas = vec![];
    for k in 0..((dur - f0) / paso) as i64 {
        let t = f0 + k as f64 * paso;
        let i = (t * FS / HOP as f64).round_ties_even() as usize;
        let v = on[i.saturating_sub(3).min(on.len())..(i + 5).min(on.len())].iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let (a, b) = (i + 6, (i + 12).min(sal.len()));
        if v < umbral || a >= b {
            continue;
        }
        let (c, d) = (i.saturating_sub(12), i.saturating_sub(6).max(1));
        let g: Vec<f64> = (0..53).map(|m| media(a, b, m) - 0.55 * media(c, d, m)).collect();
        let m = (0..53).fold(0, |x, y| if g[y] > g[x] { y } else { x });
        notas.push((t, 48 + m as i64, v, k));
    }
    if notas.is_empty() {
        anyhow::bail!("No encontré notas en la canción {}.", fname(f));
    }
    let m = percentil(&notas.iter().map(|n| n.2).collect::<Vec<_>>(), 50.0);
    notas.retain(|n| n.2 > if n.3 % 2 == 0 { 0.5 } else { 0.8 } * m);
    let k0 = notas.iter().find(|n| n.2 > 0.8 * m).map_or(0, |n| n.3);
    let notas: Vec<_> = notas.into_iter().filter(|n| n.3 >= k0).map(|n| (round(n.0, 4), n.1, round(n.2 / m, 3), n.3 - k0)).collect();
    let (t0, compas) = (f0 + k0 as f64 * paso, 16.0 * paso);
    let ult = notas.iter().rev().find(|n| n.2 > 0.6).or(notas.last()).map_or(t0, |n| n.0);
    let nb = (((ult - t0 - 1e-3) / compas).ceil() as usize).max(1);
    // Cuánto cambia el sonido de un compás a otro: ahí se corta cada etapa
    let gb = geo(40.0, 8000.0, 25);
    let feats: Vec<Vec<f64>> = (0..nb)
        .map(|c| {
            let q = |c: usize| ((t0 + c as f64 * compas) * FS / HOP as f64) as usize;
            let i = q(c).min(s.len() - 1);
            let j = q(c + 1).max(i + 1).min(s.len());
            gb.windows(2).map(|w| (s[i..j].iter().map(|x| suma(x, w[0], w[1]).unwrap_or(0.0)).sum::<f64>() / (j - i) as f64).ln_1p()).collect()
        })
        .collect();
    let prom = |a: usize, b: usize, k: usize| feats[a..b].iter().map(|f| f[k]).sum::<f64>() / (b - a) as f64;
    let novedad = (0..=nb)
        .map(|c| {
            if c == 0 || c == nb {
                return 0.0;
            }
            round((0..24).map(|k| (prom(c.saturating_sub(3), c, k) - prom(c, (c + 3).min(nb), k)).powi(2)).sum::<f64>().sqrt(), 3)
        })
        .collect();
    Ok(Oido { bpm: round(bpm, 3), t0: round(t0, 4), compas: round(compas, 5), compases: nb, novedad, fin: round(ult, 4), dur: round(dur, 3), notas })
}

/// Reparte los compases en `n` etapas parecidas, cortando donde más cambia la música.
fn cortes(o: &Oido, n: usize) -> Vec<usize> {
    let nb = o.compases;
    let r = nb as f64 / n as f64;
    let (lo, hi) = ((r * 0.72).round_ties_even().max(1.0) as usize, (r * 1.4).ceil() as usize);
    let mut m: HashMap<(usize, usize), (f64, Vec<usize>)> = HashMap::from([((0, 0), (0.0, vec![0]))]);
    for q in 1..=n {
        for fin in lo..=nb {
            let mejor = (fin.saturating_sub(hi)..=fin - lo)
                .filter_map(|a| {
                    let (v, c) = m.get(&(q - 1, a))?;
                    let nov = if fin < nb { o.novedad[fin] } else { 0.0 };
                    let mut c = c.clone();
                    c.push(fin);
                    Some((v + nov - 0.02 * ((fin - a) as f64 - r).abs(), c))
                })
                .max_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
            if let Some(x) = mejor {
                m.insert((q, fin), x);
            }
        }
    }
    m.remove(&(n, nb)).map(|x| x.1).unwrap_or_else(|| (0..=n).map(|i| i * nb / n).collect())
}

pub fn de_cancion(o: &Oido) -> Partitura {
    const N: usize = 7;
    let ini = (o.t0 - 0.40).max(0.0);
    let fin = o.fin - ini;
    let c = cortes(o, N);
    let t = |g: i64| o.t0 - ini + g as f64 * o.compas / 16.0;
    let en: HashMap<i64, &(f64, i64, f64, i64)> = o.notas.iter().map(|n| (n.3, n)).collect();
    let borde = |i: usize| if i == 0 { 0.0 } else { c[i] as f64 * o.compas + o.t0 - ini };
    let (mut etapas, mut notas) = (vec![], vec![]);
    for x in 0..N {
        etapas.push((borde(x), if x == N - 1 { (fin + 4.0).min(o.dur + 1.5 - ini) } else { borde(x + 1) }));
        let casillas = c[x] as i64 * 16..c[x + 1] as i64 * 16;
        let hay: Vec<i64> = casillas.clone().filter(|g| en.contains_key(g) && t(*g) < fin - 0.05).collect();
        let pares: Vec<i64> = hay.iter().copied().filter(|g| g % 2 == 0).collect();
        for g in if pares.is_empty() { hay } else { pares } {
            notas.push((t(g), en[&g].1, en[&g].2, 0));
        }
        notas.extend(casillas.step_by(8).filter(|g| t(*g) < fin - 0.05).map(|g| (t(g), 50, 0.8, 1)));
    }
    Partitura { etapas, notas, fin, ini, golpes: vec![] }
}

// --- Melodías clásicas ---------------------------------------------------------

fn acorde(a: &str) -> Vec<i64> {
    dato!("sat", "CH")[a].as_array().unwrap().iter().map(|x| x.as_i64().unwrap()).collect()
}

/// Notas del acorde por debajo de `arriba`, de aguda a grave.
fn tonos(a: &str, arriba: i64, abajo: i64) -> Vec<i64> {
    let c = acorde(a);
    (abajo + 1..arriba).rev().filter(|m| c.contains(&(m % 12))).collect()
}

/// Arreglo de una melodía en siete partes que van creciendo.
pub fn clasica(nombre: &str) -> Partitura {
    let p = &dato!("sat", "PIEZAS")[nombre];
    assert!(p.is_object(), "No conozco la melodía «{nombre}»");
    let (slot, sub) = (gf(p, "slot"), gi(p, "sub"));
    let paso = slot / sub as f64;
    let (mut etapas, mut notas, mut g) = (vec![], vec![], vec![]);
    let mut toca = |ins, t, m, v, largo| g.push(Golpe { ins, t, m, v, largo });
    let mut t0 = 0.0;
    for (n, (parte, k)) in gs(p, "orden").chars().zip([0, 1, 0, 5, 1, 5, 6]).enumerate() {
        let x = &p["partes"][parte.to_string()];
        let ac: Vec<String> = x[0].as_array().unwrap().iter().map(vs).collect();
        let mut s = 0.0;
        let mel: Vec<(f64, i64)> = x[1]
            .as_array()
            .unwrap()
            .iter()
            .map(|d| {
                let a = s;
                s += d[0].as_f64().unwrap();
                (a, d[1].as_i64().unwrap_or(0))
            })
            .filter(|x| x.1 != 0)
            .collect();
        let dur = ac.len() as f64 * slot;
        let ins = ["caja", "pizz", "", "", "", "campana", "caja"][k];
        let mut ev = vec![];
        if k == 5 {
            ev.extend(mel.iter().map(|(a, m)| (a * paso, *m, 1.0)));
        } else {
            // La melodía, y entre nota y nota el acorde
            let (mut act, mut j) = (74, 0);
            for i in 0..ac.len() as i64 * sub {
                let t = i as f64 * slot / sub as f64;
                if let Some((_, m)) = mel.iter().rev().find(|x| x.0 == i as f64) {
                    (act, j) = (*m, 0);
                    ev.push((t, act, 1.0));
                } else {
                    let pat = if k == 1 { [1, 0, 1, 2] } else { [0, 1, 0, 2] };
                    ev.push((t, tonos(&ac[(i / sub) as usize], act, 48)[pat[j % 4]], 0.62));
                    j += 1;
                }
            }
        }
        etapas.push((t0, t0 + dur));
        for (t, m, v) in ev {
            notas.push((t0 + t, m, v, 0));
            toca(ins, t0 + t, m, v, 0.0);
        }
        for (i, a) in ac.iter().enumerate() {
            let tt = t0 + i as f64 * slot;
            let r = (acorde(a)[0] - 36).rem_euclid(12);
            let bajo = 48 + r + if r < 2 { 12 } else { 0 };
            if k < 2 {
                notas.push((tt, bajo, 0.8, 1));
            }
            toca("bajo", tt, bajo, 0.75 + 0.05 * n as f64, 0.0);
            for x in tonos(a, 72, 54).into_iter().take(3) {
                toca("cuerdas", tt, x, [0.45, 0.5, 0.55, 0.6, 0.9, 1.0, 0.9][n], slot);
            }
            if k == 5 {
                let t: Vec<i64> = tonos(a, 70, 50).into_iter().take(4).collect();
                let d = if sub == 4 { 8 } else { 6 };
                for j in 0..d {
                    toca("arpa", tt + j as f64 * slot / d as f64, t[[0, 1, 2, 3, 2, 1, 0, 1][j % 8] % t.len()], 0.42, 0.0);
                }
            }
            if n >= 1 {
                let b = if sub == 4 { 2 } else { 1 };
                for j in 0..b {
                    toca("bombo", tt + j as f64 * slot / b as f64, 0, 0.5 + 0.08 * n as f64, 0.0);
                }
                let c = if b == 2 { 4 } else { 3 };
                for j in 0..if n >= 2 { c } else { 0 } {
                    toca("shaker", tt + (j as f64 + 0.5) * slot / c as f64, 0, 0.5 + (j % 2) as f64 * 0.25, 0.0);
                }
            }
        }
        if k == 5 {
            for (a, m) in &mel {
                toca("piano", t0 + a * paso, m - 12, 0.5, 0.0);
            }
        }
        if n == 4 || n == 5 {
            toca("subida", t0 + dur - 1.6, 0, 0.6, 0.0);
        }
        t0 += dur;
    }
    let (ac, m0) = (vs(&p["final"][0]), p["final"][1].as_i64().unwrap_or(72));
    for x in [m0 - 24, m0 - 12].into_iter().chain(tonos(&ac, m0 + 13, m0 - 8)) {
        toca("piano", t0, x, 0.8, 0.0);
        toca("campana", t0, x + if x < 72 { 12 } else { 0 }, 0.35, 0.0);
    }
    toca("bajo", t0, 36 + (acorde(&ac)[0] - 36).rem_euclid(12), 1.0, 0.0);
    toca("bombo", t0, 0, 1.0, 0.0);
    for x in tonos(&ac, 74, 52) {
        toca("cuerdas", t0, x, 0.8, 3.0);
    }
    if let Some(e) = etapas.last_mut() {
        e.1 = t0 + 4.0;
    }
    Partitura { etapas, notas, fin: t0, ini: 0.0, golpes: g }
}

// --- Sintetizador ----------------------------------------------------------------

fn hz(m: f64) -> f64 {
    440.0 * 2f64.powf((m - 69.0) / 12.0)
}

/// Azar con semilla fija: la misma canción suena siempre igual.
struct Azar(u64);

impl Azar {
    fn uno(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 11) as f64 / (1u64 << 53) as f64
    }
    fn ruido(&mut self, n: usize) -> Vec<f64> {
        (0..n).map(|_| (-2.0 * (1.0 - self.uno()).ln()).sqrt() * (2.0 * PI * self.uno()).cos()).collect()
    }
}

/// Suaviza con una ventana de `k` muestras.
fn suave(x: &[f64], k: usize) -> Vec<f64> {
    let w: Vec<f64> = (1..=k).map(|i| 0.5 - 0.5 * (2.0 * PI * i as f64 / (k + 1) as f64).cos()).collect();
    let s: f64 = w.iter().sum();
    let d = (k - 1) / 2;
    (0..x.len()).map(|i| (0..k).filter_map(|j| Some(x.get((i + d).checked_sub(j)?)? * w[j])).sum::<f64>() / s).collect()
}

fn nota(ins: &str, m: i64, d: f64, r: &mut Azar) -> Vec<f64> {
    let f = hz(m as f64);
    let p = 2.0 * PI;
    let e = |t: f64, tau: f64| (-t / tau).exp();
    let sube = |t: f64, tau: f64| 1.0 - (-t / tau).exp();
    let hacer = |s: f64, g: &dyn Fn(f64) -> f64| (0..(s * SR) as usize).map(|i| g(i as f64 / SR)).collect::<Vec<f64>>();
    // Suma un soplo corto de ruido al ataque
    let mut soplo = |y: Vec<f64>, a: f64, tau: f64, k: usize| {
        let n = suave(&r.ruido(y.len()), k);
        y.iter().zip(n).enumerate().map(|(i, (y, n))| y + a * n * e(i as f64 / SR, tau)).collect::<Vec<f64>>()
    };
    let armonicos = |h: &[(f64, f64)], g: &dyn Fn(f64, f64) -> f64| h.iter().map(|(h, a)| a * g(*h, *a)).sum::<f64>();
    let esc = |v: Vec<f64>, g: f64| v.into_iter().map(|x| x * g).collect::<Vec<f64>>();
    match ins {
        "caja" => {
            let y = hacer(2.2, &|t| {
                let y = (p * f * t).sin() * e(t, 0.55)
                    + 0.32 * (p * 3.93 * f * t).sin() * e(t, 0.10)
                    + 0.10 * (p * 9.4 * f * t).sin() * e(t, 0.03)
                    + 0.12 * (p * 2.0 * f * t).sin() * e(t, 0.3);
                y * sube(t, 0.0012)
            });
            soplo(y, 0.20, 0.004, 6)
        }
        "pizz" => {
            const H: [(f64, f64); 6] = [(1.0, 1.0), (2.0, 0.62), (3.0, 0.36), (4.0, 0.22), (5.0, 0.13), (6.0, 0.08)];
            let y = hacer(1.2, &|t| {
                armonicos(&H, &|h, _| (p * f * h * t * (1.0 + 0.0004 * h * h)).sin() * e(t, 0.26 / h.powf(0.75))) * sube(t, 0.002)
            });
            esc(soplo(y, 0.35, 0.008, 20), 0.85)
        }
        "arpa" => {
            const H: [(f64, f64); 5] = [(1.0, 1.0), (2.0, 0.45), (3.0, 0.22), (4.0, 0.12), (5.0, 0.06)];
            let y = hacer(2.4, &|t| armonicos(&H, &|h, _| (p * f * h * t).sin() * e(t, 0.85 / h.powf(0.8))) * sube(t, 0.0025));
            esc(soplo(y, 0.12, 0.005, 10), 0.72)
        }
        "piano" => {
            const H: [(f64, f64); 8] =
                [(1.0, 1.0), (2.0, 0.5), (3.0, 0.28), (4.0, 0.2), (5.0, 0.1), (6.0, 0.07), (7.0, 0.04), (8.0, 0.03)];
            let y = hacer(3.6, &|t| {
                armonicos(&H, &|h, _| {
                    (p * f * h * (1.0 + 0.00035 * h * h).sqrt() * t + h).sin()
                        * (0.6 * e(t, 0.5 / h.sqrt()) + 0.4 * e(t, 1.9 / h.powf(0.6)))
                }) * sube(t, 0.003)
            });
            esc(soplo(y, 0.18, 0.012, 30), 0.75)
        }
        "campana" => hacer(3.0, &|t| {
            let y = (p * f * t).sin() * e(t, 0.9)
                + 0.45 * (p * 2.0 * f * t + 0.3).sin() * e(t, 0.6)
                + 0.22 * (p * 3.01 * f * t).sin() * e(t, 0.35)
                + 0.14 * (p * 5.4 * f * t).sin() * e(t, 0.09);
            y * sube(t, 0.0015) * 0.8
        }),
        "bajo" => hacer(2.4, &|t| {
            [(1.0, 1.0, 1.1), (2.0, 0.5, 0.8), (3.0, 0.2, 0.45), (4.0, 0.1, 0.3)]
                .iter()
                .map(|(h, w, dd)| w * (p * f * h * t).sin() * e(t, *dd))
                .sum::<f64>()
                * sube(t, 0.005)
        }),
        "cuerdas" => {
            let n = ((d + 0.9) * SR) as usize;
            let mut y = vec![0.0; n];
            for det in [-0.0045, -0.0016, 0.0013, 0.0042] {
                let mut fase = 0.0;
                for (i, y) in y.iter_mut().enumerate() {
                    let t = i as f64 / SR;
                    fase += 1.0 + 0.0028 * (p * (5.1 + det * 60.0) * t).sin() * (t / 0.6).min(1.0);
                    let ph = p * f * (1.0 + det) * fase / SR + det * 900.0;
                    *y += (1..9).map(|h| (ph * h as f64).sin() / (h as f64).powf(1.55)).sum::<f64>();
                }
            }
            y.iter()
                .enumerate()
                .map(|(i, y)| {
                    let t = i as f64 / SR;
                    y * 0.25 * (t / 0.28).min(1.0).powf(1.3) * ((d + 0.9 - t) / 0.9).clamp(0.0, 1.0).powf(1.2)
                })
                .collect()
        }
        "bombo" => hacer(0.5, &|t| (p * (48.0 * t + 2.6 * sube(t, 0.035))).sin() * e(t, 0.16) * sube(t, 0.002)),
        _ => {
            // shaker y subida: ruido sin graves
            let (s, k) = if ins == "shaker" { (0.14, 5) } else { (1.6, 9) };
            let n = r.ruido((s * SR) as usize);
            let g = suave(&n, k);
            n.iter()
                .zip(g)
                .enumerate()
                .map(|(i, (n, g))| {
                    let t = i as f64 / SR;
                    (n - g) * if ins == "shaker" { e(t, 0.030) * sube(t, 0.006) } else { (t / 1.6).powf(2.6) * 0.5 }
                })
                .collect()
        }
    }
}

/// Volumen y cuánto eco lleva cada instrumento.
fn mezcla_de(ins: &str) -> (f64, f64) {
    match ins {
        "caja" => (0.27, 0.34),
        "pizz" => (0.27, 0.28),
        "arpa" => (0.20, 0.36),
        "piano" => (0.21, 0.30),
        "campana" => (0.19, 0.42),
        "bajo" => (0.22, 0.06),
        "cuerdas" => (0.040, 0.45),
        "bombo" => (0.30, 0.03),
        "shaker" => (0.030, 0.12),
        _ => (0.07, 0.3),
    }
}

fn apagar(x: &mut [[f64; 2]], secs: f64, curva: f64) {
    let f = ((secs * SR) as usize).min(x.len());
    let n = x.len();
    for (i, s) in x[n - f..].iter_mut().enumerate() {
        let g = (1.0 - i as f64 / (f - 1).max(1) as f64).powf(curva);
        s.iter_mut().for_each(|v| *v *= g);
    }
}

fn pico(x: &[[f64; 2]]) -> f64 {
    percentil(&x.iter().flatten().map(|v| v.abs()).collect::<Vec<_>>(), 99.95).max(1e-6)
}

fn guardar(x: &[[f64; 2]], empuje: f64, tope: f64, out: &Path) -> Result<()> {
    let x = x.iter().flatten().map(|v| ((v * empuje).tanh() / empuje.tanh() * tope) as f32).collect();
    wav::escribir(out, &wav::Wav { sr: SR as u32, ch: 2, x })
}

/// Toca una melodía clásica completa, con sala.
pub fn sonar(p: &Partitura, out: &Path) -> Result<()> {
    let n = (p.total() * SR) as usize;
    let largo = n + SR as usize * 5;
    let (mut seco, mut eco) = ([vec![0.0; largo], vec![0.0; largo]], [vec![0.0; largo], vec![0.0; largo]]);
    let mut r = Azar(5);
    let mut hechas: HashMap<(&str, i64, i64), Vec<f64>> = HashMap::new();
    for g in &p.golpes {
        let k = (g.ins, g.m, (g.largo * 1000.0).round() as i64);
        if !hechas.contains_key(&k) {
            hechas.insert(k, nota(g.ins, g.m, g.largo, &mut r));
        }
        let (gan, ec) = mezcla_de(g.ins);
        let v = gan * g.v * (0.94 + 0.10 * r.uno());
        let pan = 0.5
            + match g.ins {
                "bajo" | "bombo" => 0.0,
                "shaker" => 0.30,
                _ => ((g.m - 71) as f64 / 60.0).clamp(-0.22, 0.22),
            };
        let i = (g.t * SR).round() as usize;
        for (c, lado) in [(pan * PI / 2.0).cos(), (pan * PI / 2.0).sin()].into_iter().enumerate() {
            for (j, y) in hechas[&k].iter().enumerate().take(largo.saturating_sub(i)) {
                seco[c][i + j] += y * v * lado;
                eco[c][i + j] += y * v * lado * ec;
            }
        }
    }
    // Eco de sala: una sola transformada lleva los dos lados
    let sala = (2.4 * SR) as usize;
    let nf = (largo + sala).next_power_of_two();
    let f = Fft::new(nf);
    let mut ir = || {
        let mut v = suave(&r.ruido(sala), 7);
        for (i, x) in v.iter_mut().enumerate() {
            let t = i as f64 / SR;
            *x *= (-t / 0.50).exp() * (t / 0.014).min(1.0);
        }
        let e = v.iter().map(|x| x * x).sum::<f64>().sqrt();
        v.iter_mut().for_each(|x| *x /= e);
        v
    };
    for c in 0..2 {
        // Señal en la parte real y sala en la imaginaria: el producto sale de las simetrías
        let mut re = std::mem::take(&mut eco[c]);
        let mut im = ir();
        re.resize(nf, 0.0);
        im.resize(nf, 0.0);
        f.hacer(&mut re, &mut im);
        let (mut a, mut b) = (vec![0.0; nf], vec![0.0; nf]);
        for k in 0..nf {
            let z = (nf - k) % nf;
            let (xr, xi) = (0.5 * (re[k] + re[z]), 0.5 * (im[k] - im[z]));
            let (hr, hi) = (0.5 * (im[k] + im[z]), 0.5 * (re[z] - re[k]));
            // Conjugado, para invertir con la misma transformada
            (a[k], b[k]) = (xr * hr - xi * hi, -(xr * hi + xi * hr));
        }
        f.hacer(&mut a, &mut b);
        seco[c].iter_mut().zip(&a).for_each(|(s, e)| *s += e / nf as f64);
    }
    let mut x: Vec<[f64; 2]> = (0..n).map(|i| [seco[0][i], seco[1][i]]).collect();
    apagar(&mut x, 1.2, 1.4);
    let g = 0.72 / pico(&x);
    x.iter_mut().flatten().for_each(|v| *v *= g);
    guardar(&x, 1.15, 0.93, out)
}

/// La canción tal cual, desde donde empieza el video y con el volumen parejo.
pub fn recortar(cancion: &Path, p: &Partitura, out: &Path) -> Result<()> {
    let y = wav::decodificar(cancion, SR as u32, 2, 0.0)?;
    let (de, n) = ((p.ini * SR) as usize, (p.total() * SR) as usize);
    let mut x: Vec<[f64; 2]> = y.chunks_exact(2).skip(de).take(n).map(|c| [c[0] as f64, c[1] as f64]).collect();
    x.resize(n, [0.0; 2]);
    let g = 0.80 / pico(&x);
    x.iter_mut().flatten().for_each(|v| *v *= g);
    apagar(&mut x, 1.0, 1.3);
    guardar(&x, 1.05, 0.95, out)
}

/// Segundos en que suena algo de la melodía.
pub fn segundos(texto: &str) -> Vec<f64> {
    texto.lines().filter(|l| l.starts_with('N')).filter_map(|l| l.split(' ').nth(1)?.parse().ok()).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn transformada_de_un_tono() {
        let y: Vec<f32> = (0..22050).map(|i| (2.0 * PI * 440.0 * i as f64 / FS).sin() as f32).collect();
        let s = espectro(&y, 4096, 2);
        for c in [40, 41] {
            let m = (0..s[c].len()).max_by(|a, b| s[c][*a].total_cmp(&s[c][*b])).unwrap();
            assert!((m as f64 * FS / 8192.0 - 440.0).abs() < 3.0, "{m}");
        }
    }

    #[test]
    fn melodias_completas() {
        for (k, p) in dato!("sat", "PIEZAS").as_object().unwrap() {
            let x = clasica(k);
            assert_eq!(x.etapas.len(), 7, "{k}");
            assert!(x.total() > 65.0 && x.notas.iter().all(|n| (36..100).contains(&n.1)), "{k} {}", x.total());
            assert!(gs(p, "orden").len() == 7);
        }
        let z: std::collections::HashSet<u8> = clasica("canon").notas.iter().map(|n| n.3).collect();
        assert_eq!(z.len(), 2);
    }

    #[test]
    fn percentiles_como_numpy() {
        assert_eq!(percentil(&[4.0, 1.0, 3.0, 2.0], 50.0), 2.5);
        assert_eq!(percentil(&[1.0, 2.0, 3.0], 100.0), 3.0);
    }
}
