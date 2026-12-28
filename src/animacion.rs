//! Animación con Remotion: un agente dibuja el video en código, se revisa y se renderiza. Miniatura del kit incluida.
use crate::blender;
use crate::config::*;
use crate::crew::ordenes;
use crate::ia::{Agente, Pedido};
use crate::media::*;
use crate::modelos::Ctx;
use crate::partes;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, log, re, sv, tx, video3d};
use anyhow::{Result, bail};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

pub static KIT: LazyLock<PathBuf> = LazyLock::new(|| root("animador-remotion"));

pub fn npx_remotion(a: &[String], secs: u64) -> Result<Out> {
    let _ = std::fs::create_dir_all(KIT.join("out"));
    let mut v = sv!["remotion"];
    v.extend_from_slice(a);
    let npx = find_bin("npx").unwrap_or("/opt/homebrew/bin/npx".into());
    run(args(&npx, &v).current_dir(&*KIT), None, secs)
}

/// Carpeta del video dentro del animador.
pub struct Kit {
    pub slug: String,
    pub public: PathBuf,
}

impl Kit {
    pub fn new(ctx: &Ctx) -> Result<Self> {
        let slug = cut(&ctx.nombre(), 40);
        let public = KIT.join("public/runs").join(&slug);
        std::fs::create_dir_all(&public)?;
        Ok(Kit { public, slug })
    }
    pub fn props(&self) -> String {
        dumps(&json!({"planFile": format!("runs/{}/plan.json", self.slug)}))
    }
}

fn valido(c: &str) -> bool {
    dato!("libre", "HF_VALIDOS").as_array().unwrap().iter().any(|x| x == c)
}

pub fn normalizar(t: &str) -> String {
    let c = re!(r"(?i)\bhf\s*:\s*([a-z0-9][a-z0-9_-]*)").captures(t).map(|m| format!("hf:{}", m[1].to_lowercase()));
    let c = c.filter(|c| valido(c)).unwrap_or("hf:film".into());
    if re!(r"(?i)\+\s*3d|tomas?\s+3d|blender").is_match(t) { c + "+3d" } else { c }
}

/// La pedida a mano, la del plan o la que sugirió el investigador.
pub fn elegida(ctx: &Ctx) -> String {
    let f = env("ANIMACION");
    if !f.is_empty() {
        return normalizar(&f);
    }
    if let Some(m) = re!(r"ANIMACI[OÓ]N:\s*([\w:+-]+)").captures(&env("TEMA_FIJO")) {
        return normalizar(&m[1]);
    }
    let p = ctx.json("plan.json").map(|p| gs(&p, "animacion")).unwrap_or_default();
    if !p.trim().is_empty() {
        return normalizar(&p);
    }
    normalizar(re!(r"Formato de animación sugerido:\s*([^\n]+)").captures(ctx.resumen()).map_or("hf:film", |m| m.get(1).unwrap().as_str()))
}

fn guias(anim: &str, dst: &Path) -> Result<Vec<String>> {
    std::fs::create_dir_all(dst)?;
    let base = root("herramientas/animacion/hyperframes/skills/hyperframes/references");
    let mut v: Vec<String> = vec![];
    for n in [anim.trim_start_matches("hf:"), "story", "motion", "look", "sound", "captions", "review"] {
        let f = base.join(format!("{n}.md"));
        if f.exists() && !v.contains(&fname(&f)) {
            std::fs::copy(&f, dst.join(fname(&f)))?;
            v.push(fname(&f));
        }
    }
    if v.is_empty() {
        bail!("No encuentro las guías de HyperFrames");
    }
    Ok(v)
}

/// Tiempos, frases y sonidos del video para el animador (public/runs/<video>/plan.json).
pub fn plan_video(ctx: &Ctx, k: &Kit) -> Result<Value> {
    let Some(t) = ctx.json("audio/timing.json") else { bail!("falta audio/timing.json") };
    let mix = ctx.dir.join("audio/mix.wav");
    let r = |w: &Value, k: &str| round(gf(w, k), 3);
    let pal: Vec<Value> = arr(&t, "words").iter().map(|w| json!({"w": w["w"], "t0": r(w, "t0"), "t1": r(w, "t1")})).collect();
    let fin = pal.last().map_or(0.0, |w| gf(w, "t1") + 1.2);
    let dur = round(gf(&t, "duration").max(duration(&mix)?).max(fin), 2);
    ff(&sv!["-i", ps(&mix), "-b:a", "192k", ps(&k.public.join("mix.mp3"))])?;
    let st = ctx.story()?;
    let lin: Vec<Value> =
        arr(&t, "lines").iter().map(|l| json!({"escena": l["scene"], "t0": l["start"], "t1": l["end"], "texto": l["text"]})).collect();
    let esc: Vec<Value> = arr(&t, "scenes")
        .iter()
        .map(|s| {
            let x = st.scenes.iter().find(|e| e.index == gi(s, "index")).map(|e| e.on_screen_text.as_str()).unwrap_or_default();
            json!({"indice": s["index"], "t0": s["start"], "t1": s["end"], "texto_en_pantalla": x})
        })
        .collect();
    let son = ctx.json("audio/sound_report.json").map(|s| s["eventos"].clone()).filter(Value::is_array).unwrap_or(json!([]));
    let plan = json!({
        "duracion": dur, "audio": format!("runs/{}/mix.mp3", k.slug), "titulo": st.title, "gancho": st.hook,
        "pausa": video3d::buscar_pausa(&lin, &pal, dur), "lineas": lin, "escenas": esc, "sonido": son,
        "voz": video3d::tramos_de_voz(st, arr(&t, "lines"), &pal), "palabras": pal,
    });
    std::fs::write(k.public.join("plan.json"), dumps_in(&plan, 1))?;
    Ok(plan)
}

fn clave(a: &str) -> String {
    re!(r"[^a-z0-9_-]+").replace_all(&a.to_lowercase(), "_").trim_matches('_').to_string()
}

fn copiar_muestras(anim: &str, dst: &Path) -> Vec<String> {
    let mut f: Vec<PathBuf> = ls(&root("marca/muestras").join(clave(anim))).into_iter().filter(|p| ext(p) == "jpg").collect();
    f.sort_by(|a, b| mtime(b).total_cmp(&mtime(a)));
    f.iter()
        .take(3)
        .filter_map(|p| {
            let n = format!("muestra_{}", fname(p));
            std::fs::copy(p, dst.join(&n)).ok().map(|_| n)
        })
        .collect()
}

/// Nota de 1 a 10 y problemas de una animación, mirando sus cuadros.
pub fn corrector(s: &Settings, sys: &str, p: &str) -> Result<Value> {
    let (m, e) = (env_or("MODEL_REVISOR_ANIM", "opus"), env_or("EFFORT_REVISOR_ANIM", "high"));
    Pedido::new("corrector_animacion", sys, p, dato!("libre", "PREVIA_SCHEMA")).model(&m).effort(&e).tools("Read").json(s)
}

fn agente(s: &Settings, p: &str) -> Result<String> {
    let p = tx!("libre.agente.encargo"; p);
    let mut a = Agente::new("animador", &p, &KIT);
    a.tools = "Read,Write,Edit,Glob,Grep,Bash,Skill";
    a.allowed = tx!("libre.agente.permitidas");
    a.timeout = env_num("LIBRE_TIMEOUT", 3600);
    a.model = &s.claude_code_model;
    Ok(cut(&a.run(s)?.0, 900))
}

/// Saca cuadros sueltos antes del render y pide corregir lo que esté mal.
fn revision_previa(ctx: &Ctx, s: &Settings, k: &Kit, dur: f64) -> Result<()> {
    let (rondas, extra): (i64, i64) = (env_num("TV_RONDAS_ANIM", 1), env_num("TV_RONDA_EXTRA_ANIM", 1));
    let hasta: i64 = env_num("TV_NOTA_REHACER", 4);
    let st = ctx.story()?;
    let esc: Vec<Value> =
        st.scenes.iter().map(|e| json!({"texto": crate::crew::textos(e).join(" "), "en_pantalla": e.on_screen_text})).collect();
    let brief = cut(&dumps(&json!({"titulo": st.title, "personajes": st.characters, "escenas": esc})), 6000);
    let src = KIT.join("src/libre");
    let mut res = json!({});
    for n in 0..=rondas + extra {
        let mut imgs = vec![];
        for q in [0.02, 0.12, 0.25, 0.38, 0.5, 0.62, 0.75, 0.88, 0.97] {
            let f = (dur * 30.0 * q) as i64;
            let png = KIT.join(format!("out/previa_{}_{f}.png", k.slug));
            let a = sv!["still", "src/index.ts", "Libre", ps(&png), format!("--frame={f}"), format!("--props={}", k.props()), "--log=error"];
            if npx_remotion(&a, 300).is_ok_and(|o| o.ok) && png.exists() {
                imgs.push(ps(&png));
            }
        }
        if imgs.len() < 3 {
            log!("libre", "Corrector de animación: no pude sacar cuadros de prueba; sigo al render.");
            return Ok(());
        }
        let cod: Vec<String> = ls(&src).iter().filter(|p| ext(p) == "tsx").map(|p| ps(p)).collect();
        let com = if ctx.red() == "instagram" { tx!("libre.comics") } else { "" };
        let p = tx!("libre.revision_previa.prompt"; imgs.join(", "), cod.join(", "), com, brief);
        match corrector(s, &tx!("libre.revision_previa.system"; ordenes(&["Animador"])), &p) {
            Ok(r) => res = r,
            Err(e) => {
                log!("libre", "Corrector de animación: {}", cut(&e.to_string(), 150));
                return Ok(());
            }
        }
        let prob = strs(&res, "problemas");
        log!("libre", "Corrector de animación (ronda {n}): nota {}/10 — {}", gs(&res, "nota"), cut(&prob.join("; "), 300));
        if prob.is_empty() || gi(&res, "nota") > hasta || n >= rondas + extra {
            break;
        }
        let ex = if n >= rondas { tx!("libre.ronda_extra") } else { "" };
        agente(s, &tx!("libre.revision_previa.t"; prob.join("\n- "), ex, k.props()))?;
    }
    ctx.save("revision_animacion.json", &res)
}

fn revision_visual(ctx: &Ctx, s: &Settings, anim: &str, refe: &Path, muestras: &[String]) -> Result<()> {
    let hoja = ctx.dir.join("hoja_contacto.jpg");
    let mut reg = json!({"pedida": elegida(ctx), "usada": anim, "revision_visual": null});
    if hoja.exists() {
        let mut f = vec![ps(&resolve(&hoja))];
        f.extend(muestras.iter().map(|m| ps(&refe.join(m))));
        f.extend(ls(refe).iter().find(|p| ext(p) == "md").map(|p| ps(p)));
        let sys = "Revisas si un video animado tiene el estilo visual pedido. Mira las imágenes con Read.";
        let p = tx!("libre.revision_visual.prompt"; anim, f.join(", "));
        let r = Pedido::new("revisor_visual", sys, &p, dato!("libre", "VISUAL_SCHEMA")).model(&s.model_review).effort("high").tools("Read").json(s);
        match r {
            Ok(r) => {
                let (ok, prob) = (gb(&r, "coincide"), strs(&r, "problemas").join("; "));
                let q = if ok { "coincide" } else { "NO coincide" };
                log!("libre", "Revisión visual del estilo «{anim}»: {q} (nota {}) {}", gs(&r, "nota"), cut(&prob, 200));
                if !ok {
                    let t = format!("La animación no se parece al estilo pedido ({anim}): {}", cut(&prob, 300));
                    std::fs::write(ctx.dir.join("retener.txt"), t)?;
                } else if gi(&r, "nota") >= 7 {
                    let c = root("marca/muestras").join(clave(anim));
                    std::fs::create_dir_all(&c)?;
                    std::fs::copy(&hoja, c.join(format!("{}.jpg", cut(&ctx.nombre(), 15))))?;
                }
                reg["revision_visual"] = r;
            }
            Err(e) => log!("libre", "Revisión visual: {}", cut(&e.to_string(), 150)),
        }
    }
    ctx.save("animacion.json", &reg)
}

/// Copia las láminas de la marca que el agente tiene que mirar y dice cuáles son.
fn laminas(refe: &Path, slug: &str) -> Result<String> {
    let mut x = String::new();
    let pp = root("marca/personajes");
    if pp.join("plantilla.jpg").exists() {
        std::fs::copy(pp.join("plantilla.jpg"), refe.join("personajes_plantilla.jpg"))?;
        x += &format!("\nPLANTILLA DE PERSONAJES (OBLIGATORIO mirarla con Read: libre_ref/{slug}/personajes_plantilla.jpg).");
    }
    let copia = |d: &str, pre: &str| -> Result<String> {
        let mut v = vec![];
        for f in ls(&root(d)).iter().filter(|f| ext(f) == "jpg" && fname(f).starts_with('0')) {
            let n = format!("{pre}_{}", fname(f));
            std::fs::copy(f, refe.join(&n))?;
            v.push(format!("libre_ref/{slug}/{n}"));
        }
        Ok(v.join(", "))
    };
    let (v, m) = (copia("marca/referencias_virales_editor", "viral")?, copia("marca/referencias_madura", "madura")?);
    if !v.is_empty() {
        x += &tx!("libre.render.t"; v);
    }
    if !m.is_empty() {
        x += &tx!("libre.render.t2"; m);
    }
    x += tx!("libre.render.t3");
    if let Some(l) = read_lossy(&pp.join("LEEME.md")) {
        x += &tx!("libre.render.t4"; l);
    }
    let pm = pp.join("manos");
    if let Some(l) = read_lossy(&pm.join("LEEME.md")).filter(|_| KIT.join("src/kit/manos.tsx").exists()) {
        std::fs::copy(pm.join("hoja_manos.jpg"), refe.join("manos.jpg"))?;
        x += &format!("\n(hoja de poses de manos, OBLIGATORIO mirarla con Read: libre_ref/{slug}/manos.jpg)\n{l}\n");
    }
    Ok(x)
}

pub fn render(ctx: &Ctx, s: &Settings) -> Result<PathBuf> {
    if video3d::pedido() || partes::palitos(Some(&ctx.dir)) || ctx.dir.join("video3d").is_dir() {
        return video3d::render(ctx, s);
    }
    let pedida = elegida(ctx);
    let t3 = env("TOMAS_3D").to_lowercase();
    let con3d = pedida.contains("+3d") || matches!(t3.as_str(), "1" | "si" | "sí" | "siempre");
    let anim = pedida.replace("+3d", "");
    let k = Kit::new(ctx)?;
    let refe = KIT.join("libre_ref").join(&k.slug);
    let gu = guias(&anim, &refe)?;
    let mu = copiar_muestras(&anim, &refe);
    let plan = plan_video(ctx, &k)?;
    let dur = gf(&plan, "duracion");
    let del_nicho = |ps: &[&str]| {
        ctx.resumen().lines().filter(|l| ps.iter().any(|p| l.starts_with(p))).collect::<Vec<_>>().join("\n")
    };
    let mut x = ordenes(&["Animador"]);
    if !mu.is_empty() {
        x += &tx!("libre.render.extra_m"; mu.iter().map(|m| format!("libre_ref/{}/{m}", k.slug)).collect::<Vec<_>>().join(", "));
    }
    x += &laminas(&refe, &k.slug).unwrap_or_else(|e| {
        log!("libre", "Láminas de la marca incompletas: {e}");
        String::new()
    });
    let tec = del_nicho(&["Técnicas de los videos virales", "Videos virales de referencia", "Nicho viral", "Desglose del video viral"]);
    if !tec.is_empty() {
        x += &tx!("libre.render.extra"; cut(&tec, 2800));
    }
    let hv = ctx.dir.join("viral_ref/hoja_viral.jpg");
    if hv.exists() && std::fs::copy(&hv, refe.join("hoja_viral.jpg")).is_ok() {
        x += &tx!("libre.render.t5"; k.slug);
    }
    x += match ctx.red().as_str() {
        "youtube" => tx!("libre.render.t6"),
        "instagram" => tx!("libre.render.t7"),
        _ => "",
    };
    x += &partes::referencias(&ctx.dir, &refe);
    if con3d && !matches!(t3.as_str(), "0" | "no") {
        let nicho = cut(&del_nicho(&["Nicho viral", "Técnicas", "Miniatura del nicho"]).replace('\n', "; "), 600);
        match blender::tomas(ctx, s, &k.slug, &k.public, &plan, &nicho, env_num("TOMAS_3D_MAX", 6)) {
            Ok(h) => {
                let h = crate::google::integrar(ctx, s, &k.slug, &k.public, h.clone()).unwrap_or_else(|e| {
                    log!("libre", "Veo falló ({}); sigo con las tomas de Blender.", cut(&e.to_string(), 200));
                    h
                });
                x += &blender::instrucciones(&h);
            }
            Err(e) => log!("libre", "Tomas 3D fallaron ({}); sigo sin 3D.", cut(&e.to_string(), 200)),
        }
    }
    log!("libre", "Animador libre: estilo «{anim}» ({}); {dur:.1} s. El agente dibuja y revisa (puede tardar 20-40 min)…", gu.join(", "));
    let actual = KIT.join("src/libre/Actual.tsx");
    std::fs::create_dir_all(actual.parent().unwrap())?;
    let antes = read_lossy(&actual).filter(|a| !a.to_lowercase().contains("plantilla vacía")).unwrap_or(tx!("libre.plantilla").into());
    let out = ctx.dir.join("video.mp4");
    let r = dibujar(ctx, s, &k, &anim, &gu, &plan, &x, &actual, &out);
    std::fs::write(&actual, antes)?;
    r?;
    let t = if k.public.join("toma3d_1.mp4").exists() { " +3d" } else { "" };
    std::fs::write(ctx.dir.join("animacion.txt"), format!("{anim}{t}\n"))?;
    let _ = ff(&sv!["-i", ps(&out), "-vf", "fps=1/4,scale=216:384,tile=8x3", "-frames:v", "1", ps(&ctx.dir.join("hoja_contacto.jpg"))]);
    revision_visual(ctx, s, &anim, &refe, &mu)?;
    let fondo = if k.public.join("miniatura3d.png").exists() { format!("runs/{}/miniatura3d.png", k.slug) } else { String::new() };
    if let Err(e) = miniatura(ctx, s, &fondo) {
        log!("libre", "Miniatura: {e}");
    }
    watermark(&ctx.dir, &out);
    Ok(out)
}

#[allow(clippy::too_many_arguments)]
fn dibujar(ctx: &Ctx, s: &Settings, k: &Kit, anim: &str, gu: &[String], plan: &Value, x: &str, actual: &Path, out: &Path) -> Result<()> {
    let dur = gf(plan, "duracion");
    let g: Vec<String> = gu.iter().map(|g| format!("libre_ref/{}/{g}", k.slug)).collect();
    let fr: Vec<String> = [0.03, 0.18, 0.35, 0.5, 0.68, 0.85, 0.97].iter().map(|q| ((dur * 30.0 * q) as i64).to_string()).collect();
    let r = agente(s, &tx!("libre.encargo.t"; anim, g.join(", "), k.slug, format!("[{}]", fr.join(", ")), k.slug, k.props(), x))?;
    log!("libre", "Agente: {}", cut(&r.replace('\n', " "), 300));
    revision_previa(ctx, s, k, dur)?;
    std::fs::copy(actual, ctx.dir.join("libre_Actual.tsx"))?;
    let dst = ctx.dir.join("libre_src");
    std::fs::create_dir_all(&dst)?;
    for f in ls(actual.parent().unwrap()).iter().filter(|f| ext(f).starts_with("ts")) {
        std::fs::copy(f, dst.join(fname(f)))?;
    }
    let tmp = KIT.join(format!("out/{}_libre.mp4", k.slug));
    rm(&tmp);
    let mut fallo = String::new();
    for c in [3, 1] {
        let a = sv!["render", "src/index.ts", "Libre", ps(&tmp), format!("--props={}", k.props()), format!("--concurrency={c}"), "--log=error"];
        let o = npx_remotion(&a, 5400)?;
        let t = o.text();
        std::fs::write(ctx.dir.join("libre_render.log"), format!("{}\n--- stderr ---\n{}", tail(&t, 20000), tail(&o.stderr, 20000)))?;
        if o.ok && std::fs::metadata(&tmp).is_ok_and(|m| m.len() > 100_000) {
            std::fs::rename(&tmp, out)?;
            return Ok(());
        }
        fallo = tail(if o.stderr.is_empty() { &t } else { &o.stderr }, 300);
    }
    bail!("Render libre falló: {fallo}")
}

fn hex(v: &Value) -> Option<String> {
    Some(vs(v)).filter(|c| re!(r"^#[0-9a-fA-F]{6}$").is_match(c))
}

/// Miniatura vertical hecha con los personajes del kit.
pub fn miniatura(ctx: &Ctx, s: &Settings, fondo: &str) -> Result<()> {
    let st = ctx.story()?;
    let forma: Vec<&str> =
        ctx.resumen().lines().filter(|l| l.starts_with("Miniatura del nicho") || l.starts_with("Nicho viral")).collect();
    let forma = cut(&forma.join("; "), 700);
    let forma = if forma.is_empty() {
        "\nSin datos del nicho: texto arriba, estilo borde, resalte amarillo, sin flecha/círculo/división.".into()
    } else {
        format!("\nREPLICA LA FORMA de las portadas del nicho viral (posición del texto, estilo de letra, colores, flecha/círculo/división, número de palabras): {forma}")
    };
    let sys = tx!("kit.miniaturas.system"; ordenes(&["Miniatura"]));
    let p = tx!("kit.miniaturas.prompt"; st.title, st.hook, forma);
    let r = Pedido::new("miniatura", &sys, &p, dato!("kit", "MINI_SCHEMA")).model(&s.model_scout).effort("low").max_tokens(1500).json(s);
    let m = r.unwrap_or_else(|e| {
        log!("kit", "Miniatura: texto automático falló ({}); uso el título.", cut(&e.to_string(), 100));
        let t = st.title.rsplit(['|', ':']).next().unwrap_or_default().to_uppercase();
        let w: Vec<&str> = t.split_whitespace().take(6).collect();
        let (a, b) = w.split_at(w.len().min(3));
        json!({"texto": format!("{}|{}", a.join(" "), b.join(" ")), "resaltar": w.first().into_iter().collect::<Vec<_>>()})
    });
    let fuente = format!("{} {}", st.title, env("TEMA_FIJO"));
    let cap = re!(r"(?i)cap(?:ítulo|\.)?\s*(\d+)").captures(&fuente).or(re!(r"EP\.?\s*(\d+)").captures(&fuente));
    let insignia = match cap {
        Some(c) if re!(r"(?i)camino a doomsday").is_match(&fuente) => format!("Camino a Doomsday · Cap {}", &c[1]),
        _ => String::new(),
    };
    // Dos personajes al azar, siempre los mismos para un mismo título
    let h = st.title.bytes().fold(7u64, |a, b| a.wrapping_mul(31).wrapping_add(b as u64));
    let pers: Vec<Value> = (0..2u64)
        .map(|i| {
            let e = |n: u64, v: &[&str]| v[((h >> (n * 5 + i * 25)) % v.len() as u64) as usize].to_string();
            let mut p = json!({"look": {
                "piel": e(0, &["clara", "media", "morena"]), "pelo": e(1, &["corto", "rizos", "largo", "coleta", "afro"]),
                "colorPelo": e(2, &["negro", "castano", "rubio"]), "ropa": e(3, &["camiseta", "sudadera", "chaqueta"]),
                "colorRopa": e(4, &["#16a34a", "#0ea5e9", "#f97316", "#a855f7", "#e11d48"]), "semilla": h.wrapping_add(i * 37) % 99 + 1,
                "contorno": 6, "ojosGrandes": true}, "pose": "sorpresa", "animo": "sorpresa"});
            for (k, v) in arr(&m, "poses").get(i as usize).and_then(Value::as_object).into_iter().flatten() {
                p[k] = v.clone();
            }
            p
        })
        .collect();
    let mut pos = gsd(&m, "posTexto", "arriba");
    if fondo.is_empty() {
        pos = "arriba".into();
    }
    let mut props = json!({
        "ancho": 1080, "alto": 1920, "texto": m["texto"], "resaltar": strs(&m, "resaltar"), "insignia": insignia,
        "color": hex(&m["color"]).unwrap_or("#7c3aed".into()), "icono": gs(&m, "icono"), "personajes": pers, "posTexto": pos,
    });
    for k in ["estiloTexto", "flecha", "circulo", "dividida"] {
        if !m[k].is_null() {
            props[k] = m[k].clone();
        }
    }
    if let Some(c) = hex(&m["colorResalte"]) {
        props["colorResalte"] = json!(c);
    }
    if !fondo.is_empty() {
        props["fondo"] = json!(fondo);
    }
    let pf = resolve(&ctx.dir).join("miniatura.png.props.json");
    std::fs::write(&pf, dumps(&props))?;
    let png = resolve(&ctx.dir).join("miniatura.png");
    let o = npx_remotion(&sv!["still", "src/index.ts", "Miniatura", ps(&png), format!("--props={}", ps(&pf))], 600)?;
    if !o.ok {
        log!("kit", "Miniatura miniatura.png: {}", tail(&o.fallo(), 300));
    }
    let q = |k: &str, t: &'static str| if truthy(m.get(k)) { t } else { "" };
    log!("kit", "Miniatura ({}/1): {} · forma: texto {pos}, {}{}{}{}", png.exists() as u8, gs(&m, "texto").replace('|', " "),
        gsd(&m, "estiloTexto", "borde"), q("flecha", " +flecha"), q("circulo", " +círculo"), q("dividida", " +dividida"));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn estilos() {
        for (a, b) in [("hf:motion+3d", "hf:motion+3d"), ("kit", "hf:film"), ("lemo:comic-history", "hf:film"),
                       ("mg:isometric+3d", "hf:film+3d"), ("hf:invalido", "hf:film"), ("«HF: Look» con tomas 3D", "hf:look+3d")] {
            assert_eq!(normalizar(a), b);
        }
    }
}
