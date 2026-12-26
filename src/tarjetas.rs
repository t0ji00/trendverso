//! Imágenes para publicar: tarjeta, historia, ficha y meme.
use crate::config::root;
use crate::draw::*;
use crate::media::ff;
use crate::util::*;
use crate::sv;
use anyhow::{Context, Result, bail};
use image::{Rgba, RgbaImage, imageops, imageops::FilterType};
use serde_json::Value;
use std::path::{Path, PathBuf};

const AMARILLO: Color = [255, 214, 10, 255];
const ROJO: Color = [230, 57, 70, 255];
const NEGRO: Color = [15, 15, 15, 255];

fn abrir(ps: &[PathBuf]) -> Result<RgbaImage> {
    let p = ps.iter().find(|p| p.exists()).context("falta la miniatura")?;
    Ok(image::ImageReader::open(p)?.with_guessed_format()?.decode()?.to_rgba8())
}

fn guardar(im: RgbaImage, out: &Path, calidad: u8) -> Result<()> {
    let mut f = std::io::BufWriter::new(std::fs::File::create(out)?);
    let rgb = image::DynamicImage::ImageRgba8(im).to_rgb8();
    Ok(image::codecs::jpeg::JpegEncoder::new_with_quality(&mut f, calidad).encode_image(&rgb)?)
}

/// Llena un recuadro sin deformar; `fy` dice qué parte del sobrante vertical queda arriba.
fn llena(im: &RgbaImage, w: u32, h: u32, fy: f64) -> RgbaImage {
    let r = (w as f64 / im.width() as f64).max(h as f64 / im.height() as f64);
    let g = imageops::resize(im, (im.width() as f64 * r) as u32 + 1, (im.height() as f64 * r) as u32 + 1, FilterType::CatmullRom);
    let y = ((g.height() - h.min(g.height())) as f64 * fy) as u32;
    imageops::crop_imm(&g, (g.width() - w.min(g.width())) / 2, y, w, h).to_image()
}

fn redondea(im: &mut RgbaImage, r: f32) {
    let (w, h) = im.dimensions();
    let mut m = blank(w, h);
    round_rect(&mut m, (0.0, 0.0, w as f32, h as f32), r, WHITE);
    for (p, q) in im.pixels_mut().zip(m.pixels()) {
        p.0[3] = q.0[3];
    }
}

/// `modo`: vacío (post de Facebook), historia, ficha o meme.
pub fn hacer(d: &Path, t: &Value, modo: &str) -> Result<PathBuf> {
    match modo {
        "ficha" => ficha(d, t),
        "meme" => meme(d, t),
        m => tarjeta(d, t, m == "historia"),
    }
}

fn no_cabe(y: f32) -> Result<PathBuf> {
    bail!("el texto no cabe (y={y}); acorta el título o los puntos")
}

fn tarjeta(d: &Path, t: &Value, hist: bool) -> Result<PathBuf> {
    let (w, h) = if hist { (1080u32, 1920u32) } else { (1080, 1350) };
    let (wf, hf) = (w as f32, h as f32);
    let (neg, med) = (Font::de("Poppins-Bold.ttf")?, Font::de("Poppins-Medium.ttf")?);
    let fondo = abrir(&[d.join("miniaturas/miniatura_facebook.png"), d.join("miniatura.png")])?;
    let mut im = blur(&llena(&fondo, w, h, 0.5), 22.0);
    for p in im.pixels_mut() {
        for c in &mut p.0[..3] {
            *c = (*c as f32 * 0.35) as u8;
        }
    }
    let mut y = if hist { 300.0 } else { 70.0 };
    neg.text(&mut im, 70.0, y, "TRENDVERSO", 34.0, AMARILLO);
    y += 70.0;
    for l in neg.lineas(&gs(t, "titulo"), 74.0, wf - 140.0) {
        neg.text_stroke(&mut im, 70.0, y, &l, 74.0, WHITE, 3.0);
        y += 90.0;
    }
    y += 30.0;
    let filas: Vec<Vec<String>> = strs(t, "puntos").iter().map(|p| med.lineas(p, 40.0, wf - 230.0)).collect();
    let alto = filas.iter().map(|f| f.len() as f32 * 54.0 + 34.0).sum::<f32>() + 40.0;
    let caja = y;
    let mut ov = blank(w, h);
    round_rect(&mut ov, (50.0, caja, wf - 100.0, alto), 36.0, [255, 255, 255, 235]);
    over(&mut im, &ov, 0, 0);
    y = caja + 34.0;
    for (i, f) in filas.iter().enumerate() {
        ellipse(&mut im, 90.0, y + 8.0, 40.0, 40.0, ROJO);
        let n = (i + 1).to_string();
        neg.text(&mut im, 110.0 - neg.width(&n, 28.0) / 2.0, y + 10.0, &n, 28.0, WHITE);
        for l in f {
            med.text(&mut im, 155.0, y, l, 40.0, [25, 25, 35, 255]);
            y += 54.0;
        }
        y += 34.0;
    }
    y = (y + 40.0).max(caja + alto + 40.0);
    for l in neg.lineas(&gs(t, "pregunta"), 46.0, wf - 140.0) {
        neg.text_stroke(&mut im, 70.0, y, &l, 46.0, AMARILLO, 2.0);
        y += 60.0;
    }
    let nota = gs(t, "nota");
    if med.width(&nota, 28.0) >= wf - 140.0 {
        bail!("nota muy larga");
    }
    med.text(&mut im, 70.0, hf - if hist { 340.0 } else { 110.0 }, &nota, 28.0, [220, 220, 220, 255]);
    if y >= hf - if hist { 360.0 } else { 120.0 } {
        return no_cabe(y);
    }
    neg.text(&mut im, 70.0, hf - if hist { 300.0 } else { 70.0 }, &usuario(), 34.0, WHITE);
    let out = d.join(if hist { "historia.jpg" } else { "post_facebook.jpg" });
    guardar(im, &out, 92)?;
    Ok(out)
}

fn usuario() -> String {
    crate::config::env_or("CHANNEL_HANDLE", "@mi_canal")
}

fn ficha(d: &Path, t: &Value) -> Result<PathBuf> {
    const TINTA: Color = [24, 24, 38, 255];
    const AMAR: Color = [255, 196, 0, 255];
    let (w, h) = (1080.0f32, 1350.0f32);
    let (neg, med) = (Font::de("Poppins-Bold.ttf")?, Font::de("Poppins-Medium.ttf")?);
    let mut im = RgbaImage::from_pixel(1080, 1350, Rgba([250, 246, 236, 255]));
    round_rect(&mut im, (0.0, 0.0, w, 120.0), 0.0, TINTA);
    neg.text(&mut im, 60.0, 38.0, "TRENDVERSO", 36.0, AMAR);
    let tw = neg.width("FICHA", 30.0);
    round_rect(&mut im, (w - 104.0 - tw, 34.0, tw + 44.0, 54.0), 27.0, AMAR);
    neg.text(&mut im, w - 82.0 - tw, 40.0, "FICHA", 30.0, TINTA);
    let m = abrir(&[d.join("miniatura.png"), d.join("miniaturas/miniatura_instagram.png")])?;
    // La franja de la miniatura donde suelen estar las caras (60 % de la altura)
    let (tw, th) = (960u32, 340u32);
    let alto = m.height() as f64 * (tw as f64 / m.width() as f64).max(th as f64 / m.height() as f64) + 1.0;
    let sobra = (alto - th as f64).max(1.0);
    let mut foto = llena(&m, tw, th, ((alto * 0.6 - th as f64 / 2.0) / sobra).clamp(0.0, 1.0));
    redondea(&mut foto, 30.0);
    over(&mut im, &foto, 60, 160);
    let mut y = 536.0;
    for l in neg.lineas(&gs(t, "titulo"), 52.0, w - 120.0) {
        neg.text(&mut im, 60.0, y, &l, 52.0, TINTA);
        y += 64.0;
    }
    y += 18.0;
    for (i, p) in strs(t, "puntos").iter().enumerate() {
        ellipse(&mut im, 60.0, y + 4.0, 40.0, 40.0, ROJO);
        let n = (i + 1).to_string();
        neg.text(&mut im, 80.0 - neg.width(&n, 26.0) / 2.0, y + 7.0, &n, 26.0, WHITE);
        for l in med.lineas(p, 33.0, w - 200.0) {
            med.text(&mut im, 122.0, y, &l, 33.0, [45, 45, 60, 255]);
            y += 45.0;
        }
        y += 18.0;
    }
    y += 10.0;
    for l in neg.lineas(&gs(t, "pregunta"), 38.0, w - 120.0) {
        neg.text(&mut im, 60.0, y, &l, 38.0, [92, 64, 200, 255]);
        y += 50.0;
    }
    if y >= h - 90.0 {
        return no_cabe(y);
    }
    round_rect(&mut im, (60.0, h - 81.0, w - 120.0, 2.0), 0.0, [220, 214, 200, 255]);
    let nota = gs(t, "nota");
    if med.width(&nota, 24.0) >= w - 400.0 {
        bail!("nota muy larga");
    }
    med.text(&mut im, 60.0, h - 62.0, &nota, 24.0, [130, 125, 115, 255]);
    let u = usuario();
    neg.text(&mut im, w - 60.0 - neg.width(&u, 28.0), h - 64.0, &u, 28.0, TINTA);
    let out = d.join("post_instagram.jpg");
    guardar(im, &out, 93)?;
    Ok(out)
}

/// Grano de película: ruido suave que solo aclara.
fn grano(im: &mut RgbaImage) {
    let mut s = 0x9E37_79B9_7F4A_7C15u64;
    let mut u = || {
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        (s >> 11) as f64 / (1u64 << 53) as f64
    };
    for p in im.pixels_mut() {
        let n = 14.0 * (-2.0 * u().max(1e-12).ln()).sqrt() * (std::f64::consts::TAU * u()).cos();
        for c in &mut p.0[..3] {
            *c = c.saturating_add(n.max(0.0) as u8);
        }
    }
}

fn meme(d: &Path, t: &Value) -> Result<PathBuf> {
    let (w, h, m) = (1080.0f32, 1350.0f32, 56.0f32);
    let (gr, bold) = (Font::de("Inter-Regular.otf")?, Font::de("Inter-Bold.otf")?);
    let vid = [d.join("video_antes_intro.mp4"), d.join("video.mp4")].into_iter().find(|v| v.exists()).context("falta video.mp4")?;
    let tiempos = read_json(&d.join("audio/timing.json")).context("falta audio/timing.json")?;
    let sc = arr(&tiempos, "scenes");
    let (escenas, segs) = (arr(t, "escenas"), arr(t, "segundos"));
    let cuadro = |i: usize| -> Result<RgbaImage> {
        let n = escenas.get(i).or(escenas.first()).and_then(num).unwrap_or(1.0) as usize;
        let t = match segs.get(i).and_then(num) {
            Some(s) => s,
            None => {
                let s = sc.get(n.clamp(1, sc.len().max(1)) - 1).context("no hay escenas")?;
                gf(s, "start") + 0.6 * (gf(s, "end") - gf(s, "start"))
            }
        };
        let dir = tempfile::tempdir()?;
        let f = dir.path().join("c.png");
        ff(&sv!["-ss", format!("{t:.2}"), "-i", ps(&vid), "-frames:v", "1", ps(&f)])?;
        let im = abrir(&[f])?;
        let k = im.width() as f64 / 1080.0;
        Ok(imageops::crop_imm(&im, 0, (330.0 * k) as u32, im.width(), (930.0 * k) as u32).to_image())
    };
    let mut im = RgbaImage::from_pixel(1080, 1350, Rgba(WHITE));
    let lg = root("marca/logos-y-banners");
    let mut av = llena(&abrir(&[lg.join("perfil.jpg"), lg.join("logo.png")])?, 118, 118, 0.33);
    redondea(&mut av, 59.0);
    over(&mut im, &av, m as i64, 48);
    bold.text(&mut im, m + 146.0, 62.0, "Trendverso", 42.0, NEGRO);
    gr.text(&mut im, m + 146.0, 116.0, &usuario(), 36.0, [83, 100, 113, 255]);
    for k in 0..3 {
        ellipse(&mut im, w - m - 92.0 + k as f32 * 32.0, 100.0, 20.0, 20.0, [207, 217, 222, 255]);
    }
    let mut y = 210.0;
    let comp = gs(t, "formato") == "comparacion";
    let texto = gs(t, "texto");
    if !texto.is_empty() {
        let (ls, s) = gr.ajusta(&texto, w - 2.0 * m, if comp { (54, 34) } else { (62, 38) }, if comp { 2 } else { 4 });
        for l in &ls {
            gr.text(&mut im, m, y, l, s, NEGRO);
            y += (s * 1.25).floor();
        }
        y += if comp { 24.0 } else { 40.0 };
    }
    if comp {
        let cw = (w - 60.0) / 2.0;
        let labs = [gs(t, "izq"), gs(t, "der")];
        let s = labs.iter().map(|l| gr.ajusta(l, cw - 70.0, (56, 34), 4).1).fold(f32::MAX, f32::min);
        let fs = labs.map(|l| gr.lineas(&l, s, cw - 70.0));
        let lh = (s * 1.22).floor();
        let alto = fs.iter().map(Vec::len).max().unwrap_or(1) as f32 * lh;
        for (i, ls) in fs.iter().enumerate() {
            let cx = 30.0 + i as f32 * cw + cw / 2.0;
            let ty = y + (alto - lh * ls.len() as f32) / 2.0;
            for (j, l) in ls.iter().enumerate() {
                gr.text(&mut im, cx - gr.width(l, s) / 2.0, ty + j as f32 * lh, l, s, NEGRO);
            }
        }
        let sd = (s * 1.1).floor();
        gr.text(&mut im, w / 2.0 - gr.width("//", sd) / 2.0, y + alto / 2.0 - s * 0.6, "//", sd, NEGRO);
        y += alto + 46.0;
        for i in 0..2 {
            let mut c = llena(&cuadro(i)?, cw as u32, (h - y - 50.0) as u32, 0.33);
            grano(&mut c);
            over(&mut im, &c, 30 + i as i64 * cw as i64, y as i64);
        }
    } else {
        let mut c = cuadro(0)?;
        let z = num(&t["zoom"]).unwrap_or(1.0);
        if z > 1.0 {
            let (cw, ch) = (c.width() as f64 / z, c.height() as f64 / z);
            let y0 = (c.height() as f64 - ch) * num(&t["foco_y"]).unwrap_or(0.35);
            c = imageops::crop_imm(&c, ((c.width() as f64 - cw) / 2.0) as u32, y0 as u32, cw as u32, ch as u32).to_image();
        }
        let mut c = llena(&c, (w - 2.0 * m) as u32, (h - y - 56.0) as u32, 0.33);
        grano(&mut c);
        redondea(&mut c, 34.0);
        over(&mut im, &c, m as i64, y as i64);
    }
    let out = d.join(fname(Path::new(&gsd(t, "salida", "post_facebook.jpg"))));
    guardar(im, &out, 92)?;
    Ok(out)
}

/// `trendverso tarjeta CARPETA DATOS.json [historia|ficha|meme]`
pub fn main(a: &[String]) -> Result<()> {
    let (Some(d), Some(f)) = (a.first(), a.get(1)) else { bail!("Uso: trendverso tarjeta CARPETA DATOS.json [historia|ficha|meme]") };
    let t = read_json(Path::new(f)).context("no pude leer los datos")?;
    println!("{}", ps(&hacer(Path::new(d), &t, a.get(2).map_or("", String::as_str))?));
    Ok(())
}
