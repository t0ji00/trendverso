//! Trendverso Studio: servidor local del panel (páginas y datos).
use crate::config::*;
use crate::estado::{self, Falla, ahora, carpeta, cola, falla, isof, media, resumen};
use crate::http::{consulta, unquote};
use crate::ia::{self, Pedido};
use crate::procesos::{lanzar, yo};
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{arreglos, comunidad, conexiones, construye, cuentas, dato, ideas, re, redes, sv, tx};
use anyhow::{Result, anyhow};
use chrono::Local;
use serde_json::{Value, json};
use std::collections::HashMap;
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tiny_http::{Header, Method, Request, Response, Server, StatusCode};

fn puerto() -> u16 {
    env_num("STUDIO_PORT", 8766)
}
fn web() -> PathBuf {
    root("studio/web/dist")
}
fn calendario() -> PathBuf {
    logs().join("calendario.json")
}
fn sello(f: &str) -> String {
    Local::now().format(f).to_string()
}

// --- Respuestas ------------------------------------------------------------------------------

fn header(k: &str, v: &str) -> Header {
    Header::from_bytes(k, v).unwrap_or_else(|_| Header::from_bytes("X-Studio", "1").unwrap())
}

fn head(rq: &Request, name: &str) -> String {
    rq.headers().iter().find(|h| h.field.as_str().as_str().eq_ignore_ascii_case(name)).map(|h| h.value.to_string()).unwrap_or_default()
}

fn send(rq: Request, code: u16, ctype: &str, data: Vec<u8>) {
    let mut r = Response::from_data(data).with_status_code(code).with_chunked_threshold(usize::MAX);
    r.add_header(header("Content-Type", ctype));
    r.add_header(header("Cache-Control", "no-store"));
    let _ = rq.respond(r);
}

fn send_json(rq: Request, code: u16, v: &Value) {
    send(rq, code, "application/json; charset=utf-8", v.to_string().into_bytes());
}

fn rango(h: &str, size: u64) -> Option<(u64, u64)> {
    let (a, b) = h.strip_prefix("bytes=")?.split_once('-')?;
    let (a, b) = if a.is_empty() {
        (size.saturating_sub(b.parse().ok()?), size.checked_sub(1)?)
    } else {
        (a.parse().ok()?, if b.is_empty() { u64::MAX } else { b.parse().ok()? })
    };
    let b = b.min(size.checked_sub(1)?);
    (a <= b).then_some((a, b))
}

/// Entrega un archivo que está dentro de `base`, entero o por partes.
fn archivo(rq: Request, base: &Path, rel: &str) {
    let base = resolve(base);
    let p = std::fs::canonicalize(base.join(rel)).ok().filter(|p| p.starts_with(&base) && p.is_file());
    let Some((p, mut f)) = p.and_then(|p| std::fs::File::open(&p).ok().map(|f| (p, f))) else {
        return send_json(rq, 404, &json!({"detail": "Archivo no encontrado"}));
    };
    let tipo = match ext(&p).as_str() {
        "mp4" => "video/mp4",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "wav" => "audio/wav",
        "mp3" => "audio/mpeg",
        "js" => "text/javascript; charset=utf-8",
        "css" => "text/css; charset=utf-8",
        "svg" => "image/svg+xml",
        "woff2" => "font/woff2",
        "html" => "text/html; charset=utf-8",
        _ => return send_json(rq, 403, &json!({"detail": "Tipo de archivo no permitido"})),
    };
    let size = f.metadata().map_or(0, |m| m.len());
    let pide = head(&rq, "Range");
    let mut h = vec![header("Content-Type", tipo), header("Accept-Ranges", "bytes")];
    if tipo.starts_with("text/html") {
        h.push(header("Cache-Control", "no-cache"));
    }
    let (code, a, n) = if pide.is_empty() {
        (200, 0, size)
    } else if let Some((a, b)) = rango(&pide, size) {
        h.push(header("Content-Range", &format!("bytes {a}-{b}/{size}")));
        (206, a, b - a + 1)
    } else {
        return send_json(rq, 416, &json!({"detail": "Parte del archivo no válida"}));
    };
    if f.seek(SeekFrom::Start(a)).is_ok() {
        let r = Response::new(StatusCode(code), h, f.take(n), Some(n as usize), None).with_chunked_threshold(usize::MAX);
        let _ = rq.respond(r);
    }
}

/// Solo esta Mac: ni otra computadora ni una página web abierta en el navegador.
fn de_esta_mac(host: &str, origen: &str) -> bool {
    let local = |h: &str| ["localhost", "127.0.0.1"].contains(&re!(r"^https?://|:\d+$").replace_all(h, "").as_ref());
    local(host) && (origen.is_empty() || local(origen))
}

/// El teléfono del autor por Tailscale: solo la dirección exacta y la cuenta de .env. `tailscale serve` pone la identidad
/// y borra la que mande el visitante. Sin esas dos variables no entra nadie de fuera.
fn de_mi_red(host: &str, origen: &str, cuenta: &str, dir: &str, dueno: &str) -> bool {
    let (dir, dueno) = (dir.trim(), dueno.trim());
    !dir.is_empty()
        && !dueno.is_empty()
        && host.eq_ignore_ascii_case(dir)
        && (origen.is_empty() || origen.eq_ignore_ascii_case(&format!("https://{dir}")))
        && cuenta.eq_ignore_ascii_case(dueno)
}

fn permitido(rq: &Request) -> bool {
    let (host, origen) = (head(rq, "Host"), head(rq, "Origin"));
    // Lo que llega reenviado nunca cuenta como local, aunque diga «localhost»
    let fuera = rq.headers().iter().any(|h| {
        let n = h.field.as_str().as_str().to_lowercase();
        n.starts_with("tailscale-") || n.starts_with("x-forwarded-") || n == "forwarded"
    });
    if fuera {
        // Funnel es internet abierto: nunca entra
        return head(rq, "Tailscale-Funnel-Request").is_empty()
            && de_mi_red(&host, &origen, &head(rq, "Tailscale-User-Login"), &env("STUDIO_TAILSCALE_DIRECCION"), &env("STUDIO_TAILSCALE_CUENTA"));
    }
    de_esta_mac(&host, &origen)
}

// --- Lo que mandan las páginas -----------------------------------------------------------------

struct Pide {
    q: HashMap<String, String>,
    b: Value,
}

impl Pide {
    fn q(&self, k: &str) -> &str {
        self.q.get(k).map_or("", |s| s)
    }
    fn si(&self, k: &str) -> Option<bool> {
        // Vale en la dirección o en el cuerpo: un ensayo pedido de cualquiera de las dos formas nunca publica
        let q = self.q.get(k).filter(|v| !v.is_empty()).map(|v| ["1", "true", "yes", "on"].contains(&v.to_lowercase().as_str()));
        q.or(self.b[k].as_bool())
    }
    fn s(&self, k: &str) -> String {
        gs(&self.b, k)
    }
    fn t(&self, k: &str) -> String {
        self.s(k).trim().to_string()
    }
}

type Resp = Result<Value>;

fn cuerpo(rq: &mut Request) -> Result<Value> {
    let mut t = String::new();
    rq.as_reader().take(8 << 20).read_to_string(&mut t)?;
    if t.trim().is_empty() {
        return Ok(json!({}));
    }
    serde_json::from_str(&t).or_else(|_| falla(400, "JSON inválido"))
}

fn tema_al_azar(red: &str, menos: &str, sin_voz: bool) -> Value {
    ideas::al_azar(&red.trim().to_lowercase(), menos, sin_voz)
}

fn nombre_de(t: &str, n: usize) -> String {
    let t = re!(r"[^a-z0-9]+").replace_all(&t.to_lowercase(), "-").trim_matches('-').to_string();
    if t.is_empty() { "tema".into() } else { cut(&t, n) }
}

// --- Producción ---------------------------------------------------------------------------------

fn arrancar(a: &[String], registro: &str, modo: &str, env: &[(&str, String)]) -> Result<u32> {
    let mut c = args(&ps(&yo()), a);
    c.envs(env.iter().map(|(k, v)| (*k, v)));
    let pid = estado::soltar(lanzar(&mut c, &logs().join(registro))?);
    estado::anotar_pid(pid, modo, registro)?;
    Ok(pid)
}

fn iniciar_cola() -> Resp {
    let quitada = estado::pausa().exists();
    rm(&estado::pausa());
    if estado::descanso().is_some() {
        rm(&logs().join("DESCANSO"));
        return Ok(json!({"ok": true, "unpaused": quitada, "detail": "Descanso terminado: el siguiente video arranca en unos segundos."}));
    }
    if let Some(p) = estado::procesos().first() {
        let pid = gi(p, "pid");
        return Ok(json!({
            "ok": true, "already_running": true, "unpaused": quitada, "pid": pid,
            "log": estado::ultimo_registro().map(|p| fname(&p)).unwrap_or_default(),
            "detail": format!("Ya hay un video produciéndose ahora (PID {pid}). La cola continuará automáticamente al terminar."),
        }));
    }
    if !estado::hay_cola() {
        return falla(400, "La cola está vacía. Agrega al menos un tema o usa 'Encolar random'.");
    }
    let (pid, log) = estado::lanzar_cola()?;
    let d = format!("Cola iniciada en Trendverso{}", if quitada { " (pausa desactivada)" } else { "" });
    Ok(json!({"ok": true, "pid": pid, "log": log, "unpaused": quitada, "detail": d}))
}

fn iniciar(p: &Pide) -> Resp {
    let modo = gsd(&p.b, "mode", "mock");
    match modo.as_str() {
        "queue" => return iniciar_cola(),
        "mock" | "single" => {}
        _ => return falla(400, "Modo inválido"),
    }
    let mut red = p.t("platform").to_lowercase();
    let mut tema = Value::Null;
    let mut env: Vec<(&str, String)> = vec![];
    if gb(&p.b, "random_topic") || !p.t("topic_title").is_empty() {
        if red.is_empty() {
            red = "facebook".into();
        }
        if !ideas::es_nicho(&red) {
            return falla(400, "Plataforma inválida");
        }
        tema = if p.t("topic_title").is_empty() {
            tema_al_azar(&red, "", p.t("voz") == "sin")
        } else {
            json!({"platform": red, "title": p.t("topic_title"), "prompt": p.t("topic_prompt"), "cierre": p.t("topic_cierre")})
        };
        let titulo = gs(&tema, "title");
        let mut l = vec![ideas::encabezado(&red, &titulo, p.t("voz") == "sin")];
        l.extend(Some(gs(&tema, "prompt")).filter(|x| !x.is_empty()));
        l.extend(Some(gs(&tema, "cierre")).filter(|x| !x.is_empty()).map(|c| format!("CIERRE: {c}")));
        l.extend(Some(ideas::plantilla(&red)).filter(|x| !x.is_empty()));
        let f = logs().join("nichos").join(format!("live-{}-{red}.txt", sello("%Y%m%d-%H%M%S")));
        write_atomic(&f, (l.join("\n") + "\n").as_bytes())?;
        env.push(("TV_NICHO_FILE", ps(&f)));
        ideas::marcar_usada(&red, &titulo)?;
    }
    let mut a = sv!["--until", gsd(&p.b, "until", "evaluador")];
    if modo == "single" {
        a.insert(0, "--live".into());
    } else {
        env.push(("TRENDVERSO_MODE", "mock".into()));
    }
    if red == "satisfactorio" {
        a = sv!["satisfactorio"];
    } else if red == construye::MARCA {
        a = sv!["construye"];
    }
    if modo == "single" && crate::sinvoz::es(&ideas::encabezado(&red, &gs(&tema, "title"), p.t("voz") == "sin")) {
        a = sv!["sinvoz"];
    }
    // Lo que ya esté puesto en la configuración manda sobre estos valores
    let mut si_falta = |k: &'static str, v: &str| {
        if std::env::var_os(k).is_none() {
            env.push((k, v.into()));
        }
    };
    match red.as_str() {
        "youtube" | "instagram" | "facebook" => {
            si_falta("TARGET_SECONDS", if red == "youtube" { "65" } else { "66" });
            si_falta("TV_RANGO", "60-70");
            env.extend([("TV_3D_COMPLETO", "1".into()), ("TV_PALITOS", "1".into())]);
        }
        "tiktok" => {
            si_falta("TARGET_SECONDS", "65");
            si_falta("TV_PAUSA_GANCHO", "5.0");
            si_falta("TV_INTRO_TRAILER", "1");
            si_falta("TV_RANGO", "60-70");
        }
        _ => {}
    }
    if !red.is_empty() {
        env.push(("TV_PLATAFORMA", red));
    }
    let log = format!("corto-{}.log", sello("%Y-%m-%d-%H%M%S"));
    let pid = arrancar(&a, &log, &modo, &env)?;
    let mut r = json!({"ok": true, "pid": pid, "log": log, "unpaused": false});
    if !tema.is_null() {
        r["topic"] = tema;
    }
    Ok(r)
}

fn retomar(p: &Pide) -> Resp {
    let d = carpeta("local", &p.s("run"))?;
    let log = format!("rehacer-{}.log", sello("%Y-%m-%d-%H%M%S"));
    let a = sv![
        "--live", "--resume", ps(&d), "--from", gsd(&p.b, "start", "editor"), "--until", gsd(&p.b, "until", "evaluador"),
    ];
    let pid = arrancar(&a, &log, "resume", &[])?;
    Ok(json!({"ok": true, "pid": pid, "log": log}))
}

pub fn pausar(si: bool) -> Resp {
    let f = estado::pausa();
    if si {
        write_atomic(&f, format!("Pausado desde Trendverso Studio el {}\n", isof(ahora())).as_bytes())?;
    } else {
        rm(&f);
    }
    Ok(json!({"ok": true, "paused": f.exists()}))
}

// --- Cola ------------------------------------------------------------------------------------------

pub fn encolar(b: &Value) -> Resp {
    let t = |k: &str| gs(b, k).trim().to_string();
    let titulo = t("title");
    let red = gsd(b, "platform", "facebook").trim().to_lowercase();
    if titulo.is_empty() || !ideas::es_nicho(&red) {
        return falla(400, "Falta el título o la plataforma no es válida");
    }
    if red == "satisfactorio" && titulo == ideas::SIN_MUSICA {
        return falla(400, "No quedan canciones sin usar. Agrega música nueva en musica/satisfactorio.");
    }
    if red == construye::MARCA && titulo == ideas::SIN_MUSICA {
        return falla(400, "No queda ninguna isla sin tema, o faltan canciones en musica/construcciones.");
    }
    let d = construye::cola_para(&red);
    std::fs::create_dir_all(&d)?;
    let num = |p: &PathBuf| re!(r"^\d+").find(&fname(p)).and_then(|m| m.as_str().parse::<u32>().ok());
    let n = ls(&d).iter().filter(|p| ext(p) == "txt").filter_map(num).max().unwrap_or(0) + 1;
    let f = format!("{n:03}-{red}-{}.txt", nombre_de(&titulo, 36));
    let mut l = vec![ideas::encabezado(&red, &titulo, gs(b, "voz") == "sin")];
    for (k, pre) in [("prompt", ""), ("animation", "ANIMACIÓN: "), ("cierre", "CIERRE: ")] {
        l.extend(Some(t(k)).filter(|x| !x.is_empty()).map(|x| format!("{pre}{x}")));
    }
    if gs(b, "voice_mode") == "normal" {
        l.push("VOZ: normal".into());
    }
    write_atomic(&d.join(&f), (l.join("\n") + "\n").as_bytes())?;
    ideas::marcar_usada(&red, &titulo)?;
    Ok(json!({"ok": true, "name": f, "queue": cola()}))
}

/// Archivo de una carpeta de la cola; no acepta rutas.
fn de_cola(d: &Path, nombre: &str) -> Option<PathBuf> {
    let p = d.join(nombre);
    (Path::new(nombre).file_name().is_some_and(|n| n == nombre) && p.is_file()).then_some(p)
}

/// Cambia un tema que aún espera en la cola entre «con voz» y «sin voz».
fn voz_en_cola(nombre: &str, sin_voz: bool) -> Resp {
    let Some(p) = de_cola(&estado::temas(), nombre) else {
        return falla(404, "Ese tema ya no está en la cola: puede que su video ya haya empezado.");
    };
    let Some(n) = ideas::cambiar_voz(&read_lossy(&p).unwrap_or_default(), sin_voz) else {
        return falla(400, "Ese tema no se puede cambiar.");
    };
    // Se escribe sobre el mismo archivo: si el video empieza justo ahora, el tema no vuelve a aparecer en la cola
    use std::io::Write;
    let mut f = std::fs::OpenOptions::new().write(true).truncate(true).open(&p)?;
    f.write_all(n.as_bytes())?;
    Ok(json!({"ok": true, "queue": cola()}))
}

fn quitar_de_cola(nombre: &str, donde: &str) -> Resp {
    if !["", "temas", "rehacer", "rerender", "esperando"].contains(&donde) {
        return falla(400, "Carpeta de cola inválida");
    }
    let Some(p) = de_cola(&logs().join(if donde.is_empty() { "temas" } else { donde }), nombre) else {
        return falla(404, "Elemento no encontrado");
    };
    std::fs::remove_file(p)?;
    Ok(json!({"ok": true, "queue": cola()}))
}

fn reordenar(nombres: &[String]) -> Resp {
    let d = estado::temas();
    let mut v = vec![];
    for (i, n) in nombres.iter().enumerate() {
        let Some(p) = de_cola(&d, n) else { continue };
        let limpio = re!(r"^\d+[-_]*").replace(n, "").into_owned();
        let tmp = d.join(format!("__tmp_{:03}_{limpio}", i + 1));
        std::fs::rename(p, &tmp)?;
        v.push((tmp, format!("{:03}-{limpio}", i + 1)));
    }
    for (t, n) in v {
        std::fs::rename(t, d.join(n))?;
    }
    Ok(json!({"ok": true, "queue": cola()}))
}

pub fn a_la_cola(donde: &str, d: &Path) -> Result<String> {
    let n = format!("{}-{}.txt", sello("%Y%m%d-%H%M%S"), cut(&fname(d), 30));
    write_atomic(&logs().join(donde).join(&n), format!("output/{}\n", fname(d)).as_bytes())?;
    Ok(n)
}

fn encolar_video(donde: &str, p: &Pide) -> Resp {
    let n = a_la_cola(donde, &carpeta("local", &p.s("run"))?)?;
    Ok(json!({"ok": true, "name": n, "queue": cola()}))
}

// --- Agentes ------------------------------------------------------------------------------------------

fn agentes() -> Value {
    json!({
        "config": ia::load_agents_config(),
        "catalogs": ia::catalogo(),
        "recommended": dato!("agentes", "PUESTOS"),
        "providers_health": estado::proveedores(),
    })
}

fn guardar_agentes(b: &Value) -> Resp {
    if !b["roles"].is_object() {
        return falla(400, "Se esperaba un objeto con `roles`");
    }
    if let Err(e) = ia::revisar_puestos(&b["roles"]) {
        return falla(400, &e);
    }
    let mut c = ia::load_agents_config();
    for k in ["auto_failover", "default_primary", "default_fallback", "roles"] {
        if let Some(v) = b.get(k) {
            c[k] = v.clone();
        }
    }
    // Se guarda solo lo elegido; los nombres y descripciones son del programa
    for r in c["roles"].as_object_mut().unwrap().values_mut().filter_map(Value::as_object_mut) {
        r.retain(|k, _| ["provider", "model", "effort", "fallback_provider", "fallback_model"].contains(&k.as_str()));
    }
    ia::save_agents_config(&c)?;
    Ok(json!({"ok": true, "config": ia::load_agents_config()}))
}

fn probar_agente(p: &Pide) -> Resp {
    let prov = p.s("provider");
    if !["claude_code", "agy", "api"].contains(&prov.as_str()) {
        return falla(400, "Proveedor desconocido");
    }
    let m = gsd(&p.b, "model", if prov == "agy" { "gemini-4-hydrogen-low" } else { "haiku" });
    let forma = json!({
        "type": "object", "required": ["ok", "pong"],
        "properties": {"ok": {"type": "boolean"}, "provider": {"type": "string"}, "pong": {"type": "string"}},
    });
    let pr = format!("Responde con {{\"ok\": true, \"provider\": \"{prov}\", \"pong\": \"listo\"}}");
    let t0 = Instant::now();
    let r = Pedido::new("prueba", "Devuelve estrictamente JSON.", &pr, &forma).max_tokens(500).una(&prov, &m, "low", "prueba", &Settings::load());
    let mut o = json!({"ok": r.is_ok(), "provider": prov, "model": m, "duration_s": round(t0.elapsed().as_secs_f64(), 2)});
    match r {
        Ok((d, u)) => (o["data"], o["usage"]) = (d, u),
        Err(e) => o["error"] = json!(cut(&e.to_string(), 400)),
    }
    Ok(o)
}

// --- Videos hechos ----------------------------------------------------------------------------------------

fn detalle(fuente: &str, nombre: &str) -> Resp {
    let d = carpeta(fuente, nombre)?;
    let j = |n: &str| read_json(&d.join(n)).unwrap_or_default();
    let img = |v: &[&str]| v.iter().find(|n| d.join(n).exists()).map(|n| media(fuente, &d, n));
    Ok(json!({
        "summary": resumen(&d, fuente), "story": j("story.json"), "plan": j("plan.json"), "review": j("review.json"),
        "evaluacion": j("evaluacion.json"), "descripciones": j("descripciones.json"),
        "descripciones_md": read_lossy(&d.join("descripciones.md")).unwrap_or_default(),
        "post_meme": img(&["post_meme.jpg", "post_facebook.jpg"]), "post_tarjeta": img(&["post_tarjeta.jpg", "post_facebook.jpg"]),
        "hoja_contacto": img(&["hoja_contacto.jpg"]),
    }))
}

fn cambiar_frase(nombre: &str, p: &Pide) -> Resp {
    let d = carpeta("local", nombre)?;
    let f = d.join("story.json");
    let Some(viejo) = read_lossy(&f) else { return falla(404, "No existe story.json en esta ejecución") };
    let mut st: Value = serde_json::from_str(&viejo)?;
    let (esc, n) = (gi(&p.b, "scene_index"), gi(&p.b, "line_index"));
    let texto = p.t("text");
    let accion = gsd(&p.b, "action", "save_only");
    if texto.is_empty() || !["save_only", "enqueue_rehacer", "rerecord_scene"].contains(&accion.as_str()) {
        return falla(400, "Falta el texto o la acción no es válida");
    }
    let Some(e) = st["scenes"].as_array_mut().and_then(|v| v.iter_mut().find(|e| gi(e, "index") == esc)) else {
        return falla(404, format!("Escena {esc} no encontrada"));
    };
    let Some(l) = usize::try_from(n).ok().and_then(|n| e["lines"].as_array_mut()?.get_mut(n)) else {
        return falla(404, format!("Línea {n} no encontrada"));
    };
    l["say"] = json!(Some(p.t("say")).filter(|x| !x.is_empty()).unwrap_or(texto.clone()));
    l["text"] = json!(texto);
    write_atomic(&d.join("story.json.bak"), viejo.as_bytes())?;
    write_atomic(&f, dumps_in(&st, 2).as_bytes())?;
    let que = match accion.as_str() {
        "enqueue_rehacer" => format!("story.json actualizado y encolado en rehacer ({})", a_la_cola("rehacer", &d)?),
        "rerecord_scene" => {
            let a = sv!["--live", "--resume", ps(&d), "--from", format!("frases:{esc}")];
            arrancar(&a, &format!("frases-{}.log", sello("%Y-%m-%d-%H%M%S")), "frases", &[])?;
            format!("story.json actualizado; regrabando escena {esc} en segundo plano")
        }
        _ => "story.json actualizado".into(),
    };
    Ok(json!({"ok": true, "detail": que, "story": st}))
}

/// Partes de un formulario con archivos: nombre, nombre del archivo y contenido.
fn formulario(tipo: &str, b: &[u8]) -> Vec<(String, String, Vec<u8>)> {
    let Some(m) = re!(r#"boundary="?([^";]+)"?"#).captures(tipo) else { return vec![] };
    let sep = format!("\r\n--{}", &m[1]).into_bytes();
    let b = [b"\r\n", b].concat();
    let halla = |de: usize, que: &[u8]| memchr::memmem::find(&b[de..], que).map(|i| de + i);
    let (mut v, mut i) = (vec![], halla(0, &sep));
    while let Some(a) = i {
        let a = a + sep.len();
        let Some(fin) = halla(a, &sep) else { break };
        if let Some(c) = halla(a, b"\r\n\r\n").filter(|c| *c < fin) {
            let h = String::from_utf8_lossy(&b[a..c]).into_owned();
            let campo = |r: &regex::Regex| r.captures(&h).map_or(String::new(), |m| m[1].to_string());
            v.push((campo(re!(r#"[; ]name="([^"]*)""#)), campo(re!(r#"filename="([^"]*)""#)), b[c + 4..fin].to_vec()));
        }
        i = Some(fin);
    }
    v
}

fn clip_veo(nombre: &str, tipo: &str, b: &[u8]) -> Resp {
    let d = carpeta("local", nombre)?;
    let f = formulario(tipo, b);
    let campo = |k: &str| f.iter().find(|x| x.0 == k);
    let texto = |k: &str| campo(k).map(|x| String::from_utf8_lossy(&x.2).trim().to_string()).unwrap_or_default();
    let Some(a) = campo("file").filter(|x| !x.2.is_empty()) else { return falla(400, "Falta el archivo") };
    let n = re!(r"[^a-zA-Z0-9._-]+").replace_all(&a.1, "_").trim_start_matches('.').to_string();
    let clip = d.join("veo").join(if n.is_empty() { "clip.mp4".into() } else { n });
    write_atomic(&clip, &a.2)?;
    let r = arreglos::veo(&d, &clip, texto("toma").parse().unwrap_or(1), !["false", "0"].contains(&texto("prueba").as_str()));
    match r {
        Ok(t) => Ok(json!({"ok": true, "output": t})),
        Err(e) => falla(400, tail(&e.to_string(), 400)),
    }
}

fn rehacer_todo(fuente: &str, nombre: &str, p: &Pide) -> Resp {
    let d = carpeta(fuente, nombre)?;
    let j = |n: &str| read_json(&d.join(n)).unwrap_or_default();
    let (st, pick, inv) = (j("story.json"), j("pick.json"), j("investigacion.json"));
    let primero = |v: &[String]| v.iter().map(|x| x.trim().to_string()).find(|x| !x.is_empty()).unwrap_or_default();
    let base = re!(r"^\d{8}-\d{6}-").replace(&fname(&d), "").replace('-', " ");
    let base = base.trim().to_lowercase();
    let base = base.chars().take(1).flat_map(char::to_uppercase).chain(base.chars().skip(1)).collect();
    let titulo = primero(&[gs(&st, "title"), gs(&pick["trend"], "title"), gs(&inv, "title"), base, fname(&d)]);
    let red = read_lossy(&d.join("plataforma.txt")).map(|t| t.trim().to_lowercase()).filter(|t| ideas::es_nicho(t)).unwrap_or("facebook".into());
    let t = estado::temas();
    std::fs::create_dir_all(&t)?;
    let s = nombre_de(&titulo, 32);
    let f = std::iter::once(String::new())
        .chain(('a'..='z').map(String::from))
        .map(|x| format!("000{x}-{red}-{s}-rehacer.txt"))
        .find(|f| !t.join(f).exists())
        .ok_or_else(|| anyhow!("Ese video ya está en la cola demasiadas veces"))?;
    let mut l = vec![ideas::encabezado(&red, &titulo, d.join("sinvoz.json").exists())];
    let angulo = primero(&[gs(&st, "hook"), gs(&pick, "angle")]);
    if !angulo.is_empty() {
        l.push(format!("Ángulo de referencia del video anterior: {angulo}"));
    }
    l.push(tx!("server.api_redo_full_run.t").into());
    l.extend(Some(ideas::plantilla(&red)).filter(|x| !x.is_empty()));
    write_atomic(&t.join(&f), (l.join("\n") + "\n").as_bytes())?;
    let mut r = json!({"ok": true, "started": false, "topic_file": f, "title": titulo, "platform": red});
    let pausa = estado::pausa().exists();
    if p.b["start_now"] != json!(false) && !pausa && estado::procesos().is_empty() {
        r["started"] = json!(true);
        r["pid"] = json!(estado::lanzar_cola()?.0);
        r["detail"] = json!(format!("Rehaciendo video completo desde cero ({red}): {titulo}"));
    } else {
        let por = if pausa { " (cola en pausa)" } else { " (iniciará al terminar el video actual)" };
        r["detail"] = json!(format!("Encolado para rehacer completo ({red}): {titulo}{por}"));
    }
    Ok(r)
}

fn aprobar(nombre: &str, p: &Pide) -> Resp {
    let d = carpeta("local", nombre)?;
    let s = resumen(&d, "local").unwrap_or_default();
    let x = json!({
        "run": fname(&d), "title": gsd(&s, "title", &fname(&d)), "platform": gsd(&p.b, "platform", &gsd(&s, "platform", "youtube")),
        "date": gsd(&p.b, "date", &sello("%Y-%m-%d")), "time": gsd(&p.b, "time", "08:00"), "status": "aprobado", "notes": p.s("notes"),
        "approved_at": isof(ahora()),
    });
    apuntar(x.clone())?;
    write_json(&d.join("aprobado.json"), &x)?;
    Ok(json!({"ok": true, "entry": x}))
}

// --- Calendario, marca y redes --------------------------------------------------------------------------------

fn leer_calendario() -> Value {
    match read_json(&calendario()) {
        Some(Value::Array(v)) => json!({"items": v}),
        Some(v) => v,
        None => json!({"items": []}),
    }
}

fn guardar_calendario(c: Value) -> Resp {
    write_json(&calendario(), &c)?;
    Ok(json!({"ok": true, "calendar": c}))
}

fn apuntar(x: Value) -> Resp {
    let mut c = leer_calendario();
    match c["items"].as_array_mut() {
        Some(v) => v.push(x),
        None => c = json!({"items": [x]}),
    }
    guardar_calendario(c)
}

fn borrar_evento(i: &str) -> Resp {
    let mut c = leer_calendario();
    match (c["items"].as_array_mut(), i.parse::<usize>()) {
        (Some(v), Ok(i)) if i < v.len() => v.remove(i),
        _ => return falla(404, "Evento no encontrado"),
    };
    guardar_calendario(c)
}

fn de_marca(k: &str) -> Result<(PathBuf, &'static Value)> {
    match dato!("server", "BRAND_FILES").get(k) {
        Some(v) => Ok((root(&gs(v, "path")), v)),
        None => falla(404, "Archivo de marca desconocido"),
    }
}

fn archivos_marca() -> Value {
    let v = dato!("server", "BRAND_FILES").as_object().unwrap().iter().map(|(k, v)| {
        let m = std::fs::metadata(root(&gs(v, "path")));
        json!({"key": k, "label": v["label"], "desc": v["desc"], "exists": m.is_ok(), "size": m.map_or(0, |m| m.len())})
    });
    json!({"files": v.collect::<Vec<_>>()})
}

fn guardar_marca(k: &str, p: &Pide) -> Resp {
    let (f, _) = de_marca(k)?;
    let Some(t) = p.b["content"].as_str() else { return falla(400, "Falta el contenido") };
    if f.exists() {
        std::fs::copy(&f, f.with_file_name(format!("{}.bak", fname(&f))))?;
    }
    write_atomic(&f, t.as_bytes())?;
    Ok(json!({"ok": true, "key": k, "size": t.len()}))
}

fn canales() -> Value {
    let marcas = cuentas::cuentas().into_iter().map(|(m, c)| {
        let v: Vec<Value> = cuentas::REDES
            .iter()
            .filter(|(_, k)| gb(&c, k) || m == construye::MARCA)
            .map(|(red, k)| json!({"red": red, "usuario": gs(&c, k), "conectada": cuentas::conectada(&m, red)}))
            .collect();
        json!({"id": m, "nombre": c["nombre"], "canales": v})
    });
    json!({"marcas": marcas.collect::<Vec<_>>(), "horas": redes::ajustes()["slots"]})
}

/// Programa un video en una o varias redes.
pub fn agendar(fuente: &str, run: &str, prueba: Option<bool>, items: &[Value]) -> Result<Vec<Value>> {
    let d = carpeta(fuente, run)?;
    let mut v = vec![];
    for it in items {
        let red = gs(it, "platform");
        let r = redes::agendar(&d, redes::Pedido {
            fuente,
            red: &red,
            fecha: gs(it, "scheduled_at"),
            titulo: gs(it, "title"),
            texto: gs(it, "caption"),
            tags: it["tags"].is_array().then(|| strs(it, "tags")),
            mini: gs(it, "thumb_rel"),
            modo: gsd(it, "mode", "auto"),
            prueba,
        });
        match r {
            Ok(j) => v.push(j),
            Err(e) => return falla(400, format!("Error programando {red}: {e}")),
        }
    }
    Ok(v)
}

/// Los errores de estas pantallas llegan ya explicados.
fn claro(r: Resp) -> Resp {
    r.or_else(|e| falla(400, conexiones::explicar(&e.to_string())))
}
fn malo<T>(r: Result<T>) -> Result<T> {
    r.or_else(|e| falla(400, e.to_string()))
}

fn ruta(m: &Method, p: &[&str], x: &Pide) -> Resp {
    let ok = |v: bool| Ok(json!({"ok": v}));
    let get = *m == Method::Get;
    let post = *m == Method::Post;
    let (put, del) = (*m == Method::Put, *m == Method::Delete);
    match p {
        ["health" | "tools"] if get => Ok(estado::salud(puerto())),
        ["status"] if get => Ok(estado::estado()),
        ["telemetry"] if get => Ok(estado::uso(100)),
        ["topics", "random"] if get => Ok(tema_al_azar(if x.q("platform").is_empty() { "facebook" } else { x.q("platform") }, x.q("exclude"), x.q("voz") == "sin")),
        ["topics", "ideas"] if get => {
            let red = if x.q("platform").is_empty() { "facebook".into() } else { x.q("platform").trim().to_lowercase() };
            Ok(json!({"ok": true, "ideas": if ideas::es_red(&red) { ideas::nuevas(&red) } else { vec![] }}))
        }
        ["topics", "ideas"] if post => {
            let red = gsd(&x.b, "platform", "facebook").trim().to_lowercase();
            if !ideas::es_red(&red) {
                return falla(400, "Plataforma inválida");
            }
            let n = x.b["n"].as_i64().unwrap_or(8);
            ideas::generar(&red, n, &x.s("inspiracion"))
                .or_else(|e| falla(503, format!("No se pudieron generar las ideas: {}", cut(&e.to_string(), 250))))
        }
        ["topics", "ideas", red, id] if del => {
            let red = red.trim().to_lowercase();
            if !ideas::es_red(&red) || !ideas::descartar(&red, id)? {
                return falla(404, "Idea no encontrada");
            }
            Ok(json!({"ok": true, "ideas": ideas::nuevas(&red)}))
        }
        ["pipeline", "start"] if post => iniciar(x),
        ["pipeline", "resume"] if post => retomar(x),
        ["pipeline", "stop"] if post => Ok(json!({"ok": true, "stopped_pids": estado::parar()?})),
        ["pipeline", "pause"] if post => pausar(gb(&x.b, "paused")),
        ["pipeline", "descanso"] if post => {
            let Some(n) = x.b["minutos"].as_u64().filter(|n| *n <= 240) else {
                return falla(422, "El descanso debe ser un número entero de 0 a 240 minutos.");
            };
            write_atomic(&logs().join("descanso_min"), format!("{n}\n").as_bytes())?;
            Ok(json!({"ok": true, "descanso_min": n}))
        }
        ["queue"] if get => Ok(cola()),
        ["queue", "topics"] if post => encolar(&x.b),
        ["queue", "topics", n] if del => quitar_de_cola(n, x.q("folder")),
        ["queue", "topics", n, "voz"] if post => voz_en_cola(n, x.b["sin_voz"] == json!(true)),
        ["queue", "reorder"] if post => reordenar(&strs(&x.b, "names")),
        ["queue", d @ ("rehacer" | "rerender")] if post => encolar_video(d, x),
        ["agents"] if get => Ok(agentes()),
        ["agents"] if put => guardar_agentes(&x.b),
        ["agents", "test"] if post => probar_agente(x),
        ["runs"] if get => {
            let f = if x.q("source").is_empty() { "all" } else { x.q("source") };
            Ok(estado::videos_hechos(f, x.q("limit").parse().unwrap_or(80)))
        }
        ["runs", n, "patch-line"] if post => cambiar_frase(n, x),
        ["runs", n, "approve"] if post => aprobar(n, x),
        ["runs", f, n, "redo-full"] if post => rehacer_todo(f, n, x),
        ["runs", f, n] if get => detalle(f, n),
        ["cuentas"] if get => Ok(canales()),
        ["calendar"] | ["calendario"] if get => Ok(leer_calendario()),
        ["calendar"] if put => guardar_calendario(x.b.clone()),
        ["calendar", "item"] if post => apuntar(x.b.clone()),
        ["calendar", "item", i] if del => borrar_evento(i),
        ["brand", "files"] if get => Ok(archivos_marca()),
        ["brand", "file", k] if get => {
            let (f, v) = de_marca(k)?;
            Ok(json!({"key": k, "label": v["label"], "content": read_lossy(&f).unwrap_or_default()}))
        }
        ["brand", "file", k] if put => guardar_marca(k, x),
        ["social", "status"] if get => Ok(redes::conexiones(x.si("verify") == Some(true))),
        ["social", "settings"] if put => Ok(json!({"ok": true, "config": redes::guardar_ajustes(&x.b)?})),
        ["social", "next-slot"] if get => {
            let m = if x.q("source").is_empty() || x.q("run").is_empty() {
                String::new()
            } else {
                cuentas::marca_de_run(&carpeta(x.q("source"), x.q("run"))?)
            };
            malo(redes::hueco(if x.q("platform").is_empty() { "youtube" } else { x.q("platform") }, None, &m, ""))
        }
        ["social", "preview", f, n] if get => {
            let d = carpeta(f, n)?;
            malo(redes::datos_del_video(&d, if x.q("platform").is_empty() { "youtube" } else { x.q("platform") }, f))
        }
        ["social", "shorten-caption"] if post => {
            let t = redes::acortar(&x.s("caption"), x.b["max_chars"].as_i64().unwrap_or(390).clamp(100, 2000) as usize);
            Ok(json!({"ok": true, "length": t.chars().count(), "caption": t}))
        }
        ["social", "jobs"] if get => {
            let mut j = redes::trabajos();
            j.reverse();
            Ok(json!({"jobs": j, "config": redes::ajustes()}))
        }
        ["social", "schedule"] if post => {
            let j = agendar(&gsd(&x.b, "source", "local"), &x.s("run"), x.b["dry_run"].as_bool(), arr(&x.b, "items"))?;
            Ok(json!({"ok": true, "jobs": j}))
        }
        ["social", "jobs", id, "run-now"] if post => {
            if !redes::trabajos().iter().any(|j| gs(j, "id") == *id) {
                return falla(404, "Trabajo no encontrado");
            }
            Ok(json!({"ok": true, "job": redes::ejecutar(id, x.si("dry_run"), false)?}))
        }
        ["social", "jobs", id] if del => {
            if !redes::borrar(id)? {
                return falla(404, "Trabajo no encontrado");
            }
            ok(true)
        }
        ["conexiones"] if get => Ok(conexiones::estado()),
        ["conexiones", "revisar"] if post => ok(conexiones::revisar_todas(&x.s("marca"), &x.s("red"))),
        ["conexiones", "youtube"] if post => claro(conexiones::abrir_youtube(&x.s("marca")).map(|u| json!({"url": u}))),
        ["conexiones", "youtube", m] if get => Ok(conexiones::seguir_youtube(m)),
        ["conexiones", "meta"] if post => claro(conexiones::conectar_meta(&x.s("clave"), &x.s("secreto"))),
        ["social", "meta", "connect"] if post => claro(conexiones::conectar_meta(&x.s("user_token"), &x.s("app_secret"))),
        ["conexiones", "tiktok"] if post => claro(conexiones::conectar_tiktok(&x.s("clave"))),
        ["conexiones", "marca"] if post => {
            claro(conexiones::guardar_marca(&x.b["datos"], &x.s("marca")).map(|m| json!({"ok": true, "marca": m})))
        }
        ["conexiones", "agregar"] if post => claro(conexiones::agregar(&x.s("marca"), &x.s("red"), &x.s("usuario"))),
        ["conexiones", "reintentar"] if post => ok(conexiones::reintentar()?),
        ["comunidad"] if get => Ok(comunidad::estado()),
        ["comunidad", "leer"] if post => ok(comunidad::en_segundo_plano("leer", vec![])),
        ["comunidad", "sugerir"] if post => ok(comunidad::en_segundo_plano("sugerir", strs(&x.b, "ids"))),
        ["comunidad", "recomendar"] if post => ok(comunidad::en_segundo_plano("recomendar", vec![])),
        ["comunidad", "recomendacion"] if post => claro(comunidad::marcar_recomendacion(&x.s("id"), &x.s("estado"))),
        ["comunidad", "responder"] if post => claro(comunidad::responder(&x.s("id"), &x.s("texto"))),
        ["comunidad", "marcar"] if post => claro(comunidad::marcar(&x.s("id"), &x.s("estado"))),
        ["comunidad", "guionista"] if post => claro(comunidad::al_guionista(&x.s("id"), &x.s("texto"))),
        ["vivo"] if get => {
            let s = estado::estado();
            let paso = gsd(&s, "current", if gb(&s, "finished") { "listo" } else { "espera" });
            let c: Vec<String> = arr(&cola(), "temas").iter().take(5).map(|t| gs(t, "summary")).collect();
            Ok(json!({"ok": true, "paso": paso, "titulo": gsd(&s["info"], "title", "Trendverso Studio"), "eta": s["eta"], "cola": c}))
        }
        ["chat"] if get => Ok(json!({
            "ok": true, "votacion": {"opciones": [], "votos": []}, "saludos": [], "preguntas": [], "top": [], "sugerencias": 0,
            "metas": {}, "conectado": false,
        })),
        _ => falla(404, "Endpoint no encontrado"),
    }
}

// --- Consola en vivo --------------------------------------------------------------------------------------------

/// Manda las líneas nuevas del registro a medida que salen.
fn consola(rq: Request) {
    let mut w = rq.into_writer();
    let cab = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n";
    let mut manda = |t: &str| w.write_all(t.as_bytes()).and_then(|_| w.flush()).is_ok();
    if !manda(cab) {
        return;
    }
    let (mut cual, mut pos, mut quieto) = (PathBuf::new(), 0u64, 0);
    loop {
        let mut sale = String::new();
        if let Some(p) = estado::ultimo_registro() {
            let largo = std::fs::metadata(&p).map_or(0, |m| m.len());
            if p != cual || largo < pos {
                let t = read_lossy(&p).unwrap_or_default();
                let l: Vec<&str> = t.lines().collect();
                sale = dumps(&json!({"log": fname(&p), "lines": l[l.len().saturating_sub(80)..], "reset": true}));
                (cual, pos) = (p, t.len() as u64);
            } else if largo > pos {
                let mut b = vec![];
                if let Ok(mut f) = std::fs::File::open(&p) {
                    let _ = f.seek(SeekFrom::Start(pos)).and_then(|_| f.read_to_end(&mut b));
                }
                // Solo líneas completas: la última puede estar a medio escribir
                let n = b.iter().rposition(|c| *c == b'\n').map_or(0, |i| i + 1);
                pos += n as u64;
                let t = String::from_utf8_lossy(&b[..n]);
                let l: Vec<&str> = t.lines().filter(|l| !l.trim().is_empty()).collect();
                if !l.is_empty() {
                    sale = dumps(&json!({"log": fname(&p), "lines": l}));
                }
            }
        }
        quieto = if sale.is_empty() { quieto + 1 } else { 0 };
        // Un comentario de vez en cuando descubre si la página ya se cerró
        let vive = if !sale.is_empty() { manda(&format!("data: {sale}\n\n")) } else { quieto % 10 != 0 || manda(": \n\n") };
        if !vive {
            return;
        }
        std::thread::sleep(Duration::from_millis(1500));
    }
}

// --- Servidor -----------------------------------------------------------------------------------------------------

fn responder(rq: Request, r: Resp) {
    match r {
        Ok(v) => send_json(rq, 200, &v),
        Err(e) => {
            let c = e.downcast_ref::<Falla>().map_or(500, |f| f.0);
            send_json(rq, c, &json!({"detail": e.to_string()}));
        }
    }
}

fn atender(mut rq: Request) {
    let url = rq.url().to_string();
    let (camino, q) = url.split_once('?').unwrap_or((&url, ""));
    let partes: Vec<String> = camino.trim_matches('/').split('/').map(unquote).collect();
    let p: Vec<&str> = partes.iter().map(String::as_str).collect();
    if !permitido(&rq) {
        return send_json(rq, 403, &json!({"detail": "Solo se puede desde Trendverso Studio en esta Mac."}));
    }
    let get = *rq.method() == Method::Get;
    match p.as_slice() {
        ["api", "logs", "stream"] if get => consola(rq),
        ["api", "runs", n, "veo-clip"] if *rq.method() == Method::Post => {
            let (tipo, mut b) = (head(&rq, "Content-Type"), vec![]);
            let r = match rq.as_reader().take(1 << 30).read_to_end(&mut b) {
                Ok(_) => clip_veo(n, &tipo, &b),
                Err(e) => falla(400, e.to_string()),
            };
            responder(rq, r);
        }
        ["api", resto @ ..] => {
            let r = if get { Ok(json!({})) } else { cuerpo(&mut rq) };
            let r = r.and_then(|b| ruta(&rq.method().clone(), resto, &Pide { q: consulta(q), b }));
            responder(rq, r);
        }
        ["media", f, n, rel @ ..] if get => match carpeta(f, n) {
            Ok(d) => {
                let rel = rel.join("/");
                let ok = ["mp4", "png", "jpg", "jpeg", "webp", "wav", "mp3"].contains(&ext(Path::new(&rel)).as_str());
                if ok { archivo(rq, &d, &rel) } else { send_json(rq, 403, &json!({"detail": "Tipo de archivo no permitido"})) }
            }
            Err(e) => responder(rq, Err(e)),
        },
        ["assets", rel @ ..] if get => archivo(rq, &web().join("assets"), &rel.join("/")),
        ["vivo"] if get => archivo(rq, &root("scripts"), "vivo.html"),
        _ if get && web().join("index.html").exists() => archivo(rq, &web(), "index.html"),
        _ if get => send(rq, 200, "text/html; charset=utf-8", tx!("server.serve_spa.t").into()),
        _ => send_json(rq, 404, &json!({"detail": "Endpoint no encontrado"})),
    }
}

/// Repite una tarea en segundo plano sin que un fallo la detenga.
fn cada(secs: u64, f: impl Fn() + Send + std::panic::RefUnwindSafe + 'static) {
    std::thread::spawn(move || {
        loop {
            let _ = std::panic::catch_unwind(&f);
            std::thread::sleep(Duration::from_secs(secs));
        }
    });
}

pub fn main(a: &[String]) -> Result<()> {
    let p = puerto();
    let s = Server::http(("127.0.0.1", p)).map_err(|e| anyhow!("No pude abrir el puerto {p}: {e}"))?;
    println!("Trendverso Studio en http://127.0.0.1:{p}");
    // Para probar una copia sin publicar ni leer comentarios
    if !a.iter().any(|x| x == "--sin-tareas") {
        cada(60, || {
            redes::agendar_guardados();
            let _ = redes::procesar_pendientes();
        });
        cada(300, comunidad::al_dia);
    }
    let s = Arc::new(s);
    loop {
        let rq = s.recv()?;
        std::thread::spawn(move || atender(rq));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn solo_paginas_de_esta_mac() {
        assert!(de_esta_mac("localhost:8766", "") && de_esta_mac("127.0.0.1:8766", "http://localhost:5173"));
        assert!(!de_esta_mac("trendverso.example:8766", "") && !de_esta_mac("localhost:8766", "https://example.com"));
        assert!(!de_esta_mac("localhost:8766", "http://localhost.example.com") && !de_esta_mac("localhost:8766", "null"));
    }

    #[test]
    fn solo_mi_cuenta_por_tailscale() {
        let (d, c) = ("mac.red.ts.net:8443", "yo@example.com");
        assert!(de_mi_red(d, "", c, d, c) && de_mi_red(d, "https://mac.red.ts.net:8443", "Yo@example.com", d, c));
        assert!(!de_mi_red(d, "", "otro@example.com", d, c) && !de_mi_red(d, "", "", d, c));
        assert!(!de_mi_red("otra.red.ts.net:8443", "", c, d, c) && !de_mi_red("localhost:8766", "", c, d, c));
        assert!(!de_mi_red(d, "https://example.com", c, d, c) && !de_mi_red(d, "http://mac.red.ts.net:8443", c, d, c));
        assert!(!de_mi_red("", "", "", "", "") && !de_mi_red(d, "", "", d, ""));
    }

    #[test]
    fn la_cola_acepta_lo_que_ofrece_la_pantalla() {
        let v = include_str!("../studio/web/src/components/QueueView.tsx");
        let v = v.split_once("Marca / Nicho").unwrap().1.split_once("</select>").unwrap().0;
        let r: Vec<String> = re!(r#"option value="([a-z]+)""#).captures_iter(v).map(|c| c[1].to_string()).collect();
        assert!(r.len() >= 5 && r.iter().all(|x| ideas::es_nicho(x)), "{r:?}");
        assert!(!ideas::es_nicho("otra") && !ideas::es_nicho(""));
    }

    #[test]
    fn partes_de_archivo() {
        assert_eq!(rango("bytes=0-", 10), Some((0, 9)));
        assert_eq!(rango("bytes=-3", 10), Some((7, 9)));
        assert_eq!(rango("bytes=2-50", 10), Some((2, 9)));
        assert_eq!(rango("bytes=10-", 10), None);
    }

    #[test]
    fn lee_formularios() {
        let b = b"--X\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp4\"\r\nContent-Type: video/mp4\r\n\r\n\x00\r\n\x01\r\n--X\r\nContent-Disposition: form-data; name=\"toma\"\r\n\r\n2\r\n--X--\r\n";
        let f = formulario("multipart/form-data; boundary=X", b);
        assert_eq!(f[0], ("file".into(), "a.mp4".into(), b"\x00\r\n\x01".to_vec()));
        assert_eq!((f[1].0.as_str(), f[1].2.as_slice()), ("toma", b"2".as_slice()));
    }

    #[test]
    fn la_cola_no_acepta_rutas() {
        let d = tempfile::tempdir().unwrap();
        std::fs::create_dir(d.path().join("temas")).unwrap();
        std::fs::write(d.path().join("x.txt"), "x").unwrap();
        std::fs::write(d.path().join("temas/y.txt"), "y").unwrap();
        assert!(de_cola(&d.path().join("temas"), "y.txt").is_some());
        assert!(de_cola(&d.path().join("temas"), "../x.txt").is_none());
    }
}
