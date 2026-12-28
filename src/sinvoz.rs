//! Videos sin narrador, para Cine, Finanzas y Comics (el autor, 27 dic 2026): la historia va en frases cortas en pantalla, con música y efectos al compás.
//! El tema de la cola empieza con «[YOUTUBE] SIN NARRADOR:» (o FACEBOOK, o INSTAGRAM); cada marca pone sus reglas. Las escenas las escribe y las dibuja el mismo motor 3D de los narrados.
use crate::animacion::{KIT, Kit, npx_remotion};
use crate::config::*;
use crate::ia::Pedido;
use crate::media::{duration, ff};
use crate::medida::{self, etapa};
use crate::modelos::{Ctx, Story};
use crate::procesos::abrir_studio;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{crew, dato, equipo, http, log, partes, re, sv, tx, video3d};
use anyhow::{Context, Result, bail};
use chrono::Local;
use serde_json::{Value, json};
use sha1::{Digest, Sha1};
use std::path::{Path, PathBuf};

const Q: &str = "sinvoz";
/// Lo que queda después del último compás, para que la música y la imagen se apaguen.
const COLA: f64 = 0.75;
const MINIMO: f64 = 60.5;
const MAXIMO: f64 = 69.0;
const LETRAS: usize = 24;

/// ¿Este tema de la cola es un video sin narrador?
pub fn es(tema: &str) -> bool {
    tema.lines().next().unwrap_or_default().contains("SIN NARRADOR:")
}

/// La red del tema: decide las reglas de la marca y dónde se publica.
fn red_de(tema: &str) -> &'static str {
    let l = tema.lines().next().unwrap_or_default();
    ["facebook", "instagram"].into_iter().find(|r| l.contains(&format!("[{}]", r.to_uppercase()))).unwrap_or("youtube")
}

/// Lo que se le pide al guionista, sin las líneas que solo sirven a los narrados.
fn pedido(tema: &str) -> String {
    let t = tema.split_once("SIN NARRADOR:").map_or(tema, |x| x.1);
    t.lines().filter(|l| !["VOZ:", "ANIMACIÓN:"].iter().any(|p| l.starts_with(p))).collect::<Vec<_>>().join("\n").trim().to_string()
}

/// Las reglas de la marca, adaptadas a un video que solo se lee.
fn marca(red: &str) -> String {
    match red {
        "facebook" => tx!("sinvoz.marca.facebook"; crate::ideas::plantilla(red)),
        "instagram" => tx!("sinvoz.marca.instagram"; crate::ideas::plantilla(red)),
        _ => tx!("sinvoz.marca.youtube").to_string(),
    }
}

fn estado() -> PathBuf {
    logs().join("sinvoz")
}

// --- Música -----------------------------------------------------------------------

#[derive(Clone)]
struct Musica {
    clave: String,
    archivo: PathBuf,
    /// Segundos de un compás de 4 pulsos.
    compas: f64,
    fase: f64,
    ficha: Value,
}

impl Musica {
    fn de(v: &Value) -> Self {
        Musica {
            clave: gs(v, "clave"),
            archivo: root("musica").join(gs(v, "archivo")),
            compas: 240.0 / gf(v, "bpm"),
            fase: gf(v, "fase"),
            ficha: v.clone(),
        }
    }
    fn pulso(&self) -> f64 {
        self.compas / 4.0
    }
    /// Compases que caben entre el mínimo y el máximo del video.
    fn rango(&self) -> (i64, i64) {
        (((MINIMO - COLA) / self.compas).ceil() as i64, ((MAXIMO - COLA) / self.compas).floor() as i64)
    }
}

/// Las canciones medidas a mano y las de `musica/sin-narrador`, que trae su ficha en pistas.json.
fn musicas() -> Vec<Musica> {
    dato!("sinvoz", "MUSICA").as_array().unwrap().iter().map(Musica::de).chain(pistas()).filter(|m| m.archivo.is_file()).collect()
}

fn pistas() -> Vec<Musica> {
    let d = root("musica/sin-narrador");
    let v = read_json(&d.join("pistas.json")).unwrap_or_default();
    let l = v.as_array().cloned().unwrap_or_else(|| arr(&v, "pistas").to_vec());
    l.iter().filter_map(|x| {
        let f = d.join(fname(Path::new(&gsd(x, "archivo", &gs(x, "file")))));
        pista(&f, x).map_err(|e| log!(Q, "Música {}: {}", fname(&f), cut(&e.to_string(), 160))).ok()
    }).collect()
}

/// Mide la canción una sola vez; el resultado queda en logs/sinvoz/musica.
fn pista(f: &Path, x: &Value) -> Result<Musica> {
    let clave = crate::sat::clave(&stem(f));
    let guardado = estado().join("musica").join(format!("{clave}.json"));
    let tramos = |v: &[(i64, i64)]| json!(v.iter().map(|(a, b)| json!([a, b])).collect::<Vec<_>>());
    let ficha = match read_json(&guardado).filter(|_| mtime(&guardado) > mtime(f)) {
        Some(v) => v,
        None => {
            let c = crate::compases::medir(f, num(&x["bpm"]))?;
            let v = json!({"bpm": c.bpm, "fase": c.fase, "quieto": tramos(&c.quieto), "fuerte": tramos(&c.fuerte)});
            std::fs::create_dir_all(guardado.parent().unwrap())?;
            write_json(&guardado, &v)?;
            v
        }
    };
    let tonos = if x["tono"].is_array() { strs(x, "tono") } else { vec![gs(x, "tono")] };
    let tonos: Vec<&str> = tonos.iter().map(|t| if t.starts_with("personaje") { "personaje" } else { t.as_str() }).collect();
    let mut v = ficha;
    v["clave"] = json!(clave);
    v["suena"] = json!(gsd(x, "suena", &gsd(x, "descripcion", &stem(f))));
    v["tonos"] = json!(tonos);
    (v["voz"], v["letra"]) = (json!(gb(x, "voz")), json!(gs(x, "letra")));
    let mut m = Musica::de(&v);
    m.archivo = f.to_path_buf();
    Ok(m)
}

/// Las que se le ofrecen al guionista: las hechas para este formato que no sonaron en los últimos videos. Las demás son la reserva.
fn libres() -> Vec<Musica> {
    let usadas: Vec<String> = ls(&root("output")).iter().rev().filter_map(|d| read_json(&d.join("sinvoz.json"))).take(8).map(|p| gs(&p, "musica")).collect();
    let nuevas = |v: Vec<Musica>| -> Vec<Musica> { v.into_iter().filter(|m| !usadas.contains(&m.clave)).collect() };
    [nuevas(pistas()), nuevas(musicas())].into_iter().find(|v| cubre(v)).unwrap_or_else(musicas)
}

/// ¿Hay al menos una canción para cada tono?
fn cubre(v: &[Musica]) -> bool {
    ["deporte", "personaje", "crimen", "terror"].iter().all(|t| v.iter().any(|m| strs(&m.ficha, "tonos").iter().any(|x| x == t)))
}

/// `trendverso ritmo canción.mp3 [bpm]`: muestra dónde caen los compases.
pub fn main_ritmo(a: &[String]) -> Result<()> {
    let c = crate::compases::medir(Path::new(a.first().context("Falta la canción")?), a.get(1).and_then(|b| b.parse().ok()))?;
    println!("{} bpm, fase {}, tranquilo {:?}, fuerte {:?}", c.bpm, c.fase, c.quieto, c.fuerte);
    Ok(())
}

/// De qué compases de la canción sale cada tramo: (compás del video, compás de la canción, cuántos).
/// Cada vez que la historia cambia de tensión, la canción entra en el comienzo de una parte de ese tipo.
fn cortes(m: &Musica, tomas: &[Value]) -> Vec<(i64, i64, i64)> {
    let partes = |k: &str| -> Vec<(i64, i64)> { arr(&m.ficha, k).iter().map(|x| (x[0].as_i64().unwrap(), x[1].as_i64().unwrap())).collect() };
    let mut bloques: Vec<(String, i64, i64)> = vec![];
    let mut b = 0;
    for t in tomas {
        let (k, n) = (gs(t, "musica"), gi(t, "compases"));
        match bloques.last_mut() {
            Some(x) if x.0 == k => x.2 += n,
            _ => bloques.push((k, b, n)),
        }
        b += n;
    }
    let mut van = std::collections::HashMap::new();
    let mut o = vec![];
    for (k, mut b, mut n) in bloques {
        let p = partes(&k);
        if p.is_empty() {
            continue; // silencio
        }
        while n > 0 {
            let i: &mut usize = van.entry(k.clone()).or_default();
            let (a, z) = p[*i % p.len()];
            *i += 1;
            let c = n.min(z - a);
            o.push((b, a, c));
            (b, n) = (b + c, n - c);
        }
    }
    o
}

// --- El plan ----------------------------------------------------------------------

/// Una toma con sus segundos.
struct Toma {
    nombre: String,
    t0: f64,
    t1: f64,
}

fn tiempos(m: &Musica, tomas: &[Value]) -> Vec<Toma> {
    let mut b = 0;
    tomas
        .iter()
        .enumerate()
        .map(|(i, t)| {
            let a = b;
            b += gi(t, "compases");
            Toma { nombre: format!("T{:02}", i + 1), t0: a as f64 * m.compas, t1: b as f64 * m.compas }
        })
        .collect()
}

/// Las frases con sus segundos. Una toma sin frase deja en pantalla la anterior.
fn frases(m: &Musica, tomas: &[Value]) -> Vec<Value> {
    let mut o: Vec<Value> = vec![];
    for (x, t) in tiempos(m, tomas).iter().zip(tomas) {
        let l: Vec<Value> = arr(t, "frase")
            .iter()
            .map(|l| {
                let c = gs(l, "color");
                let mut v = json!({"t": round(x.t0 + gf(l, "pulso") * m.pulso() + 0.02, 3), "w": gs(l, "texto").trim().to_uppercase()});
                if c != "blanco" {
                    v["c"] = json!(c);
                }
                v
            })
            .collect();
        match o.last_mut() {
            Some(u) if l.is_empty() => u["t1"] = json!(round(x.t1, 3)),
            _ => o.push(json!({"t0": round(x.t0, 3), "t1": round(x.t1, 3), "l": l})),
        }
    }
    o
}

/// Qué no cumple el guion, con palabras que el guionista pueda usar para corregirlo.
fn fallos(p: &Value) -> Vec<String> {
    let Some(m) = musicas().into_iter().find(|m| m.clave == gs(p, "musica")) else {
        return vec!["esa música no está en la lista".into()];
    };
    fallos_con(p, &m)
}

fn fallos_con(p: &Value, m: &Musica) -> Vec<String> {
    let t = arr(p, "tomas");
    let mut o = vec![];
    let (total, (lo, hi)) = (t.iter().map(|t| gi(t, "compases")).sum::<i64>(), m.rango());
    if !(lo..=hi).contains(&total) {
        o.push(format!("las tomas suman {total} compases y con la música «{}» tienen que sumar entre {lo} y {hi}", m.clave));
    }
    if !(13..=26).contains(&t.len()) {
        o.push(format!("hay {} tomas y tienen que ser entre 13 y 26", t.len()));
    }
    if t.first().is_none_or(|t| arr(t, "frase").is_empty()) {
        o.push("la primera toma necesita una frase".into());
    }
    let con = t.iter().filter(|t| !arr(t, "frase").is_empty()).count();
    if !(13..=22).contains(&con) {
        o.push(format!("hay {con} frases y tienen que ser entre 15 y 20"));
    }
    if t.iter().filter(|t| gs(t, "musica") == "silencio").map(|t| gi(t, "compases")).sum::<i64>() > 1 {
        o.push("solo puede haber un compás de «silencio» en todo el video".into());
    }
    for (i, x) in t.iter().enumerate() {
        let c = gi(x, "compases");
        let pulsos = c as f64 * 4.0;
        if !(1..=4).contains(&c) {
            o.push(format!("la toma {i} dura {c} compases: tienen que ser de 1 a 4"));
        }
        let l = arr(x, "frase");
        if l.len() > 3 {
            o.push(format!("la frase de la toma {i} tiene {} líneas: máximo 3", l.len()));
        }
        for y in l {
            let w = gs(y, "texto");
            if w.trim().is_empty() || w.trim().chars().count() > LETRAS {
                o.push(format!("la línea «{w}» de la toma {i} tiene que tener de 1 a 22 letras"));
            }
            // La última línea necesita tiempo para leerse, contando las tomas siguientes que la dejan puesta
            let sigue: i64 = t[i + 1..].iter().take_while(|t| arr(t, "frase").is_empty()).map(|t| gi(t, "compases")).sum();
            let queda = (pulsos + sigue as f64 * 4.0 - gf(y, "pulso")) * m.pulso();
            if gf(y, "pulso") < 0.0 || queda < 0.85 {
                o.push(format!("la línea «{w}» de la toma {i} entra en el pulso {} y no da tiempo de leerla", gf(y, "pulso")));
            }
        }
        if l.windows(2).any(|w| gf(&w[1], "pulso") < gf(&w[0], "pulso")) {
            o.push(format!("las líneas de la toma {i} no van en orden"));
        }
        for y in arr(x, "sonidos") {
            if !(0.0..pulsos).contains(&gf(y, "pulso")) {
                o.push(format!("un efecto de la toma {i} cae en el pulso {} y la toma tiene {pulsos}", gf(y, "pulso")));
            }
        }
    }
    let nuevos = t.iter().flat_map(|t| arr(t, "sonidos")).filter(|x| biblioteca(&gs(x, "nombre")).is_empty()).count();
    if nuevos > 12 {
        o.push(format!("pide {nuevos} efectos nuevos y el máximo es 10"));
    }
    o
}

// --- Guion ------------------------------------------------------------------------

fn hechas() -> Vec<String> {
    ls(&root("output")).iter().filter(|d| d.join("sinvoz.json").exists()).filter_map(|d| read_json(&d.join("sinvoz.json"))).map(|p| gs(&p, "tema")).collect()
}

fn sensible(tema: &str) -> bool {
    re!(r"(?i)crim|asesin|terror|de miedo|desapar|secuestr|polic|detective|embruj|leyenda|misteri").is_match(tema)
}

fn escribir(s: &Settings, red: &str, tema: &str) -> Result<Value> {
    let mut s = s.clone();
    s.claude_code_timeout = s.claude_code_timeout.max(1500);
    let mus: Vec<String> = libres()
        .iter()
        .map(|m| {
            let (lo, hi) = m.rango();
            let canta = match (gb(&m.ficha, "voz"), gs(&m.ficha, "letra")) {
                (true, l) if l.is_empty() => " Lleva voces cantadas.".to_string(),
                (true, l) => format!(" Lleva voces cantadas; se oye: «{}».", cut(&l, 260)),
                _ => String::new(),
            };
            format!("- {}: {}. Tonos: {}. Un compás dura {:.2} s; entre {lo} y {hi} compases.{canta}", m.clave, gs(&m.ficha, "suena"), strs(&m.ficha, "tonos").join(", "), m.compas)
        })
        .collect();
    if mus.is_empty() {
        bail!("no está la música de los videos sin narrador (musica/)");
    }
    let sys = format!("{}\n{}\n{}", tx!("sinvoz.guion.system"), marca(red), tx!("sinvoz.sensible"));
    let ya = hechas();
    let p = tx!("sinvoz.guion.prompt"; crew::hoy(), tema, mus.join("\n"), NOMBRES.join(", "), if ya.is_empty() { "ninguna".into() } else { ya.join("; ") }, crew::ordenes(&["Guionista"]));
    let esq = dato!("sinvoz", "GUION_SCHEMA");
    let pedir = |p: &str| Pedido::new("guionista", &sys, p, esq).effort("medium").model(&s.model_writer).tools("WebSearch,WebFetch").max_tokens(32000).json(&s);
    let mut g = pedir(&p)?;
    for _ in 0..3 {
        let f = fallos(&g);
        if f.is_empty() {
            return Ok(g);
        }
        log!(Q, "Guion sin narrador: hay que corregir → {}", cut(&f.join("; "), 300));
        g = pedir(&tx!("sinvoz.corregir"; f.join("\n- "), dumps(&g)))?;
    }
    let f = fallos(&g);
    if !f.is_empty() {
        bail!("el guion sin narrador sigue con fallos: {}", cut(&f.join("; "), 300));
    }
    Ok(g)
}

/// Comprueba los hechos y las frases. Devuelve la revisión; `sirve` en falso obliga a escribir otra historia.
fn corregir(s: &Settings, red: &str, g: &mut Value) -> Result<Value> {
    let mut s = s.clone();
    s.claude_code_timeout = s.claude_code_timeout.max(1500);
    let l: Vec<Value> = arr(g, "tomas")
        .iter()
        .enumerate()
        .map(|(i, t)| json!({"toma": i, "lineas": arr(t, "frase").iter().map(|x| gs(x, "texto")).collect::<Vec<_>>(), "dibujo": gs(t, "accion")}))
        .collect();
    let p = dumps_in(
        &json!({"hoy": crew::hoy(), "titulo": g["titulo"], "portada": g["portada"], "publicacion": g["caption"], "aviso": g["aviso"], "tono": g["tono"], "hechos": g["hechos"], "tomas": l}),
        1,
    );
    let sys = tx!("sinvoz.revision.system"; tx!("sinvoz.sensible"), marca(red));
    let r = Pedido::new("revisor_guion", &sys, &p, dato!("sinvoz", "REVISION_SCHEMA")).effort("medium").model(&env_or("MODEL_REVISOR", "opus")).tools("WebSearch,WebFetch").json(&s)?;
    aplicar(g, arr(&r, "cambios"));
    Ok(r)
}

fn aplicar(g: &mut Value, cambios: &[Value]) {
    for c in cambios {
        let (t, l, x) = (gi(c, "toma"), gi(c, "linea"), gs(c, "texto").trim().to_string());
        if x.is_empty() {
            continue;
        }
        let k = match t {
            -1 => "titulo",
            -2 => "portada",
            -3 => "caption",
            _ => "",
        };
        if !k.is_empty() {
            g[k] = json!(x);
            continue;
        }
        let antes = g.clone();
        let Some(y) = usize::try_from(t).ok().and_then(|t| g["tomas"].get_mut(t)).and_then(|y| y["frase"].get_mut(l.max(0) as usize)) else { continue };
        if x.chars().count() <= LETRAS {
            log!(Q, "Corrector: «{}» → «{x}» ({})", gs(y, "texto"), cut(&gs(c, "por_que"), 100));
            y["texto"] = json!(x);
        } else {
            log!(Q, "Corrector: «{x}» no cabe; dejo «{}».", gs(&arr(&arr(&antes, "tomas")[t as usize], "frase")[l.max(0) as usize], "texto"));
        }
    }
}

/// La historia en el formato que usan las descripciones, la portada y las revisiones.
fn historia(g: &Value) -> Result<Story> {
    let mut esc = vec![];
    for (i, t) in arr(g, "tomas").iter().enumerate() {
        let x: Vec<String> = arr(t, "frase").iter().map(|l| gs(l, "texto")).collect();
        if !x.is_empty() {
            esc.push(json!({"index": i + 1, "visual_prompt": format!("{} — {}", gs(t, "lugar"), gs(t, "accion")), "on_screen_text": x.join(" "),
                            "lines": [{"speaker": "Pantalla", "text": x.join(" ")}]}));
        }
    }
    let per: Vec<Value> = arr(g, "personajes").iter().map(|p| json!({"name": p["nombre"], "description": p["aspecto"], "voice_style": ""})).collect();
    let gancho = esc.first().map(|e| gs(e, "on_screen_text")).unwrap_or_default();
    Story::from_value(&json!({
        "title": g["titulo"], "hook": gancho, "synopsis": g["sinopsis"], "art_style": "palitos 3D", "characters": per, "scenes": esc,
        "caption": g["caption"], "hashtags": g["hashtags"], "topic": g["tema"], "format": "historia",
    }))
}

// --- Sonido -----------------------------------------------------------------------

const NOMBRES: [&str; 13] = ["boom", "cash", "click", "ding", "glitch", "impact", "pop", "riser", "scratch", "shimmer", "swipe", "tick", "whoosh"];

/// Las versiones de un efecto de la biblioteca.
fn biblioteca(nombre: &str) -> Vec<PathBuf> {
    if !NOMBRES.contains(&nombre) {
        return vec![];
    }
    let mut v: Vec<PathBuf> = ls(&root("marca/eleven/sfx")).into_iter().filter(|p| ext(p) == "mp3" && stem(p).starts_with(&format!("{nombre}_"))).collect();
    v.sort();
    v
}

/// Un efecto a la medida. Los que ya se crearon se guardan y no se vuelven a pagar.
fn nuevo(describe: &str, segundos: f64) -> Result<PathBuf> {
    let d = estado().join("efectos");
    std::fs::create_dir_all(&d)?;
    let seg = segundos.clamp(1.0, 5.0);
    let id: String = Sha1::digest(format!("{}|{seg:.1}", describe.trim().to_lowercase()).as_bytes()).iter().take(8).map(|b| format!("{b:02x}")).collect();
    let f = d.join(format!("{id}.mp3"));
    if f.is_file() {
        return Ok(f);
    }
    let k = env("ELEVENLABS_API_KEY");
    if k.is_empty() {
        bail!("falta la clave de los efectos");
    }
    let b = json!({"text": format!("{}, close, clean, no music", describe.trim()), "duration_seconds": seg, "prompt_influence": 0.5});
    let r = http::post_json("https://api.elevenlabs.io/v1/sound-generation", &[("xi-api-key", k.as_str())], &b, 200)?;
    if !r.ok() {
        bail!("{}: {}", r.code, cut(&r.text(), 160));
    }
    write_atomic(&f, &r.body)?;
    Ok(f)
}

struct Efecto {
    archivo: PathBuf,
    t: f64,
    db: f64,
    dura: Option<f64>,
}

/// Efectos de cada cambio de toma, de cada frase y los que pide la historia.
fn efectos(m: &Musica, tomas: &[Value]) -> (Vec<Efecto>, Vec<Value>) {
    let (mut o, mut notas, mut turno) = (vec![], vec![], 0usize);
    let mut pon = |o: &mut Vec<Efecto>, n: &str, t: f64, db: f64| {
        let v = biblioteca(n);
        if !v.is_empty() {
            turno += 1;
            o.push(Efecto { archivo: v[turno % v.len()].clone(), t: t.max(0.0), db, dura: None });
        }
    };
    let mut antes = String::new();
    for (x, t) in tiempos(m, tomas).iter().zip(tomas) {
        let k = gs(t, "musica");
        if k == "fuerte" && antes != "fuerte" {
            pon(&mut o, "impact", x.t0, -4.0);
            if x.t0 > 2.0 {
                pon(&mut o, "riser", x.t0 - 1.6, -10.0);
            }
        } else if x.t0 > 0.0 {
            pon(&mut o, "whoosh", x.t0 - 0.18, -10.0);
        }
        antes = k;
        for l in arr(t, "frase") {
            pon(&mut o, "pop", x.t0 + gf(l, "pulso") * m.pulso(), -13.0);
        }
        for y in arr(t, "sonidos") {
            let (n, q) = (gs(y, "nombre"), x.t0 + gf(y, "pulso") * m.pulso());
            let d = gsd(y, "describe", &n);
            notas.push(json!({"t": round(q, 2), "tipo": if biblioteca(&n).is_empty() { d.clone() } else { n.clone() }}));
            if !biblioteca(&n).is_empty() {
                pon(&mut o, &n, q, -7.0);
                continue;
            }
            match nuevo(&d, gf(y, "segundos")) {
                Ok(f) => {
                    // Los efectos creados llegan con volúmenes muy distintos: se igualan antes de mezclar
                    let e = crate::media::ff_info(&sv!["-i", ps(&f), "-af", "volumedetect", "-vn", "-f", "null", "-"]);
                    let medio = crate::media::medidas(&e, "mean_volume").first().copied().unwrap_or(-20.0);
                    o.push(Efecto { archivo: f, t: q, db: (-25.0 - medio).clamp(-16.0, 12.0), dura: Some(gf(y, "segundos").clamp(1.0, 5.0)) });
                }
                Err(e) => log!(Q, "Efecto «{}»: no salió ({})", cut(&d, 60), cut(&e.to_string(), 120)),
            }
        }
    }
    (o, notas)
}

fn mezclar(m: &Musica, tomas: &[Value], ef: &[Efecto], total: f64, out: &Path) -> Result<()> {
    let (mut ent, mut fl, mut mx) = (vec![], vec![], String::new());
    let c = cortes(m, tomas);
    for (i, (v, a, n)) in c.iter().enumerate() {
        let (de, dura) = ((m.fase + *a as f64 * m.compas).max(0.0), *n as f64 * m.compas);
        ent.extend(sv!["-ss", format!("{de:.4}"), "-t", format!("{:.4}", dura + 0.03), "-i", ps(&m.archivo)]);
        // La última parte se apaga con la imagen; las demás se cortan justo en el compás
        let fin = if i + 1 == c.len() { (dura - 1.2, 1.2) } else { (dura - 0.01, 0.035) };
        fl.push(format!(
            "[{i}:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.006,afade=t=out:st={:.4}:d={},adelay={}:all=1[m{i}]",
            fin.0, fin.1, (*v as f64 * m.compas * 1000.0).round()
        ));
        mx += &format!("[m{i}]");
    }
    let (k, mut ex) = (c.len(), String::new());
    for (j, e) in ef.iter().enumerate() {
        if let Some(d) = e.dura {
            ent.extend(sv!["-t", format!("{d:.2}")]);
        }
        ent.extend(sv!["-i", ps(&e.archivo)]);
        let apaga = e.dura.map_or(String::new(), |d| format!(",afade=t=out:st={:.2}:d=0.35", (d - 0.35).max(0.1)));
        fl.push(format!("[{}:a]aresample=48000,aformat=channel_layouts=stereo,volume={:.1}dB{apaga},adelay={}:all=1[e{j}]", k + j, e.db, (e.t * 1000.0).round()));
        ex += &format!("[e{j}]");
    }
    fl.push(format!("{mx}amix=inputs={k}:normalize=0:duration=longest,apad=whole_dur={total:.3}[mu]"));
    fl.push(format!("{ex}amix=inputs={}:normalize=0:duration=longest,apad=whole_dur={total:.3},asplit[ef][key]", ef.len()));
    // La música baja un poco en cada efecto para que se oiga
    fl.push("[mu][key]sidechaincompress=threshold=0.16:ratio=2.5:attack=4:release=160[mu2]".into());
    fl.push(format!("[mu2][ef]amix=inputs=2:normalize=0:duration=longest,atrim=0:{total:.3},volume=-3dB,alimiter=limit=0.80:level=0[o]"));
    let mut a = ent;
    a.extend(sv!["-filter_complex", fl.join(";"), "-map", "[o]", "-ar", "48000", ps(out)]);
    ff(&a)
}

// --- Video ------------------------------------------------------------------------

fn encargo(red: &str, m: &Musica, g: &Value) -> String {
    let (x, t) = (tiempos(m, arr(g, "tomas")), arr(g, "tomas"));
    let tm: Vec<String> = x.iter().map(|x| format!("  {} de {:.3} a {:.3}", x.nombre, x.t0, x.t1)).collect();
    let pasa: Vec<String> = x
        .iter()
        .zip(t)
        .map(|(x, t)| {
            let f: Vec<String> = arr(t, "frase").iter().map(|l| format!("«{}» en {:.2} s", gs(l, "texto"), x.t0 + gf(l, "pulso") * m.pulso())).collect();
            format!("  {} · {} · {} · frase: {}", x.nombre, gs(t, "lugar"), gs(t, "accion"), if f.is_empty() { "sigue la anterior".into() } else { f.join(" / ") })
        })
        .collect();
    let per: Vec<String> = arr(g, "personajes").iter().map(|p| format!("  {}: {}", gs(p, "nombre"), gs(p, "aspecto"))).collect();
    let cuidado = if ["crimen", "terror"].contains(&gs(g, "tono").as_str()) { tx!("sinvoz.sensible") } else { "" };
    let dibujo = match red {
        "facebook" => tx!("video3d.render.t3"),
        "instagram" => tx!("video3d.render.t"),
        _ => "",
    };
    tx!("sinvoz.escenas"; tm.join("\n"), format!("{:.0}", 240.0 / m.compas), format!("{:.3}", m.pulso()), format!("{:.3}", m.compas),
        gs(g, "portada").to_uppercase(), gs(g, "resalta").to_uppercase(), per.join("\n"), pasa.join("\n"), format!("{}\n{cuidado}", dibujo.trim()))
}

fn video(ctx: &Ctx, s: &Settings, g: &Value) -> Result<PathBuf> {
    let (m, plan) = sonido(ctx, g)?;
    let (d, _, flojo) = video3d::escenas(ctx, s, &plan, &encargo(&ctx.red(), &m, g))?;
    if !flojo.is_empty() {
        log!(Q, "Quedó flojo: {}", cut(&flojo.join("; "), 400));
    }
    let out = montar(ctx, &m, g, &d)?;
    if env("VIDEO3D_GUARDAR_CUADROS") != "1" {
        let _ = std::fs::remove_dir_all(d.join("cuadros"));
    }
    Ok(out)
}

/// La mezcla completa y los tiempos que necesitan las escenas.
fn sonido(ctx: &Ctx, g: &Value) -> Result<(Musica, Value)> {
    let m = musicas().into_iter().find(|m| m.clave == gs(g, "musica")).context("falta la música elegida")?;
    let t = arr(g, "tomas");
    let k = Kit::new(ctx)?;
    let fr = frases(&m, t);
    let compases: i64 = t.iter().map(|t| gi(t, "compases")).sum();
    let (fin, total) = (compases as f64 * m.compas, compases as f64 * m.compas + COLA);
    let wav = k.public.join("mezcla.wav");
    let (ef, notas) = efectos(&m, t);
    etapa(&ctx.dir, "SoundDesigner", || mezclar(&m, t, &ef, total, &wav))?;
    std::fs::create_dir_all(ctx.dir.join("audio"))?;
    std::fs::copy(&wav, ctx.dir.join("audio/mix.wav"))?;
    ctx.save("audio/sound_report.json", &json!({"sfx": ef.len(), "golpes_con_silencio": t.iter().any(|t| gs(t, "musica") == "silencio"), "track": m.clave, "eventos": notas}))?;
    log!(Q, "Música «{}» y {} efectos al compás: {total:.1} s.", m.clave, ef.len());
    let lin: Vec<Value> = fr
        .iter()
        .map(|f| json!({"t0": f["t0"], "t1": f["t1"], "texto": arr(f, "l").iter().map(|l| gs(l, "w")).collect::<Vec<_>>().join(" ")}))
        .collect();
    let plan = json!({"duracion": round(fin, 3), "titulo": g["titulo"], "pausa": null, "lineas": lin, "palabras": [], "sonido": notas, "voz": []});
    Ok((m, plan))
}

/// Une los cuadros con las frases y el sonido.
fn montar(ctx: &Ctx, m: &Musica, g: &Value, d: &Path) -> Result<PathBuf> {
    let (k, t) = (Kit::new(ctx)?, arr(g, "tomas"));
    let fin = t.iter().map(|t| gi(t, "compases")).sum::<i64>() as f64 * m.compas;
    let total = fin + COLA;
    let fr = frases(m, t);
    // Se repite el último cuadro mientras se apaga
    video3d::base(d, total, &k.public.join("base3d.mp4"))?;
    std::fs::copy(root("marca/logos-y-banners/marca_agua.png"), k.public.join("marca.png"))?;
    let tm = tiempos(m, t);
    let golpes: Vec<f64> = tm.iter().zip(t).filter(|(_, t)| gs(t, "musica") != "silencio").map(|(x, _)| round(x.t0, 3)).collect();
    let r = |f: &str| format!("runs/{}/{f}", k.slug);
    std::fs::write(
        k.public.join("plan.json"),
        dumps_in(&json!({"dur": round(total, 3), "base": r("base3d.mp4"), "audio": r("mezcla.wav"), "marca": r("marca.png"), "frases": fr, "golpes": golpes, "aviso": g["aviso"], "fin": round(fin - 0.5, 3)}), 1),
    )?;
    let mj = read_json(&d.join("montaje.json")).unwrap_or(json!({}));
    let c = Some(gi(&mj["portada"], "cuadro")).filter(|c| *c > 0).unwrap_or(60);
    let pc = d.join(format!("cuadros/f{c:05}.jpg"));
    let pc = if pc.exists() { pc } else { d.join("cuadros/f00060.jpg") };
    ff(&sv!["-i", ps(&pc), ps(&k.public.join("miniatura3d.png"))])?;
    let (tmp, out) = (KIT.join("out").join(format!("{}_sinvoz.mp4", k.slug)), ctx.dir.join("video.mp4"));
    rm(&tmp);
    video3d::carpetas_responden(&KIT)?;
    let o = etapa(&ctx.dir, "montar", || {
        npx_remotion(&sv!["render", "src/sinvoz/index.tsx", "SinVoz", ps(&tmp), format!("--props={}", k.props()), "--concurrency=3", "--crf=17", "--log=error"], 5400)
    })?;
    if !o.ok || !tmp.exists() {
        bail!("El montaje sin narrador falló: {}", tail(&o.fallo(), 300));
    }
    std::fs::rename(&tmp, &out)?;
    crate::media::normalize_loudness(&out, -14.0)?;
    std::fs::write(ctx.dir.join("animacion.txt"), "3d completo, sin narrador\n")?;
    let _ = ff(&sv!["-i", ps(&out), "-vf", "fps=1/4,scale=216:384,tile=8x4", "-frames:v", "1", ps(&ctx.dir.join("hoja_contacto.jpg"))]);
    video3d::portada(ctx, &json!({"portada": {"texto": g["portada"], "resalta": g["resalta"], "abajo": mj["portada"]["abajo"]}}), &k.slug)?;
    log!(Q, "Video listo: {:.1} s", duration(&out)?);
    Ok(out)
}

/// El mismo tema a medias de las últimas 48 horas, para no repetir lo que ya se hizo.
fn a_medias(tema: &str) -> Option<PathBuf> {
    ls(&root("output"))
        .into_iter()
        .filter(|d| read_lossy(&d.join("tema.txt")).is_some_and(|t| t.trim() == tema.trim()) && !d.join("video.mp4").exists() && !d.join("rechazado.json").exists())
        .filter(|d| epoch() - mtime(d) < 48.0 * 3600.0)
        .max()
}

/// La historia no sirve: el tema queda apartado y la cola sigue con el siguiente.
struct Apartado(String);

fn hacer() -> Result<Option<Apartado>> {
    let mut s = Settings::load();
    s.mode = "live".into();
    let tema = read_lossy(Path::new(&env("TV_NICHO_FILE"))).context("no encuentro el tema")?;
    let red = red_de(&tema);
    let dir = a_medias(&tema);
    if let Some(d) = &dir {
        log!(Q, "Sigo el video que quedó a medias: {}", fname(d));
    }
    let ya = dir.is_some();
    let mut dir = dir.unwrap_or_else(|| s.output_dir.join(format!("{}-sin-narrador", Local::now().format("%Y%m%d-%H%M%S"))));
    medida::empezar(&medida::sello(&dir));
    std::fs::create_dir_all(&dir)?;
    if !ya {
        std::fs::write(dir.join("tema.txt"), &tema)?;
        std::fs::write(dir.join("plataforma.txt"), format!("{red}\n"))?;
    }
    let g = match read_json(&dir.join("sinvoz.json")) {
        Some(g) => g,
        None => {
            let pide = pedido(&tema);
            log!(Q, "Video sin narrador: {}{}", cut(pide.lines().next().unwrap_or_default(), 90), if sensible(&pide) { " (con las reglas de crímenes y terror)" } else { "" });
            let mut g = etapa(&dir, "guionista", || escribir(&s, red, &pide))?;
            let mut r = etapa(&dir, "revisor_guion", || corregir(&s, red, &mut g))?;
            if !gb(&r, "sirve") {
                log!(Q, "El corrector no aprueba la historia: {}. Pido otra.", cut(&gs(&r, "motivo"), 200));
                let otra = format!("{pide}\nLa historia anterior no sirvió ({}). Corrige eso o cuenta otra que sí cumpla el encargo.", gs(&r, "motivo"));
                g = etapa(&dir, "guionista", || escribir(&s, red, &otra))?;
                r = etapa(&dir, "revisor_guion", || corregir(&s, red, &mut g))?;
                if !gb(&r, "sirve") {
                    write_json(&dir.join("rechazado.json"), &json!({"guion": g, "revision": r}))?;
                    return Ok(Some(Apartado(cut(&gs(&r, "motivo"), 300))));
                }
            }
            log!(Q, "Guion «{}»: nota {}/10, {} hechos comprobados.", gs(&g, "titulo"), gs(&r, "nota"), arr(&r, "checks").iter().filter(|c| gs(c, "status") == "verificado").count());
            write_json(&dir.join("revision_guion.json"), &r)?;
            write_json(&dir.join("factcheck.json"), &json!({"topic": g["tema"], "checks": r["checks"], "hechos": g["hechos"]}))?;
            write_json(&dir.join("sinvoz.json"), &g)?;
            let d = dir.with_file_name(format!("{}-{}", medida::sello(&dir), partes::slug(&gs(&g, "titulo"), 40)));
            std::fs::rename(&dir, &d)?;
            dir = d;
            g
        }
    };
    let mut ctx = Ctx::new(&resolve(&dir));
    ctx.story = Some(historia(&g)?);
    ctx.save_story()?;
    if !ctx.dir.join("descripciones.json").exists() {
        etapa(&dir, "descripciones", || crew::descripciones(&mut ctx, &s))?;
    }
    if env_si("TV_SOLO_GUION") {
        println!("Guion en: {}", ps(&ctx.dir));
        return Ok(None);
    }
    ctx.video = Some(video(&ctx, &s, &g)?);
    equipo::miniatura(&mut ctx, &s)?;
    equipo::evaluador(&mut ctx, &s)?;
    if let Err(e) = crate::redes::agendar_nuevo(&ctx.dir) {
        log!(Q, "Auto-agenda falló ({}); el video quedó listo igual.", cut(&e.to_string(), 200));
    }
    medida::resumen(&ctx.dir, &medida::sello(&ctx.dir));
    println!("\nResultado en: {}", ps(&ctx.dir));
    Ok(None)
}

pub fn main() -> i32 {
    abrir_studio();
    match hacer() {
        Ok(None) => 0,
        Ok(Some(Apartado(m))) => {
            log!(Q, "Tema apartado: la historia no pasó la revisión de hechos y seguridad ({m}). La cola sigue.");
            0
        }
        Err(e) => {
            log!(Q, "ERROR FATAL: {e:#}");
            1
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn musica(k: &str) -> Musica {
        dato!("sinvoz", "MUSICA").as_array().unwrap().iter().map(Musica::de).find(|m| m.clave == k).unwrap()
    }

    fn toma(c: i64, k: &str, l: &[(f64, &str)]) -> Value {
        let f: Vec<Value> = l.iter().map(|(p, t)| json!({"pulso": p, "texto": t, "color": "blanco"})).collect();
        json!({"compases": c, "musica": k, "lugar": "x", "accion": "y", "frase": f, "sonidos": []})
    }

    #[test]
    fn la_musica_entra_en_cada_cambio() {
        let m = musica("electro");
        let t = [toma(8, "fuerte", &[]), toma(4, "quieto", &[]), toma(1, "silencio", &[]), toma(20, "fuerte", &[])];
        // Tras el silencio entra otra parte fuerte desde su comienzo; si se acaba, sigue la primera
        assert_eq!(cortes(&m, &t), [(0, 8, 8), (8, 0, 4), (13, 28, 16), (29, 8, 4)]);
        assert_eq!(m.rango(), (32, 36));
        for x in dato!("sinvoz", "MUSICA").as_array().unwrap() {
            let (a, b) = Musica::de(x).rango();
            assert!(b - a >= 2, "{}: {a}-{b}", gs(x, "clave"));
        }
    }

    #[test]
    fn todos_los_tonos_tienen_musica() {
        let v: Vec<Musica> = dato!("sinvoz", "MUSICA").as_array().unwrap().iter().map(Musica::de).collect();
        assert!(cubre(&v) && !cubre(&v[..2]));
    }

    #[test]
    fn frases_y_fallos() {
        let m = musica("electro");
        let mut t = vec![toma(2, "fuerte", &[(0.0, "Llega a la carrera"), (2.0, "con botas")])];
        t.extend((0..14).map(|_| toma(2, "fuerte", &[(0.0, "Corre")])));
        t.push(toma(1, "silencio", &[(0.0, "¿Y ahora?")]));
        t.push(toma(1, "fuerte", &[]));
        let f = frases(&m, &t);
        assert_eq!(f.len(), 16);
        assert_eq!((gf(&f[0]["l"][1], "t"), gs(&f[0]["l"][1], "w")), (0.958, "CON BOTAS".to_string()));
        assert_eq!(gf(&f[15], "t1"), 60.0, "la toma sin frase deja la anterior");
        let g = json!({"musica": "electro", "tomas": t});
        assert_eq!(fallos_con(&g, &m), Vec::<String>::new());
        let mut mal = g.clone();
        mal["tomas"][3]["frase"][0]["pulso"] = json!(7.0);
        mal["tomas"][4]["frase"][0]["texto"] = json!("una línea que no cabe en la pantalla");
        mal["tomas"][5]["compases"] = json!(9);
        assert_eq!(fallos_con(&mal, &m).len(), 4, "{:?}", fallos_con(&mal, &m));
    }

    #[test]
    fn cambios_del_corrector() {
        let mut g = json!({"titulo": "a", "tomas": [toma(2, "fuerte", &[(0.0, "Tiene 60 años")])]});
        let c = |t: i64, x: &str| json!({"toma": t, "linea": 0, "texto": x, "por_que": "dato"});
        aplicar(&mut g, &[c(0, "Tiene 61 años"), c(-1, "b"), c(9, "nada"), c(0, "Una línea demasiado larga para la pantalla")]);
        assert_eq!((gs(&g, "titulo"), gs(&g["tomas"][0]["frase"][0], "texto")), ("b".into(), "Tiene 61 años".into()));
    }

    /// Monta con cuadros ya dibujados: TV_PRUEBA_SINVOZ=carpeta con sinvoz.json, story.json y video3d/cuadros.
    #[test]
    #[ignore]
    fn montaje_completo() {
        let _ = Settings::load();
        let mut ctx = Ctx::new(Path::new(&env("TV_PRUEBA_SINVOZ")));
        let g = read_json(&ctx.dir.join("sinvoz.json")).unwrap();
        ctx.story = Some(historia(&g).unwrap());
        let (m, _) = sonido(&ctx, &g).unwrap();
        montar(&ctx, &m, &g, &ctx.dir.join("video3d")).unwrap();
    }

    #[test]
    fn reconoce_el_tema() {
        assert!(es("[YOUTUBE] SIN NARRADOR: x\nmás") && !es("[YOUTUBE] TEMA FIJO: x\nSIN NARRADOR: no"));
        assert_eq!((red_de("[FACEBOOK] SIN NARRADOR: x"), red_de("[INSTAGRAM] SIN NARRADOR: x"), red_de("[YOUTUBE] SIN NARRADOR: x")), ("facebook", "instagram", "youtube"));
        assert_eq!(pedido("[FACEBOOK] SIN NARRADOR: x.\nángulo\nVOZ: normal\nCIERRE: ¿y tú?"), "x.\nángulo\nCIERRE: ¿y tú?");
        assert!(marca("facebook").contains("GUÍA DE FINANZAS") && marca("instagram").contains("COMICS"));
        assert!(sensible("el detective que notó la pista") && !sensible("la nadadora que cruzó"));
    }
}
