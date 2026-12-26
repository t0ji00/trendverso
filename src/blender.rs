//! Tomas sueltas en Blender dentro de un video animado con Remotion.
use crate::config::*;
use crate::ia::{Agente, find_agy, find_claude};
use crate::media::ff;
use crate::modelos::Ctx;
use crate::util::*;
use crate::{log, sv, tx};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

pub fn bin() -> String {
    env_or("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
}

pub fn ejemplo() -> PathBuf {
    root("scripts/blender/atenas_747.py")
}

pub fn disponible() -> bool {
    Path::new(&bin()).exists() && ejemplo().exists() && (find_claude().is_some() || find_agy().is_some())
}

pub fn permisos() -> String {
    format!("Read,Write,Edit,Glob,Grep,Bash({}:*),Bash(ls:*),Bash(mkdir:*)", bin())
}

pub fn copiar_carpeta(a: &Path, b: &Path) -> anyhow::Result<()> {
    std::fs::create_dir_all(b)?;
    for e in std::fs::read_dir(a)? {
        let p = e?.path();
        let d = b.join(fname(&p));
        if fname(&p) == "__pycache__" {
            continue;
        }
        if p.is_dir() {
            copiar_carpeta(&p, &d)?;
        } else {
            std::fs::copy(&p, d)?;
        }
    }
    Ok(())
}

/// Deja en la carpeta los cielos, texturas y guías que el agente puede usar, y devuelve cómo se usan.
pub fn ayudas(d: &Path) -> String {
    let base = root("herramientas/blender");
    let bib = base.join("polyhaven");
    let r = || -> anyhow::Result<String> {
        let mut t = String::new();
        let cat = read_json(&bib.join("catalogo.json")).unwrap_or_default();
        if let Some(c) = cat["cielos"].as_object().filter(|c| !c.is_empty()) {
            if c.values().all(|x| bib.join("archivos").join(gs(x, "archivo")).exists()) {
                let ph = std::fs::read_to_string(base.join("ph.py"))?.replace("__BIBLIOTECA__", &ps(&bib));
                std::fs::write(d.join("ph.py"), ph)?;
                if bib.join("hoja.jpg").exists() {
                    std::fs::copy(bib.join("hoja.jpg"), d.join("polyhaven_hoja.jpg"))?;
                }
                let cielos: Vec<String> = c.iter().map(|(n, x)| format!("{n} ({})", gs(x, "desc"))).collect();
                let tex: Vec<String> = match &cat["texturas"] {
                    Value::Object(o) => o.keys().cloned().collect(),
                    _ => strs(&cat, "texturas"),
                };
                t += &tx!("toma3d.preparar_ayudas.t"; cielos.join("; "), tex.join(", "));
            }
        }
        let g = base.join("guias");
        if g.join("camara/SKILL.md").exists() && g.join("modelado/SKILL.md").exists() {
            copiar_carpeta(&g, &d.join("guias"))?;
            t += &tx!("toma3d.preparar_ayudas.t2");
        }
        Ok(t)
    };
    r().unwrap_or_else(|e| {
        log!("toma3d", "Tomas 3D: no pude preparar las ayudas de Blender ({}); sigo sin ellas.", cut(&e.to_string(), 150));
        String::new()
    })
}

fn encargo(plan: &Value, max: usize, nicho: &str, ayudas: &str) -> String {
    let esc: Vec<String> = arr(plan, "escenas")
        .iter()
        .map(|e| format!("  escena {}: {:.2}-{:.2} s · {}", gs(e, "indice"), gf(e, "t0"), gf(e, "t1"), gs(e, "texto_en_pantalla")))
        .collect();
    let lin: Vec<String> = arr(plan, "lineas")
        .iter()
        .map(|l| format!("  [{:.2}-{:.2}] (esc. {}) {}", gf(l, "t0"), gf(l, "t1"), gs(l, "escena"), gs(l, "texto")))
        .collect();
    let n = if nicho.is_empty() { String::new() } else { format!("Estilo visual del nicho viral que imitamos: {nicho}") };
    tx!("toma3d.encargo.t"; crate::crew::ordenes(&["Tomas 3D (Blender)"]), max, gs(plan, "titulo"), n, lin.join("\n"), esc.join("\n"), ayudas, bin(), bin())
}

pub fn tomas(ctx: &Ctx, s: &Settings, slug: &str, public: &Path, plan: &Value, nicho: &str, max: usize) -> anyhow::Result<Vec<Value>> {
    if !disponible() {
        log!("toma3d", "Tomas 3D: no encuentro Blender o el ejemplo; sigo sin 3D.");
        return Ok(vec![]);
    }
    let d = ctx.dir.join("toma3d");
    std::fs::create_dir_all(&d)?;
    let d = resolve(&d);
    std::fs::copy(ejemplo(), d.join("ejemplo_atenas_747.py"))?;
    let lista = || read_json(&d.join("tomas.json")).and_then(|v| v.as_array().cloned());
    if lista().is_some_and(|l| !l.is_empty() && l.iter().all(|t| !gs(t, "archivo").is_empty() && d.join(gs(t, "archivo")).exists())) {
        log!("toma3d", "Tomas 3D: ya están diseñadas (tomas.json); solo las renderizo.");
    } else {
        log!("toma3d", "Tomas 3D: el agente diseña y prueba las tomas en Blender (15-30 min)…");
        let (p, per, m) = (encargo(plan, max, nicho, &ayudas(&d)), permisos(), env_or("TOMA3D_MODEL", "opus"));
        let mut a = Agente::new("toma3d", &p, &d);
        (a.tools, a.allowed, a.model, a.timeout) = ("Read,Write,Edit,Glob,Grep,Bash", &per, &m, env_num("TOMA3D_TIMEOUT", 5400));
        match a.run(s) {
            Ok((t, prov)) => log!("toma3d", "Tomas 3D ({prov}): {}", cut(&t, 300).replace('\n', " ")),
            Err(e) => log!("toma3d", "Tomas 3D: el agente falló ({}); uso lo que haya dejado.", cut(&e.to_string(), 150)),
        }
    }
    let Some(lista) = lista() else {
        log!("toma3d", "Tomas 3D: no hay tomas.json; sigo sin 3D.");
        return Ok(vec![]);
    };
    let ini = std::time::Instant::now();
    let (tope, total): (u64, u64) = (env_num("TOMA3D_RENDER_TIMEOUT", 1500), env_num("TOMA3D_PRESUPUESTO", 2700));
    let blender = |py: &Path, extra: &[String], secs| {
        let mut a = sv!["-b", "-P", ps(py), "--"];
        a.extend_from_slice(extra);
        run(args(&bin(), &a).current_dir(&d), None, secs)
    };
    let pngs = |f: &Path| ls(f).into_iter().filter(|p| ext(p) == "png").collect::<Vec<_>>();
    let mut hechas = vec![];
    for (k, t) in lista.iter().take(max).enumerate() {
        let (k, py) = (k + 1, d.join(gs(t, "archivo")));
        if !py.is_file() {
            continue;
        }
        if ini.elapsed().as_secs() > total {
            log!("toma3d", "Tomas 3D: se acabó el tiempo de render 3D ({} min); sigo sin las tomas restantes.", total / 60);
            break;
        }
        let fr = d.join(format!("frames{k}"));
        let _ = std::fs::remove_dir_all(&fr);
        log!("toma3d", "Tomas 3D: renderizando {} (EEVEE 1080x1920)…", fname(&py));
        let r = blender(&py, &[ps(&fr)], tope).and_then(|o| {
            if pngs(&fr).is_empty() {
                std::fs::write(d.join(format!("blender_toma{k}.log")), format!("{}\n{}", tail(&o.text(), 4000), tail(&o.stderr, 4000)))?;
                anyhow::bail!("Blender no generó cuadros (ver toma3d/blender_toma{k}.log)");
            }
            let dst = public.join(format!("toma3d_{k}.mp4"));
            ff(&sv![
                "-framerate", "30", "-i", ps(&fr.join("f_%04d.png")), "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-crf", "16", ps(&dst),
            ])?;
            std::fs::copy(&dst, d.join(fname(&dst)))?;
            Ok(())
        });
        match r {
            Ok(()) => {
                let _ = std::fs::remove_dir_all(&fr);
                hechas.push(json!({"src": format!("runs/{slug}/toma3d_{k}.mp4"), "t0": gf(t, "t0"), "t1": gf(t, "t1"),
                                   "escena": t["escena"], "descripcion": gs(t, "descripcion")}));
            }
            Err(e) if e.to_string().contains(" excedió ") => {
                log!("toma3d", "Tomas 3D: {} pasó de {} min; no intento las demás (hoy Blender va lento).", fname(&py), tope / 60);
                break;
            }
            Err(e) => log!("toma3d", "Tomas 3D: {} falló ({})", fname(&py), cut(&e.to_string(), 200)),
        }
    }
    let mini = d.join("miniatura3d.py");
    if mini.exists() {
        let fr = d.join("frames_mini");
        let r = blender(&mini, &sv![ps(&fr), "--frames", "1"], 900);
        match (r, pngs(&fr).first()) {
            (_, Some(p)) => {
                std::fs::copy(p, public.join("miniatura3d.png"))?;
                std::fs::copy(p, d.join("miniatura3d.png"))?;
                log!("toma3d", "Tomas 3D: fondo de miniatura listo.");
            }
            (Err(e), _) => log!("toma3d", "Tomas 3D: la miniatura 3D falló ({})", cut(&e.to_string(), 200)),
            _ => {}
        }
        let _ = std::fs::remove_dir_all(&fr);
    }
    log!("toma3d", "Tomas 3D listas: {}", hechas.len());
    Ok(hechas)
}

pub fn instrucciones(h: &[Value]) -> String {
    if h.is_empty() {
        return String::new();
    }
    let f: Vec<String> = h
        .iter()
        .map(|h| {
            format!("- {} → de {:.2} s a {:.2} s (escena {}): {}", gs(h, "src"), gf(h, "t0"), gf(h, "t1"), gs(h, "escena"), gs(h, "descripcion"))
        })
        .collect();
    tx!("toma3d.instrucciones.t"; f.join("\n"))
}
