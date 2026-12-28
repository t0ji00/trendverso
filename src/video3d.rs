//! Video completo en 3D: un agente escribe las tomas en Blender, se revisan, se dibujan y se montan con Remotion.
use crate::animacion::{KIT, Kit, miniatura, npx_remotion, plan_video};
use crate::blender::{bin, copiar_carpeta, permisos};
use crate::config::*;
use crate::ia::Agente;
use crate::media::{ff, watermark};
use crate::medida::etapa;
use crate::modelos::{Ctx, Story};
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, log, re, sv, tx};
use anyhow::{Result, bail};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Mutex;

const FPS: f64 = 30.0;
pub type Tomas = Vec<(String, f64, f64)>;

fn motor() -> PathBuf {
    root("herramientas/blender/video3d")
}

pub fn pedido() -> bool {
    env_si("TV_3D_COMPLETO")
}

/// Motor que dibuja los cuadros: Three.js si está instalado, o Blender con VIDEO3D_MOTOR=blender.
/// Queda anotado en la carpeta del video para que al reanudarlo no cambie de motor.
fn con_three(dir: &Path) -> bool {
    let nota = dir.join("motor3d.txt");
    let pedido = std::env::var("VIDEO3D_MOTOR").ok().filter(|m| !m.is_empty());
    let anotado = || std::fs::read_to_string(&nota).ok().map(|t| t.trim().to_string());
    let motor = pedido.or_else(anotado).unwrap_or_else(|| {
        // Un video con cuadros sin nota es de antes de Three.js: lo termina Blender.
        let nuevo = ls(&dir.join("video3d/cuadros")).is_empty() && root("herramientas/three/dibuja.sh").exists();
        if nuevo { "three" } else { "blender" }.into()
    });
    let _ = std::fs::write(&nota, format!("{motor}\n"));
    motor == "three"
}

/// Dibuja las tomas con Three.js; sigue donde quedó si se cortó.
fn dibujar_three(d: &Path, extra: &[String]) -> Result<()> {
    let guion = root("herramientas/three/dibuja.sh");
    if !guion.exists() {
        bail!("Falta herramientas/three/dibuja.sh para dibujar con Three.js");
    }
    // Las tomas ya sacadas de Blender se guardan: la prueba y el dibujo final usan las mismas si el guion no cambió
    let mut v = sv![ps(&guion), ps(d), "--conserva", ps(&d.join("sacadas"))];
    v.extend_from_slice(extra);
    let mut c = args("/bin/bash", &v);
    c.current_dir(d).env("BLENDER", bin()).env("TV_POLYHAVEN", root("herramientas/blender/polyhaven"));
    let o = run(&mut c, None, env_num("VIDEO3D_THREE_TIMEOUT", 10800))?;
    if !o.ok {
        bail!("Three.js no pudo dibujar todas las tomas: {}", tail(&o.fallo(), 400));
    }
    Ok(())
}

/// Remotion se congela sin avisar si macOS no deja abrir alguna carpeta de arriba (pasó el 26 dic 2026).
pub fn carpetas_responden(d: &Path) -> Result<()> {
    for a in d.ancestors() {
        if !(1..=10).any(|_| run(Command::new("/bin/ls").arg(a), None, 30).is_ok()) {
            bail!("macOS no deja abrir {}: el montaje se quedaría congelado", a.display());
        }
    }
    Ok(())
}

/// Dónde el narrador susurra o sube la voz, para que la cámara lo siga (`voz_cam.py`). Se apaga con VIDEO3D_CAMARA_VOZ=0.
/// Las marcas vienen del guion y los segundos, de la voz grabada; `golpes` son las palabras gritadas.
pub fn tramos_de_voz(st: &Story, lineas: &[Value], palabras: &[Value]) -> Vec<Value> {
    if env("VIDEO3D_CAMARA_VOZ") == "0" {
        return vec![];
    }
    let mut o = vec![];
    for l in lineas {
        let (a, b) = (gf(l, "start"), gf(l, "end"));
        let linea = st.scenes.iter().find(|e| e.index == gi(l, "scene")).and_then(|e| e.lines.get(gi(l, "line") as usize));
        let pal: Vec<&Value> = palabras.iter().filter(|p| gf(p, "t0") >= a - 0.05 && gf(p, "t0") < b).collect();
        let Some(x) = linea.filter(|_| !pal.is_empty()) else { continue };
        // Las palabras del guion y las que se oyeron pueden no ser las mismas: se reparten por orden
        let tono = x.actuada();
        let cuenta = |t: &str| crate::pronuncia::sin_marcas(&crate::pronuncia::sin_tonos(t)).split_whitespace().count();
        let total = cuenta(tono).max(1);
        let cual = |pos: usize| pal[(cuenta(&tono[..pos]) * pal.len() / total).min(pal.len() - 1)];
        let marcas: Vec<(usize, String)> = re!(r"\{([^{}]*)\}").captures_iter(tono).map(|m| (m.get(0).unwrap().start(), m[1].trim().to_lowercase())).collect();
        for (i, (pos, m)) in marcas.iter().enumerate() {
            let (tipo, fuerza) = match m.as_str() {
                "susurro" => ("susurro", 1.0),
                "alarma" => ("grito", 1.0),
                "fuerte" => ("grito", 0.8),
                _ => continue,
            };
            let hasta = marcas.get(i + 1).map(|x| x.0);
            let t0 = if cuenta(&tono[..*pos]) == 0 { a } else { gf(cual(*pos), "t0") };
            let t1 = hasta.map_or(b, |h| gf(cual(h), "t0"));
            let golpes: Vec<f64> = re!(r"\*[^*]+\*")
                .find_iter(tono)
                .filter(|g| tipo == "grito" && g.start() > *pos && hasta.is_none_or(|h| g.start() < h))
                .map(|g| round(gf(cual(g.start()), "t0"), 3))
                .collect();
            if t1 - t0 > 0.3 {
                o.push(json!({"tipo": tipo, "fuerza": fuerza, "t0": round(t0, 3), "t1": round(t1, 3), "golpes": golpes}));
            }
        }
    }
    o
}

/// Momento a mitad del video donde se pide el like, para poner la pausa animada.
pub fn buscar_pausa(lineas: &[Value], palabras: &[Value], dur: f64) -> Option<Value> {
    let pide = re!(r"(?i)\blikes?\b|me gusta|\bfollow\b|s[ií]gue(me|nos)\b");
    let t0 = |i: usize| gf(&lineas[i], "t0");
    let i = (0..lineas.len())
        .filter(|&i| pide.is_match(&gs(&lineas[i], "texto")) && 0.22 * dur < t0(i) && t0(i) < 0.74 * dur)
        .min_by(|a, b| (t0(*a) / dur - 0.45).abs().total_cmp(&(t0(*b) / dur - 0.45).abs()))?;
    let a = t0(i);
    let sig = if i + 1 < lineas.len() { t0(i + 1) } else { dur };
    let b = (gf(&lineas[i], "t1") + 0.12).max(a + 2.0).min(sig - 0.02).min(a + 7.0);
    if b - a < 1.2 {
        return None;
    }
    let ws: Vec<&Value> = palabras.iter().filter(|w| (a - 0.05..b).contains(&gf(w, "t0"))).collect();
    let en = |r: &regex::Regex| ws.iter().find(|w| r.is_match(&gs(w, "w"))).map(|w| gf(w, "t0"));
    let sigue = en(re!(r"(?i)^s[ií]gue|^follow"));
    let like = en(re!(r"(?i)^likes?\b|^gusta")).unwrap_or(sigue.map_or(a + 0.9, |s| s - 0.45));
    let sigue = sigue.unwrap_or(like + 0.5);
    let r = |x| round(x, 3);
    Some(json!({"t0": r(a), "t1": r(b), "like": r(like.max(a + 0.3)), "sigue": r(sigue.min(b - 0.5))}))
}

fn cierre(plan: &Value) -> Value {
    let dur = gf(plan, "duracion");
    let fin: Vec<&Value> = arr(plan, "palabras").iter().filter(|w| gf(w, "t0") > dur - 9.0).collect();
    let en = |r: &regex::Regex, desde: f64| fin.iter().find(|w| gf(w, "t0") >= desde && r.is_match(&gs(w, "w"))).map(|w| gf(w, "t0"));
    let s = en(re!(r"(?i)^s[ií]g[ua]"), 0.0).unwrap_or(dur - 3.0);
    let red = en(re!(r"(?i)^redes|^cuentas"), s).unwrap_or(s + 0.6);
    json!({"t0": round((dur - 6.5).max(s - 0.35), 3), "sigue": round(red.min(dur - 0.9), 3)})
}

fn blender(d: &Path, a: &[String], secs: u64) -> Result<String> {
    let mut v = sv!["-b", "-P", "tomas.py", "--"];
    v.extend_from_slice(a);
    let o = run(args(&bin(), &v).current_dir(d).env("TV_POLYHAVEN", root("herramientas/blender/polyhaven")), None, secs)?;
    Ok(o.text() + &o.stderr)
}

fn errores(o: &str) -> String {
    if let Some(i) = o.find("Traceback") {
        let r = &o[i..];
        if let Some(f) = ["\nERROR EN", "\nBlender quit"].iter().filter_map(|k| r.find(k)).min() {
            return tail(&r[..f], 900);
        }
    }
    if o.contains("ERROR EN") { tail(o, 600) } else { String::new() }
}

/// Las tomas tienen que cubrir todo el video menos la pausa, sin huecos ni cruces.
fn huecos(t: &Tomas, pausa: Option<&Value>, dur: f64) -> Vec<String> {
    if t.is_empty() {
        return vec!["guion.py no tiene tomas".into()];
    }
    let (mut p, mut esp) = (vec![], 0.0f64);
    for (n, a, b) in t {
        if let Some(q) = pausa {
            let (x, y) = (gf(q, "t0"), gf(q, "t1"));
            if (esp - x).abs() < 0.034 {
                esp = y;
            }
            if *a < x - 0.034 && *b > x + 0.034 {
                p.push(format!("{n} pasa por encima de la pausa ({x}–{y}): tiene que terminar en {x}"));
            }
        }
        if (a - esp).abs() > 0.034 {
            p.push(format!("{n} empieza en {a:.2} y debía empezar en {esp:.2}"));
        }
        esp = *b;
    }
    if esp < dur - 0.04 {
        p.push(format!("la última toma termina en {esp:.2} y el video dura {dur:.2}"));
    }
    p
}

fn encargo(plan: &Value, extra: &str) -> String {
    let lin: Vec<String> =
        arr(plan, "lineas").iter().map(|l| format!("  [{:.2}–{:.2}] {}", gf(l, "t0"), gf(l, "t1"), gs(l, "texto"))).collect();
    let son: Vec<String> = arr(plan, "sonido")
        .iter()
        .take(40)
        .map(|e| format!("{}: {}", gs(e, "t"), gsd(e, "tipo", &gs(e, "type"))))
        .collect();
    let hay = |f: &str, t: &str| if motor().join(f).exists() { t.to_string() } else { String::new() };
    let p = &plan["pausa"];
    let pausa = if p.is_object() {
        format!(
            "de {} a {} s no se dibuja nada: una toma termina exactamente en {} y la siguiente empieza exactamente en {} con la misma pose y la misma acción",
            p["t0"], p["t1"], p["t0"], p["t1"]
        )
    } else {
        "este guion no la trae; no dejes huecos".into()
    };
    let d = format!("{:.2}", gf(plan, "duracion"));
    tx!("video3d.encargo.t";
        gs(plan, "titulo"),
        hay("mejoras.md", "Lee también mejoras.md: lo que salió flojo en los videos anteriores; en este no se repite."),
        hay("mejoras_logradas.md", "Lee mejoras_logradas.md: lo que cada video ya hizo mejor que el anterior; todo eso se mantiene."),
        lin.join("\n"), d, pausa, if son.is_empty() { "ninguno".into() } else { son.join("; ") }, extra, d, bin(), bin(), bin())
}

fn agente(s: &Settings, p: &str, d: &Path) -> Result<String> {
    let (per, m) = (permisos(), env_or("VIDEO3D_MODEL", "opus"));
    let mut a = Agente::new("toma3d", p, d);
    (a.tools, a.allowed, a.model, a.timeout) = ("Read,Write,Edit,Glob,Grep,Bash", &per, &m, env_num("VIDEO3D_TIMEOUT", 12600));
    Ok(cut(&a.run(s)?.0, 900))
}

/// Lee las tomas que declara guion.py, en orden.
fn tomas(d: &Path) -> Result<Tomas, String> {
    if !d.join("guion.py").exists() {
        return Err("falta guion.py".into());
    }
    let o = blender(d, &sv!["--lista", "tomas.json"], 300).map_err(|e| e.to_string())?;
    if !o.contains("LISTA") {
        let e = errores(&o);
        return Err(if e.is_empty() { tail(&o, 600) } else { e });
    }
    let v = read_json(&d.join("tomas.json")).unwrap_or_default();
    let mut t: Tomas = v
        .as_object()
        .into_iter()
        .flatten()
        .map(|(k, x)| (k.clone(), num(&x[0]).unwrap_or(0.0), num(&x[1]).unwrap_or(0.0)))
        .collect();
    t.sort_by(|a, b| a.1.total_cmp(&b.1));
    Ok(t)
}

/// Un cuadro de cada toma, solo para saber que todas dibujan.
fn pruebas(d: &Path, t: &Tomas, carpeta: &str) -> Result<Vec<String>> {
    let out = d.join(carpeta);
    std::fs::create_dir_all(&out)?;
    let hay = |n: &str| ls(&out).iter().any(|p| ext(p) == "jpg" && fname(p).starts_with(&format!("{n}_")));
    let mut err = vec![];
    for (n, ..) in t.iter().filter(|x| !hay(&x.0)) {
        let o = blender(d, &sv!["--toma", n, "--salida", carpeta, "--rapida", "--pct", "20", "--cuadros", "50%"], 900)?;
        if o.contains("ERROR EN") || !hay(n) {
            let e = errores(&o);
            err.push(format!("{n}: {}", if e.is_empty() { "no dibujó" } else { &e }));
        }
    }
    Ok(err)
}

/// Dibuja todas las tomas, primero las más largas, en varios carriles.
fn dibujar(d: &Path, t: &Tomas) -> Result<()> {
    std::fs::create_dir_all(d.join("cuadros"))?;
    let mut c = t.clone();
    c.sort_by(|a, b| (a.2 - a.1).total_cmp(&(b.2 - b.1)));
    let (cola, fallos) = (Mutex::new(c), Mutex::new(vec![]));
    let (pct, taa) = (env_or("VIDEO3D_PCT", "100"), env_or("VIDEO3D_MUESTRAS", "32"));
    std::thread::scope(|sc| {
        for _ in 0..env_num("VIDEO3D_CARRILES", 2) {
            sc.spawn(|| {
                loop {
                    let Some((n, a, b)) = cola.lock().unwrap().pop() else { return };
                    let lista = (1..=2).any(|i| {
                        let v = sv!["--toma", n, "--salida", "cuadros", "--pct", pct, "--taa", taa];
                        let o = blender(d, &v, (600.0 + (b - a) * FPS * 14.0) as u64).unwrap_or_else(|e| e.to_string());
                        if o.contains("TOMA LISTA") {
                            log!("video3d", "Video 3D: toma {n} lista ({} por dibujar).", cola.lock().unwrap().len());
                            return true;
                        }
                        let _ = std::fs::write(d.join(format!("error_{n}_{i}.log")), tail(&o, 6000));
                        false
                    });
                    if !lista {
                        fallos.lock().unwrap().push(n);
                    }
                }
            });
        }
    });
    let mut f = fallos.into_inner().unwrap();
    f.sort();
    if !f.is_empty() {
        bail!("Blender no pudo dibujar: {} (ver video3d/error_*.log)", f.join(", "));
    }
    Ok(())
}

/// Une los cuadros; donde falta alguno repite el anterior.
pub fn base(d: &Path, dur: f64, dst: &Path) -> Result<()> {
    let seq = d.join("seq");
    let _ = std::fs::remove_dir_all(&seq);
    std::fs::create_dir_all(&seq)?;
    let cuadros = resolve(&d.join("cuadros"));
    let mut ult = None;
    for f in 1..=(dur * FPS).ceil() as usize {
        let p = cuadros.join(format!("f{f:05}.jpg"));
        if p.exists() {
            ult = Some(p);
        }
        let Some(u) = &ult else { bail!("falta el primer cuadro") };
        std::os::unix::fs::symlink(u, seq.join(format!("{f:05}.jpg")))?;
    }
    ff(&sv![
        "-framerate", "30", "-i", ps(&seq.join("%05d.jpg")), "-filter_complex", tx!("video3d.acabado"), "-c:v", "libx264", "-preset", "fast",
        "-crf", "13", "-g", "30", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", ps(dst),
    ])?;
    let _ = std::fs::remove_dir_all(&seq);
    Ok(())
}

/// Cuadros de una toma, del primero al último.
fn rango(x: &(String, f64, f64)) -> (usize, usize) {
    ((x.1 * FPS).round() as usize + 1, (x.2 * FPS).round() as usize)
}

const MOMENTOS: usize = 6;

/// Prueba chica de cada toma con el motor final: seis momentos y, de cada uno, el cuadro de 0,2 s después.
fn vista(d: &Path, t: &Tomas, three: bool, carpeta: &str) -> Result<()> {
    if three {
        let n: Vec<&str> = t.iter().map(|x| x.0.as_str()).collect();
        return dibujar_three(d, &sv!["--vista", carpeta, "--momentos", MOMENTOS, "--muestras", 8, "--tomas", n.join(",")]);
    }
    let out = d.join(carpeta);
    std::fs::create_dir_all(&out)?;
    for x in t {
        let (a, b) = rango(x);
        let (m, paso) = momentos(a, b);
        let l: Vec<String> = m.iter().flat_map(|f| [f.to_string(), (f + paso).to_string()]).collect();
        let o = blender(d, &sv!["--toma", x.0, "--salida", carpeta, "--rapida", "--pct", "35", "--cuadros", l.join(",")], 1200)?;
        for (k, f) in m.iter().enumerate() {
            for (l, f) in [("a", *f), ("b", f + paso)] {
                let de = out.join(format!("{}_{f:05}.jpg", x.0));
                if !de.exists() {
                    bail!("{}: {}", x.0, tail(&errores(&o), 300));
                }
                std::fs::copy(de, out.join(format!("{}_{k}{l}.jpg", x.0)))?;
            }
        }
    }
    Ok(())
}

/// Seis momentos repartidos y cuánto adelantarse para ver qué se movió (igual que en dibuja.py).
fn momentos(a: usize, b: usize) -> (Vec<usize>, usize) {
    let paso = 6.min(b.saturating_sub(a) / 2);
    let largo = b.saturating_sub(paso).saturating_sub(a) as f64;
    ((0..MOMENTOS).map(|k| a + (largo * (k as f64 + 0.5) / MOMENTOS as f64) as usize).collect(), paso)
}

fn lista_ff(nombre: &Path, fotos: impl Iterator<Item = PathBuf>) -> Result<()> {
    let l: String = fotos.map(|f| format!("file '{}'\n", ps(&f))).collect();
    Ok(std::fs::write(nombre, l)?)
}

/// Por toma: seis momentos y, debajo, lo que se movió 0,2 s después; y su luz media.
fn tira(v: &Path, x: &(String, f64, f64)) -> Result<(PathBuf, i64)> {
    let (l1, l2, img) = (v.join(format!("{}_a.txt", x.0)), v.join(format!("{}_b.txt", x.0)), v.join(format!("{}.jpg", x.0)));
    lista_ff(&l1, (0..MOMENTOS).map(|k| v.join(format!("{}_{k}a.jpg", x.0))))?;
    lista_ff(&l2, (0..MOMENTOS).map(|k| v.join(format!("{}_{k}b.jpg", x.0))))?;
    ff(&sv![
        "-f", "concat", "-safe", "0", "-i", ps(&l1), "-f", "concat", "-safe", "0", "-i", ps(&l2), "-filter_complex",
        "[0:v]scale=300:-2,format=yuv420p,split[a][b];[b]format=gray[b1];[1:v]scale=300:-2,format=gray[c];\
         [b1][c]blend=all_mode=difference,lutyuv=y='min(val*8,255)',format=yuv420p,scale=150:-2,tile=6x1[m];[a]tile=6x1[h];[m]scale=1800:-2[n];[h][n]vstack",
        "-frames:v", "1", ps(&img),
    ])?;
    let a = sv!["-v", "error", "-i", ps(&img), "-vf", "crop=iw:ih/2:0:0,scale=1:1:flags=area,format=gray", "-f", "rawvideo", "-"];
    let luz = run(&mut args(&crate::media::ffmpeg(), &a), None, 60)?.stdout.first().map_or(-1, |x| *x as i64);
    Ok((resolve(&img), luz))
}

/// El revisor de video: una sola mirada a la prueba, con las tomas una por una y juntas para comparar lugares, luz y ropa.
fn revisar(s: &Settings, d: &Path, todas: &Tomas, nuevas: &Tomas, carpeta: &str, avisos: &[String], comics: bool) -> Result<Value> {
    let v = d.join(carpeta);
    let frases = read_json(&d.join("tiempos.json")).unwrap_or_default();
    let mut imgs = vec![];
    let mut orden = vec![];
    for x in nuevas {
        let (img, luz) = tira(&v, x)?;
        let dice: Vec<String> = arr(&frases, "lineas").iter().filter(|l| gf(l, "t1") > x.1 && gf(l, "t0") < x.2).map(|l| gs(l, "texto")).collect();
        orden.push(format!("{} ({:.1}–{:.1} s, luz {luz}): «{}»", x.0, x.1, x.2, cut(&dice.join(" "), 400)));
        imgs.push(ps(&img));
    }
    // Las hojas de comparación llevan todas las tomas; si es la segunda mirada, las que no cambiaron salen de la primera prueba
    let foto = |n: &str, k: usize| [&v, &d.join("vista0")].iter().map(|c| c.join(format!("{n}_{k}a.jpg"))).find(|p| p.exists());
    let mut hojas = vec![];
    for (i, g) in todas.chunks(9).enumerate() {
        let (l, h) = (v.join(format!("c{i}.txt")), v.join(format!("juntas{}.jpg", i + 1)));
        lista_ff(&l, g.iter().flat_map(|x| [foto(&x.0, 0), foto(&x.0, MOMENTOS - 1)]).flatten())?;
        ff(&sv!["-f", "concat", "-safe", "0", "-i", ps(&l), "-vf", "scale=260:-2,tile=6x3:padding=4", "-frames:v", "1", ps(&h)])?;
        hojas.push(ps(&resolve(&h)));
    }
    let nombres: Vec<&str> = todas.iter().map(|x| x.0.as_str()).collect();
    let av = if avisos.is_empty() { "ninguno".into() } else { avisos.join("\n- ") };
    let p = tx!("video3d.revisor.prompt"; imgs.join(", "), orden.join("\n"), hojas.join(", "), nombres.join(", "), av, ps(&resolve(&v)),
        if comics { tx!("video3d.comics") } else { "" });
    let mut n = crate::ia::Pedido::new("corrector_animacion", tx!("video3d.revisor.system"), &p, dato!("video3d", "REVISOR_SCHEMA"))
        .model(&env_or("MODEL_REVISOR_ANIM", "opus")).effort("medium").tools("Read").json(s)?;
    if let Some(l) = n["problemas"].as_array_mut() {
        l.retain(|x| todas.iter().any(|t| t.0 == gs(x, "toma")));
    }
    Ok(n)
}

fn texto_fallo(x: &Value) -> String {
    format!("{} ({}): {} → {}", gs(x, "toma"), gs(x, "tipo"), gs(x, "que_pasa"), gs(x, "arreglo"))
}

/// Lo que choca según las medidas de la escena, sin gastar IA.
fn choques(d: &Path, t: &Tomas) -> Vec<String> {
    let (cola, o) = (Mutex::new(t.clone()), Mutex::new(vec![]));
    std::thread::scope(|sc| {
        for _ in 0..2 {
            sc.spawn(|| {
                loop {
                    let Some(x) = cola.lock().unwrap().pop() else { return };
                    match blender(d, &sv!["--toma", x.0, "--choques"], 400) {
                        Ok(s) => o.lock().unwrap().extend(s.lines().filter_map(|l| l.strip_prefix("CHOQUE ")).map(String::from)),
                        Err(e) => log!("video3d", "Choques de {}: {}", x.0, cut(&e.to_string(), 120)),
                    }
                }
            });
        }
    });
    let mut o = o.into_inner().unwrap();
    o.sort();
    o
}

/// Una pasada del revisor antes de dibujar y una segunda solo a las tomas con fallos graves.
/// Devuelve lo que falló, también lo corregido, para que el siguiente video no lo repita.
#[allow(clippy::too_many_arguments)]
fn revision(ctx: &Ctx, s: &Settings, d: &Path, t: &Tomas, three: bool, pausa: Option<&Value>, dur: f64, comics: bool) -> Result<Vec<String>> {
    let hecho = d.join("revisado.json");
    if let Some(v) = read_json(&hecho) {
        return Ok(strs(&v, "problemas"));
    }
    log!("video3d", "Reviso los choques y preparo la prueba de {} tomas…", t.len());
    let av = etapa(&ctx.dir, "preparar revisión", || {
        let av = choques(d, t);
        vista(d, t, three, "vista0").map(|_| av)
    })?;
    let mut n = etapa(&ctx.dir, "revisar", || revisar(s, d, t, t, "vista0", &av, comics))?;
    let todos: Vec<String> = arr(&n, "problemas").iter().map(texto_fallo).collect();
    let graves: Vec<Value> = arr(&n, "problemas").iter().filter(|x| gb(x, "grave")).cloned().collect();
    log!("video3d", "Revisor de video: nota {}/10, {} graves de {} — {}", gs(&n, "nota"), graves.len(), todos.len(), cut(&todos.join("; "), 500));
    if !graves.is_empty() {
        let l: Vec<String> = graves.iter().map(texto_fallo).collect();
        let guion = std::fs::read(d.join("guion.py"))?;
        etapa(&ctx.dir, "corregir escenas", || agente(s, &tx!("video3d.revisor.arreglo"; l.join("\n- "), ps(&d.join("vista0")), bin()), d))?;
        let cambia: Tomas = t.iter().filter(|x| graves.iter().any(|g| gs(g, "toma") == x.0)).cloned().collect();
        let fallo = match tomas(d) {
            Ok(n) if n != *t => Some("cambió los tiempos de las tomas".to_string()),
            Ok(n) => huecos(&n, pausa, dur).first().cloned().or(vista(d, &cambia, three, "vista1").err().map(|e| e.to_string())),
            Err(e) => Some(e),
        };
        if let Some(f) = fallo {
            log!("video3d", "El arreglo no sirve ({}); dejo el guion como estaba.", cut(&f, 200));
            std::fs::write(d.join("guion.py"), guion)?;
            tomas(d).map_err(|e| anyhow::anyhow!("{e}"))?;
        } else {
            let m = etapa(&ctx.dir, "revisar", || revisar(s, d, t, &cambia, "vista1", &choques(d, &cambia), comics))?;
            let q: Vec<String> = arr(&m, "problemas").iter().filter(|x| gb(x, "grave")).map(texto_fallo).collect();
            log!("video3d", "Segunda mirada a {} tomas: {} graves — {}", cambia.len(), q.len(), cut(&q.join("; "), 400));
            if !q.is_empty() {
                let antes = std::fs::read(d.join("guion.py"))?;
                etapa(&ctx.dir, "corregir escenas", || agente(s, &tx!("video3d.revisor.arreglo"; q.join("\n- "), ps(&d.join("vista1")), bin()), d))?;
                let mal = match tomas(d) {
                    Ok(n) if n == *t => vista(d, &cambia, three, "vista2").err().map(|e| e.to_string()),
                    Ok(_) => Some("cambió los tiempos de las tomas".into()),
                    Err(e) => Some(e),
                };
                if let Some(f) = mal {
                    log!("video3d", "El segundo arreglo no sirve ({}); dejo el anterior.", cut(&f, 200));
                    std::fs::write(d.join("guion.py"), antes)?;
                    tomas(d).map_err(|e| anyhow::anyhow!("{e}"))?;
                }
            }
            n["segunda"] = m;
        }
    }
    n["detalle"] = n["problemas"].take();
    n["problemas"] = json!(todos);
    ctx.save("revision_animacion.json", &n)?;
    std::fs::write(hecho, dumps(&n))?;
    Ok(todos)
}

/// Luz media y firma de cada cuadro, en 32 × 56 puntos grises.
fn medir(cuadros: &Path, a: usize, b: usize) -> Result<Vec<Vec<u8>>> {
    let v = sv![
        "-v", "error", "-start_number", a, "-i", ps(&cuadros.join("f%05d.jpg")), "-frames:v", b - a + 1, "-vf", "scale=32:56:flags=area,format=gray",
        "-f", "rawvideo", "-"
    ];
    Ok(run(&mut args(&crate::media::ffmpeg(), &v), None, 300)?.stdout.chunks(32 * 56).map(<[u8]>::to_vec).collect())
}

/// Qué se ve mal en una toma ya dibujada, solo midiendo: cuadros que faltan, negros, destellos o imagen congelada.
fn medidas_malas(m: &[Vec<u8>], esperados: usize) -> Vec<String> {
    if m.len() < esperados {
        return vec![format!("faltan {} cuadros", esperados - m.len())];
    }
    let luz: Vec<f64> = m.iter().map(|x| x.iter().map(|p| *p as f64).sum::<f64>() / x.len().max(1) as f64).collect();
    let mut o = vec![];
    if luz.iter().all(|l| *l < 14.0) {
        o.push("casi negra".into());
    }
    // Un destello: un cuadro muy distinto de sus dos vecinos, que entre sí se parecen
    if let Some(k) = (1..luz.len().saturating_sub(1)).find(|k| {
        let (x, y, z) = (luz[k - 1], luz[*k], luz[k + 1]);
        (y - x).abs() > 18.0 && (y - z).abs() > 18.0 && (x - z).abs() < 8.0
    }) {
        o.push(format!("salto de luz en su cuadro {}", k + 1));
    }
    if m.len() >= 20 && m.windows(2).all(|w| w[0] == w[1]) {
        o.push("congelada".into());
    }
    o
}

/// Después de dibujar solo comprueba el programa. Lo que salió mal se borra y se dibuja otra vez, una sola vez.
fn comprobar_dibujo(d: &Path, t: &Tomas, three: bool) -> Result<Vec<String>> {
    let c = resolve(&d.join("cuadros"));
    let mirar = |l: &Tomas| -> Result<Vec<(usize, String)>> {
        let mut o = vec![];
        for (i, x) in l.iter().enumerate() {
            let (a, b) = rango(x);
            let q = medidas_malas(&medir(&c, a, b)?, b + 1 - a);
            if !q.is_empty() {
                o.push((i, format!("{}: {}", x.0, q.join(", "))));
            }
        }
        Ok(o)
    };
    let mal = mirar(t)?;
    if mal.is_empty() {
        log!("video3d", "Dibujo comprobado: sin cuadros perdidos, negros, congelados ni saltos de luz.");
        return Ok(vec![]);
    }
    let otra: Tomas = mal.iter().map(|(i, _)| t[*i].clone()).collect();
    log!("video3d", "Dibujo otra vez: {}", mal.iter().map(|x| x.1.as_str()).collect::<Vec<_>>().join("; "));
    for x in &otra {
        let (a, b) = rango(x);
        (a..=b).for_each(|f| rm(&c.join(format!("f{f:05}.jpg"))));
    }
    if three { dibujar_three(d, &muestras_finales())? } else { dibujar(d, &otra)? }
    let queda: Vec<String> = mirar(&otra)?.into_iter().map(|x| x.1).collect();
    if !queda.is_empty() {
        log!("video3d", "Sigue igual, así que es del guion: {}", queda.join("; "));
    }
    Ok(queda)
}

fn muestras_finales() -> Vec<String> {
    sv!["--muestras", env_or("VIDEO3D_MUESTRAS", "32")]
}

fn transiciones(m: &Value, t: &Tomas, pausa: Option<&Value>) -> Vec<Value> {
    let mut o: Vec<Value> = vec![];
    for x in arr(m, "transiciones") {
        let Some(q) = num(&x["t"]) else { continue };
        let Some(c) = t.iter().skip(1).map(|t| t.1).min_by(|a, b| (a - q).abs().total_cmp(&(b - q).abs())) else { continue };
        if (c - q).abs() > 0.4
            || pausa.is_some_and(|p| gf(p, "t0") - 0.5 < c && c < gf(p, "t1") + 0.1)
            || o.iter().any(|y| (c - gf(y, "t")).abs() < 0.6)
        {
            continue;
        }
        let tipo = gs(x, "tipo");
        let tipo = if ["circulo", "barrido", "zoom", "disuelve"].contains(&tipo.as_str()) { tipo } else { "disuelve".into() };
        o.push(json!({"t": round(c, 3), "tipo": tipo, "x": num(&x["x"]).unwrap_or(540.0), "y": num(&x["y"]).unwrap_or(860.0),
                      "dir": if num(&x["dir"]).unwrap_or(1.0) >= 0.0 { 1 } else { -1 }}));
    }
    o
}

pub fn portada(ctx: &Ctx, m: &Value, slug: &str) -> Result<()> {
    let p = &m["portada"];
    let png = KIT.join("out").join(format!("portada_{slug}.png"));
    rm(&png);
    let st = ctx.story()?;
    let mut t = gs(p, "texto");
    if t.is_empty() {
        t = st.scenes.first().map(|e| e.on_screen_text.clone()).filter(|t| !t.is_empty()).unwrap_or(st.title.clone());
    }
    let t: Vec<String> = t.to_uppercase().split_whitespace().take(6).map(String::from).collect();
    let props = json!({"foto": format!("runs/{slug}/miniatura3d.png"), "texto": t.join(" "), "resalta": gs(p, "resalta").to_uppercase(),
                       "abajo": truthy(p.get("abajo"))});
    let o = npx_remotion(&sv!["still", "src/video3d/index.tsx", "Portada3D", ps(&png), format!("--props={}", dumps(&props)), "--log=error"], 300)?;
    if !o.ok || !png.exists() {
        log!("video3d", "Portada 3D: no salió ({})", tail(&o.fallo(), 200));
        return Ok(());
    }
    for n in ["miniatura_palitos.png", "miniatura.png"] {
        std::fs::copy(&png, ctx.dir.join(n))?;
    }
    Ok(())
}

/// Guarda lo aprendido para los siguientes videos, lo nuevo arriba.
fn acumular(ctx: &Ctx, archivo: &str, titulo: &str, nuevas: &[String], tope: usize) {
    if nuevas.is_empty() {
        return;
    }
    let f = motor().join(archivo);
    let viejo = read_lossy(&f).unwrap_or_default();
    let id = cut(&ctx.nombre(), 13);
    let l: Vec<String> = nuevas
        .iter()
        .map(|n| format!("- ({id}) {n}"))
        .chain(viejo.lines().filter(|l| l.starts_with("- ") && !nuevas.iter().any(|n| l.ends_with(n))).map(String::from))
        .take(tope)
        .collect();
    let _ = write_atomic(&f, format!("# {titulo}\n{}\n", l.join("\n")).as_bytes());
}

/// Deja listo el taller de las tomas: el motor, los ejemplos y los tiempos.
fn preparar(ctx: &Ctx, plan: &Value) -> Result<PathBuf> {
    let dur = gf(plan, "duracion");
    let d = ctx.dir.join("video3d");
    std::fs::create_dir_all(&d)?;
    let d = resolve(&d);
    for f in ls(&motor()).iter().filter(|f| f.is_file()) {
        std::fs::copy(f, d.join(fname(f)))?;
    }
    copiar_carpeta(&motor().join("ejemplos"), &d.join("ejemplos"))?;
    let tiempos = json!({"dur": dur, "pausa": plan["pausa"], "lineas": plan["lineas"], "palabras": plan["palabras"], "sonido": plan["sonido"], "voz": plan["voz"]});
    std::fs::write(d.join("tiempos.json"), dumps_in(&tiempos, 1))?;
    Ok(d)
}

/// Escribe, prueba, revisa y dibuja las tomas. Devuelve la carpeta, las tomas y lo que salió flojo.
pub fn escenas(ctx: &Ctx, s: &Settings, plan: &Value, extra: &str) -> Result<(PathBuf, Tomas, Vec<String>)> {
    let three = con_three(&ctx.dir);
    let (d, dur, red) = (preparar(ctx, plan)?, gf(plan, "duracion"), ctx.red());
    let pausa = Some(plan["pausa"].clone()).filter(Value::is_object);
    let mut extra = extra.to_string();
    if three {
        extra += &std::fs::read_to_string(root("herramientas/three/encargo.txt")).unwrap_or_default();
    }
    extra += &crate::partes::referencias(&ctx.dir, &d);
    let mut t = tomas(&d);
    if t.as_ref().map_or(true, Vec::is_empty) {
        log!("video3d", "Video 3D completo: {dur:.1} s. El agente escribe y prueba las tomas (1-3 h)…");
        log!("video3d", "Video 3D (agente): {}", cut(&etapa(&ctx.dir, "escribir escenas", || agente(s, &encargo(plan, &extra), &d))?.replace('\n', " "), 400));
        t = tomas(&d);
    }
    for ronda in 0..3 {
        let mut fallos = match &t {
            Ok(t) => huecos(t, pausa.as_ref(), dur),
            Err(e) => vec![e.clone()],
        };
        if let (Ok(t), true) = (&t, fallos.is_empty()) {
            fallos = etapa(&ctx.dir, "comprobar escenas", || pruebas(&d, t, &format!("pruebas{ronda}")))?;
        }
        if fallos.is_empty() {
            break;
        }
        if ronda == 2 {
            bail!("El guion 3D sigue con fallos: {}", cut(&fallos.join("; "), 300));
        }
        log!("video3d", "Video 3D: hay que corregir → {}", cut(&fallos.join("; "), 300));
        etapa(&ctx.dir, "corregir escenas", || agente(s, &tx!("video3d.render.t4"; fallos.join("\n- "), bin()), &d))?;
        t = tomas(&d);
    }
    let t = t.map_err(|e| anyhow::anyhow!("{e}"))?;
    let vistos = revision(ctx, s, &d, &t, three, pausa.as_ref(), dur, red == "instagram")?;
    log!("video3d", "Video 3D: dibujando {} tomas (alrededor de 1 h)…", t.len());
    let quedan = etapa(&ctx.dir, "dibujar", || {
        if three { dibujar_three(&d, &muestras_finales())? } else { dibujar(&d, &t)? }
        log!("video3d", "Video 3D: tomas dibujadas.");
        comprobar_dibujo(&d, &t, three)
    })?;
    let _ = std::fs::remove_dir_all(d.join("sacadas"));
    Ok((d, t, quedan.into_iter().chain(vistos).collect()))
}

pub fn render(ctx: &Ctx, s: &Settings) -> Result<PathBuf> {
    let k = Kit::new(ctx)?;
    let mut plan = plan_video(ctx, &k)?;
    let dur = gf(&plan, "duracion");
    let red = ctx.red();
    let pausa = Some(plan["pausa"].clone()).filter(Value::is_object);
    let st = ctx.story()?;
    let ideas: Vec<String> =
        st.scenes.iter().map(|e| format!("  {}. {} — {}", e.index, e.on_screen_text, cut(&e.visual_prompt, 260))).collect();
    let mut extra = format!("{}\nIDEAS DEL GUIONISTA (puedes mejorarlas):\n{}\n", crate::crew::ordenes(&["Animador"]), ideas.join("\n"));
    extra += match red.as_str() {
        "instagram" => tx!("video3d.render.t"),
        "youtube" => tx!("video3d.render.t2"),
        "facebook" => tx!("video3d.render.t3"),
        _ => "",
    };
    let (d, t, flojo) = escenas(ctx, s, &plan, &extra)?;
    base(&d, dur, &k.public.join("base3d.mp4"))?;
    let m = read_json(&d.join("montaje.json")).unwrap_or(json!({}));
    let lista = |k: &str| if m[k].is_array() { m[k].clone() } else { json!([]) };
    plan["base"] = json!(format!("runs/{}/base3d.mp4", k.slug));
    plan["montaje"] = json!({
        "transiciones": transiciones(&m, &t, pausa.as_ref()), "titulos": lista("titulos"), "sin_subtitulos": lista("sin_subtitulos"),
        "cierre": cierre(&plan), "usuario": env_or("CHANNEL_HANDLE", "@mi_canal"),
    });
    std::fs::write(k.public.join("plan.json"), dumps_in(&plan, 1))?;
    let c = Some(gi(&m["portada"], "cuadro")).filter(|c| *c > 0).unwrap_or(60);
    let pc = d.join(format!("cuadros/f{c:05}.jpg"));
    let pc = if pc.exists() { pc } else { d.join("cuadros/f00060.jpg") };
    let _ = ff(&sv!["-i", ps(&pc), ps(&k.public.join("miniatura3d.png"))]);
    let (tmp, out) = (KIT.join("out").join(format!("{}_3d.mp4", k.slug)), ctx.dir.join("video.mp4"));
    rm(&tmp);
    carpetas_responden(&KIT)?;
    let o = npx_remotion(
        &sv!["render", "src/video3d/index.tsx", "Video3D", ps(&tmp), format!("--props={}", k.props()), "--concurrency=3", "--crf=17", "--log=error"],
        5400,
    )?;
    if !o.ok || !tmp.exists() {
        bail!("Montaje 3D falló: {}", tail(&o.fallo(), 300));
    }
    std::fs::rename(&tmp, &out)?;
    std::fs::write(ctx.dir.join("animacion.txt"), "3d completo\n")?;
    ctx.save("animacion.json", &json!({"pedida": "3d", "usada": "3d", "revision_visual": null}))?;
    let _ = ff(&sv!["-i", ps(&out), "-vf", "fps=1/4,scale=216:384,tile=8x4", "-frames:v", "1", ps(&ctx.dir.join("hoja_contacto.jpg"))]);
    let nueva = read_lossy(&d.join("mejora_nueva.txt")).unwrap_or_default();
    let nueva = cut(&nueva.split_whitespace().collect::<Vec<_>>().join(" "), 400);
    let nuevas: Vec<String> = Some(nueva).filter(|n| !n.is_empty()).into_iter().collect();
    acumular(ctx, "mejoras_logradas.md", "Lo que cada video hizo mejor que el anterior (se mantiene en los siguientes)", &nuevas, 40);
    let prob: Vec<String> = flojo.into_iter().map(|x| cut(&x, 350)).collect();
    acumular(ctx, "mejoras.md", "Lo que hay que mejorar respecto a los videos 3D anteriores", &prob, 40);
    portada(ctx, &m, &k.slug)?;
    if !ctx.dir.join("miniatura_palitos.png").exists() {
        if let Err(e) = miniatura(ctx, s, &format!("runs/{}/miniatura3d.png", k.slug)) {
            log!("video3d", "Miniatura: {e}");
        }
    }
    watermark(&ctx.dir, &out);
    if env("VIDEO3D_GUARDAR_CUADROS") != "1" {
        let _ = std::fs::remove_dir_all(d.join("cuadros"));
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tomas_sin_huecos() {
        let p = json!({"t0": 4.0, "t1": 6.0});
        let t = |v: &[(&str, f64, f64)]| v.iter().map(|x| (x.0.to_string(), x.1, x.2)).collect::<Tomas>();
        assert!(huecos(&t(&[("a", 0.0, 4.0), ("b", 6.0, 10.0)]), Some(&p), 10.0).is_empty());
        assert_eq!(huecos(&t(&[("a", 0.0, 5.0), ("b", 6.0, 9.0)]), Some(&p), 10.0).len(), 3);
        assert_eq!(huecos(&t(&[("a", 0.0, 3.0), ("b", 3.5, 10.0)]), None, 10.0).len(), 1);
    }

    #[test]
    fn momentos_dentro_de_la_toma() {
        for (a, b) in [(1, 90), (91, 100), (5, 7), (5, 5)] {
            let (m, p) = momentos(a, b);
            assert_eq!(m.len(), MOMENTOS);
            assert!(m.iter().all(|f| *f >= a && f + p <= b), "{a}-{b}: {m:?} +{p}");
        }
    }

    #[test]
    fn la_camara_sigue_la_voz() {
        let pal: Vec<Value> = "Son cinco años ¿Aceptas o te vas ya?".split(' ').enumerate().map(|(i, w)| json!({"w": w, "t0": i as f64, "t1": i as f64 + 0.8})).collect();
        let lin = [json!({"scene": 1, "line": 0, "start": 0.0, "end": 8.0, "text": ""})];
        let con = |tono: &str| {
            let st: Story = serde_json::from_value(json!({"title": "", "hook": "", "synopsis": "", "art_style": "", "characters": [], "caption": "", "hashtags": [], "scenes": [{"index": 1, "visual_prompt": "", "lines": [{"speaker": "N", "text": "Son cinco años. ¿Aceptas o te vas ya?", "tono": tono}]}]})).unwrap();
            tramos_de_voz(&st, &lin, &pal)
        };
        let v = con("{alarma} Son *cinco* años. {susurro} ¿Aceptas o te vas ya?");
        assert_eq!((gs(&v[0], "tipo"), gf(&v[0], "t0"), gf(&v[0], "t1"), v[0]["golpes"].clone()), ("grito".into(), 0.0, 3.0, json!([1.0])));
        assert_eq!((gs(&v[1], "tipo"), gf(&v[1], "t0"), gf(&v[1], "t1")), ("susurro".into(), 3.0, 8.0));
        assert!(con("{serio} Son cinco años. ¿Aceptas o te vas ya?").is_empty());
    }

    #[test]
    fn pausa_del_like() {
        let l = [json!({"texto": "uno", "t0": 0.0, "t1": 20.0}), json!({"texto": "Dale like y sígueme", "t0": 25.0, "t1": 27.0}),
                 json!({"texto": "fin", "t0": 30.0, "t1": 60.0})];
        let w = [json!({"w": "like", "t0": 25.6}), json!({"w": "sígueme", "t0": 26.2})];
        let p = buscar_pausa(&l, &w, 60.0).unwrap();
        assert_eq!((gf(&p, "t0"), gf(&p, "t1"), gf(&p, "like"), gf(&p, "sigue")), (25.0, 27.12, 25.6, 26.2));
        // «seguir» no es el momento del ícono: es «follow»
        let l = [json!({"texto": "uno", "t0": 0.0, "t1": 20.0}), json!({"texto": "Recuerda, tu like y tu follow me ayudan a seguir haciendo este tipo de videos", "t0": 25.0, "t1": 29.0}),
                 json!({"texto": "fin", "t0": 30.0, "t1": 60.0})];
        let w = [json!({"w": "like", "t0": 25.8}), json!({"w": "follow", "t0": 26.4}), json!({"w": "seguir", "t0": 27.3})];
        let p = buscar_pausa(&l, &w, 60.0).unwrap();
        assert_eq!((gf(&p, "t1"), gf(&p, "like"), gf(&p, "sigue")), (29.12, 25.8, 26.4));
        assert!(buscar_pausa(&l[..1], &w, 60.0).is_none());
    }

    #[test]
    fn mide_el_dibujo() {
        let c = |l: u8, m: u8| vec![l; 111].into_iter().chain([m]).collect::<Vec<u8>>();
        let bien: Vec<_> = (0..30).map(|k| c(90, k)).collect();
        assert!(medidas_malas(&bien, 30).is_empty());
        assert_eq!(medidas_malas(&bien, 32), ["faltan 2 cuadros"]);
        let mut salto = bien.clone();
        salto[10] = c(200, 0);
        assert_eq!(medidas_malas(&salto, 30), ["salto de luz en su cuadro 11"]);
        assert_eq!(medidas_malas(&vec![c(90, 0); 30], 30), ["congelada"]);
        assert_eq!(medidas_malas(&(0..30).map(|k| c(3, k)).collect::<Vec<_>>(), 30), ["casi negra"]);
    }
}
