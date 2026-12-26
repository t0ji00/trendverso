//! Dibujo de tarjetas y textos: figuras y letras suaves sobre imágenes RGBA.
use crate::config::ROOT;
use anyhow::{Result, anyhow};
use image::{Rgba, RgbaImage, imageops};
use rustybuzz::ttf_parser::{GlyphId, OutlineBuilder};
use rustybuzz::{Face, UnicodeBuffer};
use std::path::PathBuf;
use tiny_skia::{FillRule, LineCap, LineJoin, Mask, Path, PathBuilder, Rect, Stroke, Transform};

pub type Color = [u8; 4];
pub const WHITE: Color = [255, 255, 255, 255];

// --- Figuras ------------------------------------------------------------------

/// Pone el color según la cobertura, mezclando también la transparencia.
/// Donde cubre del todo, reemplaza lo que había (no se suma encima).
fn paint(img: &mut RgbaImage, mask: &Mask, c: Color) {
    for (p, m) in img.pixels_mut().zip(mask.data()) {
        if *m == 0 {
            continue;
        }
        if *m == 255 {
            p.0 = c;
            continue;
        }
        let k = *m as f32 / 255.0;
        let (a0, a1) = (p.0[3] as f32 * (1.0 - k), c[3] as f32 * k);
        let a = a0 + a1;
        if a <= 0.0 {
            continue;
        }
        for i in 0..3 {
            p.0[i] = ((p.0[i] as f32 * a0 + c[i] as f32 * a1) / a).round() as u8;
        }
        p.0[3] = a.round() as u8;
    }
}

pub fn fill(img: &mut RgbaImage, path: &Path, rule: FillRule, c: Color) {
    if let Some(mut m) = Mask::new(img.width(), img.height()) {
        m.fill_path(path, rule, true, Transform::identity());
        paint(img, &m, c);
    }
}

fn stroke_path(path: &Path, width: f32) -> Option<Path> {
    path.stroke(&Stroke { width, line_join: LineJoin::Round, line_cap: LineCap::Round, ..Default::default() }, 1.0)
}

pub fn stroke(img: &mut RgbaImage, path: &Path, width: f32, c: Color) {
    if let Some(p) = stroke_path(path, width) {
        fill(img, &p, FillRule::Winding, c);
    }
}

fn push_round_rect(b: &mut PathBuilder, x: f32, y: f32, w: f32, h: f32, r: f32) {
    let r = r.min(w / 2.0).min(h / 2.0).max(0.0);
    let k = r * 0.447_715_2; // distancia del punto de control a la esquina
    b.move_to(x + r, y);
    b.line_to(x + w - r, y);
    b.cubic_to(x + w - k, y, x + w, y + k, x + w, y + r);
    b.line_to(x + w, y + h - r);
    b.cubic_to(x + w, y + h - k, x + w - k, y + h, x + w - r, y + h);
    b.line_to(x + r, y + h);
    b.cubic_to(x + k, y + h, x, y + h - k, x, y + h - r);
    b.line_to(x, y + r);
    b.cubic_to(x, y + k, x + k, y, x + r, y);
    b.close();
}

/// Rectángulo redondeado (x, y, ancho, alto).
pub fn round_rect(img: &mut RgbaImage, r: (f32, f32, f32, f32), radius: f32, c: Color) {
    let mut b = PathBuilder::new();
    push_round_rect(&mut b, r.0, r.1, r.2, r.3, radius);
    if let Some(p) = b.finish() {
        fill(img, &p, FillRule::Winding, c);
    }
}

pub fn ellipse(img: &mut RgbaImage, x: f32, y: f32, w: f32, h: f32, c: Color) {
    if let Some(p) = Rect::from_xywh(x, y, w, h).and_then(PathBuilder::from_oval) {
        fill(img, &p, FillRule::Winding, c);
    }
}

pub fn blur(img: &RgbaImage, sigma: f32) -> RgbaImage {
    imageops::blur(img, sigma)
}

pub fn over(base: &mut RgbaImage, top: &RgbaImage, x: i64, y: i64) {
    imageops::overlay(base, top, x, y);
}

pub fn blank(w: u32, h: u32) -> RgbaImage {
    RgbaImage::from_pixel(w.max(1), h.max(1), Rgba([0; 4]))
}

// --- Letras -------------------------------------------------------------------

pub struct Font {
    face: Face<'static>,
}

struct Pen<'a> {
    b: &'a mut PathBuilder,
    x: f32,
    y: f32,
    k: f32,
}

impl OutlineBuilder for Pen<'_> {
    fn move_to(&mut self, x: f32, y: f32) {
        self.b.move_to(self.x + x * self.k, self.y - y * self.k);
    }
    fn line_to(&mut self, x: f32, y: f32) {
        self.b.line_to(self.x + x * self.k, self.y - y * self.k);
    }
    fn quad_to(&mut self, a: f32, b: f32, x: f32, y: f32) {
        let (ox, oy, k) = (self.x, self.y, self.k);
        self.b.quad_to(ox + a * k, oy - b * k, ox + x * k, oy - y * k);
    }
    fn curve_to(&mut self, a: f32, b: f32, c: f32, d: f32, x: f32, y: f32) {
        let (ox, oy, k) = (self.x, self.y, self.k);
        self.b.cubic_to(ox + a * k, oy - b * k, ox + c * k, oy - d * k, ox + x * k, oy - y * k);
    }
    fn close(&mut self) {
        self.b.close();
    }
}

impl Font {
    /// La primera fuente que exista. Se leen una vez y quedan en memoria.
    fn first(files: Vec<PathBuf>) -> Result<Font> {
        use std::collections::HashMap;
        use std::sync::{LazyLock, Mutex};
        static CACHE: LazyLock<Mutex<HashMap<PathBuf, &'static [u8]>>> = LazyLock::new(Default::default);
        let mut cache = CACHE.lock().unwrap_or_else(|e| e.into_inner());
        for f in files {
            let data = match cache.get(&f) {
                Some(d) => *d,
                None => {
                    let Ok(d) = std::fs::read(&f) else { continue };
                    let d: &'static [u8] = Box::leak(d.into_boxed_slice());
                    cache.insert(f, d);
                    d
                }
            };
            if let Some(face) = Face::from_slice(data, 0) {
                return Ok(Font { face });
            }
        }
        Err(anyhow!("No hay ninguna fuente disponible"))
    }

    /// Fuente de marca/fuentes; si falta, una del sistema.
    pub fn de(archivo: &str) -> Result<Font> {
        Self::first(vec![
            ROOT.join("marca/fuentes").join(archivo),
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf".into(),
            "/System/Library/Fonts/Helvetica.ttc".into(),
        ])
    }

    fn k(&self, size: f32) -> f32 {
        size / self.face.units_per_em() as f32
    }

    /// Altura sobre y bajo la línea base.
    pub fn metrics(&self, size: f32) -> (f32, f32) {
        let k = self.k(size);
        ((self.face.ascender() as f32 * k).ceil(), (-(self.face.descender() as f32) * k).ceil())
    }

    fn layout(&self, text: &str, size: f32) -> (Vec<(GlyphId, f32, f32)>, f32) {
        let k = self.k(size);
        let mut buf = UnicodeBuffer::new();
        buf.push_str(text);
        buf.guess_segment_properties();
        let g = rustybuzz::shape(&self.face, &[], buf);
        let mut x = 0.0;
        let mut out = vec![];
        for (i, p) in g.glyph_infos().iter().zip(g.glyph_positions()) {
            out.push((GlyphId(i.glyph_id as u16), x + p.x_offset as f32 * k, p.y_offset as f32 * k));
            x += p.x_advance as f32 * k;
        }
        (out, x)
    }

    pub fn width(&self, text: &str, size: f32) -> f32 {
        self.layout(text, size).1
    }

    /// Contorno del texto; `y` es el borde superior de la línea.
    fn path(&self, text: &str, size: f32, x: f32, y: f32) -> Option<Path> {
        let base = y + self.metrics(size).0;
        let mut b = PathBuilder::new();
        for (id, gx, gy) in self.layout(text, size).0 {
            self.face.outline_glyph(id, &mut Pen { b: &mut b, x: x + gx, y: base - gy, k: self.k(size) });
        }
        b.finish()
    }

    pub fn text(&self, img: &mut RgbaImage, x: f32, y: f32, text: &str, size: f32, c: Color) {
        if let Some(p) = self.path(text, size, x, y) {
            fill(img, &p, FillRule::Winding, c);
        }
    }

    /// Texto con borde negro alrededor.
    pub fn text_stroke(&self, img: &mut RgbaImage, x: f32, y: f32, text: &str, size: f32, c: Color, border: f32) {
        if let Some(p) = self.path(text, size, x, y) {
            stroke(img, &p, border * 2.0, [0, 0, 0, 255]);
            fill(img, &p, FillRule::Winding, [0, 0, 0, 255]);
            fill(img, &p, FillRule::Winding, c);
        }
    }

    /// Parte el texto en líneas que caben en `max`.
    pub fn lineas(&self, texto: &str, size: f32, max: f32) -> Vec<String> {
        let (mut o, mut l) = (vec![], String::new());
        for w in texto.split_whitespace() {
            let t = if l.is_empty() { w.to_string() } else { format!("{l} {w}") };
            if !l.is_empty() && self.width(&t, size) > max {
                o.push(std::mem::replace(&mut l, w.into()));
            } else {
                l = t;
            }
        }
        o.push(l);
        o
    }

    /// El tamaño más grande con el que cabe en `max_l` líneas.
    pub fn ajusta(&self, texto: &str, max: f32, tam: (i32, i32), max_l: usize) -> (Vec<String>, f32) {
        let mut s = tam.0;
        loop {
            let l = self.lineas(texto, s as f32, max);
            if s - 2 < tam.1 || (l.len() <= max_l && l.iter().all(|x| self.width(x, s as f32) <= max)) {
                return (l, s as f32);
            }
            s -= 2;
        }
    }
}
