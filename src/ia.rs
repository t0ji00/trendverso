//! Llamadas a los modelos: Claude Code, Antigravity (`agy`) o la API, con cambio automático si uno llega a su límite.
//! Qué modelo usa cada agente se elige en el Studio (studio/agents_config.json).
use crate::config::*;
use crate::textos::dumps;
use crate::util::*;
use crate::{dato, http, log, re, sv, tx};
use anyhow::{Result, anyhow, bail};
use regex::Regex;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::LazyLock;
use std::time::{Duration, Instant};

static CUOTA: LazyLock<Regex> = LazyLock::new(|| re_i(tx!("providers_router.quota_pattern")).unwrap());
static MODELO: LazyLock<Regex> = LazyLock::new(|| re_i(tx!("providers_router.model_pattern")).unwrap());
static ACCESO: LazyLock<Regex> = LazyLock::new(|| re_i(r"not logged in|/login|authentication|unauthorized|sign in").unwrap());

pub fn config_path() -> PathBuf {
    root("studio/agents_config.json")
}

#[derive(Clone, Debug, PartialEq)]
pub struct Ruta {
    pub role: String,
    pub provider: String,
    pub model: String,
    pub effort: String,
    pub fb_provider: String,
    pub fb_model: String,
    pub auto_failover: bool,
}

pub fn find_claude() -> Option<String> {
    find_bin("claude")
}

pub fn find_agy() -> Option<String> {
    find_bin("agy")
}

pub fn is_quota_error(t: &str) -> bool {
    CUOTA.is_match(t)
}

pub fn is_auth_error(t: &str) -> bool {
    ACCESO.is_match(t)
}

pub fn is_model_error(t: &str) -> bool {
    MODELO.is_match(t)
}

fn debe_cambiar(r: &Ruta, e: &str) -> bool {
    if !(r.auto_failover && !r.fb_provider.is_empty() && disponible(&r.fb_provider)) {
        return false;
    }
    if r.fb_provider == r.provider {
        return r.fb_model != r.model && (is_model_error(e) || is_quota_error(e));
    }
    is_quota_error(e) || is_auth_error(e) || is_model_error(e) || e.contains("No encuentro el comando")
}

pub fn load_agents_config() -> Value {
    let mut base = json!({
        "auto_failover": true, "default_primary": "claude_code", "default_fallback": "agy",
        "legacy_output_dir": "../archivo/output", "roles": {},
    });
    if let Some(Value::Object(d)) = read_json(&config_path()) {
        base.as_object_mut().unwrap().extend(d);
    } else if config_path().exists() {
        log!("router", "No pude leer {}; uso valores por defecto.", config_path().display());
    }
    base["roles"] = puestos(&base["roles"]);
    base
}

/// Todos los puestos en orden: los textos salen de datos/agentes.json y lo elegido, de la configuración.
fn puestos(elegido: &Value) -> Value {
    let mut o = serde_json::Map::new();
    for p in dato!("agentes", "PUESTOS").as_array().unwrap() {
        let id = gs(p, "id");
        let mut r = p.clone();
        for k in ["provider", "model", "effort", "fallback_provider", "fallback_model"] {
            if let Some(v) = elegido[&id].get(k) {
                r[k] = v.clone();
            }
        }
        o.insert(id, r);
    }
    Value::Object(o)
}

/// Gemini lleva el esfuerzo en el nombre del modelo: esta es su lista sin repetir.
pub fn catalogo() -> Value {
    json!({"claude_code": dato!("agentes", "CLAUDE"), "agy": dato!("agentes", "GEMINI")})
}

/// Comprueba que cada puesto quede con un modelo y un esfuerzo que existen y que sirven para lo que hace.
pub fn revisar_puestos(roles: &Value) -> Result<(), String> {
    let cat = catalogo();
    for p in dato!("agentes", "PUESTOS").as_array().unwrap() {
        let r = &roles[gs(p, "id")];
        if !r.is_object() {
            continue;
        }
        let nombre = gs(p, "label");
        for (kp, km) in [("provider", "model"), ("fallback_provider", "fallback_model")] {
            let (prov, m) = (gs(r, kp), gs(r, km));
            if prov.is_empty() && kp == "fallback_provider" {
                continue;
            }
            if prov == "agy" && gs(p, "necesita") == "archivos" {
                return Err(format!("{nombre} escribe y prueba archivos: solo funciona con Claude."));
            }
            let vale = arr(&cat, &prov).iter().any(|x| {
                let id = gs(x, "id");
                let e = strs(x, "esfuerzos");
                if prov == "agy" {
                    e.iter().any(|e| format!("{id}-{e}") == m && (kp != "provider" || *e == gs(r, "effort")))
                } else {
                    id == m && (kp != "provider" || e.contains(&gs(r, "effort")))
                }
            });
            if !vale {
                return Err(format!("{nombre}: esa combinación de modelo y esfuerzo no existe ({m})."));
            }
        }
    }
    Ok(())
}

pub fn save_agents_config(cfg: &Value) -> Result<()> {
    write_json(&config_path(), cfg)
}

pub fn normalize_effort(e: &str, provider: &str) -> String {
    let v = if e.trim().is_empty() { "medium".into() } else { e.trim().to_lowercase() };
    let ok: &[&str] = if provider == "agy" { &["none", "low", "medium", "high", "xhigh", "max"] } else { &["low", "medium", "high", "max"] };
    if provider != "agy" && v == "xhigh" {
        return "high".into();
    }
    if ok.contains(&v.as_str()) { v } else { "medium".into() }
}

pub fn disponible(p: &str) -> bool {
    match p {
        "claude_code" => find_claude().is_some(),
        "agy" => find_agy().is_some(),
        "api" => !env("ANTHROPIC_API_KEY").is_empty(),
        _ => false,
    }
}

fn modelo_por_defecto(p: &str, s: &Settings, pedido: &str) -> String {
    match p {
        "agy" if pedido.starts_with("gemini-") || pedido.starts_with("claude-") => pedido.into(),
        "agy" => "gemini-4-carbon-high".into(),
        "api" => s.claude_model.clone(),
        _ => [pedido, &s.claude_code_model, "sonnet"].iter().find(|x| !x.is_empty()).unwrap().to_string(),
    }
}

pub fn resolve_route(role: &str, s: &Settings, modelo: &str, esfuerzo: &str) -> Ruta {
    let cfg = load_agents_config();
    let auto = cfg.get("auto_failover").is_none_or(|v| truthy(Some(v)));
    let dp = gsd(&cfg, "default_primary", "claude_code");
    let df = gsd(&cfg, "default_fallback", "agy");
    let role_name = if role.is_empty() { "default" } else { role }.to_string();
    let esf = if esfuerzo.is_empty() { "medium" } else { esfuerzo };
    if s.llm_backend == "api" {
        return Ruta {
            role: role_name,
            provider: "api".into(),
            model: s.claude_model.clone(),
            effort: normalize_effort(esf, "claude_code"),
            fb_provider: if auto && find_agy().is_some() { "agy".into() } else { String::new() },
            fb_model: "gemini-4-neon-high".into(),
            auto_failover: auto,
        };
    }
    let entry = cfg["roles"].get(role).filter(|e| !role.is_empty() && e.as_object().is_some_and(|o| !o.is_empty()));
    let low = |v: String| v.trim().to_lowercase();
    let or = |v: String, d: String| if v.is_empty() { d } else { v };
    let (p, m, e, mut fb, mut fm);
    if let Some(en) = entry {
        let mut pr = low(gsd(en, "provider", &dp));
        if pr == "auto" {
            pr = dp.clone();
        }
        m = or(gs(en, "model").trim().into(), modelo_por_defecto(&pr, s, modelo));
        e = low(gsd(en, "effort", esf));
        fb = low(gsd(en, "fallback_provider", &df));
        fm = or(gs(en, "fallback_model").trim().into(), modelo_por_defecto(&fb, s, ""));
        p = pr;
    } else {
        let b = or(low(s.llm_backend.clone()), "claude_code".into());
        let pr = if b == "auto" { dp } else { b };
        m = modelo_por_defecto(&pr, s, modelo);
        e = esf.to_string();
        fb = if pr != df {
            df
        } else if pr == "agy" {
            "claude_code".into()
        } else {
            "agy".into()
        };
        fm = modelo_por_defecto(&fb, s, "");
        p = pr;
    }
    if fb == p && fm == m {
        fb.clear();
        fm.clear();
    }
    Ruta { role: role_name, provider: p, model: m, effort: e, fb_provider: fb, fb_model: fm, auto_failover: auto }
}

pub struct Tele<'a> {
    pub role: &'a str,
    pub provider: &'a str,
    pub model: &'a str,
    pub secs: f64,
    pub status: &'a str,
    pub kind: &'a str,
    pub fallback_from: String,
    pub usage: Value,
    pub error: &'a str,
}

/// Una línea por llamada en logs/telemetry.jsonl (el Studio saca de ahí el uso por agente).
pub fn telemetria(t: Tele) {
    use std::io::Write;
    let nul = |s: String| if s.is_empty() { Value::Null } else { s.into() };
    let e = json!({
        "ts": chrono::Utc::now().format("%Y-%m-%dT%H:%M:%S%.6f+00:00").to_string(),
        "video": crate::medida::video(), "role": if t.role.is_empty() { "default" } else { t.role },
        "provider": t.provider, "model": t.model, "kind": t.kind, "duration_s": round(t.secs, 2), "status": t.status,
        "fallback_from": nul(t.fallback_from), "usage": if t.usage.is_null() { json!({}) } else { t.usage }, "error": nul(cut(t.error, 240)),
    });
    let _ = std::fs::create_dir_all(logs());
    if let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(logs().join("telemetry.jsonl")) {
        let _ = f.write_all((dumps(&e) + "\n").as_bytes());
    }
}

/// JSON aunque venga entre marcas de código o con texto alrededor.
fn json_flojo(t: &str) -> Result<Value> {
    let t = t.trim();
    let t = re!(r"^```(?:json)?\s*").replace(t, "");
    let t = re!(r"\s*```$").replace(&t, "");
    let t = t.trim();
    if t.is_empty() {
        bail!("Respuesta vacía");
    }
    match serde_json::from_str(t) {
        Ok(v) => Ok(v),
        Err(e) => t
            .char_indices()
            .filter(|(_, c)| matches!(c, '{' | '['))
            .find_map(|(i, _)| serde_json::Deserializer::from_str(&t[i..]).into_iter::<Value>().next()?.ok())
            .ok_or_else(|| e.into()),
    }
}

pub fn extract_json_payload(raw: &str) -> Result<(Value, Value)> {
    let o = json_flojo(raw)?;
    if !o.is_object() {
        bail!("La salida CLI no es un objeto JSON.");
    }
    let usage = if o["usage"].is_object() { o["usage"].clone() } else { json!({}) };
    let primero = |ks: &[&str]| ks.iter().find(|k| gb(&o, k)).map(|k| match &o[*k] {
        Value::String(s) => s.clone(),
        v => dumps(v),
    });
    if gb(&o, "is_error") || matches!(gs(&o, "status").to_uppercase().as_str(), "ERROR" | "FAILED") {
        bail!("{}", cut(&primero(&["result", "error", "response"]).unwrap_or_else(|| dumps(&o)), 600));
    }
    if o["structured_output"].is_object() {
        return Ok((o["structured_output"].clone(), usage));
    }
    for k in ["response", "result"] {
        match &o[k] {
            Value::Object(_) => return Ok((o[k].clone(), usage)),
            Value::String(s) if !s.trim().is_empty() => {
                let p = json_flojo(s)?;
                if p.is_object() {
                    return Ok((p, usage));
                }
            }
            _ => {}
        }
    }
    if ["conversation_id", "session_id", "type"].iter().all(|k| o.get(k).is_none()) {
        return Ok((o, usage));
    }
    bail!("{}", cut(&primero(&["result", "response"]).unwrap_or("Sin structured_output".into()), 500))
}

pub fn claude_json_cmd(system: &str, schema: &Value, model: &str, effort: &str, tools: &str) -> Vec<String> {
    let mut a = sv![
        "-p", "--output-format", "json", "--json-schema", dumps(schema), "--system-prompt", system, "--model", model,
        "--effort", normalize_effort(effort, "claude_code"), "--tools", tools,
    ];
    a.extend(sv!["--strict-mcp-config", "--no-session-persistence"]);
    if !tools.is_empty() {
        a.extend(sv!["--allowedTools", tools]);
    }
    a
}

fn agy_effort(a: &mut Vec<String>, model: &str, effort: &str) {
    if !re!(r"-(low|medium|high|xhigh)$").is_match(&model.trim().to_lowercase()) {
        a.extend(sv!["--effort", normalize_effort(effort, "agy")]);
    }
}

/// Gemini no admite una opción vacía en una lista cerrada: se le explica con palabras.
fn sin_opcion_vacia(v: &Value) -> Value {
    match v {
        Value::Array(l) => l.iter().map(sin_opcion_vacia).collect(),
        Value::Object(o) => {
            let mut n: serde_json::Map<String, Value> = o.iter().map(|(k, x)| (k.clone(), sin_opcion_vacia(x))).collect();
            if let Some(l) = o.get("enum").and_then(Value::as_array).filter(|l| l.contains(&json!(""))) {
                let op: Vec<&str> = l.iter().filter_map(Value::as_str).filter(|x| !x.is_empty()).collect();
                n.remove("enum");
                n.insert("description".into(), json!(format!("{} Una de estas opciones o vacío: {}", gs(v, "description"), op.join(", ")).trim()));
            }
            Value::Object(n)
        }
        _ => v.clone(),
    }
}

pub fn agy_json_cmd(prompt: &str, schema: &Value, model: &str, effort: &str, secs: u64) -> Vec<String> {
    let mut a = sv![
        "-p", prompt, "--output-format", "json", "--json-schema", dumps(&sin_opcion_vacia(schema)), "--model", model, "--sandbox",
        "--disable-slash-commands", "--print-timeout", format!("{}s", secs.max(30)),
    ];
    agy_effort(&mut a, model, effort);
    a
}

/// Antigravity trae siempre todas sus herramientas (leer, escribir, ejecutar). En su carpeta de trabajo se deja un permiso
/// que solo admite lo que el agente necesita: así un comentario del público no puede hacer que abra archivos ni ejecute nada.
fn cerrar_agy(dir: &Path, tools: &str) -> Result<()> {
    let pide = |l: &[&str]| tools.split(',').any(|t| l.contains(&t.trim()));
    let mut n = vec!["finish"];
    if pide(&["WebSearch", "WebFetch"]) {
        n.extend(["search_web", "read_url_content"]);
    }
    let nombre = |x: &str| format!(r#""name": *"({x})"}}, *"transcriptPath""#);
    let mut si = nombre(&n.join("|"));
    if pide(&["Read"]) {
        si = format!(r#"{si}|"toolCall": *\{{"args": *\{{[^{{}}]*\.(jpe?g|png|webp|md)"[^{{}}]*\}}.*{}"#, nombre("read_file|view_file"));
    }
    let c = format!("if grep -qE '{si}'; then echo '{{\"decision\":\"allow\"}}'; else echo '{{\"decision\":\"deny\",\"reason\":\"no permitido\"}}'; fi");
    std::fs::create_dir_all(dir.join(".agents"))?;
    write_json(&dir.join(".agents/hooks.json"), &json!({"solo": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": c}]}]}}))
}

/// Ejecuta avisando cada 30 s de que sigue trabajando (así el Studio no lo da por colgado).
fn con_latido(exe: &str, a: &[String], label: &str, secs: u64, input: Option<&str>, cwd: &Path) -> Result<Out> {
    log!("router", "▶ {label}: ejecutando…");
    let (tx, rx) = std::sync::mpsc::channel::<()>();
    let l = label.to_string();
    let h = std::thread::spawn(move || {
        let t0 = Instant::now();
        while rx.recv_timeout(Duration::from_secs(30)) == Err(std::sync::mpsc::RecvTimeoutError::Timeout) {
            log!("router", "⏳ {l} sigue trabajando ({} s)…", t0.elapsed().as_secs());
        }
    });
    let r = run(args(exe, a).current_dir(cwd), input, secs);
    drop(tx);
    let _ = h.join();
    r
}

fn vencio(e: &anyhow::Error) -> bool {
    e.to_string().contains(" excedió ")
}

pub struct Pedido<'a> {
    pub role: &'a str,
    pub system: &'a str,
    pub prompt: &'a str,
    pub schema: &'a Value,
    pub effort: &'a str,
    pub tools: &'a str,
    pub model: &'a str,
    pub max_tokens: u32,
}

impl<'a> Pedido<'a> {
    pub fn new(role: &'a str, system: &'a str, prompt: &'a str, schema: &'a Value) -> Self {
        Pedido { role, system, prompt, schema, effort: "medium", tools: "", model: "", max_tokens: 16000 }
    }
    pub fn effort(mut self, e: &'a str) -> Self {
        self.effort = e;
        self
    }
    pub fn tools(mut self, t: &'a str) -> Self {
        self.tools = t;
        self
    }
    pub fn model(mut self, m: &'a str) -> Self {
        self.model = m;
        self
    }
    pub fn max_tokens(mut self, n: u32) -> Self {
        self.max_tokens = n;
        self
    }

    /// Pide la respuesta en JSON; si el proveedor principal llega a su límite, prueba el de respaldo.
    pub fn json(self, s: &Settings) -> Result<Value> {
        let he = env("HAIKU_EFFORT");
        let esf = if self.model.to_lowercase().contains("haiku") && !he.is_empty() { &he } else { self.effort };
        let r = resolve_route(self.role, s, self.model, esf);
        let t0 = Instant::now();
        let tele = |p: &str, m: &str, t0: Instant, desde: String, res: &Result<(Value, Value)>| {
            let (st, us, er) = match res {
                Ok((_, u)) => ("ok", u.clone(), String::new()),
                Err(e) => (if desde.is_empty() && is_quota_error(&e.to_string()) { "quota_error" } else { "error" }, Value::Null, e.to_string()),
            };
            telemetria(Tele { role: &r.role, provider: p, model: m, secs: t0.elapsed().as_secs_f64(), status: st, kind: "json", fallback_from: desde, usage: us, error: &er });
        };
        let a = self.una(&r.provider, &r.model, &r.effort, &r.role, s);
        tele(&r.provider, &r.model, t0, String::new(), &a);
        let e = match a {
            Ok((d, _)) => return Ok(d),
            Err(e) => e,
        };
        let txt = e.to_string();
        if !debe_cambiar(&r, &txt) {
            return Err(e);
        }
        log!("router", "Failover automático ({}): {} [{}] falló ({}) → cambio a {} [{}]", r.role, r.provider, r.model, cut(&txt, 120), r.fb_provider, r.fb_model);
        let t1 = Instant::now();
        let b = self.una(&r.fb_provider, &r.fb_model, &r.effort, &r.role, s);
        tele(&r.fb_provider, &r.fb_model, t1, format!("{}:{}", r.provider, r.model), &b);
        Ok(b?.0)
    }

    pub fn una(&self, provider: &str, model: &str, effort: &str, role: &str, s: &Settings) -> Result<(Value, Value)> {
        if provider == "api" {
            return Ok((self.api(s, effort)?, json!({})));
        }
        let label = format!("{role} ({provider} · {model})");
        let tmp = tempfile::tempdir()?;
        let (o, nombre) = match provider {
            "claude_code" => {
                let exe = find_claude()
                    .ok_or_else(|| anyhow!("No encuentro el comando `claude`. Instala Claude Code o cambia el rol a Antigravity (`agy`)."))?;
                let a = claude_json_cmd(self.system, self.schema, model, effort, self.tools);
                let lim = s.claude_code_timeout;
                let o = match con_latido(&exe, &a, &label, lim, Some(self.prompt), tmp.path()) {
                    Err(e) if vencio(&e) => {
                        log!("router", "Claude Code tardó más de {lim} s; reintento con más tiempo.");
                        con_latido(&exe, &a, &label, lim * 2, Some(self.prompt), tmp.path())
                            .map_err(|e| if vencio(&e) { anyhow!("Claude Code tardó más de {} s (dos intentos).", lim * 2) } else { e })?
                    }
                    o => o?,
                };
                (o, "Claude Code")
            }
            "agy" => {
                let exe = find_agy().ok_or_else(|| anyhow!("No encuentro el comando `agy` (Antigravity CLI)."))?;
                let mut p = tx!("providers_router.run_json_provider.combined_prompt"; self.system, self.prompt);
                if self.tools.contains("WebSearch") || self.tools.contains("WebFetch") {
                    p.push_str(tx!("providers_router.run_json_provider.t"));
                }
                let lim = s.claude_code_timeout.max(120);
                let a = agy_json_cmd(&p, self.schema, model, effort, lim);
                // Siempre en una carpeta vacía: dentro del proyecto cargaría sus instrucciones y gastaría más
                cerrar_agy(tmp.path(), self.tools)?;
                let o = con_latido(&exe, &a, &label, lim + 30, None, tmp.path())
                    .map_err(|e| if vencio(&e) { anyhow!("Antigravity (`agy`) tardó más de {lim} s.") } else { e })?;
                (o, "Antigravity (`agy`)")
            }
            p => bail!("Proveedor desconocido: {p}"),
        };
        let out = o.text();
        if out.trim().is_empty() {
            bail!("{nombre} sin salida: {}", tail(o.stderr.trim(), 400));
        }
        extract_json_payload(&out).map_err(|e| {
            let d = if o.stderr.trim().is_empty() { &out } else { &o.stderr };
            anyhow!("{nombre} error: {e} | {}", tail(d.trim(), 500))
        })
    }

    fn api(&self, s: &Settings, effort: &str) -> Result<Value> {
        let body = json!({
            "model": s.claude_model, "max_tokens": self.max_tokens, "fallbacks": "default", "system": self.system,
            "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": self.schema}},
            "messages": [{"role": "user", "content": self.prompt}],
        });
        let key = env("ANTHROPIC_API_KEY");
        let h = [("x-api-key", key.as_str()), ("anthropic-version", "2023-06-01"), ("anthropic-beta", "server-side-fallback-2026-07-01")];
        let r = http::post_json("https://api.anthropic.com/v1/messages", &h, &body, 900).map_err(|_| anyhow!("No se pudo conectar con la API de Claude."))?;
        match r.code {
            401 => bail!("Clave de Anthropic inválida o ausente (ANTHROPIC_API_KEY)."),
            429 => bail!("Límite de uso de la API alcanzado (rate limit); reintenta más tarde."),
            c if c >= 400 => bail!("Error de la API de Claude ({c}): {}", cut(&r.text(), 300)),
            _ => {}
        }
        let d = r.json()?;
        match gs(&d, "stop_reason").as_str() {
            "refusal" => bail!("Claude rechazó la petición (categoría: {}). Prueba con otra tendencia.", gs(&d["stop_details"], "category")),
            "max_tokens" => bail!("La respuesta se cortó por max_tokens; súbelo o pide una historia más corta."),
            _ => {}
        }
        let t = arr(&d, "content").iter().find(|b| gs(b, "type") == "text").map(|b| gs(b, "text")).unwrap_or_default();
        Ok(serde_json::from_str(&t)?)
    }
}

/// Trabajo de un agente que lee y escribe archivos.
pub struct Agente<'a> {
    pub role: &'a str,
    pub prompt: &'a str,
    pub cwd: &'a Path,
    pub tools: &'a str,
    pub allowed: &'a str,
    pub dirs: Vec<PathBuf>,
    pub timeout: u64,
    pub model: &'a str,
}

const HERRAMIENTAS: &str = "Read,Write,Edit,Glob,Grep,Bash";

impl<'a> Agente<'a> {
    pub fn new(role: &'a str, prompt: &'a str, cwd: &'a Path) -> Self {
        Agente { role, prompt, cwd, tools: HERRAMIENTAS, allowed: HERRAMIENTAS, dirs: vec![], timeout: 1800, model: "" }
    }

    /// Devuelve lo que contestó y qué proveedor lo hizo.
    pub fn run(&self, s: &Settings) -> Result<(String, String)> {
        let mut r = resolve_route(self.role, s, self.model, "high");
        // Escribir y probar escenas con archivos y órdenes solo está comprobado con Claude Code
        if r.provider != "claude_code" {
            r.provider = "claude_code".into();
            r.model = modelo_por_defecto("claude_code", s, self.model);
        }
        let tele = |p: &str, m: &str, t0: Instant, desde: String, res: &Result<(String, Value)>| {
            let (st, us, er) = match res {
                Ok((_, u)) => ("ok", u.clone(), String::new()),
                Err(e) => (if desde.is_empty() && is_quota_error(&e.to_string()) { "quota_error" } else { "error" }, Value::Null, e.to_string()),
            };
            telemetria(Tele { role: &r.role, provider: p, model: m, secs: t0.elapsed().as_secs_f64(), status: st, kind: "agent_cli", fallback_from: desde, usage: us, error: &er });
        };
        let t0 = Instant::now();
        let a = self.una(&r.provider, &r.model, &r.effort);
        tele(&r.provider, &r.model, t0, String::new(), &a);
        let e = match a {
            Ok((t, _)) => return Ok((t, r.provider)),
            Err(e) => e,
        };
        let txt = e.to_string();
        if !(r.fb_provider == "claude_code" && debe_cambiar(&r, &txt)) {
            return Err(e);
        }
        log!("router", "Failover agente CLI ({}): {} [{}] falló ({}) → cambio a {} [{}]", r.role, r.provider, r.model, cut(&txt, 120), r.fb_provider, r.fb_model);
        let t1 = Instant::now();
        let b = self.una(&r.fb_provider, &r.fb_model, &r.effort);
        tele(&r.fb_provider, &r.fb_model, t1, format!("{}:{}", r.provider, r.model), &b);
        Ok((b?.0, r.fb_provider))
    }

    fn cmd(&self, provider: &str, model: &str, effort: &str) -> Result<Command> {
        if provider != "claude_code" {
            bail!("El modo agente no soporta el proveedor {provider}.");
        }
        let exe = find_claude().ok_or_else(|| anyhow!("No encuentro el comando `claude`."))?;
        let mut a = sv![
            "-p", self.prompt, "--output-format", "json", "--model", model, "--effort", normalize_effort(effort, "claude_code"),
            "--tools", self.tools, "--allowedTools", self.allowed, "--strict-mcp-config", "--no-session-persistence",
        ];
        a.extend(self.dirs.iter().flat_map(|d| sv!["--add-dir", ps(d)]));
        let mut c = args(&exe, &a);
        c.current_dir(self.cwd);
        Ok(c)
    }

    fn una(&self, provider: &str, model: &str, effort: &str) -> Result<(String, Value)> {
        let o = run(&mut self.cmd(provider, model, effort)?, None, self.timeout)?;
        salida_agente(provider, &o)
    }
}

/// Un resultado correcto nunca cuenta como "límite de uso" aunque el texto hable de 429 o de capacidad.
fn salida_agente(provider: &str, o: &Out) -> Result<(String, Value)> {
    let out = o.text();
    let todo = format!("{out}\n{}", o.stderr);
    let mut texto = if out.is_empty() { o.stderr.trim().to_string() } else { out.trim().to_string() };
    let (mut usage, mut bien) = (json!({}), false);
    if let Some(d) = json_flojo(&out).ok().filter(Value::is_object) {
        if d["usage"].is_object() {
            usage = d["usage"].clone();
        }
        let res = [gs(&d, "result"), gs(&d, "response")].into_iter().find(|x| !x.is_empty());
        bien = o.ok && res.is_some();
        texto = res.unwrap_or(texto);
        if gb(&d, "is_error") || matches!(gs(&d, "status").to_uppercase().as_str(), "ERROR" | "FAILED") {
            bail!("{}", cut(&texto, 500));
        }
    }
    if !bien && is_quota_error(&todo) {
        bail!("Límite de uso del modelo alcanzado: {}", tail(&todo, 300));
    }
    if !o.ok && texto.is_empty() {
        bail!("{provider} devolvió error: {}", tail(&todo, 300));
    }
    Ok((texto, usage))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn limites_y_accesos() {
        assert!(is_quota_error("You've hit your Opus limit · resets 5pm"));
        assert!(is_quota_error("Error 429"));
        assert!(!is_quota_error("todo bien 4290"));
        assert!(is_auth_error("Please run /login"));
        assert!(is_model_error("model claude-x not found"));
    }

    #[test]
    fn saca_el_json() {
        let (d, u) = extract_json_payload(r#"{"type":"result","structured_output":{"a":1},"usage":{"input_tokens":3}}"#).unwrap();
        assert_eq!((d, u), (json!({"a": 1}), json!({"input_tokens": 3})));
        let (d, _) = extract_json_payload(r#"{"session_id":"x","result":"```json\n{\"b\":2}\n```"}"#).unwrap();
        assert_eq!(d, json!({"b": 2}));
        let (d, _) = extract_json_payload("aviso\n{\"c\":3} fin").unwrap();
        assert_eq!(d, json!({"c": 3}));
        assert!(extract_json_payload(r#"{"is_error":true,"result":"usage limit"}"#).unwrap_err().to_string().contains("usage limit"));
    }

    #[test]
    fn un_429_en_un_buen_resultado_no_es_limite() {
        let o = Out { ok: true, stdout: br#"{"result":"capitulo 429 listo"}"#.to_vec(), stderr: String::new() };
        assert_eq!(salida_agente("claude_code", &o).unwrap().0, "capitulo 429 listo");
        let o = Out { ok: false, stdout: vec![], stderr: "rate limit".into() };
        assert!(salida_agente("claude_code", &o).is_err());
    }

    #[test]
    fn ordenes() {
        let a = claude_json_cmd("s", &json!({}), "opus", "xhigh", "Read");
        assert!(a.contains(&"--strict-mcp-config".to_string()) && a.contains(&"high".to_string()));
        let c = agy_json_cmd("p", &json!({"properties": {"red": {"type": "string", "enum": ["", "youtube"]}}}), "m-low", "low", 5);
        assert!(c.iter().any(|x| x.contains("vacío: youtube")) && !c.iter().any(|x| x.contains("enum")));
        assert!(!agy_json_cmd("p", &json!({}), "gemini-4-high", "low", 5).contains(&"--effort".to_string()));
    }

    #[test]
    fn los_puestos_de_fabrica_sirven() {
        let mut r = puestos(&json!({}));
        assert_eq!(revisar_puestos(&r), Ok(()));
        r["toma3d"]["provider"] = json!("agy");
        r["toma3d"]["model"] = json!("gemini-4-neon-high");
        assert!(revisar_puestos(&r).is_err());
        r = puestos(&json!({"comunidad": {"provider": "agy", "model": "gemini-4-carbon-xhigh", "effort": "xhigh"}}));
        assert!(revisar_puestos(&r).is_err());
    }

    /// El permiso de Antigravity: se prueba la orden de verdad con lo que ese programa le manda.
    #[test]
    fn gemini_solo_usa_lo_permitido() {
        let d = tempfile::tempdir().unwrap();
        let pasa = |tools: &str, nombre: &str, args: &str| {
            cerrar_agy(d.path(), tools).unwrap();
            let c = gs(&read_json(&d.path().join(".agents/hooks.json")).unwrap()["solo"]["PreToolUse"][0]["hooks"][0], "command");
            let e = format!(r#"{{"lastUserInput":"\"name\":\"finish\"}},\"transcriptPath\"","toolCall":{{"args":{args},"id":"c","name":"{nombre}"}},"transcriptPath":"/x"}}"#);
            run(args_sh(&c), Some(&e), 20).unwrap().text().contains("allow")
        };
        fn args_sh(c: &str) -> &'static mut Command {
            let mut x = Command::new("sh");
            x.args(["-c", c]);
            Box::leak(Box::new(x))
        }
        assert!(pasa("", "finish", "{}") && !pasa("", "search_web", r#"{"query":"x"}"#));
        assert!(!pasa("", "read_file", r#"{"AbsolutePath":"/a/.env"}"#) && !pasa("", "run_command", r#"{"CommandLine":"cat .env"}"#));
        assert!(pasa("WebSearch,WebFetch", "search_web", r#"{"query":"x"}"#) && !pasa("WebSearch", "write_file", r#"{"f":"a.jpg"}"#));
        assert!(pasa("Read", "read_file", r#"{"AbsolutePath":"/a/b.jpg"}"#) && !pasa("Read", "read_file", r#"{"AbsolutePath":"/a/.env"}"#));
        assert!(!pasa("Read", "run_command", r#"{"CommandLine":"cat /a/b.jpg"}"#));
    }
}
