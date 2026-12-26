//! Video completo en 3D: un agente escribe las tomas en Blender, se revisan, se dibujan y se montan con Remotion.
use crate::animacion::{KIT, Kit, corrector, miniatura, npx_remotion, plan_video};
use crate::blender::{bin, copiar_carpeta, permisos};
use crate::config::*;
use crate::ia::Agente;
use crate::media::{ff, watermark};
use crate::modelos::Ctx;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{log, re, sv, tx};
use anyhow::{Result, bail};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Mutex;

const FPS: f64 = 30.0;
type Tomas = Vec<(String, f64, f64)>;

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
fn dibujar_three(d: &Path) -> Result<()> {
    let guion = root("herramientas/three/dibuja.sh");
    if !guion.exists() {
        bail!("Falta herramientas/three/dibuja.sh para dibujar con Three.js");
    }
    let mut c = args("/bin/bash", &sv![ps(&guion), ps(d), "--muestras", env_or("VIDEO3D_MUESTRAS", "32")]);
    c.current_dir(d).env("BLENDER", bin()).env("TV_POLYHAVEN", root("herramientas/blender/polyhaven"));
    let o = run(&mut c, None, env_num("VIDEO3D_THREE_TIMEOUT", 10800))?;
    if !o.ok {
        bail!("Three.js no pudo dibujar todas las tomas: {}", tail(&o.fallo(), 400));
    }
    log!("video3d", "Video 3D: tomas dibujadas con Three.js.");
    Ok(())
}

/// Remotion se congela sin avisar si macOS no deja abrir alguna carpeta de arriba (pasó el 26 dic 2026).
fn carpetas_responden(d: &Path) -> Result<()> {
    for a in d.ancestors() {
        if !(1..=10).any(|_| run(Command::new("/bin/ls").arg(a), None, 30).is_ok()) {
            bail!("macOS no deja abrir {}: el montaje se quedaría congelado", a.display());
        }
    }
    Ok(())
}

/// Momento a mitad del video donde se pide el like, para poner la pausa animada.
pub fn buscar_pausa(lineas: &[Value], palabras: &[Value], dur: f64) -> Option<Value> {
    let pide = re!(r"(?i)\blikes?\b|me gusta|s[ií]gue(me|nos)\b");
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
    let sigue = en(re!(r"(?i)^s[ií]gue"));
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

fn pruebas(d: &Path, t: &Tomas, carpeta: &str) -> Result<(Vec<PathBuf>, Vec<String>)> {
    let out = d.join(carpeta);
    std::fs::create_dir_all(&out)?;
    let fotos = |n: &str| ls(&out).into_iter().filter(|p| ext(p) == "jpg" && fname(p).starts_with(&format!("{n}_"))).collect::<Vec<_>>();
    let mut err = vec![];
    for (n, ..) in t {
        if fotos(n).len() >= 3 {
            continue;
        }
        let o = blender(d, &sv!["--toma", n, "--salida", carpeta, "--rapida", "--pct", "35", "--cuadros", "6%,52%,96%"], 900)?;
        if o.contains("ERROR EN") || fotos(n).is_empty() {
            let e = errores(&o);
            err.push(format!("{n}: {}", if e.is_empty() { "no dibujó" } else { &e }));
        }
    }
    let mut hojas = vec![];
    for (i, g) in t.chunks(8).enumerate() {
        let l: String = g.iter().flat_map(|x| fotos(&x.0).into_iter().take(3)).map(|f| format!("file '{}'\n", fname(&f))).collect();
        if l.is_empty() {
            continue;
        }
        let (h, lst) = (out.join(format!("hoja{}.jpg", i + 1)), out.join(format!("l{i}.txt")));
        std::fs::write(&lst, l)?;
        let _ = ff(&sv!["-f", "concat", "-safe", "0", "-i", ps(&lst), "-vf", "scale=300:-1,tile=6x4:padding=4", "-frames:v", "1", ps(&h)]);
        if h.exists() {
            hojas.push(resolve(&h));
        }
    }
    Ok((hojas, err))
}

fn revisar(s: &Settings, d: &Path, t: &Tomas, hojas: &[PathBuf], comics: bool) -> Result<Value> {
    let orden: Vec<String> = t.iter().map(|(n, a, b)| format!("{n} ({a:.1}–{b:.1}s)")).collect();
    let l: Vec<String> = read_json(&d.join("tiempos.json")).map(|v| arr(&v, "lineas").iter().map(|l| gs(l, "texto")).collect()).unwrap_or_default();
    let h: Vec<String> = hojas.iter().map(|h| ps(h)).collect();
    let p = tx!("video3d.corrector.prompt"; h.join(", "), orden.join(", "), cut(&dumps(&json!(l)), 5000),
        if comics { tx!("video3d.comics") } else { "" });
    corrector(s, &tx!("video3d.corrector.system"), &p)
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
fn base(d: &Path, dur: f64, dst: &Path) -> Result<()> {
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

fn portada(ctx: &Ctx, m: &Value, slug: &str) -> Result<()> {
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

pub fn render(ctx: &Ctx, s: &Settings) -> Result<PathBuf> {
    let k = Kit::new(ctx)?;
    let three = con_three(&ctx.dir);
    let mut plan = plan_video(ctx, &k)?;
    let dur = gf(&plan, "duracion");
    let d = ctx.dir.join("video3d");
    std::fs::create_dir_all(&d)?;
    let d = resolve(&d);
    for f in ls(&motor()).iter().filter(|f| f.is_file()) {
        std::fs::copy(f, d.join(fname(f)))?;
    }
    copiar_carpeta(&motor().join("ejemplos"), &d.join("ejemplos"))?;
    let tiempos = json!({"dur": dur, "pausa": plan["pausa"], "lineas": plan["lineas"], "palabras": plan["palabras"], "sonido": plan["sonido"]});
    std::fs::write(d.join("tiempos.json"), dumps_in(&tiempos, 1))?;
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
    if three {
        extra += &std::fs::read_to_string(root("herramientas/three/encargo.txt")).unwrap_or_default();
    }
    extra += &crate::partes::referencias(&ctx.dir, &d);
    let mut t = tomas(&d);
    if t.as_ref().map_or(true, Vec::is_empty) {
        log!("video3d", "Video 3D completo: {dur:.1} s. El agente escribe y prueba las tomas (1-3 h)…");
        log!("video3d", "Video 3D (agente): {}", cut(&agente(s, &encargo(&plan, &extra), &d)?.replace('\n', " "), 400));
        t = tomas(&d);
    }
    let rehacer: i64 = env_num("TV_NOTA_REHACER", 4);
    for ronda in 0..3 {
        let mut fallos = match &t {
            Ok(t) => huecos(t, pausa.as_ref(), dur),
            Err(e) => vec![e.clone()],
        };
        let mut nota = json!({});
        if let (Ok(t), true) = (&t, fallos.is_empty()) {
            let (hojas, e) = pruebas(&d, t, &format!("pruebas{ronda}"))?;
            fallos = e;
            if fallos.is_empty() && !d.join("revisado.json").exists() {
                match revisar(s, &d, t, &hojas, red == "instagram") {
                    Ok(n) => {
                        ctx.save("revision_animacion.json", &n)?;
                        let p = strs(&n, "problemas");
                        log!("video3d", "Corrector de animación (3D, ronda {ronda}): nota {}/10 — {}", gs(&n, "nota"), cut(&p.join("; "), 400));
                        if gi(&n, "nota") <= rehacer && ronda < 2 {
                            fallos = p;
                        }
                        nota = n;
                    }
                    Err(e) => log!("video3d", "Corrector 3D: {}", cut(&e.to_string(), 150)),
                }
            }
        }
        if fallos.is_empty() {
            if !d.join("revisado.json").exists() {
                std::fs::write(d.join("revisado.json"), dumps(&nota))?;
            }
            break;
        }
        if ronda == 2 {
            bail!("El guion 3D sigue con fallos: {}", cut(&fallos.join("; "), 300));
        }
        log!("video3d", "Video 3D: hay que corregir → {}", cut(&fallos.join("; "), 300));
        agente(s, &tx!("video3d.render.t4"; fallos.join("\n- "), bin()), &d)?;
        t = tomas(&d);
    }
    let t = t.map_err(|e| anyhow::anyhow!("{e}"))?;
    log!("video3d", "Video 3D: dibujando {} tomas (2-3 h)…", t.len());
    if three { dibujar_three(&d)? } else { dibujar(&d, &t)? }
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
    let prob = read_json(&d.join("revisado.json")).map(|n| strs(&n, "problemas")).unwrap_or_default();
    acumular(ctx, "mejoras.md", "Lo que hay que mejorar respecto a los videos 3D anteriores", &prob, 30);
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
    fn pausa_del_like() {
        let l = [json!({"texto": "uno", "t0": 0.0, "t1": 20.0}), json!({"texto": "Dale like y sígueme", "t0": 25.0, "t1": 27.0}),
                 json!({"texto": "fin", "t0": 30.0, "t1": 60.0})];
        let w = [json!({"w": "like", "t0": 25.6}), json!({"w": "sígueme", "t0": 26.2})];
        let p = buscar_pausa(&l, &w, 60.0).unwrap();
        assert_eq!((gf(&p, "t0"), gf(&p, "t1"), gf(&p, "like"), gf(&p, "sigue")), (25.0, 27.12, 25.6, 26.2));
        assert!(buscar_pausa(&l[..1], &w, 60.0).is_none());
    }
}
