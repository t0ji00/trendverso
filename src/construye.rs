//! Construcciones de My Marble World: un lugar en miniatura que se construye solo. Cada pieza cae en una nota de la canción.
//! `trendverso/construcciones/obras` guarda las obras; `herramientas/construye` las comprueba y las dibuja con Three.js.
use crate::config::*;
use crate::ia::{Agente, Pedido};
use crate::media::{dur, ff, poner_marca};
use crate::procesos::{abrir_studio, yo};
use crate::sat::{clave, dibujar, fina, tema_file};
use crate::sat_musica::{self as musica, Partitura};
use crate::textos::{dumps, dumps_in, format as formato};
use crate::util::*;
use crate::{cuentas, dato, log, medida, re, redes, sv, tx, wav};
use anyhow::{Context, Result, anyhow, bail};
use chrono::Local;
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

/// Clave del formato y etiqueta de sus temas: [CONSTRUCCIONES].
pub const MARCA: &str = "construcciones";
/// Marca de `studio/cuentas.json` donde salen: My Marble World, junto a las canicas (el autor, 28 dic 2026).
pub const CUENTA: &str = "satisfactorio";
const TAGS: [&str; 5] = ["satisfying", "oddlysatisfying", "miniature", "asmr", "animation"];
const PREGUNTAS: [&str; 4] = [
    "When did you guess what it was?",
    "What should we build next?",
    "Which piece was the most satisfying?",
    "Would you live in this tiny place?",
];

fn taller() -> PathBuf {
    root("herramientas/construye")
}
fn obras_dir() -> PathBuf {
    root("trendverso/construcciones/obras")
}
fn estado_dir() -> PathBuf {
    logs().join("construcciones")
}

/// El nombre del canal, para los textos.
pub fn canal() -> String {
    cuentas::cuentas().get(CUENTA).map(|c| gs(c, "nombre")).filter(|n| !n.is_empty()).unwrap_or("My Marble World".into())
}

/// El nombre del canal en letras, sin el dibujo (el autor, 27 dic 2026: «no quiero el logo, quiero el nombre»). Si cambia el nombre, hay que rehacer la imagen.
const LOGO: &str = "marca_my-marble-world.png";

/// Mientras exista `logs/construcciones/REVISAR`, ninguna construcción se agenda sola, tenga o no `retener.txt`. No toca a las canicas.
pub fn en_revision() -> bool {
    estado_dir().join("REVISAR").is_file()
}

// --- La cola espera al canal ------------------------------------------------------

/// Tiene al menos una red lista para publicar.
pub fn conectado() -> bool {
    cuentas::REDES.iter().any(|(red, _)| cuentas::conectada(CUENTA, red))
}

/// Se puede producir: el autor ya aprobó el nivel de las islas (`"abierto": true` en `marca/construcciones_mundo.json`). Sin canal conectado
/// el video se guarda y sale al conectarlo (`redes::agendar_guardados`).
fn abierto() -> bool {
    mundo()["abierto"] == json!(true)
}

/// Temas que esperan a que el autor apruebe el nivel: no gastan, no publican y no paran la cola.
pub fn esperando() -> PathBuf {
    logs().join("esperando")
}

/// Carpeta donde entra un tema nuevo.
pub fn cola_para(red: &str) -> PathBuf {
    if red == MARCA && !abierto() { esperando() } else { crate::estado::temas() }
}

/// Con el nivel ya aprobado, los temas que esperaban pasan al final de la cola.
pub fn soltar_espera() -> usize {
    if !esperando().is_dir() || !abierto() { 0 } else { pasar(&esperando(), &crate::estado::temas()) }
}

fn pasar(de: &Path, a: &Path) -> usize {
    let txt = |d: &Path| ls(d).into_iter().filter(|p| ext(p) == "txt").collect::<Vec<_>>();
    let mut v = txt(de);
    v.sort();
    let num = |p: &PathBuf| re!(r"^\d+").find(&fname(p)).and_then(|m| m.as_str().parse::<u32>().ok());
    let _ = std::fs::create_dir_all(a);
    let mut n = txt(a).iter().filter_map(num).max().unwrap_or(0);
    v.iter()
        .filter(|p| {
            n += 1;
            std::fs::rename(p, a.join(format!("{n:03}-{}", re!(r"^\d+[-_]*").replace(&fname(p), "")))).is_ok()
        })
        .count()
}

// --- El mundo ---------------------------------------------------------------------

/// Las 10 islas del mundo: nombre, lugar, posición y suelo, en el orden en que se construyen.
fn mundo() -> Value {
    read_json(&root("marca/construcciones_mundo.json")).unwrap_or_default()
}

fn islas() -> Vec<Value> {
    arr(&mundo(), "islas").to_vec()
}

/// Número de la siguiente isla sin video, o nada si ya están todas. La obra de la isla N es `oNN_…`.
fn turno(islas: usize, h: &[Value]) -> Option<i64> {
    (1..=islas as i64).find(|k| !h.iter().any(|x| gi(x, "obra") == *k))
}

/// Las islas que faltan, para el Studio: «Isla 2 de 10: Palacio de las dunas».
pub fn pendientes() -> Vec<String> {
    let (v, h) = (islas(), historial());
    v.iter().enumerate().filter(|(i, _)| !h.iter().any(|x| gi(x, "obra") == *i as i64 + 1)).map(|(i, s)| format!("Isla {} de {}: {}", i + 1, v.len(), gs(s, "nombre"))).collect()
}

/// Deja en la carpeta de trabajo el mundo que ve la cámara: las islas anteriores, completas; las que faltan, vacías.
fn poner_mundo(d: &Path, k: i64) -> Result<()> {
    let hechas = obras();
    let mut lotes = vec![];
    for (i, s) in islas().iter().enumerate() {
        let n = i as i64 + 1;
        let o = hechas.iter().find(|o| o.k == n);
        let mut l = json!({"pos": s["pos"], "suelo": s["suelo"], "giro": o.map_or(0.0, |o| gf(&o.ficha, "giro"))});
        if let Some(o) = o.filter(|_| n < k) {
            let f = format!("isla{n:02}.js");
            std::fs::copy(&o.archivo, d.join(&f))?;
            l["obra"] = json!(f);
        }
        lotes.push(l);
    }
    write_json(&d.join("mundo.json"), &json!({"lote": k - 1, "hechas": k - 1, "sombra": 36, "lotes": lotes}))
}

// --- Biblioteca -----------------------------------------------------------------

fn historial_file() -> PathBuf {
    root("marca/construcciones_historial.json")
}

pub fn historial() -> Vec<Value> {
    read_json(&historial_file()).and_then(|v| v.as_array().cloned()).unwrap_or_default()
}

fn anotar(mut d: Value) -> Result<()> {
    let mut h = historial();
    h.retain(|x| x["musica"] != d["musica"] || x["musica"].is_null());
    d["fecha"] = json!(Local::now().format("%Y-%m-%dT%H:%M").to_string());
    h.push(d);
    write_atomic(&historial_file(), (dumps_in(&json!(h), 1) + "\n").as_bytes())
}

#[derive(Clone)]
pub struct Cancion {
    clave: String,
    pub titulo: String,
    archivo: PathBuf,
}

/// Las canciones de una carpeta de `musica`, de la más vieja a la más nueva.
fn canciones(c: &str) -> Vec<Cancion> {
    let mut f: Vec<PathBuf> = ls(&root("musica").join(c)).into_iter().filter(|p| ["wav", "mp3", "m4a"].contains(&ext(p).as_str())).collect();
    f.sort_by(|a, b| mtime(a).total_cmp(&mtime(b)));
    f.into_iter().map(|p| Cancion { clave: clave(&stem(&p)), titulo: redes::titular(&stem(&p).replace(['-', '_'], " ")), archivo: p }).collect()
}

/// Canciones de `musica/construcciones` que ni las construcciones ni las canicas han usado: salen en el mismo canal y ninguna se repite.
pub fn musica_libre() -> Vec<Cancion> {
    let usadas: Vec<String> = historial().iter().chain(&crate::sat::historial()).map(|x| gs(x, "musica")).collect();
    canciones(MARCA).into_iter().filter(|m| !usadas.contains(&m.clave)).collect()
}

/// La canción hecha para la isla que toca va delante: es la que suena si el tema no nombra otra.
fn la_suya_primero(mut v: Vec<Cancion>, suya: &str) -> Vec<Cancion> {
    if let Some(i) = v.iter().position(|m| m.titulo.eq_ignore_ascii_case(suya)) {
        let m = v.remove(i);
        v.insert(0, m);
    }
    v
}

/// La canción del tema y, si el título no es una canción, lo que se pidió construir.
/// El título de una canción que ya no está libre no es un pedido: toca la siguiente.
fn leer_tema(tema: &str, libres: &[Cancion], todas: &[Cancion]) -> (Option<Cancion>, String) {
    let t = tema.to_lowercase();
    if let Some(m) = libres.iter().find(|m| t.contains(&m.titulo.to_lowercase())) {
        return (Some(m.clone()), String::new());
    }
    let pide = re!(r"TEMA FIJO:\s*(.+?)\.?\s*(?:\n|$)").captures(tema).map(|m| m[1].trim().to_string()).unwrap_or_default();
    let es_cancion = todas.iter().any(|m| m.titulo.eq_ignore_ascii_case(&pide));
    (libres.first().cloned(), if es_cancion || pide == crate::ideas::SIN_MUSICA { String::new() } else { cut(&pide, 200) })
}

/// Una obra terminada: `oNN_nombre.js` con su ficha y su hoja al lado.
struct Obra {
    k: i64,
    archivo: PathBuf,
    ficha: Value,
}

fn obras() -> Vec<Obra> {
    let mut v: Vec<Obra> = ls(&obras_dir())
        .into_iter()
        .filter_map(|f| {
            let k = re!(r"^o(\d+)_.*\.js$").captures(&fname(&f))?[1].parse().ok()?;
            Some(Obra { k, ficha: read_json(&f.with_extension("json"))?, archivo: f })
        })
        .collect();
    v.sort_by_key(|o| o.k);
    v
}

/// Las notas para el motor: una por instante, con la melodía por delante del bajo.
fn notas(p: &Partitura, semilla: i64) -> Value {
    let mut n: BTreeMap<i64, (i64, f64, u8)> = BTreeMap::new();
    for (t, m, v, z) in &p.notas {
        let k = (t * 1000.0).round() as i64;
        if n.get(&k).is_none_or(|x| *z < x.2) {
            n.insert(k, (*m, *v, *z));
        }
    }
    json!({
        "dur": round(p.total(), 4), "fin": round(p.fin, 4), "semilla": semilla, "etapas": p.etapas,
        "notas": n.iter().map(|(t, (m, v, _))| json!([*t as f64 / 1000.0, m, round(*v, 2)])).collect::<Vec<_>>(),
    })
}

/// Un golpecito de piedra y madera en cada nota, afinado con ella y muy por debajo de la música.
fn golpecitos(f: &Path, notas: &Value) -> Result<()> {
    let mut w = wav::leer(f)?;
    let (sr, mut z) = (w.sr as f64, 22222u32);
    for n in arr(notas, "notas") {
        let (t, m) = (n[0].as_f64().unwrap_or(0.0), n[1].as_f64().unwrap_or(60.0));
        let mut fr = 440.0 * 2f64.powf((m - 69.0) / 12.0);
        while fr < 350.0 {
            fr *= 2.0;
        }
        while fr > 800.0 {
            fr /= 2.0;
        }
        for i in 0..(0.22 * sr) as usize {
            let (q, k) = (i as f64 / sr, (t * sr) as usize + i);
            z = z.wrapping_mul(1664525).wrapping_add(1013904223);
            let ruido = z as f64 / u32::MAX as f64 * 2.0 - 1.0;
            let a = std::f64::consts::TAU * fr * q;
            let s = 0.075 * (0.6 * a.sin() * (-q * 38.0).exp() + 0.35 * (a * 2.76).sin() * (-q * 70.0).exp() + 0.3 * ruido * (-q * 220.0).exp());
            for c in 0..w.ch {
                if let Some(x) = w.x.get_mut(k * w.ch + c) {
                    *x = (*x + s as f32).clamp(-0.98, 0.98);
                }
            }
        }
    }
    wav::escribir(f, &w)
}

// --- Obras nuevas ------------------------------------------------------------------

/// Comprueba la obra de una carpeta sin dibujarla: piezas, notas, apoyo, cámara y encuadre.
fn medir(d: &Path) -> Result<(Vec<String>, Value)> {
    let node = find_bin("node").unwrap_or("/opt/homebrew/bin/node".into());
    let o = run(args(&node, &sv!["src/revisa.mjs", ps(&resolve(d))]).current_dir(taller()), None, 180)?;
    let v: Value = o.text().lines().last().and_then(|l| serde_json::from_str(l).ok()).ok_or_else(|| anyhow!("La comprobación se cortó: {}", tail(&o.fallo(), 400)))?;
    Ok((strs(&v, "problemas"), v["medidas"].clone()))
}

fn revisar_ficha(d: &Path) -> std::result::Result<Value, String> {
    let m = read_json(&d.join("ficha.json")).unwrap_or_default();
    if !["nombre", "lugar", "titulo"].iter().all(|k| gb(&m, k)) {
        return Err("ficha.json: faltan nombre, lugar o titulo.".into());
    }
    let l = gs(&m, "lugar");
    if obras().iter().any(|o| clave(&gs(&o.ficha, "lugar")) == clave(&l) || clave(&gs(&o.ficha, "nombre")) == clave(&gs(&m, "nombre"))) {
        return Err(format!("«{l}» ya se construyó: inventa otra cosa."));
    }
    if strs(&m, "nuevo").iter().filter(|x| !x.trim().is_empty()).count() < 2 {
        return Err("ficha.json: faltan en \"nuevo\" las dos cosas que ninguna construcción anterior tuvo y en qué etapa se ven.".into());
    }
    Ok(m)
}

/// Los cuadros que se miran: dos por etapa con el final, y el golpe y el remate de cerca.
fn cuadros(n: &Value) -> (Vec<i64>, usize) {
    let (fin, dur) = (gf(n, "fin"), gf(n, "dur"));
    let et: Vec<f64> = arr(n, "etapas").iter().filter_map(|e| e[0].as_f64()).collect();
    let mut s: Vec<f64> = et.windows(2).flat_map(|w| [0.35, 0.85].map(|x| w[0] + (w[1] - w[0]) * x)).collect();
    s.extend([fin - 0.4, (fin + 2.0).min(dur - 0.1)]);
    let primeros = s.len();
    s.extend((0..5).map(|i| et[1] - 0.6 + 0.4 * i as f64).chain((0..5).map(|i| fin - 1.6 + 0.8 * i as f64)));
    (s.iter().map(|t| ((t * 60.0) as i64).clamp(0, (dur * 60.0) as i64 - 1)).collect(), primeros)
}

/// Mide la obra y deja las dos hojas que miran el agente y el revisor.
fn probar(d: &Path) -> Result<(Vec<String>, Value)> {
    let (mut prob, m) = medir(d)?;
    if let Some(mut w) = read_json(&d.join("mundo.json")) {
        let i = gi(&w, "lote") as usize;
        w["lotes"][i]["giro"] = m["giro"].clone();
        write_json(&d.join("mundo.json"), &w)?;
    }
    if m.get("piezas").is_none() {
        return Ok((prob, m));
    }
    if let Err(e) = revisar_ficha(d) {
        prob.push(e);
    }
    hojas(d).map(|e| prob.extend(e))?;
    Ok((prob, m))
}

fn hojas(d: &Path) -> Result<Option<String>> {
    let n = read_json(&d.join("notas.json")).context("Falta notas.json")?;
    let (lista, primeros) = cuadros(&n);
    // De lejos (hoja, movimiento) y a tamaño real (cerca: detalle; vida: el mismo lugar cada medio segundo)
    let (fin, et) = (gf(&n, "fin"), arr(&n, "etapas").iter().filter_map(|e| e[0].as_f64()).collect::<Vec<_>>());
    let cu = |v: &[f64]| v.iter().map(|t| (t * 60.0) as i64).collect::<Vec<_>>();
    let cerca = cu(&[et[3] + 3.0, et[4] + 5.0, et[5] + 3.0, fin + 1.5]);
    let vida = cu(&(0..8).map(|i| et[5] + 1.0 + 0.5 * i as f64).collect::<Vec<_>>());
    for (nombre, lista, corte, escala, muestras, col, recorte) in [
        ("hoja.png", &lista[..primeros], 0, "0.25", 6, 7, ""),
        ("movimiento.png", &lista[primeros..], 1, "0.25", 6, 5, ""),
        ("cerca.png", &cerca[..], 2, "1", 10, 2, "crop=1080:1080:0:480,"),
        ("vida.png", &vida[..], 3, "0.5", 8, 4, ""),
    ] {
        let t = tempfile::tempdir()?;
        let fotos = t.path().join(format!("f{corte}"));
        let op = sv!["--sequence", "--image-format=png", "--concurrency=1", format!("--scale={escala}")];
        let o = dibujar(&taller(), d, &fotos, json!({"muestras": muestras, "desde": 0, "lista": lista}), &op)?;
        if !o.ok {
            return Ok(Some(format!("La obra no se pudo dibujar: {}", tail(&format!("{}\n{}", o.stderr, o.text()), 500))));
        }
        let mut f: Vec<PathBuf> = ls(&fotos).into_iter().filter(|f| ext(f) == "png").collect();
        f.sort();
        if f.len() != lista.len() {
            bail!("La prueba dio {} fotos de {}.", f.len(), lista.len());
        }
        for (i, x) in f.iter().enumerate() {
            std::fs::rename(x, t.path().join(format!("c{i:02}.png")))?;
        }
        ff(&sv!["-i", ps(&t.path().join("c%02d.png")), "-frames:v", "1", "-vf", format!("{recorte}tile={col}x{}", f.len().div_ceil(col)), ps(&d.join(nombre))])?;
    }
    Ok(None)
}

/// `trendverso probar-obra`: lo corre el agente dentro de su carpeta.
pub fn main_probar() -> Result<()> {
    let (p, m) = probar(&std::env::current_dir()?)?;
    println!("{}", dumps(&m));
    if p.is_empty() {
        println!("APROBADA");
    }
    p.iter().for_each(|x| println!("PROBLEMA: {x}"));
    Ok(())
}

const PARTES: [&str; 6] = ["obra.js", "ficha.json", "hoja.png", "movimiento.png", "cerca.png", "vida.png"];

fn lecciones() -> String {
    let mut t = read_lossy(&root("marca/construcciones_lecciones.md")).unwrap_or_default().trim().to_string();
    let v = obras();
    let ya: Vec<String> = v.iter().flat_map(|o| strs(&o.ficha, "nuevo")).filter(|x| !x.is_empty()).collect();
    if !ya.is_empty() {
        t += &format!("\n- Ya se estrenó, y no cuenta como nuevo:\n  · {}", tail(&ya.join("\n  · "), 6000));
    }
    if let Some(o) = v.last() {
        strs(&o.ficha, "por_mejorar").iter().for_each(|q| t += &format!("\n- A la última le faltó: {q}"));
    }
    t
}

/// Un agente diseña una construcción nueva y otro la revisa; se queda la mejor de dos versiones.
fn crear(s: &Settings, notas: &Value, k: i64) -> Result<()> {
    let v = obras();
    let todas = islas();
    let isla = &todas[k as usize - 1];
    let d = estado_dir().join(format!("obra-{k:02}"));
    // Una obra ya diseñada cuyo video se cortó antes de guardarla: se comprueba en vez de empezar de cero
    let hecha = PARTES[..2].iter().all(|n| d.join(n).is_file());
    std::fs::create_dir_all(&d)?;
    std::fs::copy(taller().join("src/kit.mjs"), d.join("kit.mjs"))?;
    write_json(&d.join("notas.json"), notas)?;
    poner_mundo(&d, k)?;
    if let Some(o) = v.iter().rfind(|o| o.k < k) {
        std::fs::copy(&o.archivo, d.join("ejemplo.js"))?;
        let _ = std::fs::copy(o.archivo.with_extension("png"), d.join("anterior.png"));
    }
    let prueba = format!("{} probar-obra", ps(&yo()));
    let permitido = format!("Read,Write,Edit,Glob,Grep,Bash({prueba}),Bash(ls:*)");
    let lugares = v.iter().map(|o| gs(&o.ficha, "lugar")).collect::<Vec<_>>().join(", ");
    let (et, no) = (arr(notas, "etapas"), arr(notas, "notas"));
    let por: Vec<String> = et.iter().enumerate().map(|(i, e)| {
        let c = no.iter().filter(|n| n[0].as_f64() >= e[0].as_f64().map(|x| x - 0.02) && n[0].as_f64() < e[1].as_f64().map(|x| x - 0.02)).count();
        format!("etapa {} {c}", i + 1)
    }).collect();
    let revisar = || probar(&d).or_else(|e| {
        log!(MARCA, "La comprobación se cortó ({}); la repito una vez.", cut(&e.to_string(), 120));
        probar(&d)
    });
    let previo = if hecha { Some(revisar()?) } else { None };
    let mut fallas: Vec<String> = previo.as_ref().map(|x| x.0.clone()).unwrap_or_default();
    let mut previo = previo.filter(|x| x.0.is_empty());
    let mut mejor: Option<(f64, Value, Vec<String>, Vec<Vec<u8>>)> = None;
    for ronda in 1..=3 {
        let (f, m) = if let Some(x) = previo.take() {
            log!(MARCA, "Escena nueva {k}: retomo la construcción que ya estaba diseñada.");
            x
        } else {
            log!(MARCA, "Escena nueva {k}, ronda {ronda}: el agente diseña la construcción y la prueba (20-60 min)…");
            let corrige = if fallas.is_empty() { String::new() } else { format!("YA HAY UNA VERSIÓN en esta carpeta. Corrige esto:\n- {}", fallas.join("\n- ")) };
            let p = formato(
                tx!("construye.encargo"),
                &[
                    ("canal", &canal()),
                    ("lugares", if lugares.is_empty() { "(nada todavía)" } else { &lugares }),
                    ("isla", &k.to_string()),
                    ("total_islas", &todas.len().to_string()),
                    ("nombre", &gs(isla, "nombre")),
                    ("lugar", &gs(isla, "lugar")),
                    ("suelo", &isla["suelo"].to_string()),
                    ("lecciones", &lecciones()),
                    ("total", &format!("{:.0}", gf(notas, "dur"))),
                    ("notas", &por.join(", ")),
                    ("probar", &prueba),
                    ("radio", "7"),
                    ("alto", "14"),
                    ("fallas", &corrige),
                ],
            );
            let mut a = Agente::new("creador_construcciones", &p, &d);
            (a.allowed, a.timeout, a.model) = (&permitido, 5400, "opus");
            if let Err(e) = a.run(s) {
                if !re!(r"(?i)tard[óo]|tiempo").is_match(&e.to_string()) {
                    return Err(e);
                }
                log!(MARCA, "El agente tardó demasiado; reviso lo que dejó.");
            }
            revisar()?
        };
        fallas = f;
        if !fallas.is_empty() {
            log!(MARCA, "Escena nueva {k}: {}", cut(&fallas[0], 200));
            continue;
        }
        let ficha = read_json(&d.join("ficha.json")).unwrap_or_default();
        let p = formato(
            tx!("construye.revision"),
            &[("lugares", &lugares), ("carpeta", &ps(&resolve(&d))), ("lugar", &gs(&ficha, "lugar")), ("nuevo", &strs(&ficha, "nuevo").join("; "))],
        );
        let quien = format!("Eres el revisor de {}. Abre todas las imágenes con Read.", canal());
        let r = Pedido::new("revisor_visual", &quien, &p, dato!("construcciones", "REVISION")).model("haiku").effort("medium").tools("Read").json(s).ok();
        // La nota de la isla es la más baja de las cuatro: floja en una sola cosa ya no pasa
        let Some(v) = r else { bail!("El revisor no respondió; el tema se queda para después.") };
        let (nota, quejas) = (nota_menor(&v), strs(&v, "problemas"));
        log!(MARCA, "Escena nueva {k}: detalle {}, fondo {}, animación {}, conjunto {}; {} piezas. {}", gf(&v, "detalle"), gf(&v, "fondo"), gf(&v, "animacion"), gf(&v, "nota"), gi(&m, "piezas"), cut(&quejas.join("; "), 200));
        if mejor.as_ref().is_none_or(|x| nota > x.0) {
            let b = PARTES.iter().map(|n| std::fs::read(d.join(n))).collect::<std::io::Result<_>>()?;
            mejor = Some((nota, m, quejas.clone(), b));
        }
        if nota >= 7.0 {
            break;
        }
        fallas = if quejas.is_empty() { sv!["Hazla más vistosa y mejor encuadrada."] } else { quejas };
    }
    let Some((nota, m, quejas, b)) = mejor.filter(|x| x.0 >= 7.0) else {
        bail!("No salió una construcción buena: {}", cut(fallas.first().map_or("", |x| x), 120));
    };
    for (n, b) in PARTES.iter().zip(b) {
        write_atomic(&d.join(n), &b)?;
    }
    log!(MARCA, "Me quedo con la mejor versión: nota {nota}.");
    guardar(&d, k, &m, &quejas)
}

fn nota_menor(v: &Value) -> f64 {
    ["nota", "detalle", "fondo", "animacion"].map(|k| gf(v, k)).into_iter().fold(10.0, f64::min)
}

fn guardar(d: &Path, k: i64, m: &Value, quejas: &[String]) -> Result<()> {
    let f = read_json(&d.join("ficha.json")).context("Falta ficha.json")?;
    let base = obras_dir().join(format!("o{k:02}_{}", cut(&clave(&gs(&f, "nombre")), 24)));
    let corta = |v: &[String], n: usize| v.iter().take(5).map(|x| cut(x, n)).collect::<Vec<_>>();
    let ficha = json!({
        "nombre": f["nombre"], "lugar": cut(&gs(&f, "lugar"), 80), "titulo": cut(&gs(&f, "titulo"), 80),
        "giro": m["giro"],
        "mejora": cut(&gs(&f, "mejora"), 300), "nuevo": corta(&strs(&f, "nuevo"), 250), "por_mejorar": corta(quejas, 200), "piezas": m["piezas"],
    });
    std::fs::create_dir_all(obras_dir())?;
    std::fs::copy(d.join("hoja.png"), base.with_extension("png"))?;
    write_atomic(&base.with_extension("json"), dumps(&ficha).as_bytes())?;
    // La obra va al final: solo cuenta cuando su ficha ya está
    write_atomic(&base.with_extension("js"), &std::fs::read(d.join("obra.js"))?)
}

// --- El video -----------------------------------------------------------------------

fn avisar(t: &str) {
    log!(MARCA, "{t}");
    redes::aviso_mac(&canal(), &cut(t, 180));
}

fn dejar_tema(d: &Path) -> Result<()> {
    if let Some(p) = tema_file() {
        std::fs::create_dir_all(d)?;
        std::fs::copy(&p, d.join(fname(&p)))?;
    }
    Ok(())
}

/// Deja el tema en «pausados» y explica por qué no se hizo.
fn apartar(motivo: &str) -> Result<()> {
    dejar_tema(&crate::estado::temas().join("pausados"))?;
    avisar(motivo);
    Ok(())
}

fn carpeta(nombre: &str, titulo: &str, texto: &str, redes: Value, extra: &[(&str, String)]) -> Result<PathBuf> {
    let d = root("output").join(format!("{}-{nombre}", Local::now().format("%Y%m%d-%H%M%S")));
    std::fs::create_dir_all(&d)?;
    let mut desc = json!({"youtube_titulo": cut(&format!("{titulo} #satisfying"), 100)});
    desc.as_object_mut().unwrap().extend(redes.as_object().cloned().unwrap_or_default());
    let st = json!({"title": titulo, "caption": texto, "hashtags": TAGS, "scenes": []});
    let fijos = [
        ("plataforma.txt", format!("{MARCA}\n")),
        ("marca.txt", format!("{CUENTA}\n")),
        ("story.json", dumps_in(&st, 1)),
        ("descripciones.json", dumps_in(&desc, 1)),
    ];
    for (n, t) in fijos.iter().chain(extra) {
        write_atomic(&d.join(n), t.as_bytes())?;
    }
    Ok(d)
}

/// Dibuja el video por trozos de 600 cuadros; los ya hechos se conservan si se corta.
fn imagen(trab: &Path, prueba: bool, total: f64) -> Result<Vec<PathBuf>> {
    trozos(trab, prueba, 0, (total * 60.0) as usize, (1080, 1920))
}

/// `desde` puede ser negativo: en el video largo, la cámara llega volando antes del segundo cero de la isla.
fn trozos(trab: &Path, prueba: bool, desde: i64, n: usize, (ancho, alto): (u32, u32)) -> Result<Vec<PathBuf>> {
    let (escala, muestras) = if prueba { (1.0 / 3.0, 4) } else { (1.0, env_num("TV_CONSTRUYE_MUESTRAS", 20) as u32) };
    let mut partes = vec![];
    for a in (0..n).step_by(600) {
        let b = (a + 600).min(n);
        let dst = trab.join(format!("t{a:06}.mp4"));
        if !dst.is_file() {
            let tmp = trab.join("trozo.tmp.mp4");
            let op = sv!["--concurrency=2", "--crf=10", "--jpeg-quality=100", "--color-space=bt709", "--muted", format!("--scale={escala}")];
            let o = dibujar(&taller(), trab, &tmp, json!({"muestras": muestras, "desde": desde + a as i64, "cuadros": b - a, "ancho": ancho, "alto": alto}), &op)?;
            if !o.ok || !tmp.is_file() {
                bail!("Falló el trozo {a}: {}", tail(&format!("{}\n{}", o.stderr, o.text()), 500));
            }
            std::fs::rename(&tmp, &dst)?;
        }
        log!(MARCA, "Imagen: {b} de {n} cuadros");
        partes.push(dst);
    }
    Ok(partes)
}

// --- El video largo: las 10 islas en un solo viaje, sin cortes ------------------------

/// Segundos: lo que se queda en una isla terminada, lo que tarda en volar a la siguiente y el paseo final por el mundo entero.
const COLA: f64 = 1.0;
const VUELO: f64 = 4.5;
const CIERRE: f64 = 20.0;

/// Segundo del video largo en que empieza la canción de cada isla, y lo que dura todo.
fn horario(durs: &[f64]) -> (Vec<f64>, f64) {
    let (mut t, mut v) = (0.0, vec![]);
    for (i, d) in durs.iter().enumerate() {
        t += if i > 0 { VUELO } else { 0.0 };
        v.push(t);
        t += d + COLA;
    }
    (v, t + CIERRE)
}

/// Dibuja el mundo completo, acostado, y une las canciones. Queda retenido: sale cuando el autor lo apruebe.
fn largo(prueba: bool) -> Result<()> {
    let (ob, h, todas) = (obras(), historial(), [canciones(MARCA), canciones("satisfactorio")].concat());
    let base = estado_dir().join(if prueba { "largo-prueba" } else { "largo" });
    struct Isla {
        obra: Obra,
        par: Partitura,
        nts: Value,
        mus: Cancion,
    }
    let mut v: Vec<Isla> = vec![];
    for obra in ob {
        let clave_ = h.iter().find(|x| gi(x, "obra") == obra.k).map(|x| gs(x, "musica"));
        let mus = match &clave_ {
            Some(c) => todas.iter().find(|m| m.clave == *c),
            None if prueba => todas.get(v.len()),
            None => None,
        };
        let Some(mus) = mus.cloned() else { bail!("No encuentro la canción de la isla {}.", obra.k) };
        let par = musica::de_cancion(&musica::escuchar(&mus.archivo)?);
        let semilla = mus.clave.bytes().fold(7i64, |a, b| (a * 31 + b as i64) % 9973);
        let nts = notas(&par, semilla);
        v.push(Isla { obra, par, nts, mus });
    }
    if v.len() < if prueba { 2 } else { islas().len() } {
        bail!("Faltan islas para el video largo: hay {}.", v.len());
    }
    let (t0, total) = horario(&v.iter().map(|i| i.par.total()).collect::<Vec<_>>());
    log!(MARCA, "Video largo: {} islas, {:.1} minutos.", v.len(), total / 60.0);
    std::fs::create_dir_all(&base)?;
    let (mut lista, mut entradas, mut filtro) = (String::new(), sv![], String::new());
    for i in 0..v.len() {
        let d = base.join(format!("isla{:02}", i + 1));
        std::fs::create_dir_all(&d)?;
        let mut lotes = vec![];
        for (j, s) in islas().iter().enumerate() {
            let mut l = json!({"pos": s["pos"], "suelo": s["suelo"], "giro": 0.0});
            if let Some(x) = v.iter().find(|x| x.obra.k == j as i64 + 1) {
                let q = v.iter().position(|y| y.obra.k == x.obra.k).unwrap_or(0);
                l["giro"] = json!(gf(&x.obra.ficha, "giro"));
                l["t0"] = json!(t0[q]);
                l["obra"] = json!(format!("isla{:02}.js", j + 1));
                l["notas"] = json!(format!("notas{:02}.json", j + 1));
                std::fs::copy(&x.obra.archivo, d.join(format!("isla{:02}.js", j + 1)))?;
                write_json(&d.join(format!("notas{:02}.json", j + 1)), &x.nts)?;
            }
            lotes.push(l);
        }
        let (x, fin) = (&v[i], i + 1 == v.len());
        let mut m = json!({"lote": x.obra.k - 1, "hechas": x.obra.k - 1, "sombra": 36, "t0": t0[i], "lotes": lotes});
        if i > 0 {
            m["vuelo"] = json!(VUELO);
        }
        if fin {
            m["cierre"] = json!(CIERRE);
        }
        let firma = json!({"mundo": m, "notas": v.iter().map(|x| &x.nts).collect::<Vec<_>>(), "obras": v.iter().map(|x| std::fs::read_to_string(&x.obra.archivo).unwrap_or_default()).collect::<Vec<_>>()});
        if read_json(&d.join("firma.json")) != Some(firma.clone()) {
            ls(&d).iter().filter(|p| ext(p) == "mp4").for_each(|p| rm(p));
            write_json(&d.join("firma.json"), &firma)?;
        }
        write_json(&d.join("mundo.json"), &m)?;
        write_json(&d.join("notas.json"), &x.nts)?;
        std::fs::copy(&x.obra.archivo, d.join("obra.js"))?;
        let desde = if i > 0 { -(VUELO * 60.0).round() as i64 } else { 0 };
        let hasta = ((x.par.total() + COLA + if fin { CIERRE } else { 0.0 }) * 60.0).round() as i64;
        log!(MARCA, "Isla {} de {}: {}", i + 1, v.len(), gs(&x.obra.ficha, "nombre"));
        for p in trozos(&d, prueba, desde, (hasta - desde) as usize, (1920, 1080))? {
            lista += &format!("file '{}'\n", ps(&p));
        }
        let w = d.join("musica.wav");
        musica::recortar(&x.mus.archivo, &x.par, &w)?;
        golpecitos(&w, &x.nts)?;
        entradas.extend(sv!["-i", ps(&w)]);
        filtro += &format!("[{}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={}:all=1[m{i}];", i + 1, (t0[i] * 1000.0).round() as i64);
    }
    write_atomic(&base.join("lista.txt"), lista.as_bytes())?;
    // Entre canción y canción se oye un viento suave, para que el vuelo no quede en silencio
    let n = v.len();
    filtro += &format!("anoisesrc=color=brown:sample_rate=48000:amplitude=0.05:duration={total:.2},lowpass=f=420,aformat=channel_layouts=stereo[v];");
    filtro += &(0..n).map(|i| format!("[m{i}]")).collect::<String>();
    filtro += &format!("[v]amix=inputs={}:normalize=0:duration=longest,afade=t=out:st={:.2}:d=4,loudnorm=I=-14:TP=-1.2:LRA=11[a]", n + 1, total - 4.0);
    let video = base.join("video.mp4");
    let mut a = sv!["-f", "concat", "-safe", "0", "-i", ps(&base.join("lista.txt"))];
    a.extend(entradas);
    a.extend(sv!["-filter_complex", filtro, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", ps(&video)]);
    ff(&a)?;
    let d = dur(&video);
    if (d - total).abs() > 1.5 {
        bail!("El video largo quedó en {d:.1} s y debía durar {total:.1}.");
    }
    if prueba {
        println!("Prueba en {} ({d:.1} s)", ps(&video));
        return Ok(());
    }
    let mundo_ = gs(&mundo(), "nombre_en");
    let titulo = format!("{} Floating Islands Build Themselves to Music", v.len());
    let seg = |t: f64| format!("{}:{:02}", t as i64 / 60, t as i64 % 60);
    let caps = v.iter().enumerate().map(|(i, x)| format!("{} {}", seg(t0[i]), gs(&x.obra.ficha, "titulo"))).collect::<Vec<_>>().join("\n");
    let texto = format!("{mundo_}: every note places a piece, from the first island to the last. No cuts.\n\n{caps}");
    let tags = TAGS.map(|t| format!("#{t}")).join(" ");
    let out = carpeta("builds-largo", &titulo, &texto, json!({"youtube_descripcion": format!("{texto}\n\n{tags}")}), &[("construcciones.json", dumps_in(&json!({"largo": true, "islas": n, "duracion": round(d, 2)}), 1)), ("solo_red.txt", "youtube\n".into())])?;
    write_atomic(&out.join("retener.txt"), "Video largo: el autor lo revisa antes de publicar. Solo va a YouTube.\n".as_bytes())?;
    ff(&sv!["-ss", format!("{:.2}", total - 6.0), "-i", ps(&video), "-frames:v", "1", ps(&out.join("miniatura.png"))])?;
    std::fs::copy(&video, out.join("video.mp4"))?;
    poner_marca(LOGO, &out.join("video.mp4"), 0.8, 0.3, &fina(1920));
    anotar(json!({"musica": Value::Null, "titulo": titulo, "obra": 0, "largo": true, "lugar": "el mundo completo", "carpeta": fname(&out)}))?;
    write_atomic(&out.join(redes::GUARDADO), "Video terminado: se agenda al quitar retener.txt.\n".as_bytes())?;
    avisar("El video largo de las 10 islas está listo y espera tu visto bueno.");
    println!("\nResultado en: {}", ps(&out));
    Ok(())
}

/// `trendverso marca-builds video.mp4`: pone la marca de agua de las construcciones en un video ya hecho.
pub fn main_marca(a: &[String]) -> Result<()> {
    let v = PathBuf::from(a.first().context("Falta el video")?);
    let ancho = if a.iter().any(|x| x == "largo") { 1920 } else { 1080 };
    poner_marca(LOGO, &v, 0.8, 0.3, &fina(ancho));
    Ok(())
}

/// `trendverso mundo-largo [prueba]`: el video acostado con todas las islas. `prueba` lo dibuja chico con las que haya.
pub fn main_largo(a: &[String]) -> Result<()> {
    largo(a.iter().any(|x| x == "prueba"))
}

/// `trendverso construye`: el siguiente video de construcciones de la cola.
pub fn main() -> i32 {
    abrir_studio();
    match hacer() {
        Ok(()) => 0,
        Err(e) => {
            log!(MARCA, "ERROR FATAL: {e:#}");
            1
        }
    }
}

fn hacer() -> Result<()> {
    let s = Settings::load();
    let prueba = env("TV_CONSTRUYE_PRUEBA") == "1";
    if !prueba && !abierto() {
        dejar_tema(&esperando())?;
        avisar(&format!("{}: falta que el autor apruebe el nivel de las islas; el tema queda esperando y la cola sigue.", canal()));
        return Ok(());
    }
    let tema = tema_file().and_then(|p| read_lossy(&p)).unwrap_or_default();
    let toca = turno(islas().len(), &historial()).and_then(|k| islas().get(k as usize - 1).map(|i| gs(i, "cancion"))).unwrap_or_default();
    let (Some(mus), _) = leer_tema(&tema, &la_suya_primero(musica_libre(), &toca), &[canciones(MARCA), canciones("satisfactorio")].concat()) else {
        return apartar("No quedan canciones sin usar. Agrega música nueva en musica/construcciones.");
    };
    let o = musica::escuchar(&mus.archivo)?;
    log!(MARCA, "Canción a {} BPM con {} notas.", o.bpm, o.notas.len());
    let par = musica::de_cancion(&o);
    let (total, fin) = (par.total(), par.fin);
    if total < 65.2 && !prueba {
        return apartar(&format!("La canción «{}» da un video de {total:.0} s y el mínimo es 65.", mus.titulo));
    }
    let sello = Local::now().format("%Y%m%d-%H%M%S").to_string();
    medida::empezar(&sello);
    let medido = estado_dir().join(format!("medida-{sello}"));
    std::fs::create_dir_all(&medido)?;
    let semilla = mus.clave.bytes().fold(7i64, |a, b| (a * 31 + b as i64) % 9973);
    let nts = notas(&par, semilla);
    let Some(k) = turno(islas().len(), &historial()) else {
        if !historial().iter().any(|x| gb(x, "largo")) {
            largo(prueba)?;
        }
        return apartar("Las 10 islas y su video largo ya están hechos: falta la lista del mundo siguiente.");
    };
    if !obras().iter().any(|o| o.k == k) {
        match medida::etapa(&medido, "crear la construcción", || crear(&s, &nts, k)) {
            Ok(()) => {}
            // Sin cuota no es culpa del tema: la cola lo devuelve y espera
            Err(e) if crate::ia::is_quota_error(&e.to_string()) => return Err(e),
            Err(e) => return apartar(&cut(&e.to_string(), 170)),
        }
    }
    let Obra { archivo, ficha: obra, .. } = obras().into_iter().find(|o| o.k == k).ok_or_else(|| anyhow!("No encuentro la obra {k}"))?;
    let trab = estado_dir().join(format!("{}-{}-o{k}", mus.clave, if prueba { "prueba" } else { "fino" }));
    std::fs::create_dir_all(&trab)?;
    log!(MARCA, "Música: {} · {total:.1} s · {}", mus.titulo, gs(&obra, "lugar"));
    // Los trozos ya dibujados solo sirven si la obra, las notas y el motor siguen iguales
    let codigo = std::fs::read(&archivo)?;
    let nuevo = ls(&taller().join("src")).iter().map(|f| mtime(f)).fold(0.0, f64::max);
    if std::fs::read(trab.join("obra.js")).ok() != Some(codigo.clone()) || read_json(&trab.join("notas.json")) != Some(nts.clone()) || mtime(&trab.join("obra.js")) < nuevo {
        ls(&trab).iter().filter(|p| re!(r"^t\d{6}\.mp4$").is_match(&fname(p))).for_each(|p| rm(p));
        write_atomic(&trab.join("obra.js"), &codigo)?;
        write_json(&trab.join("notas.json"), &nts)?;
    }
    poner_mundo(&trab, k)?;
    let (prob, _) = medir(&trab)?;
    if let Some(p) = prob.first() {
        // La obra se diseñó con otra canción: lo que no encaje con esta queda anotado, salvo que no se pueda armar
        log!(MARCA, "Aviso de la comprobación: {}", cut(p, 200));
        if p.starts_with("obra.js") || p.starts_with("Falta obra") {
            bail!("{p}");
        }
    }
    let wavf = trab.join("musica.wav");
    musica::recortar(&mus.archivo, &par, &wavf)?;
    golpecitos(&wavf, &nts)?;
    log!(MARCA, "Música lista.");
    let partes = medida::etapa(&medido, "dibujar", || imagen(&trab, prueba, total))?;
    let lista: String = partes.iter().map(|p| format!("file '{}'\n", fname(p))).collect();
    write_atomic(&trab.join("lista.txt"), lista.as_bytes())?;
    let video = trab.join("video.mp4");
    ff(&sv![
        "-f", "concat", "-safe", "0", "-i", ps(&trab.join("lista.txt")), "-i", ps(&wavf), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest",
        ps(&video),
    ])?;
    let d = dur(&video);
    if prueba {
        println!("Prueba en {} ({d:.1} s)", ps(&video));
        return Ok(());
    }
    if d < 65.0 {
        bail!("El video quedó en {d:.1} s y debe durar al menos 65.");
    }
    let tags = TAGS.map(|t| format!("#{t}")).join(" ");
    let titulo = re!(r"(?m)^TITULO:[ \t]*(.{8,80})$").captures(&tema).map_or_else(|| gs(&obra, "titulo"), |m| m[1].trim().to_string());
    let credito = format!("Music: \"{}\", original.", mus.titulo);
    let preg = PREGUNTAS[historial().len() % PREGUNTAS.len()];
    let texto = tx!("construye.texto"; preg, canal(), credito);
    let punto = if titulo.ends_with(['.', '?', '!']) { "" } else { "." };
    let corto = format!("{titulo}{punto} {preg} {tags}");
    let base = format!("builds-{}", mus.clave);
    let ficha = json!({"musica": mus.clave, "obra": k, "lugar": obra["lugar"], "duracion": round(d, 2)});
    let redes_ = json!({"youtube_descripcion": format!("{texto}\n\n{tags}"), "facebook": corto, "instagram": corto, "tiktok": corto});
    let out = carpeta(&base, &titulo, &texto, redes_, &[("construcciones.json", dumps_in(&ficha, 1))])?;
    let seg = format!("{:.2}", (fin + 1.7).min(total - 1.0));
    ff(&sv!["-ss", seg, "-i", ps(&video), "-frames:v", "1", ps(&out.join("miniatura_vertical.png"))])?;
    // Una isla con `"revisar": true` en el mundo no sale hasta que el autor la vea: se quita `retener.txt` de su carpeta
    let retener = en_revision() || islas().get(k as usize - 1).is_some_and(|i| gb(i, "revisar"));
    if retener {
        write_atomic(&out.join("retener.txt"), "el autor lo revisa antes de publicar.\n".as_bytes())?;
    }
    let copia = out.join("video.mp4");
    std::fs::copy(&video, &copia)?;
    poner_marca(LOGO, &copia, 0.8, 0.3, &fina(1080));
        anotar(json!({"musica": mus.clave, "titulo": titulo, "obra": k, "lugar": obra["lugar"], "carpeta": fname(&out)}))?;
    partes.iter().for_each(|p| rm(p));
    log!(MARCA, "Video listo: {d:.1} s");
    for j in redes::agendar_nuevo(&out)? {
        log!(MARCA, "Agenda: {} {} {} {}", &base, gs(&j, "platform"), gs(&j, "scheduled_at"), gs(&j, "status"));
    }
    write_atomic(&out.join(redes::GUARDADO), "Video terminado: se agenda solo en cada red que se conecte.\n".as_bytes())?;
    if !retener && !conectado() {
        log!(MARCA, "{} todavía no tiene canal conectado: el video queda guardado y se agenda solo al conectarlo.", canal());
    }
    let quedan = musica_libre().len();
    if quedan < 2 {
        avisar(&format!("Quedan {quedan} canciones sin usar para las construcciones."));
    }
    let _ = std::fs::rename(medido.join("etapas.json"), out.join("etapas.json"));
    let _ = std::fs::remove_dir_all(&medido);
    medida::resumen(&out, &sello);
    println!("\nResultado en: {}", ps(&out));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn cancion(t: &str) -> Cancion {
        Cancion { clave: clave(t), titulo: t.into(), archivo: PathBuf::new() }
    }

    #[test]
    fn el_tema_trae_una_cancion_o_una_idea() {
        let v = [cancion("Dune Palace"), cancion("Amor Sunset")];
        let (m, p) = leer_tema("[CONSTRUCCIONES] TEMA FIJO: Amor Sunset.\nalgo", &v, &v);
        assert_eq!((m.unwrap().titulo.as_str(), p.as_str()), ("Amor Sunset", ""));
        let (m, p) = leer_tema("[CONSTRUCCIONES] TEMA FIJO: Un faro en una isla.\nalgo", &v, &v);
        assert_eq!((m.unwrap().titulo.as_str(), p.as_str()), ("Dune Palace", "Un faro en una isla"));
        let (m, p) = leer_tema("[CONSTRUCCIONES] TEMA FIJO: Amor Sunset.", &v[..1], &v);
        assert_eq!((m.unwrap().titulo.as_str(), p.as_str()), ("Dune Palace", ""));
        assert!(leer_tema("[CONSTRUCCIONES] TEMA FIJO: x.", &[], &[]).0.is_none());
        let suya = la_suya_primero(v.to_vec(), "amor sunset");
        assert_eq!(leer_tema("[CONSTRUCCIONES] TEMA FIJO: Isla 4 de 10: El faro.", &suya, &v).0.unwrap().titulo, "Amor Sunset");
        assert_eq!(leer_tema("[CONSTRUCCIONES] TEMA FIJO: Dune Palace.", &suya, &v).0.unwrap().titulo, "Dune Palace");
    }

    #[test]
    fn lo_que_esperaba_entra_al_final_de_la_cola() {
        let t = tempfile::tempdir().unwrap();
        let (a, b) = (t.path().join("esperando"), t.path().join("temas"));
        std::fs::create_dir_all(&a).unwrap();
        std::fs::create_dir_all(&b).unwrap();
        for (d, n) in [(&a, "002-construcciones-uno.txt"), (&a, "001-construcciones-dos.txt"), (&b, "007-youtube-x.txt")] {
            std::fs::write(d.join(n), n).unwrap();
        }
        assert_eq!(pasar(&a, &b), 2);
        let mut v: Vec<String> = ls(&b).iter().map(|p| fname(p)).collect();
        v.sort();
        assert_eq!(v, ["007-youtube-x.txt", "008-construcciones-dos.txt", "009-construcciones-uno.txt"]);
        assert!(ls(&a).is_empty());
    }

    #[test]
    fn las_islas_van_en_orden_y_ninguna_floja_pasa() {
        let v = islas();
        assert_eq!(v.len(), 10);
        assert!(v.iter().all(|i| arr(i, "pos").len() == 3 && gb(i, "cancion") && gb(i, "nombre") && gb(i, "lugar") && gf(&i["suelo"], "radio") <= 7.0));
        let h = |k: &[i64]| k.iter().map(|k| json!({"obra": k})).collect::<Vec<_>>();
        assert_eq!(turno(10, &h(&[])), Some(1));
        assert_eq!(turno(10, &h(&[1, 2])), Some(3));
        assert_eq!(turno(10, &h(&[1, 3])), Some(2));
        assert_eq!(turno(10, &h(&(1..=10).collect::<Vec<_>>())), None);
        assert_eq!(nota_menor(&json!({"nota": 9, "detalle": 8, "fondo": 5, "animacion": 8})), 5.0);
        assert_eq!(nota_menor(&json!({"nota": 9})), 0.0);
    }

    #[test]
    fn el_video_largo_no_deja_huecos_entre_islas() {
        let (t, total) = horario(&[70.0, 75.0]);
        assert_eq!(t, [0.0, 70.0 + COLA + VUELO]);
        assert_eq!(total, 70.0 + 75.0 + 2.0 * COLA + VUELO + CIERRE);
    }

    #[test]
    fn una_nota_por_instante_con_la_melodia_primero() {
        let mut p = musica::clasica("minueto");
        p.notas = vec![(1.0, 50, 0.8, 1), (1.0, 72, 2.0, 0), (2.0, 50, 0.8, 1)];
        assert_eq!(notas(&p, 1)["notas"], json!([[1.0, 72, 2.0], [2.0, 50, 0.8]]));
    }

    /// Las obras guardadas se arman, pasan la comprobación y traen su ficha.
    #[test]
    fn las_obras_guardadas_estan_completas() {
        for o in obras() {
            assert!(o.archivo.with_extension("png").is_file(), "{}", fname(&o.archivo));
            assert!(["nombre", "lugar", "titulo"].iter().all(|k| gb(&o.ficha, k)));
        }
    }
}
