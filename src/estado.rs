//! Lo que enseña el Studio: qué se está haciendo, cola, registros, videos hechos y uso de los agentes.
use crate::config::*;
use crate::ia::*;
use crate::procesos::*;
use crate::util::*;
use crate::{construye, dato, http, re, redes, sv, tx};
use anyhow::Result;
use chrono::{DateTime, Duration, Local, NaiveDate, NaiveDateTime};
use serde_json::{Map, Value, json};
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::{LazyLock, Mutex};

/// Error con su código HTTP.
#[derive(Debug)]
pub struct Falla(pub u16, pub String);

impl std::fmt::Display for Falla {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        f.write_str(&self.1)
    }
}
impl std::error::Error for Falla {}

pub fn falla<T>(code: u16, msg: impl Into<String>) -> Result<T> {
    Err(Falla(code, msg.into()).into())
}

pub struct Evento {
    pub t: NaiveDateTime,
    pub who: String,
    pub msg: String,
}

pub fn ahora() -> NaiveDateTime {
    Local::now().naive_local()
}

/// `datetime.isoformat()` sin zona.
pub fn isof(d: NaiveDateTime) -> String {
    d.format(if d.and_utc().timestamp_subsec_micros() == 0 { "%Y-%m-%dT%H:%M:%S" } else { "%Y-%m-%dT%H:%M:%S%.6f" }).to_string()
}

pub fn de_epoch(t: f64) -> NaiveDateTime {
    DateTime::from_timestamp_micros((t * 1e6) as i64).unwrap_or_default().with_timezone(&Local).naive_local()
}

fn segs(d: Duration) -> f64 {
    d.num_milliseconds() as f64 / 1000.0
}

pub fn pausa() -> PathBuf {
    logs().join("PAUSA")
}
pub fn temas() -> PathBuf {
    logs().join("temas")
}

/// Carpeta de videos viejos, solo de lectura.
pub fn archivo_viejo() -> Option<PathBuf> {
    let p = gs(&load_agents_config(), "legacy_output_dir");
    Some(resolve(&ROOT.join(p.trim()))).filter(|d| !p.trim().is_empty() && d.is_dir())
}

fn existe(d: &Path, n: &str) -> bool {
    d.join(n).exists()
}

// --- Procesos -------------------------------------------------------------------------------

fn pids_file() -> PathBuf {
    logs().join("studio_pids.json")
}

pub fn vivo(pid: i64) -> bool {
    // SAFETY: la señal 0 solo pregunta si el proceso existe
    pid > 0 && unsafe { libc::kill(pid as i32, 0) } == 0
}

fn pids() -> Vec<Value> {
    read_json(&pids_file()).and_then(|v| v.as_array().cloned()).unwrap_or_default().into_iter().filter(|x| vivo(gi(x, "pid"))).collect()
}

pub fn anotar_pid(pid: u32, modo: &str, registro: &str) -> Result<()> {
    let mut v = pids();
    v.push(json!({"pid": pid, "mode": modo, "started": isof(ahora()), "log": registro}));
    write_json(&pids_file(), &json!(v))
}

pub fn olvidar_pids() -> Result<()> {
    write_json(&pids_file(), &json!([]))
}

fn cwd_de(pid: i64) -> String {
    let o = run(&mut args("lsof", &sv!["-a", "-p", pid, "-d", "cwd", "-Fn"]), None, 3).map(|o| o.text()).unwrap_or_default();
    o.lines().find_map(|l| l.strip_prefix('n')).unwrap_or("").trim().into()
}

fn es_video(cmd: &str) -> bool {
    !cmd.contains("studio/server.py")
        && re!(r" -m trendverso|rerender_libre\.py|(^|/| )trendverso (--live|--until|satisfactorio|construye|partes|sinvoz|rerender)( |$)").is_match(cmd)
}

/// Procesos de video de esta copia del proyecto.
pub fn procesos() -> Vec<Value> {
    let seguidos: HashMap<i64, Value> = pids().into_iter().map(|x| (gi(&x, "pid"), x)).collect();
    let raiz = resolve(&ROOT);
    let o = run(&mut args("ps", &sv!["-Ao", "pid=,ppid=,command="]), None, 5).map(|o| o.text()).unwrap_or_default();
    o.lines()
        .filter_map(|l| {
            let m = re!(r"^\s*(\d+)\s+(\d+)\s+(.*)$").captures(l)?;
            let (pid, cmd) = (m[1].parse::<i64>().ok()?, m[3].to_string());
            let mia = || cmd.contains(&ps(&raiz)) || seguidos.contains_key(&pid) || resolve(Path::new(&cwd_de(pid))) == raiz;
            (es_video(&cmd) && mia()).then(|| {
                let meta = seguidos.get(&pid).cloned().unwrap_or(json!({}));
                json!({"pid": pid, "ppid": m[2].parse::<i64>().unwrap_or(0), "cmd": cut(&cmd, 180), "meta": meta})
            })
        })
        .collect()
}

/// El programa que está trabajando ahora mismo dentro del video (agente, Blender, ffmpeg…).
fn trabajando(procs: &[Value]) -> Value {
    if procs.is_empty() {
        return Value::Null;
    }
    let o = run(&mut args("ps", &sv!["-Ao", "pid=,ppid=,%cpu=,etime=,command="]), None, 5).map(|o| o.text()).unwrap_or_default();
    let mut hijos: HashMap<i64, Vec<(i64, f64, String, String)>> = HashMap::new();
    for l in o.lines() {
        if let Some(m) = re!(r"^\s*(\d+)\s+(\d+)\s+([\d.]+)\s+(\S+)\s+(.*)$").captures(l) {
            let n = |i: usize| m[i].parse::<i64>().unwrap_or(0);
            hijos.entry(n(2)).or_default().push((n(1), m[3].parse().unwrap_or(0.0), m[4].into(), m[5].into()));
        }
    }
    let mut cola: Vec<i64> = procs.iter().map(|p| gi(p, "pid")).collect();
    let mut vistos: HashSet<i64> = cola.iter().copied().collect();
    let (mut i, mut todos) = (0, vec![]);
    while i < cola.len() {
        for h in hijos.get(&cola[i]).into_iter().flatten() {
            if vistos.insert(h.0) {
                cola.push(h.0);
                todos.push(h);
            }
        }
        i += 1;
    }
    const MARCAS: [(&str, &str); 9] = [
        ("/agy ", "agy"), ("agy -p", "agy"), ("/claude ", "claude"), ("claude -p", "claude"), ("blender", "blender"),
        ("remotion", "remotion"), ("ffmpeg", "ffmpeg"), ("yt_dlp", "yt-dlp"), ("node ", "node"),
    ];
    for (pid, cpu, t, cmd) in todos.into_iter().rev().filter(|x| !x.3.contains("caffeinate") && !x.3.starts_with("bash ")) {
        if let Some((_, n)) = MARCAS.iter().find(|(m, _)| cmd.contains(m)) {
            let modelo = re!(r"--model\s+(\S+)").captures(cmd).map(|m| m[1].to_string()).unwrap_or_default();
            return json!({"name": n, "model": modelo, "pid": pid, "cpu": cpu, "elapsed": t});
        }
    }
    Value::Null
}

/// Para en seco los videos en marcha (cada uno con todo lo que tenga abierto).
pub fn parar() -> Result<Vec<i64>> {
    let mut o = vec![];
    for p in procesos() {
        let pid = gi(&p, "pid");
        // SAFETY: solo se envía una señal; el grupo propio nunca se toca
        let ok = unsafe {
            let g = libc::getpgid(pid as i32);
            (g > 1 && g != libc::getpgrp() && libc::killpg(g, libc::SIGTERM) == 0) || libc::kill(pid as i32, libc::SIGTERM) == 0
        };
        if ok {
            o.push(pid);
        }
    }
    olvidar_pids()?;
    Ok(o)
}

pub fn energia() -> &'static str {
    match run(&mut args("pmset", &sv!["-g", "batt"]), None, 3) {
        Ok(o) if o.text().contains("Battery Power") => "bateria",
        Ok(_) => "cargador",
        Err(_) => "desconocido",
    }
}

// --- Salud ------------------------------------------------------------------------------------

pub fn proveedores() -> Value {
    let casa = PathBuf::from(env("HOME"));
    let uno = |exe: Option<String>, d: PathBuf, si: &str, no: &str, falta: &str| match exe {
        None => json!({"installed": false, "path": null, "authenticated": false, "detail": falta}),
        Some(x) => json!({"installed": true, "path": x, "authenticated": d.exists(), "detail": if d.exists() { si } else { no }}),
    };
    json!({
        "claude_code": uno(find_claude(), casa.join(".claude"), "Claude Code listo", "Ejecuta `claude` y `/login`.", "claude no instalado"),
        "agy": uno(
            find_agy(),
            casa.join(".gemini/antigravity"),
            "Binario instalado; usa 'Probar conexión' para verificar cuota activa.",
            "Ejecuta `agy` en Terminal para iniciar sesión.",
            "agy no instalado",
        ),
    })
}

pub fn salud(puerto: u16) -> Value {
    let s = Settings::load();
    let k = |n: &str| !crate::cuentas::valor(n).is_empty();
    let viejo = archivo_viejo();
    let hay = |b: &str| find_bin(b).is_some();
    json!({
        "ok": true, "workspace": ps(&ROOT), "port": puerto, "legacy_archive_available": viejo.is_some(),
        "legacy_archive_path": viejo.map(|p| ps(&p)), "power": energia(), "providers": proveedores(),
        "tools": {
            "python_venv": root(".venv/bin/python").exists() || py_voz().exists(), "ffmpeg": hay("ffmpeg"),
            "blender": hay("blender") || Path::new("/Applications/Blender.app").exists(), "node": hay("node"),
            "remotion": root("animador-remotion/node_modules/remotion").exists(),
        },
        "keys": {
            "elevenlabs": k("ELEVENLABS_API_KEY"), "youtube": k("YOUTUBE_API_KEY"), "meta": k("META_PAGE_ACCESS_TOKEN"),
            "tiktok": k("TIKTOK_ACCESS_TOKEN"), "anthropic_api": k("ANTHROPIC_API_KEY"), "openai": k("OPENAI_API_KEY"),
            "pollinations": k("POLLINATIONS_TOKEN"),
        },
        "google_media": crate::google::resumen_gasto(), "settings_mode": s.mode, "llm_backend": s.llm_backend,
    })
}

pub fn uso(limite: usize) -> Value {
    let t = read_lossy(&logs().join("telemetry.jsonl")).unwrap_or_default();
    let l: Vec<&str> = t.lines().collect();
    let ev: Vec<Value> = l[l.len().saturating_sub(500)..].iter().filter_map(|x| serde_json::from_str(x).ok()).collect();
    let mut por: Map<String, Value> = Map::new();
    let mut cambios = 0;
    for e in &ev {
        let s = por
            .entry(gsd(e, "provider", "unknown"))
            .or_insert_with(|| json!({"calls": 0, "ok": 0, "errors": 0, "quota_errors": 0, "total_s": 0.0, "tokens": 0}));
        let k = match gs(e, "status").as_str() {
            "ok" => "ok",
            "quota_error" => "quota_errors",
            _ => "errors",
        };
        s["calls"] = json!(gi(s, "calls") + 1);
        s[k] = json!(gi(s, k) + 1);
        s["total_s"] = json!(gf(s, "total_s") + gf(e, "duration_s"));
        s["tokens"] = json!(gi(s, "tokens") + gi(&e["usage"], "total_tokens"));
        cambios += gb(e, "fallback_from") as i32;
    }
    for s in por.values_mut() {
        s["avg_s"] = json!(round(gf(s, "total_s") / gf(s, "calls").max(1.0), 2));
        s["total_s"] = json!(round(gf(s, "total_s"), 1));
    }
    let rec: Vec<&Value> = ev.iter().rev().take(limite).collect();
    json!({"total_calls": ev.len(), "failovers": cambios, "by_provider": por, "recent": rec})
}

// --- Registros ----------------------------------------------------------------------------------

fn inicio_de(p: &Path) -> NaiveDateTime {
    re!(r"(\d{4})-(\d\d)-(\d\d)-(\d\d)(\d\d)")
        .captures(&fname(p))
        .and_then(|m| {
            let n = |i: usize| m[i].parse::<u32>().unwrap_or(0);
            NaiveDate::from_ymd_opt(n(1) as i32, n(2), n(3))?.and_hms_opt(n(4), n(5), 0)
        })
        .unwrap_or_else(|| de_epoch(mtime(p)))
}

fn leer_registro(p: &Path) -> Vec<Evento> {
    let base = inicio_de(p);
    let mut ult = base;
    let mut o = vec![];
    for l in read_lossy(p).unwrap_or_default().lines() {
        let hora = re!(r"^(\d\d):(\d\d):(\d\d) (\S+)\s+(.*)$").captures(l).and_then(|m| {
            let n = |i: usize| m[i].parse::<u32>().unwrap_or(99);
            Some((base.date().and_hms_opt(n(1), n(2), n(3))?, m[4].to_string(), m[5].to_string()))
        });
        if let Some((mut t, who, msg)) = hora {
            while t < base - Duration::hours(1) {
                t += Duration::days(1);
            }
            ult = t;
            o.push(Evento { t, who, msg });
        } else if !l.trim().is_empty() {
            o.push(Evento { t: ult, who: String::new(), msg: l.trim().into() });
        }
    }
    o
}

pub fn ultimo_registro() -> Option<PathBuf> {
    let v: Vec<PathBuf> = ls(&logs())
        .into_iter()
        .filter(|p| {
            let n = fname(p);
            ext(p) == "log" && n != "studio.log" && !n.starts_with("studio-queue-") && p.metadata().is_ok_and(|m| m.len() > 0)
        })
        .collect();
    let prefiere = |p: &&PathBuf| ["corto-", "largo-", "rehacer-", "rerender-"].iter().any(|x| fname(p).starts_with(x));
    let nuevo = |a: &&PathBuf, b: &&PathBuf| mtime(a).total_cmp(&mtime(b));
    v.iter().filter(prefiere).max_by(nuevo).or_else(|| v.iter().max_by(nuevo)).cloned()
}

/// Lo que suele tardar cada agente, según los registros. Cada registro se lee una sola vez mientras no cambie.
fn promedios() -> Value {
    type Tiempos = Vec<(String, f64)>;
    static CACHE: LazyLock<Mutex<HashMap<PathBuf, (f64, Tiempos)>>> = LazyLock::new(Default::default);
    let mut c = CACHE.lock().unwrap_or_else(|e| e.into_inner());
    let mut datos: HashMap<(&str, String), Vec<f64>> = HashMap::new();
    for p in ls(&logs()).into_iter().filter(|p| ext(p) == "log") {
        let mt = mtime(&p);
        let tipo = if fname(&p).contains("largo") { "largo" } else { "corto" };
        if c.get(&p).is_none_or(|x| x.0 != mt) {
            let t = read_lossy(&p).unwrap_or_default();
            let v = re!(r"(?m)✓ (\w+) \(([\d.]+) s\)")
                .captures_iter(&t)
                .filter_map(|m| Some((m[1].to_string(), m[2].parse::<f64>().ok()?)))
                .filter(|x| x.1 > 0.5)
                .collect();
            c.insert(p.clone(), (mt, v));
        }
        for (k, s) in &c[&p].1 {
            datos.entry((tipo, k.clone())).or_default().push(*s);
        }
    }
    let mut o = json!({});
    for t in ["corto", "largo"] {
        for k in orden() {
            let v = datos.get(&(t, k.clone())).map(Vec::as_slice).unwrap_or_default();
            let mut u = v[v.len().saturating_sub(5)..].to_vec();
            u.sort_by(f64::total_cmp);
            o[t][&k] = match u.len() {
                0 => dato!("server", "DEFAULT_AVG")[t][&k].clone(),
                n if n % 2 == 1 => json!(u[n / 2].round() as i64),
                n => json!(((u[n / 2 - 1] + u[n / 2]) / 2.0).round() as i64),
            };
            o[t]["_n"][&k] = json!(v.len());
        }
    }
    o
}

fn orden() -> Vec<String> {
    dato!("server", "ORDER").as_array().unwrap().iter().map(vs).collect()
}

// --- Videos hechos ---------------------------------------------------------------------------------

fn carpetas() -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = ls(&root("output")).into_iter().filter(|p| fname(p).starts_with("20") && p.is_dir()).collect();
    v.sort();
    v.reverse();
    v
}

fn carpeta_de(ev: &[Evento]) -> Option<PathBuf> {
    let mut todas = carpetas();
    for e in ev {
        let Some(m) = re!(r"(?:→|Resultado en:|pendiente \()\s*(\S.*?)(?:\)|$)").captures(&e.msg) else { continue };
        let n = fname(Path::new(m[1].split(':').next().unwrap_or("").trim()));
        let corto = cut(&n, 15);
        if let Some(c) = todas.iter().find(|c| fname(c) == n || (n.ends_with("-live") && fname(c).starts_with(&corto))) {
            return Some(c.clone());
        }
    }
    if ev.iter().any(|e| e.msg.contains("Video 3D") || e.msg.starts_with("Editor → VoiceGenerator")) {
        let tocado = |r: &PathBuf| [r.clone(), r.join("video3d"), r.join("video3d/cuadros")].iter().map(|p| mtime(p)).fold(0.0, f64::max);
        todas.truncate(60);
        return todas.into_iter().max_by(|a, b| tocado(a).total_cmp(&tocado(b)));
    }
    todas.into_iter().next()
}

fn video_de(d: &Path) -> Option<PathBuf> {
    let todos: Vec<PathBuf> = ls(d).into_iter().filter(|p| ext(p) == "mp4").collect();
    let viejo = |p: &&PathBuf| ["video_v1", "video_suelto", "video_v2_pausas", "video_antes", "film"].iter().any(|x| fname(p).starts_with(x));
    let mut v: Vec<&PathBuf> = todos.iter().filter(|p| !viejo(p)).collect();
    if v.is_empty() {
        v = todos.iter().collect();
    }
    let nuevo = |a: &&&PathBuf, b: &&&PathBuf| mtime(a).total_cmp(&mtime(b));
    v.iter().filter(|p| fname(p) != "video.mp4").max_by(nuevo).or_else(|| v.iter().max_by(nuevo)).map(|p| p.to_path_buf())
}

pub fn media(fuente: &str, d: &Path, rel: &str) -> String {
    format!("/media/{fuente}/{}/{}", http::quote(&fname(d)), rel.split('/').map(http::quote).collect::<Vec<_>>().join("/"))
}

pub fn resumen(d: &Path, fuente: &str) -> Option<Value> {
    let n = fname(d);
    if !d.is_dir() || n.starts_with('_') || n.ends_with("-live") {
        return None;
    }
    let leer = |f: &str| read_json(&d.join(f)).unwrap_or_default();
    let (st, rev, eva) = (leer("story.json"), leer("review.json"), leer("evaluacion.json"));
    let vid = video_de(d);
    let mt = mtime(vid.as_deref().unwrap_or(d));
    let minis: Vec<String> = ["youtube", "tiktok", "facebook", "instagram"]
        .iter()
        .map(|k| format!("miniaturas/miniatura_{k}.png"))
        .filter(|r| existe(d, r))
        .map(|r| media(fuente, d, &r))
        .collect();
    let plat = read_lossy(&d.join("plataforma.txt")).unwrap_or_default();
    Some(json!({
        "run": n, "source": fuente, "readonly": fuente == "archive", "title": gsd(&st, "title", &redes::titular(&n.replace('-', " "))),
        "format": st["format"], "platform": if plat.trim().is_empty() { "multi" } else { plat.trim() }, "has_video": vid.is_some(),
        "video": vid.map(|v| media(fuente, d, &fname(&v))), "minis": minis,
        "score": if gb(&eva, "nota") { eva["nota"].clone() } else { rev["quality_score"].clone() }, "approved": rev["approved"],
        "date": de_epoch(mt).format("%Y-%m-%d %H:%M").to_string(), "mtime": mt,
    }))
}

pub fn videos_hechos(fuente: &str, limite: usize) -> Value {
    let viejo = archivo_viejo();
    let mut v = vec![];
    for (f, base) in [("local", Some(root("output"))), ("archive", viejo.clone())] {
        if let Some(b) = base.filter(|_| fuente == "all" || fuente == f) {
            v.extend(ls(&b).iter().filter_map(|d| resumen(d, f)));
        }
    }
    v.sort_by(|a, b| gf(b, "mtime").total_cmp(&gf(a, "mtime")));
    v.truncate(limite);
    json!({"items": v, "archive_available": viejo.is_some()})
}

/// Carpeta de un video, sin dejar salir de donde están los videos.
pub fn carpeta(fuente: &str, nombre: &str) -> Result<PathBuf> {
    let base = match fuente {
        "local" => resolve(&root("output")),
        "archive" => match archivo_viejo() {
            Some(d) => d,
            None => return falla(404, "Archivo no disponible"),
        },
        _ => return falla(400, "Fuente inválida (usa local o archive)"),
    };
    let d = resolve(&base.join(nombre));
    if d == base || !d.starts_with(&base) || !d.is_dir() {
        return falla(404, "Carpeta de video no encontrada");
    }
    Ok(d)
}

// --- Cola --------------------------------------------------------------------------------------------

fn textos_de(d: &Path) -> Vec<PathBuf> {
    ls(d).into_iter().filter(|p| ext(p) == "txt" && p.is_file()).collect()
}

pub fn hay_cola() -> bool {
    [temas(), logs().join("rehacer"), logs().join("rerender")].iter().any(|d| !textos_de(d).is_empty())
}

pub fn cola() -> Value {
    construye::soltar_espera();
    let leer = |d: PathBuf| -> Vec<Value> {
        let mut v = textos_de(&d);
        v.sort();
        v.iter()
            .map(|p| {
                let t = read_lossy(p).unwrap_or_default().trim().to_string();
                let m = re!(r"(?is)^\[(YOUTUBE|FACEBOOK|INSTAGRAM|TIKTOK|SATISFACTORIO|CONSTRUCCIONES)\]\s*(.*)$").captures(&t);
                let (pl, c) = m.map_or(("auto".into(), t.clone()), |m| (m[1].to_lowercase(), m[2].trim().to_string()));
                let voz = crate::ideas::cambiar_voz(&t, false).is_some();
                let c = re!(r"(?i)^(?:TEMA FIJO|SIN NARRADOR): *").replace(&c, "").into_owned();
                json!({"name": fname(p), "platform": pl, "content": t, "summary": cut(&c, 160), "sin_voz": crate::sinvoz::es(&t), "elige_voz": voz})
            })
            .collect()
    };
    json!({"paused": pausa().exists(), "temas": leer(temas()), "rehacer": leer(logs().join("rehacer")), "rerender": leer(logs().join("rerender")), "esperando": leer(construye::esperando())})
}

fn cuantos(c: &Value) -> Value {
    json!({"temas": arr(c, "temas").len(), "rehacer": arr(c, "rehacer").len(), "rerender": arr(c, "rerender").len(), "esperando": arr(c, "esperando").len()})
}

/// Minutos de descanso entre videos, los mismos que usa scripts/_descanso.sh (30 si no se ha elegido).
pub fn descanso_min() -> u32 {
    let t = read_lossy(&logs().join("descanso_min")).unwrap_or_default();
    t.trim().parse().unwrap_or(30)
}

/// Hasta cuándo descansa la Mac entre videos.
pub fn descanso() -> Option<NaiveDateTime> {
    let t = read_lossy(&logs().join("DESCANSO"))?;
    let v: Vec<i64> = t.split_whitespace().filter_map(|x| x.parse().ok()).collect();
    (v.len() == 2 && vivo(v[0])).then(|| de_epoch(v[1] as f64))
}

fn hora12(d: NaiveDateTime, f: &str) -> String {
    d.format(f).to_string().trim_start_matches('0').into()
}

// --- Estado ----------------------------------------------------------------------------------------------

fn tema_de(procs: &[Value]) -> String {
    let raiz = resolve(&ROOT);
    for p in procs {
        let c = gs(p, "cmd");
        let Some(m) = re!(r"TV_NICHO_FILE=(\S+)").captures(&c) else { continue };
        let f = resolve(&raiz.join(m[1].trim_matches(['"', '\''])));
        let Some(t) = read_lossy(&f).filter(|_| f.starts_with(&raiz)) else { continue };
        if let Some(m) = re!(r"(?i)(?:TEMA FIJO|SIN NARRADOR):\s*(.+)").captures(&t) {
            return m[1].trim().trim_end_matches('.').into();
        }
        let l = t.lines().map(|l| re!(r"(?i)^\[(YOUTUBE|FACEBOOK|INSTAGRAM|TIKTOK)\]\s*").replace(l.trim(), "").into_owned());
        if let Some(l) = l.into_iter().find(|l| !l.is_empty()) {
            return cut(&l, 120);
        }
    }
    String::new()
}

/// Paso desde el que se retomó un video.
fn retomado(ev: &[Evento]) -> Option<String> {
    for e in ev.iter().take(12) {
        if e.msg.starts_with("Retomo solo la animación") {
            return Some("editor".into());
        }
        if let Some(m) = re!(r"(?i)(?:lo termino desde|Retomando .* desde)\s+'?(\w+)'?").captures(&e.msg) {
            let r = m[1].to_lowercase();
            let k = gsd(dato!("server", "ALIAS"), &r, if r == "voices" || r == "voz" { "editor" } else { &r });
            if orden().contains(&k) {
                return Some(k);
            }
        }
    }
    let q = ev.iter().take(10).map(|e| e.who.to_lowercase()).collect::<Vec<_>>().join(" ");
    if ["investigador", "trend_hunter", "productor", "guionista"].iter().any(|k| q.contains(k)) {
        return None;
    }
    [("editor", "editor"), ("voice_generator", "editor"), ("miniatura", "miniatura"), ("evaluador", "evaluador")]
        .iter()
        .find(|(m, _)| q.contains(&format!("trendverso.{m}")))
        .map(|x| x.1.into())
}

pub fn estado() -> Value {
    let mut r = del_video();
    r["descanso_min"] = json!(descanso_min());
    if let Some(f) = descanso() {
        r["descanso"] = json!(isof(f));
        r["eta"] = Value::Null;
        let t = tx!("server.compute_status.t"; hora12(f, "%I:%M %p"));
        aviso(&mut r, "ok", t);
    }
    r
}

/// Pone un aviso el primero de la lista.
fn aviso(r: &mut Value, lvl: &str, txt: String) {
    match r["recs"].as_array_mut() {
        Some(a) => a.insert(0, json!({"lvl": lvl, "txt": txt})),
        None => r["recs"] = json!([{"lvl": lvl, "txt": txt}]),
    }
}

fn del_video() -> Value {
    let procs = procesos();
    let paused = pausa().exists();
    let prom = promedios();
    let cola = cola();
    let nombres = dato!("server", "NAMES");
    let agentes: Map<String, Value> = load_agents_config()["roles"]
        .as_object()
        .into_iter()
        .flatten()
        .map(|(k, v)| (k.clone(), json!({"provider": v["provider"], "model": v["model"]})))
        .collect();
    let Some(reg) = ultimo_registro() else {
        let pasos: Vec<Value> = orden()
            .iter()
            .map(|k| json!({"key": k, "label": nombres[k], "state": if k == "publish" { "manual" } else { "pendiente" }, "avg": prom["corto"][k]}))
            .collect();
        return json!({
            "ok": true, "idle": true, "paused": paused, "running": !procs.is_empty(), "processes": procs, "queue_counts": cuantos(&cola),
            "progress_pct": 0, "active_worker": trabajando(&procs), "steps": pasos, "activity": [],
            "recs": [{"lvl": "ok", "txt": "Trendverso Studio listo. Agrega un tema o lanza una prueba desde Estudio en Vivo."}],
            "power": energia(), "telemetry": uso(15), "agents_summary": agentes,
        });
    };
    let ev = leer_registro(&reg);
    let nombre = fname(&reg);
    let tipo = if nombre.contains("largo") { "largo" } else { "corto" };
    let (a, now) = (&prom[tipo], ahora());
    let dice = |t: &str| ev.iter().any(|e| e.msg.contains(t));
    let corrida = carpeta_de(&ev);
    let inicio = ev.first().map_or_else(|| inicio_de(&reg), |e| e.t);
    let mut hechos: HashMap<String, (f64, NaiveDateTime)> = HashMap::new();
    for e in &ev {
        if let Some(m) = re!(r"✓ (\w+) \(([\d.]+) s\)").captures(&e.msg) {
            hechos.insert(m[1].into(), (m[2].parse().unwrap_or(0.0), e.t));
        }
    }
    if !hechos.contains_key("editor") && dice("Retomo solo la animación") {
        if let Some(l) = ev.iter().find(|e| e.msg.starts_with("Video listo (animador libre")) {
            hechos.insert("editor".into(), (segs(l.t - inicio).max(0.0), l.t));
        }
    }
    let acabado = dice("Resultado en:") || dice("Frases regrabadas");
    let error = dice("Traceback (most recent call last)") || dice("ERROR FATAL:");
    let vive = !procs.is_empty() || (epoch() - mtime(&reg) < 900.0 && !acabado && !error);
    let ord = orden();
    let pos = |k: &str| ord.iter().position(|x| x == k).map_or(-1, |i| i as i64);
    let mut desde = retomado(&ev).map_or(-1, |k| pos(&k));
    // Con guion propio no hay Investigador
    let prod = ev.iter().position(|e| e.who == "trendverso.productor");
    if prod.is_some_and(|i| !ev[..i].iter().any(|e| e.who == "trendverso.investigador")) {
        desde = desde.max(pos("productor"));
    }
    let (mut pasos, mut actual, mut fin, mut tarde) = (vec![], None::<String>, inicio, Value::Null);
    for (i, k) in ord.iter().enumerate() {
        let mut s = json!({"key": k, "label": nombres[k], "avg": a[k], "n": a["_n"][k]});
        if k == "publish" {
            s["state"] = json!("manual");
        } else if let Some((seg, t)) = hechos.get(k) {
            s["state"] = json!("listo");
            s["secs"] = json!(seg.round() as i64);
            fin = *t;
        } else if desde > i as i64 {
            s["state"] = json!("listo");
            s["resumed"] = json!(true);
        } else if actual.is_none() && !acabado {
            actual = Some(k.clone());
            let van = segs(now - fin).max(0.0).round() as i64;
            let d = &dato!("server", "DEFAULT_AVG")[tipo];
            let espera = gi(a, k).max(if d[k].is_null() { 300 } else { gi(d, k) });
            let (pasa, tardo) = ((van - espera).max(0), vive && van > espera);
            s["state"] = json!(if error { "error" } else if vive { "en_curso" } else { "pausa" });
            for (c, v) in [("secs", json!(van)), ("expected_s", json!(espera)), ("overtime_s", json!(pasa)), ("overdue", json!(tardo))] {
                s[c] = v;
            }
            if tardo {
                tarde = json!({"key": k, "label": s["label"], "secs": van, "expected_s": espera, "overtime_s": pasa});
            }
        } else {
            s["state"] = json!(if acabado { "omitido" } else { "pendiente" });
        }
        pasos.push(s);
    }
    let (mut resta, mut unidades, mut activo) = (0, 0.0, false);
    for s in pasos.iter().filter(|s| gs(s, "key") != "publish") {
        match gs(s, "state").as_str() {
            "pendiente" => resta += gi(s, "avg"),
            "listo" => unidades += 1.0,
            "en_curso" => {
                resta += (gi(s, "avg") - gi(s, "secs")).max(30);
                activo = true;
                let media = if gb(s, "avg") { gf(s, "avg") } else { 60.0 };
                unidades += (gf(s, "secs") / media.max(30.0)).clamp(0.08, 0.92);
            }
            _ => {}
        }
    }
    let mut pct = if acabado { 100 } else { (unidades / (ord.len() - 1) as f64 * 100.0).round() as i64 };
    if activo && !acabado {
        pct = pct.clamp(1, 99);
    }
    let mut info = json!({});
    if let Some(d) = &corrida {
        let leer = |n: &str| read_json(&d.join(n)).filter(Value::is_object);
        info = json!({"run": fname(d), "source": "local"});
        if let Some(st) = leer("story.json") {
            for k in ["title", "hook", "format"] {
                info[k] = st[k].clone();
            }
            info["scenes"] = json!(arr(&st, "scenes").len());
        } else if let Some(p) = leer("pick.json") {
            info["title"] = p["trend"]["title"].clone();
        }
        for (k, f) in [("plan", "plan.json"), ("evaluacion", "evaluacion.json"), ("review", "review.json")] {
            if let Some(v) = leer(f) {
                info[k] = v;
            }
        }
        if let Some(v) = video_de(d) {
            info["video"] = json!(media("local", d, &fname(&v)));
        }
        if let Some(p) = read_lossy(&d.join("plataforma.txt")) {
            info["platform"] = json!(p.trim());
        }
    }
    let t = tema_de(&procs);
    if !gb(&info, "title") && !t.is_empty() {
        info["title"] = json!(t);
    }
    if !gb(&info, "platform") {
        if let Some(p) = procs.iter().find_map(|p| re!(r"TV_PLATAFORMA=([a-zA-Z0-9_-]+)").captures(p["cmd"].as_str()?).map(|m| m[1].to_lowercase())) {
            info["platform"] = json!(p);
        }
    }
    let en = energia();
    let mut recs = vec![];
    let mut rec = |lvl: &str, txt: String| recs.push(json!({"lvl": lvl, "txt": txt}));
    if !tarde.is_null() {
        let (s, e) = (gi(&tarde, "secs"), gi(&tarde, "expected_s"));
        let (l, m, s2, em) = (gs(&tarde, "label"), s / 60, s % 60, ((e as f64 / 60.0).round() as i64).max(1));
        if s as f64 >= e as f64 * 1.5 {
            rec("alta", format!("⚠️ {l} lleva {m}m {s2:02}s (esperado ~{em}m). Revisa la consola en vivo por si se bloqueó."));
        } else {
            rec("media", format!("⏱️ {l} lleva más tiempo del esperado ({m}m {s2:02}s vs ~{em}m)."));
        }
    }
    if paused {
        rec("media", "Cola en PAUSA (logs/PAUSA activo).".into());
    }
    if en == "bateria" && vive {
        rec("alta", "La Mac está con batería: conéctala al cargador para evitar suspensión.".into());
    }
    if error {
        rec("alta", format!("La última ejecución ({nombre}) tuvo un error. Revisa la consola en vivo."));
    }
    if acabado && gb(&info, "video") {
        rec("ok", "Último video terminado y listo para revisión.".into());
    }
    let act: Vec<Value> = ev[ev.len().saturating_sub(60)..]
        .iter()
        .map(|e| json!({"t": hora12(e.t, "%I:%M:%S %p"), "who": e.who.rsplit('.').next().unwrap_or(""), "msg": cut(&e.msg, 300)}))
        .collect();
    let eta = (actual.is_some() && vive).then(|| isof(now + Duration::seconds(resta)));
    let r = json!({
        "ok": true, "idle": false, "paused": paused, "running": !procs.is_empty(), "processes": procs, "log": nombre, "kind": tipo,
        "started": isof(inicio), "finished": acabado, "error": error, "alive": vive, "current": actual, "overdue_step": tarde,
        "progress_pct": pct, "active_worker": trabajando(&procs), "steps": pasos, "eta": eta, "remaining": resta, "info": info,
        "activity": act, "recs": recs, "power": en, "queue_counts": cuantos(&cola), "telemetry": uso(15), "agents_summary": agentes,
    });
    let es = |q: &str| ev.iter().take(20).any(|e| e.who.contains(q));
    if es("satisfactorio") || es(construye::MARCA) {
        canicas(r, &ev, inicio, now, es(construye::MARCA))
    } else if ev.iter().any(|e| e.msg.contains("Video 3D")) || procs.iter().any(|p| gs(p, "cmd").contains("TV_3D_COMPLETO=1")) {
        en_3d(r, &ev, now, corrida.as_deref())
    } else {
        r
    }
}

// --- Avance de los videos 3D ---------------------------------------------------------------------------------

/// Segundos que tarda un cuadro mientras no haya medida propia.
const POR_CUADRO: f64 = 3.2;

#[derive(Default)]
struct Cuadros {
    hechos: i64,
    total: i64,
    nuevos: i64,
    ultimo: Option<NaiveDateTime>,
}

fn cuadros(d: Option<&Path>, desde: Option<NaiveDateTime>) -> Cuadros {
    let mut c = Cuadros::default();
    let Some(d) = d.map(|d| d.join("video3d")) else { return c };
    let Some(Value::Object(t)) = read_json(&d.join("tomas.json")) else { return c };
    c.total = t.values().map(|v| ((num(&v[1]).unwrap_or(0.0) - num(&v[0]).unwrap_or(0.0)) * 30.0).round() as i64).sum();
    let v: Vec<NaiveDateTime> = ls(&d.join("cuadros"))
        .iter()
        .filter(|p| fname(p).starts_with('f') && ext(p) == "jpg")
        .map(|p| de_epoch(mtime(p)))
        .collect();
    c.hechos = v.len() as i64;
    c.ultimo = v.iter().max().copied();
    c.nuevos = desde.map_or(0, |t| v.iter().filter(|x| **x >= t).count() as i64);
    c
}

fn pone(s: &mut Value, v: Value) {
    if let (Some(s), Value::Object(v)) = (s.as_object_mut(), v) {
        s.extend(v);
    }
}

/// Cambia el paso «Editor» por las cuatro partes de un video 3D.
fn en_3d(mut r: Value, ev: &[Evento], now: NaiveDateTime, run: Option<&Path>) -> Value {
    let ult = |t: &str| ev.iter().rev().find(|e| e.msg.starts_with(t)).map(|e| e.t);
    let mut pasos = arr(&r, "steps").to_vec();
    let Some(i) = pasos.iter().position(|s| gs(s, "key") == "editor") else { return r };
    let ed = pasos[i].clone();
    let (est, vive) = (gs(&ed, "state"), gb(&r, "alive"));
    let mut partes: Vec<Value> = dato!("progreso_3d", "PARTES")
        .as_array()
        .unwrap()
        .iter()
        .map(|p| json!({"key": p[0], "label": p[1], "avg": p[2], "n": 0, "state": "pendiente"}))
        .collect();
    let (escribe, dibuja) = (ult("Video 3D completo"), ult("Video 3D: dibujando"));
    let c = cuadros(run, dibuja);
    let mut tope = None;
    if dibuja.is_some() && c.total > 0 {
        partes[2]["avg"] = json!((c.total as f64 * POR_CUADRO).round() as i64);
    }
    if est == "listo" || est == "omitido" {
        for s in &mut partes {
            s["state"] = json!(est);
            if gb(&ed, "resumed") {
                s["resumed"] = json!(true);
            }
        }
        if let (false, true, Some(a), Some(b)) = (gb(&ed, "resumed"), gb(&ed, "secs"), escribe, dibuja) {
            partes[1]["secs"] = json!(segs(b - a).round() as i64);
        }
    } else if est != "pendiente" {
        let empezo = now - Duration::seconds(gi(&ed, "secs"));
        let mut desde = [Some(empezo), escribe, dibuja, None];
        let mut n = if dibuja.is_some() { 2 } else { escribe.is_some() as usize };
        if n == 2 && c.total > 0 && c.hechos >= c.total {
            n = 3;
            desde[3] = c.ultimo;
        }
        for k in 0..n {
            partes[k]["state"] = json!("listo");
            if let (Some(a), Some(b)) = (desde[k], desde[k + 1]) {
                partes[k]["secs"] = json!(segs(b - a).max(0.0).round() as i64);
            }
        }
        let seg = segs(now - desde[n].unwrap_or(empezo)).max(0.0).round() as i64;
        let s = &mut partes[n];
        if n == 2 && c.total > 0 {
            s["label"] = json!(format!("Dibujo 3D ({} %)", (100.0 * c.hechos as f64 / c.total as f64).round()));
            let ritmo = if c.nuevos >= 60 { seg as f64 / c.nuevos as f64 } else { POR_CUADRO };
            s["avg"] = json!((seg as f64 + (c.total - c.hechos) as f64 * ritmo * 1.04).round() as i64);
        }
        let esp = gi(s, "avg").max(60);
        let tardo = vive && seg as f64 > esp as f64 * 1.25;
        pone(s, json!({"state": est, "secs": seg, "expected_s": esp, "overtime_s": (seg - esp).max(0), "overdue": tardo}));
        if vive && n == 2 && c.ultimo.is_some_and(|u| now - u > Duration::minutes(20)) {
            tope = Some(("alta", tx!("progreso_3d.ajustar.tope").to_string()));
        } else if tardo {
            let m = (esp as f64 / 60.0).round();
            tope = Some(("media", format!("⏱️ {} lleva más de lo normal ({} min; suele tardar {m}).", gs(s, "label"), seg / 60)));
        }
        r["current"] = s["key"].clone();
    }
    pasos.splice(i..=i, partes);
    if gb(&ed, "overdue") {
        r["overdue_step"] = Value::Null;
        let v: Vec<Value> = arr(&r, "recs").iter().filter(|x| !gs(x, "txt").contains("Editor lleva")).cloned().collect();
        r["recs"] = json!(v);
    }
    if let Some((l, t)) = tope {
        aviso(&mut r, l, t);
    }
    let (mut hecho, mut resta) = (0.0, 0.0);
    for s in pasos.iter().filter(|s| gs(s, "key") != "publish") {
        let (m, seg) = (gf(s, "avg"), gf(s, "secs"));
        match gs(s, "state").as_str() {
            "pendiente" => resta += m,
            "en_curso" | "error" | "pausa" => {
                hecho += seg;
                resta += (m - seg).max(60.0);
            }
            "listo" => hecho += if seg > 0.0 { seg } else { m },
            _ => {}
        }
    }
    r["steps"] = json!(pasos);
    if !gb(&r, "finished") {
        r["remaining"] = json!(resta.round() as i64);
        r["progress_pct"] = json!(((100.0 * hecho / (hecho + resta).max(1.0)).round() as i64).clamp(1, 99));
        r["eta"] = json!((vive && gb(&r, "current")).then(|| isof(now + Duration::seconds(resta as i64))));
    }
    r
}

/// Los videos de canicas y de construcciones no llevan guion ni voz: sus pasos son otros.
fn canicas(mut r: Value, ev: &[Evento], inicio: NaiveDateTime, now: NaiveDateTime, obra: bool) -> Value {
    let ult = |f: &dyn Fn(&str) -> bool| ev.iter().rev().find(|e| f(&e.msg));
    let creando = ult(&|m| re!(r"^Escena nueva \d+").is_match(m));
    let elegida = ult(&|m| m.starts_with("Música: "));
    let lista = ult(&|m| m.starts_with("Música lista"));
    let parte = ult(&|m| re!(r"^Imagen: \d+ de \d+").is_match(m));
    let video = ult(&|m| m.starts_with("Video listo"));
    // Un tema que queda esperando a su canal no deja ningún video a medias
    let espera = ult(&|m| m.contains("el tema queda esperando")).is_some();
    let (acabado, error, vive) = (gb(&r, "finished") || espera, gb(&r, "error"), gb(&r, "alive"));
    let (n, tot) = parte
        .and_then(|e| re!(r"(\d+) de (\d+)").captures(&e.msg))
        .map_or((0.0, 0.0), |m| (m[1].parse::<f64>().unwrap_or(0.0), m[2].parse::<f64>().unwrap_or(0.0)));
    let actual = if acabado {
        None
    } else if video.is_some() {
        Some("publish")
    } else if tot > 0.0 && n >= tot {
        Some("montaje")
    } else if lista.is_some() {
        Some("imagen")
    } else if creando.is_some() && elegida.is_none() {
        Some("escena")
    } else {
        Some("musica")
    };
    let def = if obra { dato!("progreso_construcciones", "PASOS") } else { dato!("progreso_canicas", "PASOS") }.as_array().unwrap();
    let cual = actual.and_then(|k| def.iter().position(|p| p[0] == k));
    let (mut pasos, mut resta, mut frac) = (vec![], 0, 0.0);
    for (i, p) in def.iter().enumerate() {
        let k = p[0].as_str().unwrap();
        let mut s = json!({"key": k, "label": p[1], "avg": p[2], "n": 0});
        if acabado || cual.is_some_and(|c| i < c) {
            s["state"] = json!(if k == "escena" && creando.is_none() { "omitido" } else { "listo" });
        } else if Some(i) == cual {
            let e = match k {
                "musica" => elegida,
                "escena" => creando,
                "imagen" => lista,
                "montaje" => parte,
                _ => video,
            };
            let de = e.map_or(inicio, |e| e.t);
            let seg = segs(now - de).max(0.0).round() as i64;
            if let (true, Some(u)) = (k == "imagen" && tot > 0.0, parte) {
                s["label"] = json!(format!("Imagen 3D ({n}/{tot})"));
                frac = n / tot;
                if n > 0.0 {
                    s["avg"] = json!((segs(u.t - de) / n * tot).round() as i64);
                }
            }
            let m = gi(&s, "avg");
            let st = if error { "error" } else if vive { "en_curso" } else { "pausa" };
            pone(&mut s, json!({"state": st, "secs": seg, "expected_s": m, "overtime_s": 0, "overdue": false}));
            resta += (m - seg).max(30);
        } else {
            s["state"] = json!("pendiente");
            if k != "publish" && !(k == "escena" && creando.is_none()) {
                resta += gi(&s, "avg");
            }
        }
        pasos.push(s);
    }
    let pct = match actual {
        None => 100,
        Some("musica") => 2,
        Some("escena") => 6,
        Some("imagen") => 10 + (80.0 * frac).round() as i64,
        Some("montaje") => 92,
        _ => 98,
    };
    let v: Vec<Value> = arr(&r, "recs").iter().filter(|x| !gs(x, "txt").contains("Investigador")).cloned().collect();
    r["recs"] = json!(v);
    if vive && !acabado && !error {
        aviso(&mut r, "ok", format!("Video de {}: no usa Investigador ni Guionista. Avanza por partes de imagen.", if obra { "construcciones" } else { "canicas" }));
    }
    if !acabado {
        let t = elegida.and_then(|e| re!(r"^Música: (.+?) · ").captures(&e.msg)).map_or("canción nueva".into(), |m| m[1].to_string());
        r["info"] = json!({"title": format!("{} · {t}", if obra { construye::canal() } else { "My Marble World".into() }), "platform": if obra { construye::MARCA } else { "satisfactorio" }});
    }
    let eta = (actual.is_some() && vive).then(|| isof(now + Duration::seconds(resta)));
    pone(&mut r, json!({"steps": pasos, "current": actual, "overdue_step": null, "progress_pct": pct, "remaining": resta, "eta": eta}));
    r
}

/// Arranca la cola en segundo plano, sin esperar el descanso entre videos.
pub fn lanzar_cola() -> Result<(u32, String)> {
    let n = format!("studio-queue-{}.log", Local::now().format("%Y-%m-%d-%H%M%S"));
    let mut c = args("bash", &sv![ps(&root("scripts/_Video con tema.command"))]);
    c.env("TV_SIN_DESCANSO", "1");
    let pid = soltar(lanzar(&mut c, &logs().join(&n))?);
    anotar_pid(pid, "queue", &n)?;
    Ok((pid, n))
}

/// Deja un proceso suelto y lo recoge al terminar, para que no quede como zombi.
pub fn soltar(mut c: std::process::Child) -> u32 {
    let pid = c.id();
    std::thread::spawn(move || c.wait());
    pid
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reconoce_los_videos() {
        for c in [
            "caffeinate -dimsu .venv/bin/python -m trendverso --live --resume x",
            "/U/Trendverso/codigo/target/release/trendverso --live --until evaluador",
            "bash -c env A=1 target/release/trendverso satisfactorio > x",
        ] {
            assert!(es_video(c), "{c}");
        }
        for c in ["/x/target/release/trendverso studio", "python studio/server.py", "tail -f trendverso.log", "/x/trendverso programador"] {
            assert!(!es_video(c), "{c}");
        }
    }

    #[test]
    fn registro_pasa_la_medianoche() {
        let d = tempfile::tempdir().unwrap();
        let p = d.path().join("corto-2026-12-25-235503.log");
        std::fs::write(&p, "23:55:03 trendverso.a  uno\nsuelto\n00:10:00 trendverso.b  dos\n").unwrap();
        let e = leer_registro(&p);
        assert_eq!((isof(e[1].t).as_str(), isof(e[2].t).as_str()), ("2026-12-25T23:55:03", "2026-12-26T00:10:00"));
    }
}
