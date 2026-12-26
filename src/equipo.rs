//! Los agentes del flujo: Investigador, Productor, Guionista, Corrector de guion, Editor, Miniatura y Evaluador.
use crate::animacion::normalizar;
use crate::blender;
use crate::config::*;
use crate::crew::{self, ordenes, seccion};
use crate::ia::{Agente, Pedido};
use crate::modelos::*;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, guion, log, montaje, partes, re, tx, viral, voz};
use anyhow::{Result, anyhow};
use serde_json::{Value, json};
use std::path::Path;

fn red() -> String {
    env("TV_PLATAFORMA")
}

/// Carpetas de output/ de la más nueva a la más vieja.
fn corridas() -> Vec<std::path::PathBuf> {
    let mut v: Vec<_> = ls(&root("output")).into_iter().filter(|d| d.is_dir() && fname(d).starts_with('2')).collect();
    v.reverse();
    v
}

fn guia_finanzas() -> String {
    format!("\n{}", read_lossy(&root("marca/guia_finanzas.md")).unwrap_or_default().trim())
}

fn plan(ctx: &Ctx) -> Option<Value> {
    ctx.json("plan.json").filter(|p| p.as_object().is_some_and(|o| !o.is_empty()))
}

fn plan_texto(p: &Value) -> String {
    format!("PLAN DE PRODUCCIÓN (del Productor; síguelo):\n{}", dumps_in(p, 1))
}

// --- Investigador -----------------------------------------------------------------------

/// Todo lo que ya se hizo, para no repetir.
fn catalogo() -> Vec<String> {
    let mut o = vec![];
    for d in ls(&root("videos")).iter().filter(|d| d.is_dir() && fname(d) != "Para revisar") {
        o.extend(ls(d).iter().filter(|x| x.is_dir()).map(|x| format!("{}: {}", fname(d), fname(x))));
    }
    o.sort();
    for d in corridas().iter().rev() {
        let t = read_json(&d.join("story.json")).map(|s| gs(&s, "title")).unwrap_or_default();
        if !t.trim().is_empty() {
            o.push(format!("hecho: {}", cut(t.trim(), 90)));
        }
    }
    o
}

fn formato_obligado() -> String {
    let nf = env("TV_NICHO_FILE");
    let nf = if nf.is_empty() { logs().join("nicho_forzado.txt") } else { nf.into() };
    let f = read_lossy(&nf).map(|t| tx!("researchers.formato_obligado._forz"; t.trim())).unwrap_or_default();
    f + &tx!("researchers.formato_obligado.tema"; "", catalogo().join(" | ")) + tx!("researchers.formato_obligado.humor")
}

fn contexto(s: &Settings) -> String {
    let largo = if s.video_format == "largo" {
        "un video LARGO de YouTube (5-10 minutos, horizontal)"
    } else {
        "un video vertical de 60-70 s"
    };
    let t = env("TEMA_FIJO").replace("(reintento)", "");
    let extra = if t.trim().is_empty() { String::new() } else { tx!("researchers.context.extra"; t.trim()) };
    let hoy = format!("{}, {}", crew::hoy(), chrono::Local::now().format("%H:%M"));
    tx!("researchers.context.t"; s.language, hoy, largo, extra)
}

fn replica_viral() -> String {
    let g = tx!("equipo.gancho_aprendizaje");
    match red().as_str() {
        "facebook" => tx!("equipo.replica_viral.t"; g, tx!("equipo.ensenanza_finanzas"), guia_finanzas()),
        "youtube" => format!(
            "\n{g}\n{} Verifica nombre en español latino, año, director, personajes y premisa con fuentes reales.",
            tx!("equipo.cine_ensenanza")
        ),
        "instagram" => format!("\n{g}\n{}", tx!("equipo.analisis_comics")),
        _ => String::new(),
    }
}

/// Títulos de los últimos 12 videos.
fn recientes() -> Vec<String> {
    let mut v: Vec<_> = corridas().into_iter().map(|d| d.join("story.json")).filter(|f| f.exists()).collect();
    v.extend(ls(&root("videos")).iter().flat_map(|d| ls(d)).map(|d| d.join("story.json")).filter(|f| f.exists()));
    v.sort_by(|a, b| mtime(b).total_cmp(&mtime(a)));
    v.iter().take(12).rev().filter_map(|f| read_json(f)).map(|s| gs(&s, "title")).filter(|t| !t.is_empty()).collect()
}

pub fn investigador(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() {
        let t = Trend {
            title: "Tendencia simulada de prueba".into(),
            source: "mock".into(),
            summary: "Formato de animación sugerido: kit".into(),
            ..Default::default()
        };
        log!("investigador", "Investigador (mock): {}", t.title);
        ctx.trends = vec![t.clone()];
        ctx.pick = Some(Pick { trend: t, angle: "Historia corta de prueba".into(), why_it_works: "Mock".into(), audience: "General".into() });
    } else {
        ctx.trends = crate::fuentes::collect(s);
        let mut vir = String::new();
        for t in ctx.trends.iter().filter(|t| matches!(t.source.as_str(), "shorts_virales" | "youtube")).take(25) {
            vir += &format!("- {} {}\n", t.title, t.url);
        }
        if !vir.is_empty() {
            vir = format!("Videos virales de la semana (YouTube):\n{vir}");
        }
        let sen: Vec<String> = ctx.trends.iter().take(40).map(|t| format!("- [{}] {}", t.source, t.title)).collect();
        let mut ya = recientes();
        ya.extend(catalogo());
        let ya = if ya.is_empty() { "ninguno".into() } else { ya.join("; ") };
        log!("investigador", "Investigador: buscando nicho viral, tema y datos…");
        let gan = read_lossy(&root("marca/formatos_ganadores.md"))
            .map(|t| tx!("equipo.formatos_ganadores.t"; cut(&t, 2500)))
            .unwrap_or_default();
        let sys = tx!("equipo.investigador.run.system"; ordenes(&["Investigadores"]), gs(dato!("researchers", "FOCUS"), "A"),
            tx!("researchers.redes"), tx!("researchers.rules"),
            if s.video_format == "largo" { "" } else { tx!("researchers.case_rules") }, replica_viral(), gan);
        let p = tx!("equipo.investigador.run.prompt"; contexto(s), vir, sen.join("\n"), ya, "ninguno", formato_obligado());
        let mut w = s.clone();
        w.claude_code_timeout = w.claude_code_timeout.max(1500);
        let m = env_or("MODEL_INVESTIGADOR", "sonnet");
        let p = Pedido::new("investigador", &sys, &p, dato!("researchers", "PROPOSAL_SCHEMA"))
            .tools("WebSearch,WebFetch")
            .effort("high")
            .model(&m)
            .json(&w)?;
        ctx.save("investigacion.json", &p)?;
        let datos: Vec<String> = arr(&p, "facts").iter().map(|f| format!("{} (fuente: {})", gs(f, "fact"), gs(f, "source"))).collect();
        let d = &p["desglose"];
        let des = if d.is_object() {
            let t: Vec<String> = strs(d, "tomas").into_iter().take(30).collect();
            format!("\nDesglose del video viral: {} — ritmo: {} — tomas: {}", gs(d, "video"), gs(d, "ritmo"), t.join(" | "))
        } else {
            String::new()
        };
        let n = &p["nicho"];
        let nic = if n.is_object() { format!("\nNicho viral: {} — {}", gs(n, "name"), gs(n, "why")) } else { String::new() };
        let ev = arr(&p, "viral_evidence");
        let refs: Vec<String> =
            ev.iter().take(4).map(|e| format!("{} {} {}", gs(e, "platform"), gs(e, "views"), gs(e, "url"))).collect();
        let refs = if refs.is_empty() { String::new() } else { format!("\nVideos virales de referencia: {}", refs.join("; ")) };
        let mut r = tx!("equipo.investigador.run.summary"; datos.join("\n- "), gsd(&p, "animacion", "hf:film"), gs(&p, "tecnicas"), des,
            gs(&p, "formato_viral"), gs(&p, "estructura"), gs(&p, "miniatura_nicho"), nic, refs);
        let urls: Vec<String> = ev.iter().map(|e| gs(e, "url")).chain([gs(d, "video")]).collect();
        match viral::analizar(&ctx.dir, &urls) {
            Ok(t) => r += &t,
            Err(e) => log!("investigador", "Video viral: no pude analizarlo ({})", cut(&e.to_string(), 150)),
        }
        ctx.pick = Some(Pick {
            trend: Trend { title: gs(&p, "title"), source: "investigador".into(), summary: r, ..Default::default() },
            angle: gs(&p, "angle"),
            why_it_works: gs(&p, "why"),
            audience: gs(&p, "audience"),
        });
        log!("investigador", "Investigador eligió: {}", gs(&p, "title"));
    }
    ctx.save("trends.json", &ctx.trends)?;
    ctx.save("pick.json", &ctx.pick)
}

// --- Productor --------------------------------------------------------------------------

/// Estilos y formatos de los últimos videos, para variar.
fn ultimos(n: usize) -> (Vec<String>, Vec<String>) {
    corridas()
        .iter()
        .filter_map(|d| {
            let a = read_json(&d.join("animacion.json"))?;
            let u = gsd(&a, "usada", &gsd(&a, "pedida", "?"));
            let f = read_json(&d.join("plan.json")).map(|p| gsd(&p, "formato_video", "?")).unwrap_or("?".into());
            Some((u.split('+').next().unwrap_or("?").to_string(), f))
        })
        .take(n)
        .unzip()
}

pub fn productor(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let pick = ctx.pick.clone().ok_or_else(|| anyhow!("El Productor necesita la investigación (pick.json)."))?;
    if s.is_mock() {
        log!("productor", "Productor (mock): plan listo.");
        return ctx.save("plan.json", &json!({
            "formato_video": "historia", "animacion": "hf:film", "por_que_animacion": "Mock", "duracion_s": s.target_seconds,
            "estructura": [{"parte": "Gancho", "segundos": "0-3", "objetivo": "Atrapar"}], "tono_narracion": "Cercano",
            "estilo_visual": "Oscuro", "personajes": ["Narrador"], "escenas_clave": ["Escena 1"], "musica": "media 100 BPM",
            "miniatura": {"idea": "Mock", "texto": "PRUEBA", "emocion": "sorpresa"},
        }));
    }
    partes::palitos(Some(&ctx.dir));
    log!("productor", "Productor: desglosando el video del nicho en un plan de producción…");
    let (an, fo) = ultimos(6);
    let o = |v: &[String], d: &str| if v.is_empty() { d.to_string() } else { v.join(", ") };
    let sys = tx!("equipo.productor.run.system"; ordenes(&["Productor"]));
    let p = tx!("equipo.productor.run.prompt"; pick.trend.title, pick.angle, pick.audience, cut(&pick.trend.summary, 6000), s.target_seconds,
        o(&an, "ninguna"), o(&fo, "ninguno"), tx!("equipo.catalogo_anim.t"));
    let m = env_or("MODEL_PRODUCTOR", "sonnet");
    let mut plan = Pedido::new("productor", &sys, &p, dato!("equipo", "PLAN_SCHEMA")).model(&m).effort("high").json(s)?;
    let mut cod = normalizar(&gs(&plan, "animacion"));
    if an.contains(&cod.replace("+3d", "")) {
        let r = ["hf:film", "hf:story", "hf:look", "hf:motion", "hf:overlays"];
        let n = r.iter().find(|x| !an.iter().any(|a| a == *x)).unwrap_or(&r[0]);
        log!("productor", "Productor repitió/eligió «{cod}»; uso «{n}» para que haya variedad.");
        cod = format!("{n}{}", if cod.ends_with("+3d") { "+3d" } else { "" });
    }
    plan["animacion"] = json!(cod);
    let sug = format!("Formato de animación sugerido: {cod}");
    let viejo = re!(r"Formato de animación sugerido:[^\n]*");
    let r = &pick.trend.summary;
    let r = if viejo.is_match(r) { viejo.replace_all(r, regex::NoExpand(&sug)).into_owned() } else { format!("{r}\n{sug}") };
    log!("productor", "Productor: formato «{}», animación «{cod}» (recientes: {})", gs(&plan, "formato_video"),
        an.iter().take(3).cloned().collect::<Vec<_>>().join(", "));
    ctx.save("plan.json", &plan)?;
    let mut pick = pick;
    pick.trend.summary = format!("{r}\n{}", plan_texto(&plan));
    ctx.pick = Some(pick);
    ctx.save("pick.json", &ctx.pick)?;
    log!("productor", "Plan listo: {} partes, {} escenas clave.", arr(&plan, "estructura").len(), arr(&plan, "escenas_clave").len());
    Ok(())
}

// --- Guionista --------------------------------------------------------------------------

/// Preguntas finales ya usadas en esa red y comentarios reales de la gente.
fn comunidad(ctx: &Ctx) -> String {
    let red = red();
    let marca = match red.as_str() {
        "facebook" => "Finanzas",
        "youtube" => "Cine",
        "instagram" => "Comics",
        _ => return String::new(),
    };
    let mut t = tx!("equipo.comunidad").to_string();
    let yo = ctx.nombre();
    let usadas: Vec<String> = corridas()
        .iter()
        .filter(|d| fname(d) != yo && red_de(d) == red)
        .filter_map(|d| partes::lineas(d).into_iter().rfind(|l| l.contains('?')))
        .take(4)
        .collect();
    if !usadas.is_empty() {
        t += &tx!("equipo.comunidad.t"; usadas.join(" | "));
    }
    let c = read_lossy(&root("marca/comentarios.md")).and_then(|t| seccion(&t, marca)).unwrap_or_default();
    let c: Vec<String> = c.lines().filter_map(|l| l.strip_prefix("- ")).map(|l| cut(l.trim(), 220)).collect();
    if !c.is_empty() {
        t += &tx!("equipo.comunidad.t2"; c[c.len().saturating_sub(8)..].join(" | "));
    }
    t
}

/// Quita de las primeras frases los avisos de ficción o IA: van en pantalla y en la descripción.
fn gancho_limpio(ctx: &mut Ctx) -> Result<()> {
    let av = regex::RegexBuilder::new(tx!("equipo.gancho_limpio._aviso")).case_insensitive(true).build()?;
    let mut n = 0;
    for l in ctx.story.iter_mut().flat_map(|s| &mut s.scenes).flat_map(|e| &mut e.lines).take(3) {
        for v in [&mut l.text, &mut l.say] {
            let x = av.replace_all(v, "").trim().to_string();
            if x != v.trim() {
                let mut c = x.chars();
                *v = c.next().map(|p| p.to_uppercase().chain(c).collect()).unwrap_or_default();
                n += 1;
            }
        }
    }
    if n > 0 {
        log!("guionista", "Gancho: quité {n} aviso(s) de ficción/IA de las primeras frases (van en pantalla y descripción).");
        ctx.save_story()?;
    }
    Ok(())
}

pub fn guionista(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let mut x = tx!("equipo.guionista_extra").to_string();
    if let Some(p) = plan(ctx) {
        x += &format!("\n{}", plan_texto(&p));
    }
    match red().as_str() {
        "instagram" => x += &tx!("equipo.guionista.run.t"; tx!("equipo.analisis_comics")),
        "youtube" => {
            x += &format!("\n{}", tx!("equipo.cine_ensenanza"));
            let r = partes::regla();
            if !r.is_empty() {
                x += &format!("\n{r}");
            }
        }
        "facebook" => x += &format!("\n{}\n{}", tx!("equipo.ensenanza_finanzas"), guia_finanzas()),
        _ => {}
    }
    if matches!(red().as_str(), "facebook" | "instagram" | "youtube") {
        x += &format!("\n{}", tx!("equipo.gancho_aprendizaje"));
    }
    x += &format!("\n{}", comunidad(ctx));
    guion::escribir(ctx, s, &x)?;
    crew::verificador(ctx, s)?;
    crew::pronunciacion(ctx, s)?;
    crew::descripciones(ctx, s)?;
    gancho_limpio(ctx)?;
    let v = ctx.dir.join("toma3d");
    if v.exists() {
        std::fs::rename(&v, ctx.dir.join(format!("toma3d.anterior-{}", epoch() as i64)))?;
        log!("guionista", "Guion nuevo: aparté las tomas 3D anteriores para que el editor las rediseñe.");
    }
    Ok(())
}

// --- Corrector de guion -----------------------------------------------------------------

fn reglas_red() -> String {
    let r = match red().as_str() {
        "facebook" => tx!("equipo.reglas_red.r"),
        "instagram" => tx!("equipo.reglas_red.r2"),
        "youtube" => tx!("equipo.reglas_red.r3"),
        _ => return String::new(),
    };
    tx!("equipo.reglas_red.t"; r, tx!("equipo.gancho_aprendizaje"))
}

fn reglas_pron() -> String {
    let c = tx!("story_writer.common_rules");
    let b = c.find("PRONUNCIACIÓN").map(|i| &c[i..]).unwrap_or_default();
    let b = b.find("Todo es ORIGINAL").map_or(b, |j| &b[..j]);
    tx!("equipo.reglas_pron.t"; b, tail(&read_lossy(&root("marca/pronunciacion.txt")).unwrap_or_default(), 5000))
}

fn parecidas(a: &str, b: &str) -> bool {
    let (a, b) = (a.to_lowercase(), b.to_lowercase());
    let (a, b) = (a.trim(), b.trim());
    !a.is_empty() && !b.is_empty() && crate::dif::ratio(a, b) >= 0.8
}

fn frases(st: &Value) -> Vec<(usize, usize, String, String)> {
    let mut o = vec![];
    for (i, e) in arr(st, "scenes").iter().enumerate() {
        for (j, l) in arr(e, "lines").iter().enumerate() {
            o.push((i, j, gs(l, "text"), gs(l, "say")));
        }
    }
    o
}

fn repetidas(st: &Value) -> Vec<String> {
    let l = frases(st);
    l.iter()
        .enumerate()
        .filter_map(|(k, x)| {
            let y = l[..k].iter().find(|y| parecidas(&x.2, &y.2))?;
            Some(format!("[{}.{}] repite [{}.{}]: «{}»", x.0, x.1, y.0, y.1, cut(&x.2, 60)))
        })
        .collect()
}

fn habla(l: &Value) -> usize {
    gsd(l, "say", &gs(l, "text")).split_whitespace().count()
}

/// Quita las líneas que ya no van y las escenas que se quedan vacías.
fn podar(st: &mut Value, mut sigue: impl FnMut(&Value) -> bool) {
    let Some(e) = st["scenes"].as_array_mut() else { return };
    for e in e.iter_mut() {
        if let Some(l) = e["lines"].as_array_mut() {
            l.retain(|l| sigue(l));
        }
    }
    e.retain(|e| !arr(e, "lines").is_empty());
}

fn linea<'a>(st: &'a mut Value, c: &Value) -> Option<&'a mut Value> {
    let i = |k: &str| c[k].as_u64().map(|x| x as usize);
    st["scenes"].get_mut(i("escena")?)?.get_mut("lines")?.get_mut(i("linea")?)
}

fn a_tiempo(st: &mut Value, s: &Settings) {
    if s.video_format == "largo" {
        return;
    }
    let seg = guion::rango().1;
    let tope = seg as usize * 2;
    let total = |st: &Value| arr(st, "scenes").iter().flat_map(|e| arr(e, "lines")).map(habla).sum::<usize>();
    let m = env_or("MODEL_REVISOR", "opus");
    for _ in 0..2 {
        let hay = total(st);
        if hay <= tope {
            break;
        }
        log!("revisor_guion", "Guion de {hay} palabras: el máximo para no pasar de {seg} s es {tope}. Lo acorto.");
        let l: Vec<Value> = frases(st)
            .into_iter()
            .map(|(i, j, t, v)| {
                let n = if v.is_empty() { &t } else { &v }.split_whitespace().count();
                json!({"escena": i, "linea": j, "palabras": n, "texto": t, "voz": v})
            })
            .collect();
        let p = tx!("equipo.revisorguion.a_tiempo.prompt"; hay, tope - 4, hay - tope + 4, dumps(&json!(l)));
        let r = Pedido::new("revisor_guion", tx!("equipo.revisorguion.a_tiempo.system"), &p, dato!("equipo", "REV_SCHEMA"))
            .model(&m)
            .effort("medium")
            .json(s);
        let d = match r {
            Ok(d) => d,
            Err(e) => return log!("revisor_guion", "No pude acortar el guion ({})", cut(&e.to_string(), 160)),
        };
        for c in arr(&d, "cambios") {
            if gi(c, "escena") == 0 && gi(c, "linea") == 0 {
                continue;
            }
            let Some(l) = linea(st, c) else { continue };
            let t = gs(c, "texto").trim().to_string();
            let v = gsd(c, "voz", &t).trim().to_string();
            if t.is_empty() {
                l["_borrar"] = json!(true);
            } else if v.split_whitespace().count() < habla(l) {
                l["text"] = json!(t);
                l["say"] = json!(v);
            }
        }
        podar(st, |l| !gb(l, "_borrar"));
    }
    log!("revisor_guion", "Guion final: {} palabras (máximo {tope}).", total(st));
}

pub fn revisor_guion(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() {
        log!("revisor_guion", "Corrector de guion (mock): OK.");
        return ctx.save("revision_guion.json", &json!({"nota": 8, "titulo": "", "problemas": [], "cambios": []}));
    }
    let mut st = ctx.json("story.json").ok_or_else(|| anyhow!("No hay historia."))?;
    let rep = repetidas(&st);
    if !rep.is_empty() {
        log!("revisor_guion", "Corrector de guion: frases repetidas detectadas: {}", cut(&rep.join("; "), 300));
    }
    let l: Vec<Value> = frases(&st).into_iter().map(|(i, j, t, v)| json!({"escena": i, "linea": j, "texto": t, "voz": v})).collect();
    let p = format!(
        "{}{}{}{}TÍTULO: {}\nGANCHO: {}\n\nFRASES:\n{}",
        partes::control(), reglas_pron(), reglas_red(),
        if rep.is_empty() { String::new() } else { tx!("equipo.revisorguion.run.prompt"; rep.join("; ")) },
        gs(&st, "title"), gs(&st, "hook"), cut(&dumps(&json!(l)), 10000)
    );
    let (m, e) = (env_or("MODEL_REVISOR", "opus"), env_or("EFFORT_REVISOR", "high"));
    let sys = tx!("equipo.revisorguion.run.system"; ordenes(&["Revisor"]));
    let d = match Pedido::new("revisor_guion", &sys, &p, dato!("equipo", "REV_SCHEMA")).model(&m).effort(&e).json(s) {
        Ok(d) => d,
        Err(e) => {
            log!("revisor_guion", "Corrector de guion: no pude revisar ({})", cut(&e.to_string(), 200));
            return Ok(());
        }
    };
    let mut n = 0;
    for c in arr(&d, "cambios") {
        let Some(l) = linea(&mut st, c) else { continue };
        let (t, antes) = (gs(c, "texto").trim().to_string(), gs(l, "text"));
        let (id, por) = (format!("[{}.{}]", c["escena"], c["linea"]), cut(&gs(c, "por_que"), 80));
        if t.is_empty() {
            log!("revisor_guion", "Corrector de guion: {id} BORRO «{}» ({por})", cut(&antes, 60));
            l["_borrar"] = json!(true);
        } else if t != antes {
            log!("revisor_guion", "Corrector de guion: {id} «{}» → «{}» ({por})", cut(&antes, 60), cut(&t, 60));
            l["say"] = json!(gsd(c, "voz", &t).trim());
            l["text"] = json!(t);
        } else {
            continue;
        }
        n += 1;
    }
    podar(&mut st, |l| !gb(l, "_borrar"));
    if !repetidas(&st).is_empty() {
        log!("revisor_guion", "Corrector de guion: siguen frases repetidas; las quito automáticamente.");
        let mut vistas: Vec<String> = vec![];
        podar(&mut st, |l| {
            let t = gs(l, "text");
            let nueva = !vistas.iter().any(|v| parecidas(&t, v));
            if nueva {
                vistas.push(t);
            }
            nueva
        });
    }
    a_tiempo(&mut st, s);
    let (t, viejo) = (gs(&d, "titulo").trim().to_string(), gs(&st, "title"));
    if !t.is_empty() && t != viejo {
        log!("revisor_guion", "Corrector de guion: título «{viejo}» → «{t}»");
        if gs(&st, "hook") == viejo {
            st["hook"] = json!(t);
        }
        let f = ctx.dir.join("descripciones.json");
        if let Some(x) = read_lossy(&f).filter(|_| !viejo.is_empty()) {
            std::fs::write(f, x.replace(&viejo, &t))?;
        }
        st["title"] = json!(t);
    }
    ctx.story = Some(Story::from_value(&st)?);
    ctx.save("story.json", &st)?;
    ctx.save("revision_guion.json", &d)?;
    log!("revisor_guion", "Corrector de guion: nota {}/10, {n} frases corregidas antes de grabar la voz.", gs(&d, "nota"));
    Ok(())
}

// --- Editor -----------------------------------------------------------------------------

type Paso = (&'static str, fn(&mut Ctx, &Settings) -> Result<()>);

pub fn editor(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let pasos: [Paso; 9] = [
        ("Pronouncer", crew::pronunciacion),
        ("VoiceGenerator", voz::generar),
        ("Timing", voz::tiempos),
        ("ArtDirector", crew::director_arte),
        ("ImageScout", crew::imagenes_ref),
        ("ImageCreator", montaje::imagenes),
        ("Director", crew::director),
        ("SoundDesigner", crew::sonido),
        ("VideoEditor", montaje::editar),
    ];
    let revisado = ctx.dir.join("revision_guion.json").exists();
    for (n, f) in pasos.into_iter().skip(revisado as usize) {
        log!("editor", "Editor → {n}");
        f(ctx, s)?;
    }
    Ok(())
}

// --- Miniatura y control técnico --------------------------------------------------------

pub fn miniatura(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let d = ctx.dir.join("miniaturas");
    std::fs::create_dir_all(&d)?;
    if s.is_mock() {
        log!("miniatura", "Miniatura (mock): omitida.");
        return Ok(());
    }
    if partes::palitos(Some(&ctx.dir)) && partes::miniaturas_palitos(&ctx.dir) {
        log!("miniatura", "Miniaturas de palitos listas para las cuatro redes.");
    } else if blender::disponible() {
        let d = resolve(&d);
        let minis = dato!("equipo", "MINIS").as_object().unwrap();
        let ped: Vec<String> =
            minis.iter().map(|(k, v)| format!("- miniatura_{k}.png: {}x{}. {}", v[0], v[1], vs(&v[2]))).collect();
        let parte = if ctx.dir.join("toma3d/miniatura3d.py").exists() { "; parte de ../toma3d/miniatura3d.py" } else { "" };
        let idea = plan(ctx).map(|p| p["miniatura"].clone()).filter(Value::is_object).unwrap_or(json!({}));
        let titulo = ctx.story.as_ref().map(|s| s.title.as_str()).unwrap_or_default();
        let enc = tx!("equipo.miniatura.run.enc"; ordenes(&["Miniatura"]), ped.join("\n"), dumps(&idea), titulo, parte, blender::bin(),
            blender::ayudas(&d));
        std::fs::copy(blender::ejemplo(), d.join("ejemplo.py"))?;
        log!("miniatura", "Miniatura: diseñando las 4 miniaturas en Blender…");
        let (per, m) = (format!("Read,Write,Edit,Glob,Grep,Bash({}:*),Bash(ls:*)", blender::bin()), env_or("MODEL_MINIATURA", "sonnet"));
        let mut a = Agente::new("miniatura", &enc, &d);
        (a.tools, a.allowed, a.model, a.timeout) = ("Read,Write,Edit,Glob,Grep,Bash", &per, &m, env_num("MINIATURA_TIMEOUT", 1800));
        a.dirs = vec![resolve(&ctx.dir)];
        match a.run(s) {
            Ok((_, p)) => log!("miniatura", "Miniatura completada con proveedor: {p}"),
            Err(e) => log!("miniatura", "Miniatura: el agente falló ({}); uso lo que dejó.", cut(&e.to_string(), 150)),
        }
        let h: Vec<&str> = minis.keys().map(String::as_str).filter(|k| d.join(format!("miniatura_{k}.png")).exists()).collect();
        log!("miniatura", "Miniaturas listas: {}", if h.is_empty() { "ninguna".into() } else { h.join(", ") });
        if h.contains(&"tiktok") && !ctx.dir.join("miniatura.png").exists() {
            std::fs::copy(d.join("miniatura_tiktok.png"), ctx.dir.join("miniatura.png"))?;
        }
    } else {
        log!("miniatura", "Miniatura: Blender o claude no disponibles; queda la miniatura del editor.");
    }
    control(ctx, s)?;
    tarjetas(ctx);
    Ok(())
}

fn control(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let v = ctx.video.clone().unwrap_or(ctx.dir.join("video.mp4"));
    let (mut o, checks) = viral::tecnicos(ctx.story()?, Some(&v), &s.platforms, true);
    o.extend(viral::de_audio(&ctx.dir, s.ear_min_score));
    let ok = !o.iter().any(|i| gs(i, "severity") == "alta");
    log!("miniatura", "Chequeo técnico: {}, {} observaciones", if ok { "OK" } else { "CON PROBLEMAS" }, o.len());
    for i in &o {
        log!("miniatura", "  [{}] {}: {}", gs(i, "severity"), gs(i, "area"), gs(i, "problem"));
    }
    ctx.review = Some(Review {
        approved: ok,
        quality_score: if ok { 10 } else { 0 },
        summary: "Chequeo técnico local (equipo v3).".into(),
        issues: o,
        checks,
    });
    ctx.save("review.json", &ctx.review)
}

fn tarjetas(ctx: &Ctx) {
    let t = ctx.json("descripciones.json").map(|d| d["post_tarjeta"].clone()).filter(|t| truthy(Some(t)));
    let Some(t) = t else {
        return log!("miniatura", "Post: sin datos de tarjeta en descripciones.json; no la hago.");
    };
    let _ = std::fs::write(ctx.dir.join("post_tarjeta.json"), dumps(&t));
    for (n, m, bien) in [
        ("Post", "", "tarjeta lista → post_facebook.jpg"),
        ("Historia", "historia", "lista → historia.jpg"),
        ("Post Instagram", "ficha", "ficha lista → post_instagram.jpg"),
    ] {
        match crate::tarjetas::hacer(&ctx.dir, &t, m) {
            Ok(_) => log!("miniatura", "{n}: {bien}"),
            Err(e) => log!("miniatura", "{n}: no salió ({})", tail(&e.to_string(), 200)),
        }
    }
}

// --- Evaluador --------------------------------------------------------------------------

pub fn evaluador(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    if s.is_mock() {
        return Ok(());
    }
    let r: &Path = &ctx.dir;
    let j = |f: &str| ctx.json(f).unwrap_or_default();
    let (g, a) = (j("revision_guion.json"), j("revision_animacion.json"));
    let ns: Vec<f64> = [&g, &a].iter().filter_map(|x| x["nota"].as_i64()).map(|n| n as f64).collect();
    let nota = if ns.is_empty() { 0 } else { (ns.iter().sum::<f64>() / ns.len() as f64).round_ties_even() as i64 };
    let mej = |q: &str, t: String| json!({"segundo": "-", "agente": q, "que_mejorar": t});
    let mut m: Vec<Value> = strs(&g, "problemas").into_iter().map(|p| mej("Guionista", format!("(corregido antes de la voz) {p}"))).collect();
    m.extend(strs(&a, "problemas").into_iter().map(|p| mej("Editor", format!("(corregido antes del render) {p}"))));
    let (ng, na) = (gsd(&g, "nota", "?"), gsd(&a, "nota", "?"));
    let mut res = format!("Nota de los correctores: guion {ng}/10, animación {na}/10. Falta la revisión del autor.");
    let mut d = json!({"nota": nota, "resumen": "", "fortalezas": [], "mejoras": [], "pronunciacion": []});
    let so = j("audio/sound_report.json");
    if so.is_object() {
        if !gb(&so, "golpes_con_silencio") {
            m.push(mej("Sonido", "No hubo subida tonal → silencio → golpe en el giro.".into()));
        }
        d["sonido"] = json!({"sfx": so["sfx"], "golpes_con_silencio": so["golpes_con_silencio"], "track": so["track"]});
    }
    let tec = viral::chequeo(r)?;
    if tec.is_empty() {
        log!("evaluador", "Chequeo técnico: OK (archivo, cuadros negros, silencios, saturación, subtítulos).");
    } else {
        let t = tec.join("; ");
        res += &format!(" CHEQUEO TÉCNICO: {t}");
        std::fs::write(r.join("retener.txt"), format!("Chequeo técnico: {t}"))?;
        log!("evaluador", "Chequeo técnico FALLÓ (video retenido): {t}");
        m.extend(tec.into_iter().map(|t| mej("Técnico", t)));
    }
    d["mejoras"] = json!(m);
    d["resumen"] = json!(res);
    ctx.save("evaluacion.json", &d)?;
    match viral::predecir(r) {
        Ok(Some(v)) => {
            res += &format!(" Índice de viralidad: {}/100 ({}).", v["indice"], gs(&v, "veredicto"));
            log!("evaluador", "Índice de viralidad: {}/100 ({}) {} — {}", v["indice"], gs(&v, "veredicto"), dumps(&v["puntos"]),
                cut(&strs(&v, "a_mejorar").join("; "), 300));
            d["resumen"] = json!(res);
            d["viralidad"] = v;
        }
        Ok(None) => {}
        Err(e) => log!("evaluador", "Medidor de viralidad: {}", cut(&e.to_string(), 150)),
    }
    ctx.save("evaluacion.json", &d)?;
    log!("evaluador", "Nota de los correctores: {nota}/10 (guion {ng}, animación {na}). Lo revisa el autor.");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn podar_y_repetidas() {
        let mut st = json!({"scenes": [
            {"lines": [{"text": "Hola a todos los que llegaron"}, {"text": "x", "_borrar": true}]},
            {"lines": [{"text": "Hola a todos los que llegaron."}]}]});
        assert_eq!(repetidas(&st).len(), 1);
        podar(&mut st, |l| !gb(l, "_borrar"));
        assert_eq!(frases(&st).len(), 2);
        assert!(linea(&mut st, &json!({"escena": 5, "linea": 0})).is_none());
        assert!(linea(&mut st, &json!({"escena": -1, "linea": 0})).is_none());
    }
}
