//! El flujo completo de un video y la línea de comandos `trendverso --live …`.
use crate::config::*;
use crate::modelos::*;
use crate::procesos::*;
use crate::util::*;
use crate::{crew, equipo, log, medida, montaje, partes, publicar, re, sv, tx};
use anyhow::{Result, anyhow, bail};
use chrono::{Duration, Local, Timelike};
use std::path::{Path, PathBuf};

type Paso = fn(&mut Ctx, &Settings) -> Result<()>;
const PASOS: [(&str, Paso); 8] = [
    ("investigador", equipo::investigador),
    ("productor", equipo::productor),
    ("guionista", equipo::guionista),
    ("revisor_guion", equipo::revisor_guion),
    ("editor", equipo::editor),
    ("miniatura", equipo::miniatura),
    ("evaluador", equipo::evaluador),
    ("publish", publicar::paso),
];

fn indice(p: &str) -> Result<usize> {
    let p = match p {
        "trends" => "investigador",
        "story" => "guionista",
        "video" | "voices" | "voz" => "editor",
        "review" => "evaluador",
        "plan" => "productor",
        p => p,
    };
    PASOS.iter().position(|x| x.0 == p).ok_or_else(|| {
        anyhow!("Paso desconocido: {p}. Opciones: {}", PASOS.map(|x| x.0).join(", "))
    })
}

fn horizontal(s: &mut Settings) {
    (s.video_width, s.video_height) = (1920, 1080);
    s.platforms.retain(|p| p == "youtube" || p == "facebook");
}

fn correr(ctx: &mut Ctx, s: &Settings, desde: usize, hasta: usize, sello: Option<&str>) -> Result<()> {
    medida::empezar(&medida::sello(&ctx.dir));
    for (n, f) in &PASOS[desde..=hasta.max(desde)] {
        let t = std::time::Instant::now();
        let d = ctx.dir.clone();
        medida::etapa(&d, n, || f(ctx, s))?;
        log!("", "✓ {n} ({:.1} s)", t.elapsed().as_secs_f64());
        if matches!(*n, "guionista" | "revisor_guion") {
            if let (Some(t), Some(st)) = (partes::titular(&ctx.dir)?, &mut ctx.story) {
                st.title = t;
            }
        }
        if let ("guionista", Some(sello), Some(st)) = (*n, sello, &ctx.story) {
            let d = ctx.dir.with_file_name(format!("{sello}-{}", partes::slug(&st.title, 40)));
            std::fs::rename(&ctx.dir, &d)?;
            ctx.dir = d;
        }
        if *n == "evaluador" {
            if !s.is_mock() {
                if let Err(e) = crate::redes::agendar_nuevo(&ctx.dir) {
                    log!("", "Auto-agenda falló ({}); el video quedó listo igual.", cut(&e.to_string(), 200));
                }
            }
            partes::crear_segunda(&ctx.dir)?;
        }
    }
    Ok(())
}

pub fn nuevo(s: &mut Settings, hasta: &str) -> Result<Ctx> {
    let hasta = indice(hasta)?;
    if s.video_format == "largo" {
        horizontal(s);
        s.target_seconds = (LONG_MINUTES.0 + LONG_MINUTES.1) * 30;
    }
    let sello = Local::now().format("%Y%m%d-%H%M%S").to_string();
    let d = s.output_dir.join(format!("{sello}-{}", s.mode));
    std::fs::create_dir_all(&d)?;
    let red = env("TV_PLATAFORMA");
    if !red.is_empty() {
        std::fs::write(d.join("plataforma.txt"), red + "\n")?;
    }
    partes::iniciar(&d)?;
    let mut ctx = Ctx::new(&d);
    log!("", "Modo {} → {}", s.mode, ps(&d));
    correr(&mut ctx, s, 0, hasta, Some(&sello))?;
    Ok(ctx)
}

pub fn cargar(d: &Path) -> Result<Ctx> {
    if !d.is_dir() {
        bail!("No existe la carpeta {}", ps(d));
    }
    let mut ctx = Ctx::new(&resolve(d));
    ctx.story = ctx.json("story.json").map(|s| Story::from_value(&s)).transpose()?;
    ctx.pick = ctx.json("pick.json").map(serde_json::from_value).transpose()?;
    Ok(ctx)
}

pub fn retomar(s: &mut Settings, d: &Path, desde: &str, hasta: &str) -> Result<Ctx> {
    let mut desde = desde;
    let hasta = indice(hasta)?;
    let mut ctx = cargar(d)?;
    partes::retomar(&ctx.dir);
    if ctx.story.as_ref().is_some_and(Story::largo) {
        horizontal(s);
    }
    if desde == "montaje" {
        log!("", "Retomo solo la animación y el montaje.");
        medida::empezar(&medida::sello(&ctx.dir));
        let d = ctx.dir.clone();
        medida::etapa(&d, "montar", || montaje::editar(&mut ctx, s))?;
        desde = "miniatura";
    }
    if desde == "voz_lista" {
        log!("", "Retomando el video adelantado desde 'editor': guion y voz ya están hechos.");
        set_env("TV_VOZ_LISTA", "1");
        desde = "editor";
    }
    correr(&mut ctx, s, indice(desde)?, hasta, None)?;
    Ok(ctx)
}

/// Un video a medias: marcado para rehacer o con la voz hecha y sin terminar.
fn pendiente() -> Option<(PathBuf, String)> {
    let v: Vec<PathBuf> = ls(&root("output")).into_iter().filter(|p| p.is_dir() && re!(r"^20\d\d.*-").is_match(&fname(p))).collect();
    for r in &v[v.len().saturating_sub(6)..] {
        let f = r.join("rehacer.txt");
        if let Some(t) = read_lossy(&f) {
            rm(&f);
            return Some((r.clone(), Some(t.trim().to_string()).filter(|t| !t.is_empty()).unwrap_or("video".into())));
        }
    }
    for r in v.iter().rev().take(3) {
        if r.join("video.mp4").exists() {
            return None;
        }
        if r.join("story.json").exists() && r.join("audio").is_dir() && epoch() - mtime(r) < 48.0 * 3600.0 {
            return Some((r.clone(), if r.join("audio/mix.wav").exists() { "video" } else { "voices" }.into()));
        }
    }
    None
}

fn esperar_turno() {
    let max = env_num("TV_MAX_PARALELO", 1usize).max(1);
    let yo = std::process::id() as i32;
    let otros = || videos().into_iter().filter(|p| *p < yo).count();
    if otros() < max {
        return;
    }
    log!("", "En cola: ya hay {max} videos en producción; empiezo en cuanto termine uno…");
    while otros() >= max {
        std::thread::sleep(std::time::Duration::from_secs(30));
    }
    log!("", "Turno: el video anterior terminó, empiezo este.");
}

// --- Lista de temas (marca/temas.txt) ---------------------------------------------------

fn temas() -> PathBuf {
    root("marca/temas.txt")
}

pub fn es_tema(l: &str) -> bool {
    !l.trim().is_empty() && !l.trim_start().starts_with('#')
}

/// Hora «@HH:MM» de un tema; si ya pasó hace más de 12 h es la de mañana.
pub fn hora(l: &str) -> Option<chrono::NaiveDateTime> {
    let m = re!(r"^\s*@(\d{1,2}):(\d{2})\s").captures(l)?;
    let ya = Local::now().naive_local();
    let t = ya.date().and_hms_opt(m[1].parse().ok()?, m[2].parse().ok()?, 0)?;
    Some(if t < ya - Duration::hours(12) { t + Duration::days(1) } else { t })
}

pub fn sin_hora(l: &str) -> String {
    re!(r"^\s*@\d{1,2}:\d{2}\s+").replace(l, "").into_owned()
}

fn tomar_tema() -> Result<()> {
    let leer = || -> Vec<String> { read_lossy(&temas()).unwrap_or_default().lines().map(String::from).collect() };
    let Some(l) = leer().into_iter().find(|l| es_tema(l)) else { return Ok(()) };
    if let Some(t) = hora(&l).filter(|t| *t > Local::now().naive_local()) {
        log!("", "Siguiente tema programado: espero hasta las {} para empezar.", t.format("%I:%M %p"));
        while Local::now().naive_local() < t {
            std::thread::sleep(std::time::Duration::from_secs(20));
        }
    }
    let mut v = leer();
    let Some(i) = v.iter().position(|l| es_tema(l)) else { return Ok(()) };
    let l = sin_hora(&v.remove(i));
    write_atomic(&temas(), (v.join("\n") + "\n").as_bytes())?;
    let (t, c) = l.split_once("||").unwrap_or((&l, ""));
    let (t, c) = (t.trim(), c.trim());
    if matches!(t.to_lowercase().as_str(), "(libre)" | "libre") {
        log!("", "Tema libre: lo eligen los investigadores.");
        return Ok(());
    }
    set_env("TEMA_FIJO", t);
    if !c.is_empty() {
        set_env("CIERRE_FIJO", c);
    }
    log!("", "Tema pedido por ti: {t}{}", if c.is_empty() { String::new() } else { format!(" (cierre: {c})") });
    Ok(())
}

fn devolver_tema() -> Result<()> {
    let t = env("TEMA_FIJO");
    if t.is_empty() || t.ends_with("(reintento)") {
        return Ok(());
    }
    let c = env("CIERRE_FIJO");
    let l = format!("{t} (reintento){}", if c.is_empty() { String::new() } else { format!(" || {c}") });
    let mut v: Vec<String> = read_lossy(&temas()).unwrap_or_default().lines().map(String::from).collect();
    let i = v.iter().position(|l| es_tema(l)).unwrap_or(v.len());
    v.insert(i, l);
    write_atomic(&temas(), (v.join("\n") + "\n").as_bytes())?;
    log!("", "El video falló: devuelvo el tema a la lista para reintentarlo → {}", cut(&t, 60));
    Ok(())
}

fn siguiente_tema(hasta: &str) {
    let t = read_lossy(&temas()).unwrap_or_default();
    let Some(l) = t.lines().find(|l| es_tema(l)) else { return };
    if logs().join("esperar_revision.txt").exists() {
        return log!("", "Siguiente tema: en pausa hasta que el autor revise el último video.");
    }
    let ya = Local::now();
    let reg: Vec<PathBuf> = ls(&logs()).into_iter().filter(|p| ext(p) == "log").collect();
    let hoy = ya.format("%Y-%m-%d").to_string();
    let hechos = reg
        .iter()
        .map(|p| fname(p))
        .filter(|n| n.starts_with(&format!("corto-{hoy}-")) || (n.starts_with("rehacer") && n.contains(&format!("-{hoy}-"))))
        .count();
    let tope: usize = env_num("VIDEOS_POR_DIA", 3);
    if hechos >= tope || !(7..20).contains(&ya.hour()) {
        let m = tx!("trendverso_main.siguiente_tema.t").replacen("%d", &hechos.to_string(), 1).replacen("%d", &tope.to_string(), 1);
        return log!("", "{m}");
    }
    let yo = std::process::id() as i32;
    let otros: Vec<String> = videos().into_iter().filter(|p| *p != yo).map(|p| p.to_string()).collect();
    if !otros.is_empty() {
        return log!("", "Siguiente tema: ya hay otro video en cola ({}); no lanzo otro.", otros.join(","));
    }
    let f = logs().join(format!("corto-{}-auto.log", ya.format("%Y-%m-%d-%H%M")));
    match lanzar(&mut despierto(&sv!["--live", "--until", hasta]), &f) {
        Ok(_) => log!("", "Siguiente tema en cola ({}): arrancó solo → logs/{}", cut(l, 60), fname(&f)),
        Err(e) => log!("", "Siguiente tema: no pude arrancarlo ({e})"),
    }
}

/// Borra las tomas de voz descartadas de un video terminado.
fn limpiar(d: &Path) {
    if !d.join("video.mp4").exists() {
        return;
    }
    let mut n = 0;
    for p in ls(&d.join("audio")).iter().filter(|p| fname(p).ends_with("_t1.wav") || fname(p).ends_with("_t2.wav")) {
        n += std::fs::metadata(p).map_or(0, |m| m.len());
        rm(p);
    }
    log!("", "Limpieza: liberados {:.0} MB de archivos de trabajo.", n as f64 / 1e6);
}

const AYUDA: &str = "Uso: trendverso [--live] [--publish] [--until PASO] [--resume CARPETA] [--from PASO]

  --live             usar servicios reales en vez del modo simulado
  --publish          publicar de verdad (sin esto es solo prueba)
  --until PASO       último paso a ejecutar
  --resume CARPETA   retomar una ejecución de output/ (con --from)
  --from PASO        paso desde el que retomar, montaje o frases:N,M

Pasos: investigador, productor, guionista, revisor_guion, editor, miniatura, evaluador, publish";

pub fn main(a: &[String]) -> i32 {
    let (mut live, mut publica, mut hasta, mut desde, mut carpeta) =
        (false, false, "publish".to_string(), "video".to_string(), None::<PathBuf>);
    let mut it = a.iter();
    while let Some(x) = it.next() {
        let (k, v) = x.split_once('=').map_or((x.as_str(), None), |(k, v)| (k, Some(v.to_string())));
        let mut val = || v.clone().or_else(|| it.next().cloned()).unwrap_or_default();
        match k {
            "--live" => live = true,
            "--publish" => publica = true,
            "-v" | "--verbose" => {}
            "--until" => hasta = val(),
            "--from" => desde = val(),
            "--resume" => carpeta = Some(val().into()),
            "-h" | "--help" => {
                println!("{AYUDA}");
                return 0;
            }
            _ => {
                eprintln!("No conozco «{x}».\n{AYUDA}");
                return 2;
            }
        }
    }
    if let Err(e) = indice(&hasta) {
        eprintln!("{e}");
        return 2;
    }
    let mut s = Settings::load();
    let obrero = env("TV_WORKER") == "1";
    if live {
        abrir_studio();
        if !obrero {
            esperar_turno();
        }
        s.mode = "live".into();
    }
    if publica {
        s.publish_dry_run = false;
    }
    let mut encadena = carpeta.is_none();
    if carpeta.is_none() && !s.is_mock() {
        // El «pendiente» puede ser el que otro proceso está haciendo ahora mismo: no se toca
        if !live && !obrero && videos().iter().any(|p| *p != std::process::id() as i32) {
            eprintln!("Ya hay un video en producción. Espera a que termine o pon --live para hacer cola.");
            return 2;
        }
        if let Some((r, d)) = pendiente() {
            log!("", "Hay un video pendiente ({}): lo termino desde '{d}' antes de empezar uno nuevo.", fname(&r));
            (carpeta, desde, encadena) = (Some(r), d, true);
        }
    }
    encadena &= !s.is_mock() && !obrero;
    let r = (|| -> Result<Option<Ctx>> {
        let Some(c) = &carpeta else {
            if !s.is_mock() {
                tomar_tema()?;
            }
            return nuevo(&mut s, &hasta).map(Some);
        };
        if let Some(f) = desde.strip_prefix("frases:") {
            let n: Vec<i64> = f.split(',').filter_map(|x| x.trim().parse().ok()).collect();
            let ctx = cargar(c)?;
            crate::voz::regrabar(&ctx, &s, &n)?;
            println!("\nFrases regrabadas en: {}", ps(&ctx.dir.join("audio")));
            return Ok(None);
        }
        retomar(&mut s, c, &desde, &hasta).map(Some)
    })();
    let ctx = match r {
        Ok(Some(c)) => c,
        Ok(None) => return 0,
        Err(e) => {
            log!("", "ERROR FATAL: {e:#}");
            if let Err(e) = devolver_tema() {
                log!("", "No pude devolver el tema a la lista ({e})");
            }
            if encadena {
                siguiente_tema(&hasta);
            }
            return 1;
        }
    };
    if let Err(e) = crew::mejora(&ctx, &s) {
        log!("", "Mejora: no pude actualizar las lecciones ({e})");
    }
    if !s.is_mock() && hasta == "review" {
        if let Err(e) = crate::programar::programar(&ctx.dir) {
            log!("", "Programar: {e}");
        }
    }
    limpiar(&ctx.dir);
    if !s.is_mock() {
        medida::resumen(&ctx.dir, &medida::sello(&ctx.dir));
    }
    println!("\nResultado en: {}", ps(&ctx.dir));
    if let Some(v) = &ctx.video {
        println!("Video: {}", ps(v));
    }
    if encadena {
        siguiente_tema(&hasta);
    }
    0
}
