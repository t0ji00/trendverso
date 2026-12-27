//! Agentes del guion y del montaje: verificador, pronunciación, arte, imágenes, director, sonido, descripciones y mejora.
use crate::config::*;
use crate::http;
use crate::ia::Pedido;
use crate::modelos::*;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, log, re, sv, tx};
use anyhow::{Result, bail};
use regex::{Captures, Regex};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use unicode_normalization::UnicodeNormalization;

/// Sin tildes
pub fn plano(t: &str) -> String {
    t.nfd().filter(|c| !unicode_normalization::char::is_combining_mark(*c)).collect()
}

fn lineas(st: &Story) -> Value {
    st.scenes
        .iter()
        .flat_map(|s| s.lines.iter().enumerate().map(|(n, l)| json!({"scene": s.index, "line": n, "text": l.text})))
        .collect()
}

fn linea<'a>(st: &'a mut Story, e: &Value) -> Option<&'a mut Line> {
    let (s, n) = (gi(e, "scene"), usize::try_from(gi(e, "line")).ok()?);
    st.scenes.iter_mut().rev().find(|x| x.index == s && n < x.lines.len()).map(|x| &mut x.lines[n])
}

pub fn hoy() -> String {
    chrono::Local::now().format("%d/%m/%Y").to_string()
}

// --- Órdenes y lecciones -------------------------------------------------------

/// Lo que hay bajo "## título" hasta la siguiente sección.
pub fn seccion(txt: &str, titulo: &str) -> Option<String> {
    let cab = format!("## {titulo}");
    let mut it = txt.split('\n').skip_while(|l| *l != cab);
    it.next()?;
    Some(it.take_while(|l| !l.starts_with("## ")).collect::<Vec<_>>().join("\n").trim().to_string())
}

pub fn lecciones(sec: &str) -> String {
    seccion(&read_lossy(&root("marca/lecciones.md")).unwrap_or_default(), sec).unwrap_or_default()
}

/// Órdenes de marca/pipeline.md para esos agentes, con las lecciones que les tocan.
pub fn ordenes(agentes: &[&str]) -> String {
    let Some(txt) = read_lossy(&root("marca/pipeline.md")) else { return String::new() };
    let mut ag: Vec<&str> = vec![];
    for a in agentes {
        let d = match *a {
            "Investigadores" | "Scout" | "Debate" | "Juez" => "Investigador",
            "Verificador" | "Revisión del guion" | "Pronunciación" | "Descripciones" | "Revisor" => "Guionista",
            "Director de arte" | "Imágenes de referencia" | "Director de escenas" | "Sonido" | "Tomas 3D (Blender)" | "Animador"
            | "Jefe de calidad" => "Editor",
            a => a,
        };
        if !ag.contains(&d) {
            ag.push(d);
        }
    }
    let mut secs = vec!["Reglas de todos"];
    if !env("TV_INTRO_TRAILER").is_empty() {
        secs.push("Intro tráiler");
    }
    if !env("TV_POCA_VOZ").is_empty() {
        secs.push("Poca voz (prueba)");
    }
    if ag.contains(&"Guionista") {
        secs.push("Lista del revisor");
    }
    secs.extend(&ag);
    let mut p: Vec<String> = secs.iter().filter_map(|s| Some(format!("[{s}]\n{}", seccion(&txt, s)?))).collect();
    let pl = env("TV_PLATAFORMA").to_uppercase();
    if !pl.is_empty() && !ag.contains(&"Investigador") {
        let busca = |ini: String| txt.lines().map(str::trim).find(|l| l.starts_with(&ini)).map(String::from);
        let b: Vec<String> =
            [busca(format!("- [{pl}]")), busca("Referencias a franquicias".into())].into_iter().flatten().collect();
        if !b.is_empty() {
            p.push(format!("[Nicho de esta red]\n{}", b.join("\n")));
        }
    }
    let r = crate::partes::regla();
    if !r.is_empty() {
        p.push(format!("[Dos partes]\n{r}"));
    }
    let r = crate::partes::regla_palitos();
    if !r.is_empty() {
        p.push(format!("[Estilo de este video: PALITOS PARA ADULTOS]\n{r}"));
    }
    let mut lec: Vec<String> = vec![];
    if let Some(l) = read_lossy(&root("marca/lecciones.md")) {
        for a in &ag {
            let ss: &[&str] = match *a {
                "Guionista" => &["Guion"],
                "Editor" => &["Animación y dibujo", "Voz y sonido"],
                "Miniatura" => &["Animación y dibujo"],
                "Investigador" | "Productor" => {
                    lec = vec![tail(l.trim(), 5000)];
                    break;
                }
                _ => continue,
            };
            for s in ss {
                let t = lecciones(s);
                let t = format!("{s}:\n{t}");
                if !t.ends_with(":\n") && !lec.contains(&t) {
                    lec.push(t);
                }
            }
        }
    }
    if !lec.is_empty() {
        p.push(tx!("crew.ordenes.t"; cut(&lec.join("\n"), 5000)));
    }
    format!("ÓRDENES DEL PIPELINE (marca/pipeline.md; mandan si algo choca):\n{}\n\n", p.join("\n"))
}

// --- Verificador -----------------------------------------------------------------

pub fn verificador(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let contexto = cut(&ctx.json("pick.json").map(|p| gs(&p["trend"], "summary")).unwrap_or_default(), 3000);
    let sys = tx!("crew.factchecker.run.system"; ordenes(&["Verificador"]));
    let p = tx!("crew.factchecker.run.prompt"; hoy(), contexto, dumps_in(&lineas(ctx.story()?), 1));
    let d = Pedido::new("verificador", &sys, &p, dato!("crew", "VERIFY_SCHEMA"))
        .model(&s.model_verify)
        .tools("WebSearch,WebFetch")
        .json(s)?;
    let st = ctx.story.as_mut().unwrap();
    for e in arr(&d, "edits") {
        let t = gs(e, "text").trim().to_string();
        if let Some(l) = linea(st, e).filter(|l| !t.is_empty() && t != l.text) {
            log!("verificador", "Corrijo escena {}: «{}» → «{}» ({})", gi(e, "scene"), cut(&l.text, 60), cut(&t, 60), cut(&gs(e, "reason"), 80));
            l.text = t;
            l.say.clear();
        }
    }
    if st.topic.is_empty() {
        st.topic = gs(&d, "topic").trim().into();
    }
    let ch = arr(&d, "checks");
    let mal = ch.iter().filter(|c| gs(c, "status") != "verificado").count();
    log!("verificador", "Datos revisados: {} · dudosos/falsos corregidos: {mal} · tema: {}", ch.len(), st.topic);
    ctx.save("factcheck.json", &d)?;
    ctx.save_story()
}

// --- Pronunciación ----------------------------------------------------------------

fn romano(r: &str) -> usize {
    let v: Vec<i64> = r.chars().map(|c| match c { 'I' => 1, 'V' => 5, _ => 10 }).collect();
    v.iter().enumerate().map(|(i, x)| if v.get(i + 1).is_some_and(|y| x < y) { -x } else { *x }).sum::<i64>() as usize
}

/// "Felipe II" → "Felipe segundo"; "Rocky IV" → "Rocky cuatro"
pub fn romanos_en_palabras(say: &str) -> String {
    let conv = |prev: &str, r: &str| -> Option<&'static str> {
        if r.is_empty() || !re!(r"^X{0,3}(IX|IV|V?I{0,3})$").is_match(r) {
            return None;
        }
        let n = romano(r);
        if !(1..=30).contains(&n) {
            return None;
        }
        let p = prev.to_lowercase();
        let rey = dato!("crew", "_REGIOS").as_array()?.iter().any(|x| x == p.trim_matches(['[', ']', ':', ',', '.']));
        dato!("crew", if rey && n <= 10 { "_ORD" } else { "_CARD" })[n].as_str()
    };
    let s = re!(r"\[\[en:([^\]]+)\]\]").replace_all(say, |m: &Captures| {
        re!(r"^(.*\S)\s+([IVX]+)$")
            .captures(m[1].trim_end())
            .filter(|c| c[2].len() > 1 || &c[2] == "V")
            .and_then(|c| Some(format!("[[en:{}]] {}", &c[1], conv(c[1].split_whitespace().last()?, &c[2])?)))
            .unwrap_or_else(|| m[0].to_string())
    });
    let re = re!(r"(\S+)\s+([IVX]+)");
    let (mut o, mut i) = (String::new(), 0);
    while let Some(m) = re.captures_at(&s, i) {
        let g = m.get(0).unwrap();
        let sigue = s[g.end()..].chars().next().is_some_and(|c| c.is_alphanumeric() || c == '_' || c == ']');
        let (p, r) = (&m[1], &m[2]);
        let suelta = r.len() == 1 && !(r == "V" && p.starts_with(char::is_uppercase));
        o.push_str(&s[i..g.start()]);
        match conv(p, r).filter(|_| !sigue && !suelta) {
            Some(w) => {
                o.push_str(&format!("{p} {w}"));
                i = g.end();
            }
            None => {
                let fin = m.get(1).unwrap().end();
                o.push_str(p);
                i = fin;
            }
        }
    }
    o + &s[i..]
}

pub fn pronunciacion(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let sys = tx!("crew.pronouncer.run.system"; ordenes(&["Pronunciación"]));
    let p = dumps_in(&lineas(ctx.story()?), 1);
    let d = Pedido::new("pronunciacion", &sys, &p, dato!("crew", "PRON_SCHEMA")).model(&s.model_pronounce).json(s)?;
    for e in arr(&d, "lines") {
        let t = gs(e, "say").trim().to_string();
        if let Some(l) = linea(ctx.story.as_mut().unwrap(), e).filter(|_| !t.is_empty()) {
            l.say = romanos_en_palabras(&t);
        }
    }
    log!("pronunciacion", "Pronunciación preparada para {} frases.", arr(&d, "lines").len());
    ctx.save_story()
}

/// Marca dónde susurrar, subir la voz o cambiar de tono. Solo toca las frases que aún no tienen marcas.
/// Si falla, el video sigue con la voz sin marcas.
pub fn tonos(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    // Con la voz ya grabada no se marca nada: cambiaría el audio de un video dibujado
    if ctx.dir.join("audio/voz.wav").exists() {
        return Ok(());
    }
    marcar_tonos(ctx, s)
}

pub fn marcar_tonos(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || s.voice_provider != "elevenlabs" || !crate::voz::modelo_actua(&s.elevenlabs_model) {
        return Ok(());
    }
    let Some(st) = ctx.story.as_ref().filter(|st| st.scenes.iter().flat_map(|e| &e.lines).any(|l| !l.marcada())) else { return Ok(()) };
    let l: Value = st
        .scenes
        .iter()
        .flat_map(|e| e.lines.iter().enumerate().map(|(n, l)| json!({"scene": e.index, "line": n, "say": l.voz()})))
        .collect();
    let sys = tx!("crew.tonos.system"; ordenes(&["Voz"]));
    let d = match Pedido::new("pronunciacion", &sys, &dumps_in(&l, 1), dato!("crew", "TONO_SCHEMA")).model(&s.model_pronounce).json(s) {
        Ok(d) => d,
        Err(e) => {
            log!("tonos", "Sin marcas de tono ({}); la voz sigue sin ellas.", cut(&e.to_string(), 160));
            return Ok(());
        }
    };
    let (mut n, mut mal) = (0, 0);
    for e in arr(&d, "lines") {
        let Some(l) = linea(ctx.story.as_mut().unwrap(), e).filter(|l| !l.marcada()) else { continue };
        let antes = std::mem::replace(&mut l.tono, gs(e, "tono").trim().to_string());
        if l.marcada() {
            n += 1;
        } else {
            l.tono = antes;
            mal += 1;
        }
    }
    log!("tonos", "Tono de voz marcado en {n} frases{}.", if mal > 0 { format!(" ({mal} descartadas: cambiaban las palabras)") } else { String::new() });
    ctx.save_story()
}

// --- Arte -------------------------------------------------------------------------

/// Últimos valores distintos de una clave en art.json de otros videos.
fn recientes(ctx: &Ctx, clave: &str) -> Vec<String> {
    let mut a: Vec<PathBuf> = ls(ctx.dir.parent().unwrap_or(Path::new(".")))
        .into_iter()
        .filter(|d| *d != ctx.dir)
        .map(|d| d.join("art.json"))
        .filter(|p| p.exists())
        .collect();
    a.sort_by(|x, y| mtime(y).total_cmp(&mtime(x)));
    let mut v: Vec<String> = vec![];
    for p in a {
        let k = read_json(&p).map(|j| gs(&j, clave)).unwrap_or_default();
        if !k.is_empty() && !v.contains(&k) {
            v.push(k);
        }
        if v.len() >= 3 {
            break;
        }
    }
    v
}

pub fn musica(ctx: &Ctx) -> Value {
    if let Some(m) = ctx.json("debate.json").map(|d| d["juez"]["music"].clone()).filter(Value::is_object) {
        return m;
    }
    let txt = ctx.json("plan.json").map(|p| gs(&p, "musica")).unwrap_or_default();
    let mut g = plano(&txt.to_lowercase());
    let has = |ks: &[&str]| ks.iter().any(|k| g.contains(k));
    let energy = if has(&["despecho", "suspens", "misterio", "tension", "noir", "detectiv", "intriga"]) {
        "suspenso"
    } else if has(&["epic", "orquest", "trailer", "heroic", "cinemat"]) {
        "epica"
    } else if has(&["melancol", "nocturn", "triste", "lento", "calma", "tranquil", "piano suave", "r&b", "rnb", "ambient"]) {
        "tranquila"
    } else if has(&["inspira", "emotiv", "esperanz", "country", "navidad"]) {
        "inspirador"
    } else if has(&["bailable", "house", "energ", "rapido", "rock", "electro", "fiesta"]) {
        "alta"
    } else {
        "media"
    };
    if has(&["reggaeton", "dembow", "romant", "pareja", "amor", "despecho"]) {
        g.push_str(" reggaeton romantico dembow latino");
    }
    if g.is_empty() {
        g = "pop electronico latino".into();
    }
    json!({"energy": energy, "bpm": 100, "genre": g, "why": format!("plan del Productor: {}", cut(&txt, 120))})
}

pub fn director_arte(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let st = ctx.story()?;
    let estilos = recientes(ctx, "style");
    let quedan = |k: &str, usados: &[String]| -> Value {
        let t = dato!("crew", k).as_array().unwrap();
        let q: Vec<Value> = t.iter().filter(|x| !usados.iter().any(|u| *x == u)).cloned().collect();
        if q.is_empty() { t.clone().into() } else { q.into() }
    };
    let mut sch = dato!("crew", "ART_SCHEMA").clone();
    sch["properties"]["style"]["enum"] = quedan("LEMO_STYLES", &estilos);
    sch["properties"]["look"]["enum"] = quedan("LOOKS", &recientes(ctx, "look"));
    let desc: Vec<String> = dato!("crew", "LOOK_DESC").as_object().unwrap().iter().map(|(k, v)| format!("{k}: {}", vs(v))).collect();
    let sys = tx!("crew.artdirector.run.system"; ordenes(&["Director de arte"]), desc.join("; "));
    let esc: Vec<Value> = st
        .scenes
        .iter()
        .map(|e| json!({"i": e.index, "beat": e.beat, "texto": e.on_screen_text, "lineas": textos(e)}))
        .collect();
    let p = dumps(&json!({"titulo": st.title, "tema": st.topic, "formato": st.format, "musica": musica(ctx), "escenas": esc}));
    let d = Pedido::new("director_arte", &sys, &p, &sch).model(&s.model_art).json(s)?;
    if !estilos.is_empty() {
        log!("arte", "Arte: estilos de los últimos videos {} → este usa otro.", estilos.join(", "));
    }
    ctx.save("art.json", &d)?;
    let wm = &d["watermark"];
    log!("arte", "Marca de agua: opacidad {:.2}", num(&wm["opacity"]).unwrap_or(0.55));
    log!("arte", "Arte: estilo {}, acento {} ({})", gs(&d, "style"), gs(&d, "accent"), cut(&gs(&d, "why"), 80));
    Ok(())
}

pub fn textos(e: &Scene) -> Vec<&str> {
    e.lines.iter().map(|l| l.text.as_str()).collect()
}

// --- Imágenes de referencia (Wikimedia Commons, licencia libre) ----------------------

fn sin_html(s: &str) -> String {
    cut(re!(r"<[^>]+>").replace_all(s, "").trim(), 120)
}

fn busca_foto(b: &Value, n: usize, out: &Path) -> Result<Option<Value>> {
    const UA: (&str, &str) = ("User-Agent", "TrendversoBot/1.0 (https://github.com/t0ji00/trendverso)");
    let q = http::form(&[
        ("action", "query"), ("format", "json"), ("generator", "search"), ("gsrnamespace", "6"), ("gsrlimit", "6"),
        ("gsrsearch", &format!("{} filetype:bitmap", gs(b, "q"))), ("prop", "imageinfo"),
        ("iiprop", "url|extmetadata|size|mime"), ("iiurlwidth", "1080"),
    ]);
    let d = http::get(&format!("https://commons.wikimedia.org/w/api.php?{q}"), &[UA], 20)?.json()?;
    let mut ps: Vec<&Value> = d["query"]["pages"].as_object().map(|o| o.values().collect()).unwrap_or_default();
    ps.sort_by_key(|p| p["index"].as_i64().unwrap_or(99));
    for p in ps {
        let ii = &p["imageinfo"][0];
        let meta = |k: &str| sin_html(&gs(&ii["extmetadata"][k], "value"));
        let lic = meta("LicenseShortName");
        let l = lic.to_lowercase();
        let libre = dato!("crew", "OK_LICENSES").as_array().unwrap().iter().any(|k| l.contains(&vs(k)));
        if !libre || !matches!(gs(ii, "mime").as_str(), "image/jpeg" | "image/png") || gi(ii, "width") < 600 {
            continue;
        }
        let Ok(r) = http::get(&gsd(ii, "thumburl", &gs(ii, "url")), &[UA], 30) else { continue };
        if !r.ok() {
            continue;
        }
        let f = format!("ref_{n:02}.jpg");
        write_atomic(&out.join(&f), &r.body)?;
        let autor = Some(meta("Artist")).filter(|a| !a.is_empty()).unwrap_or("desconocido".into());
        return Ok(Some(json!({
            "file": format!("refs/{f}"), "scene": b["scene"], "uso": b["uso"], "para": b["para"],
            "titulo": gs(p, "title").replace("File:", ""), "autor": autor, "licencia": lic, "fuente": gs(ii, "descriptionurl"),
        })));
    }
    Ok(None)
}

fn fotos_propias(st: &Story, out: &Path) -> Vec<Value> {
    let dir = root("marca/fotos");
    let norm = |t: &str| plano(t).chars().filter(char::is_ascii).collect::<String>().to_lowercase();
    let cred: std::collections::HashMap<String, String> = read_lossy(&dir.join("creditos.txt"))
        .unwrap_or_default()
        .lines()
        .filter(|l| !l.trim().starts_with('#'))
        .filter_map(|l| l.split_once('='))
        .map(|(a, b)| (a.trim().into(), b.trim().into()))
        .collect();
    let mut res = vec![];
    for f in ls(&dir) {
        let e = ext(&f);
        if !matches!(e.as_str(), "jpg" | "jpeg" | "png") || res.len() >= 3 {
            continue;
        }
        let nombre = stem(&f);
        let k = re!(r"\s*\(\d+\)$").replace(&nombre, "");
        let k = norm(&re!(r"[_\-]+").replace_all(&k, " ")).trim().to_string();
        let Some(sc) = st.scenes.iter().find(|sc| !k.is_empty() && norm(&format!("{} {}", sc.on_screen_text, textos(sc).join(" "))).contains(&k))
        else {
            continue;
        };
        let d = format!("foto_{:02}.{e}", res.len() + 1);
        if std::fs::copy(&f, out.join(&d)).is_err() {
            continue;
        }
        let c = cred.get(&fname(&f)).cloned();
        res.push(json!({
            "file": format!("refs/{d}"), "scene": sc.index, "uso": "insertar",
            "para": format!("foto real de {nombre} cuando se le menciona (marco limpio, entra con zoom suave)"),
            "titulo": fname(&f), "autor": c.clone().unwrap_or("aportada por Trendverso".into()),
            "licencia": "con permiso", "fuente": c.unwrap_or_default(),
        }));
    }
    res
}

pub fn imagenes_ref(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let st = ctx.story()?;
    let sys = tx!("crew.imagescout.run.system"; ordenes(&["Imágenes de referencia"]));
    let esc: Vec<Value> = st.scenes.iter().map(|e| json!({"i": e.index, "texto": e.on_screen_text, "lineas": textos(e)})).collect();
    let p = dumps(&json!({"titulo": st.title, "tema": st.topic, "escenas": esc}));
    let plan = Pedido::new("director_arte", &sys, &p, dato!("crew", "REFS_SCHEMA")).model(&s.model_art).effort("low").json(s)?;
    let out = ctx.dir.join("refs");
    std::fs::create_dir_all(&out)?;
    let mut v = vec![];
    for b in arr(&plan, "busquedas") {
        match busca_foto(b, v.len() + 1, &out) {
            Ok(f) => v.extend(f),
            Err(e) => log!("imagenes", "Imágenes: búsqueda «{}» falló ({e})", gs(b, "q")),
        }
    }
    v.extend(fotos_propias(st, &out));
    let l: Vec<String> = v.iter().map(|r| format!("{}:{}", gs(r, "uso"), cut(&gs(r, "para"), 25))).collect();
    log!("imagenes", "Imágenes: {} de referencia/inserción con licencia libre ({}).", v.len(), if l.is_empty() { "ninguna".into() } else { l.join(", ") });
    ctx.save("refs.json", &v)
}

// --- Director de escenas -------------------------------------------------------------

pub fn director(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let st = ctx.story()?;
    let Some(t) = ctx.json("audio/timing.json") else { bail!("falta audio/timing.json") };
    let art = ctx.json("art.json").unwrap_or_default();
    let pal: Vec<String> = arr(&t, "words").iter().map(|w| format!("{}@{:.2}", gs(w, "w"), gf(w, "t0"))).collect();
    let desglose: Vec<&str> = ctx
        .resumen()
        .lines()
        .filter(|l| ["Desglose del video viral", "Formato del video viral", "Técnicas de los videos virales"].iter().any(|p| l.starts_with(p)))
        .collect();
    let esc: Vec<Value> = arr(&t, "scenes")
        .iter()
        .zip(&st.scenes)
        .map(|(a, e)| {
            json!({"i": a["index"], "inicio": a["start"], "fin": a["end"], "beat": e.beat, "paso": e.step, "texto": e.on_screen_text,
                   "clave": e.keyword, "lineas": textos(e)})
        })
        .collect();
    let sys = tx!("crew.director.run.system"; ordenes(&["Director de escenas"]));
    let p = dumps(&json!({
        "tema": st.topic, "desglose_video_viral": cut(&desglose.join("\n"), 2500), "estilo": art["style"], "acento": art["accent"],
        "mascota_por_escena": art["mascot"], "duracion": t["duration"], "escenas": esc, "palabras": pal.join(" "),
    }));
    let mut d = Pedido::new("director_escenas", &sys, &p, dato!("crew", "DIRECTOR_SCHEMA")).model(&s.model_director).json(s)?;
    d["duration"] = t["duration"].clone();
    ctx.save("storyboard.json", &d)?;
    let n = |k| arr(&d, k).len();
    log!("director", "Storyboard: {} tomas, {} efectos, {} momentos de mascota.", n("shots"), n("sfx"), n("mascot"));
    Ok(())
}

// --- Sonido ----------------------------------------------------------------------------

pub fn sonido(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() {
        return Ok(());
    }
    let m = musica(ctx);
    let pista = crate::google::preparar_musica(ctx, &m);
    let r = crate::sonido::mezclar(&ctx.dir, &m, pista.as_deref());
    if let Err(e) = r {
        log!("sonido", "El diseñador de sonido falló ({}); sigo solo con la voz.", cut(&e.to_string(), 300));
        std::fs::copy(ctx.dir.join("audio/voz.wav"), ctx.dir.join("audio/mix.wav"))?;
        return ctx.save("audio/sound_report.json", &json!({"sfx": 0, "error": cut(&e.to_string(), 300)}));
    }
    let r = ctx.json("audio/sound_report.json").unwrap_or_default();
    log!("sonido", "Mezcla lista: música {} {} BPM · {} efectos ({} movidos fuera de la voz).", gs(&r, "genre"), gi(&r, "bpm"), gi(&r, "sfx"), gi(&r, "moved"));
    Ok(())
}

/// Instala en el entorno de voz lo que falte (faster-whisper, yt-dlp).
pub fn asegurar(paquetes: &[&str]) -> Result<()> {
    let py = ps(&py_voz());
    let falta: Vec<&str> = paquetes
        .iter()
        .filter(|p| !run(&mut args(&py, &sv!["-c", format!("import {}", p.replace('-', "_"))]), None, 120).is_ok_and(|o| o.ok))
        .copied()
        .collect();
    if falta.is_empty() {
        return Ok(());
    }
    let pip = || {
        let mut a = sv!["-m", "pip", "install", "-q"];
        a.extend(falta.iter().map(|x| x.to_string()));
        args(&py, &a)
    };
    let ok = |c: &mut std::process::Command| run(c, None, 1800).is_ok_and(|o| o.ok);
    if ok(&mut pip()) {
        return Ok(());
    }
    if let Some(uv) = find_bin("uv") {
        let mut a = sv!["pip", "install", "--python", py, "-q"];
        a.extend(falta.iter().map(|x| x.to_string()));
        if ok(&mut args(&uv, &a)) {
            return Ok(());
        }
    }
    let _ = run(&mut args(&py, &sv!["-m", "ensurepip", "-q"]), None, 300);
    if ok(&mut pip()) {
        return Ok(());
    }
    bail!("No pude instalar {falta:?} en .venv-voz")
}

// --- Descripciones -----------------------------------------------------------------------

pub fn descripciones(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() || ctx.story.is_none() {
        return Ok(());
    }
    let st = ctx.story()?;
    let sys = tx!("crew.captioner.run.system"; ordenes(&["Descripciones"]));
    let guion: Vec<&str> = st.scenes.iter().flat_map(textos).collect();
    let esc: Vec<Value> = st.scenes.iter().enumerate().map(|(i, e)| json!({"n": i + 1, "voz": textos(e).join(" ")})).collect();
    let p = dumps(&json!({
        "titulo": st.title, "tema": st.topic, "gancho": st.hook, "guion": guion, "escenas": esc,
        "verificacion": ctx.json("factcheck.json").unwrap_or(json!({})),
    }));
    let p = cut(&p, 12000);
    let mut d = Pedido::new("descripciones", &sys, &p, dato!("crew", "CAPTION_SCHEMA")).model(&s.model_review).effort("low").json(s)?;
    let t = gs(&d, "youtube_titulo");
    d["youtube_titulo"] = json!(re!(r"(?i)^(Resumen de (?:pel[ií]cula|serie):\s*){2,}").replace(t.trim(), "$1"));
    let g = |k| gs(&d, k);
    let mut md = format!(
        "# Descripciones — {}\n\n## Facebook\n{}\n\n## Instagram\n{}\n\n## YouTube Shorts\n**Título:** {}\n\n{}\n\n## TikTok\n{}\n",
        st.title, g("facebook"), g("instagram"), g("youtube_titulo"), g("youtube_descripcion"), g("tiktok")
    );
    let refs = ctx.json("refs.json").unwrap_or_default();
    let cr: Vec<String> = refs
        .as_array()
        .into_iter()
        .flatten()
        .filter(|r| gs(r, "uso") == "insertar")
        .map(|r| format!("- {} — {} · {} · {}", gs(r, "titulo"), gs(r, "autor"), gs(r, "licencia"), gs(r, "fuente")))
        .collect();
    if !cr.is_empty() {
        md += &format!("\n## Créditos de imágenes (añádelos al final de la descripción)\n{}\n", cr.join("\n"));
    }
    write_atomic(&ctx.dir.join("descripciones.md"), md.as_bytes())?;
    ctx.save("descripciones.json", &d)?;
    for k in ["facebook", "instagram"] {
        let n = g(k).trim().chars().count();
        if n > 400 {
            log!("descripciones", "Meta Insights: caption de {k} tiene {n} chars (> 400 recomendados); considera acortarlo.");
        }
    }
    log!("descripciones", "Descripciones listas → descripciones.md");
    Ok(())
}

// --- Mejora continua ------------------------------------------------------------------------

/// Saca lecciones de cada video para el siguiente (marca/lecciones.md).
pub fn mejora(ctx: &Ctx, s: &Settings) -> Result<()> {
    // Con solo la voz no hay video que evaluar: no se tocan las lecciones
    if crate::config::env_si("TV_SOLO_VOZ") {
        return Ok(());
    }
    if s.is_mock() {
        return Ok(());
    }
    let marca = root("marca");
    let leer = |n: &str| read_lossy(&marca.join(n)).unwrap_or_default();
    let ear = ctx.json("audio/ear.json").unwrap_or_default();
    let mal: Vec<Value> = ear
        .as_object()
        .into_iter()
        .flat_map(|o| o.values())
        .filter(|v| v.is_object() && num(&v["parecido"]).filter(|x| *x != 0.0).unwrap_or(1.0) < 0.93)
        .take(20)
        .map(|v| json!({"texto": v["texto"], "se_oyó": v["dicho"]}))
        .collect();
    let rev = ctx.json("review.json").unwrap_or_default();
    let sys = tx!("crew.improver.run.system"; ordenes(&["Jefe de calidad"]));
    let p = dumps(&json!({
        "lecciones_previas": tail(&leer("lecciones.md"), 6000), "feedback_autor": tail(&leer("feedback.txt"), 3000),
        "revisor": {"puntuacion": rev["quality_score"], "problemas": rev["issues"]}, "oido_mal_escuchado": mal,
    }));
    let d = Pedido::new("lecciones", &sys, &p, dato!("crew", "LEARN_SCHEMA")).model(&s.model_editor).effort("low").json(s)?;
    let mut md = String::from("# Lecciones de Trendverso (se actualizan solas después de cada video)\n");
    for (k, t) in [("animacion", "Animación y dibujo"), ("voz", "Voz y sonido"), ("guion", "Guion")] {
        md += &format!("\n## {t}\n");
        for x in strs(&d, k) {
            md += &format!("- {x}\n");
        }
    }
    write_atomic(&marca.join("lecciones.md"), md.as_bytes())?;
    let hay = leer("pronunciacion.txt");
    let low = hay.to_lowercase();
    let nuevas: Vec<String> = arr(&d, "pronunciacion")
        .iter()
        .filter(|p| !gs(p, "escrito").trim().is_empty() && !low.contains(&gs(p, "escrito").to_lowercase()))
        .map(|p| format!("{} = {}", gs(p, "escrito"), gs(p, "dice")))
        .collect();
    if !nuevas.is_empty() {
        write_atomic(&marca.join("pronunciacion.txt"), format!("{hay}\n{}\n", nuevas.join("\n")).as_bytes())?;
    }
    let n = |k| arr(&d, k).len();
    log!("mejora", "Mejora: {} lecciones de animación, {} de voz, {} de guion; {} pronunciaciones nuevas.", n("animacion"), n("voz"), n("guion"), nuevas.len());
    Ok(())
}

/// Primera captura de una expresión hecha al vuelo.
pub fn cap(r: &str, t: &str) -> Option<String> {
    Regex::new(r).ok()?.captures(t).map(|c| c[1].to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn romanos() {
        assert_eq!(romanos_en_palabras("Felipe II y [[en:Rocky IV]] ganan"), "Felipe segundo y [[en:Rocky]] cuatro ganan");
        assert_eq!(romanos_en_palabras("Luis XIV y yo, I guess"), "Luis catorce y yo, I guess");
        assert_eq!(romanos_en_palabras("Star Wars V llegó"), "Star Wars cinco llegó");
    }

    #[test]
    fn secciones() {
        let t = "# x\n## Guion\n- a\n- b\n## Otra\nc";
        assert_eq!(seccion(t, "Guion").unwrap(), "- a\n- b");
        assert_eq!(seccion(t, "Otra").unwrap(), "c");
        assert!(seccion(t, "Nada").is_none());
    }
}
