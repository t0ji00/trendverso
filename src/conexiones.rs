//! Pantalla Conexiones: cómo está cada cuenta, conectar y renovar claves. Las claves nunca salen de aquí.
use crate::config::*;
use crate::cuentas::{self, REDES};
use crate::procesos::{lanzar, yo};
use crate::util::*;
use crate::{construye, dato, http, ideas, meta, re, redes, sv, tiktok, tx, youtube};
use anyhow::{Result, anyhow, bail};
use chrono::Local;
use serde_json::{Value, json};
use std::path::PathBuf;
use std::process::Child;
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};

static IO: Mutex<()> = Mutex::new(());
static REVISANDO: AtomicBool = AtomicBool::new(false);
static REINTENTO: Mutex<Option<Child>> = Mutex::new(None);

fn archivo() -> PathBuf {
    logs().join("conexiones.json")
}

/// Convierte el error de una red en algo que se entienda, sin claves dentro.
pub fn explicar(e: &str) -> String {
    let casos = [
        (re!(r"(?i)uploadLimitExceeded|exceeded the number of videos"), "YouTube llegó a su límite diario de subidas. Se puede reintentar al pasar 24 horas."),
        (re!(r"(?i)quotaExceeded|exceeded your .{0,10}quota"), "Se agotó la cuota diaria de YouTube. Vuelve al día siguiente."),
        (re!(r"(?i)invalid_grant|expired or revoked|expirado o inválido"), "El permiso venció o fue retirado. Hay que reconectar la cuenta."),
        (
            re!(r"(?i)access token.*(expired|invalid|session)|session has been invalidated|HTTP 190|OAuthException"),
            "Meta ya no acepta la clave. Hay que renovarla en «Clave de Meta».",
        ),
        (re!(r"(?i)Access token is not valid|respondió 401"), "Buffer no acepta la clave. Pega una nueva."),
        (re!(r"(?i)no está conectad"), "La cuenta no está conectada."),
        (
            re!(r"(?i)timed out|tiempo de espera|conexión a internet|getaddrinfo|Connection|Name or service|nodename"),
            "No hubo conexión a internet o el servicio no respondió.",
        ),
    ];
    if let Some(x) = casos.iter().find(|x| x.0.is_match(e)) {
        return x.1.into();
    }
    let e = e.split_whitespace().collect::<Vec<_>>().join(" ");
    cut(&re!(r"(access_token|key|token)=[^&\s]+").replace_all(&e, "$1=…"), 220)
}

fn enlace(red: &str, m: &str, c: &Value) -> String {
    let u = gs(c, dato!("conexiones", "REDES")[red].as_str().unwrap_or(red));
    match red {
        "youtube" => Some(gs(c, "youtube")).filter(|y| !y.is_empty()).map_or(String::new(), |y| format!("https://www.youtube.com/channel/{y}")),
        "facebook" => format!("https://www.facebook.com/{}", gsd(&cuentas::meta_guardada()["facebook"][m], "page_id", &http::quote(&u))),
        "instagram" => format!("https://www.instagram.com/{u}/"),
        _ => format!("https://www.tiktok.com/@{u}"),
    }
}

pub fn estado() -> Value {
    let vistas = read_json(&archivo()).unwrap_or_default();
    let jobs = redes::trabajos();
    let ahora = redes::corta(redes::ahora());
    let mut marcas = vec![];
    for (m, c) in cuentas::cuentas() {
        let mut filas = vec![];
        for (red, k) in REDES.iter().filter(|(_, k)| gb(&c, k) || m == construye::MARCA) {
            // Un canal nuevo enseña todas las redes, listas para agregar
            if !gb(&c, k) {
                filas.push(json!({
                    "red": red, "usuario": "", "enlace": "", "estado": "falta", "detalle": "", "revisada": "", "vence": "", "ultimo": null,
                    "proximo": null, "programados": 0, "fallidos": 0, "error": "",
                }));
                continue;
            }
            let mios: Vec<&Value> = jobs.iter().filter(|j| gs(j, "platform") == *red && cuentas::marca_de(j, "") == m).collect();
            let por = |clave: &str, f: &dyn Fn(&str, &str) -> bool| {
                let mut v: Vec<&Value> = mios.iter().filter(|j| f(&gs(j, "status"), &gs(j, "scheduled_at"))).copied().collect();
                v.sort_by_key(|j| gs(j, clave));
                v
            };
            let hechos = por("scheduled_at", &|s, t| s == "published" || (s == "scheduled_native" && *t <= *ahora));
            let prox = por("scheduled_at", &|s, t| ["scheduled_native", "scheduled_local"].contains(&s) && *t > *ahora);
            let fallas = por("updated_at", &|s, _| s == "failed");
            let ficha = |j: Option<&&Value>| {
                j.map(|j| json!({"titulo": j["title"], "fecha": cut(&gs(j, "scheduled_at"), 16), "enlace": j["remote_url"]}))
            };
            let hay = cuentas::conectada(&m, red);
            let v = &vistas[format!("{m}/{red}")];
            let st = match (hay, v["ok"].as_bool()) {
                (false, _) => "sin_conectar",
                (_, Some(true)) => "conectada",
                (_, Some(false)) => "error",
                _ => "sin_revisar",
            };
            let si = |k: &str| if hay { gs(v, k) } else { String::new() };
            filas.push(json!({
                "red": red, "usuario": c[*k], "enlace": enlace(red, &m, &c), "estado": st, "detalle": si("detalle"), "revisada": si("fecha"),
                "vence": si("vence"), "ultimo": ficha(hechos.last()), "proximo": ficha(prox.first()), "programados": prox.len(),
                "fallidos": fallas.len(), "error": fallas.last().map_or(String::new(), |j| explicar(&gs(j, "error"))),
            }));
        }
        let mut datos = json!({});
        for k in ["nombre", "youtube_usuario", "youtube", "facebook", "instagram", "tiktok"] {
            datos[k] = json!(gs(&c, k));
        }
        marcas.push(json!({"id": m, "nombre": c["nombre"], "cuentas": filas, "datos": datos}));
    }
    let hay = |k: &str| !cuentas::valor(k).is_empty();
    json!({
        "marcas": marcas, "claves": {"meta": hay("META_USER_TOKEN"), "buffer": hay("BUFFER_API_KEY"), "google": youtube::client_secret().is_some()},
        "revisando": REVISANDO.load(Ordering::Relaxed), "reintentando": reintentando(),
    })
}

fn comprobar(m: &str, red: &str) -> Result<Value> {
    let c = cuentas::cuentas().get(m).cloned().ok_or_else(|| anyhow!("Esa marca no existe."))?;
    match red {
        "youtube" => {
            let canal = match youtube::Yt::de(m)?.canal() {
                Err(e) if e.to_string().to_lowercase().contains("insufficient") => {
                    return Ok(json!({"ok": true, "detalle": "La clave sirve para subir videos"}));
                }
                r => r?.unwrap_or_default(),
            };
            let t = gs(&canal["snippet"], "title");
            if gb(&c, "youtube") && canal["id"] != c["youtube"] {
                bail!("La clave es de otro canal: {t}");
            }
            Ok(json!({"ok": true, "detalle": t}))
        }
        "tiktok" => {
            let n = tiktok::canal(&cuentas::valor("BUFFER_API_KEY"), &gs(&c, "tiktok"))?.2;
            Ok(json!({"ok": true, "detalle": format!("Por Buffer: {n}")}))
        }
        _ => {
            let (page, tok, ig) = cuentas::creds_meta(m, red)?;
            let (id, campos) = if red == "instagram" { (ig, "id,username") } else { (page, "id,name") };
            let d = meta::get(&id, &tok, &[("fields", campos)])?;
            let mut r = json!({"ok": true, "detalle": gsd(&d, "name", &format!("@{}", gs(&d, "username")))});
            let u = cuentas::valor("META_USER_TOKEN");
            if let Ok(t) = meta::revisar_clave(&tok, if u.is_empty() { &tok } else { &u }) {
                let fin = ["expires_at", "data_access_expires_at"].iter().map(|k| gi(&t, k)).filter(|x| *x > 0).min();
                if let Some(f) = fin.and_then(|f| chrono::DateTime::from_timestamp(f, 0)) {
                    r["vence"] = json!(f.with_timezone(&Local).format("%Y-%m-%d").to_string());
                }
            }
            Ok(r)
        }
    }
}

pub fn revisar(m: &str, red: &str) {
    let mut r = comprobar(m, red).unwrap_or_else(|e| json!({"ok": false, "detalle": explicar(&e.to_string())}));
    r["fecha"] = json!(Local::now().format("%Y-%m-%dT%H:%M").to_string());
    let _l = IO.lock().unwrap_or_else(|e| e.into_inner());
    let mut d = read_json(&archivo()).filter(Value::is_object).unwrap_or(json!({}));
    d[format!("{m}/{red}")] = r;
    let _ = write_json(&archivo(), &d);
}

/// Comprueba las cuentas en segundo plano. `false` si ya se estaba haciendo.
pub fn revisar_todas(m: &str, red: &str) -> bool {
    if REVISANDO.swap(true, Ordering::SeqCst) {
        return false;
    }
    let (m, red) = (m.to_string(), red.to_string());
    std::thread::spawn(move || {
        for (mm, c) in cuentas::cuentas() {
            for (rr, k) in REDES {
                if gb(&c, k) && (m.is_empty() || m == mm) && (red.is_empty() || red == rr) && cuentas::conectada(&mm, rr) {
                    revisar(&mm, rr);
                }
            }
        }
        REVISANDO.store(false, Ordering::SeqCst);
    });
    true
}

fn guardar_env(k: &str, v: &str) -> Result<()> {
    let _l = IO.lock().unwrap_or_else(|e| e.into_inner());
    let p = root(".env");
    let t = match std::fs::read_to_string(&p) {
        Ok(t) => t,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => String::new(),
        Err(e) => return Err(e.into()),
    };
    let ini = format!("{k}=");
    let mut l: Vec<&str> = t.lines().filter(|x| !x.starts_with(&ini)).collect();
    let nueva = format!("{k}={v}");
    l.push(&nueva);
    write_secret(&p, (l.join("\n") + "\n").as_bytes())
}

fn limpia(v: &str) -> Result<String> {
    let v: String = v.split_whitespace().collect();
    if v.is_empty() || v.len() > 2000 || !v.bytes().all(|b| b.is_ascii_graphic()) {
        bail!("Eso no parece una clave. Cópiala completa y pégala otra vez.");
    }
    Ok(v)
}

pub fn conectar_tiktok(clave: &str) -> Result<Value> {
    let clave = limpia(clave)?;
    let con: Vec<String> = cuentas::cuentas().values().map(|c| gs(c, "tiktok")).filter(|t| !t.is_empty()).collect();
    // Sirve si la clave ve al menos una de las cuentas
    let n = match con.iter().find_map(|u| tiktok::canal(&clave, u).ok()) {
        Some(x) => x.2,
        None => tiktok::canal(&clave, con.first().map_or("", |u| u))?.2,
    };
    guardar_env("BUFFER_API_KEY", &clave)?;
    revisar_todas("", "tiktok");
    Ok(json!({"ok": true, "detalle": format!("Buffer conectado: {n}")}))
}

pub fn conectar_meta(token: &str, secreto: &str) -> Result<Value> {
    let mut sin = vec![];
    let guardada = cuentas::valor("META_USER_TOKEN");
    let nueva = !token.trim().is_empty();
    let mut tok = if nueva { limpia(token)? } else { guardada };
    if nueva {
        if !secreto.trim().is_empty() {
            tok = meta::clave_larga(&cuentas::valor("META_APP_ID"), &limpia(secreto)?, &tok)?;
        }
        let d = meta::revisar_clave(&tok, &tok)?;
        let (fin, hay) = (gi(&d, "expires_at"), strs(&d, "scopes"));
        if fin != 0 && fin - (epoch() as i64) < 7 * 86400 {
            bail!("{}", tx!("conexiones.conectar_meta.t"));
        }
        let falta = |k: &str| -> Vec<String> {
            strs(&json!({"x": dato!("conexiones", k)}), "x").into_iter().filter(|p| !hay.is_empty() && !hay.contains(p)).collect()
        };
        let f = falta("PERMISOS_META");
        if !f.is_empty() {
            bail!("A esa clave le faltan permisos: {}. No la guardé: agrégalos en el Explorador y genera otra.", f.join(", "));
        }
        sin = falta("PERMISOS_COMENTARIOS");
    }
    if tok.is_empty() {
        bail!("Falta la clave de Meta.");
    }
    let l = cuentas::conectar_meta_cuentas(&tok)?;
    if !l.iter().any(|x| x.contains("CONECTAD")) {
        bail!("Esa clave no ve ninguna de tus páginas. Marca las páginas al autorizarla.");
    }
    if nueva {
        guardar_env("META_USER_TOKEN", &tok)?;
    }
    revisar_todas("", "");
    Ok(json!({"ok": true, "lineas": l, "sin_comentarios": sin}))
}

fn registro(m: &str) -> PathBuf {
    logs().join(format!("oauth-{m}.log"))
}

fn tiene_canal(m: &str) -> bool {
    cuentas::cuentas().get(m).is_some_and(|c| gb(c, "youtube_usuario") || m == construye::MARCA)
}

/// Abre el permiso de Google en otro proceso y devuelve la dirección para autorizar.
pub fn abrir_youtube(m: &str) -> Result<String> {
    if !tiene_canal(m) {
        bail!("Esa marca no tiene canal de YouTube.");
    }
    let f = registro(m);
    rm(&f);
    let mut c = args(&ps(&yo()), &sv!["conectar", "youtube", m]);
    c.env("TV_OAUTH_URL", "1");
    let mut h = lanzar(&mut c, &f)?;
    for _ in 0..60 {
        std::thread::sleep(std::time::Duration::from_millis(250));
        let t = read_lossy(&f).unwrap_or_default();
        if let Some(m) = re!(r"ABRIR: (https://accounts\.google\.com/\S+)").captures(&t) {
            let u = m[1].to_string();
            crate::estado::soltar(h);
            return Ok(u);
        }
        if let Ok(Some(_)) = h.try_wait() {
            break;
        }
    }
    let _ = h.kill();
    let _ = h.wait();
    bail!("Google no dio la dirección para autorizar. Revisa el internet e intenta otra vez.")
}

pub fn seguir_youtube(m: &str) -> Value {
    let t = if tiene_canal(m) { read_lossy(&registro(m)).unwrap_or_default() } else { String::new() };
    let tras = |k: &str| t.split_once(k).map(|x| x.1.trim().lines().next().unwrap_or("").to_string());
    match (tras("CONECTADO:"), tras("ERROR:")) {
        (Some(d), _) => json!({"estado": "conectada", "detalle": d}),
        (_, Some(e)) => json!({"estado": "error", "detalle": explicar(&e)}),
        _ => json!({"estado": "esperando", "detalle": ""}),
    }
}

pub fn guardar_marca(datos: &Value, m: &str) -> Result<String> {
    let campos = ["nombre", "youtube_usuario", "youtube", "facebook", "instagram", "tiktok"];
    let mut d = json!({});
    for k in campos {
        d[k] = json!(gs(datos, k).trim());
    }
    for k in ["youtube_usuario", "instagram", "tiktok"] {
        let v = gs(&d, k).trim_start_matches('@').to_string();
        if !v.is_empty() && !re!(r"^[\w.\-]{1,60}$").is_match(&v) {
            bail!("El usuario «{}» no es válido: pon solo el nombre de usuario, sin enlace.", cut(&v, 40));
        }
        d[k] = json!(v);
    }
    if gb(&d, "youtube") && !re!(r"^UC[A-Za-z0-9_-]{22}$").is_match(&gs(&d, "youtube")) {
        bail!("{}", tx!("conexiones.guardar_marca.t"));
    }
    let nombre = gs(&d, "nombre");
    if nombre.is_empty() || nombre.chars().count() > 60 {
        bail!("Falta el nombre de la marca.");
    }
    if !REDES.iter().any(|(_, k)| gb(&d, k)) {
        bail!("Pon al menos una red social.");
    }
    let _l = IO.lock().unwrap_or_else(|e| e.into_inner());
    let mut todas = cuentas::todas();
    let id = if m.is_empty() {
        let id = cut(&ideas::normal(&nombre).replace(' ', ""), 24);
        let mismo = |c: &Value| gs(c, "nombre").to_lowercase() == nombre.to_lowercase();
        if id.is_empty() || todas.contains_key(&id) || dato!("cuentas", "MARCA_POR_ORIGEN").get(&id).is_some() || todas.values().any(mismo) {
            bail!("Ya hay una marca con ese nombre.");
        }
        id
    } else if todas.contains_key(m) {
        m.to_string()
    } else {
        bail!("Esa marca no existe.");
    };
    for (otra, c) in todas.iter().filter(|x| *x.0 != id) {
        for k in &campos[1..] {
            let v = gs(&d, k);
            if !v.is_empty() && v.to_lowercase() == gs(c, k).to_lowercase() {
                bail!("«{v}» ya está en la marca {}.", if gb(c, "nombre") { gs(c, "nombre") } else { otra.clone() });
            }
        }
    }
    let mut n = json!({"origen": id});
    for (k, v) in todas.get(&id).and_then(Value::as_object).into_iter().flatten().filter(|x| !campos.contains(&x.0.as_str())) {
        n[k] = v.clone();
    }
    for k in campos.iter().filter(|k| gb(&d, k)) {
        n[*k] = d[*k].clone();
    }
    todas.insert(id.clone(), n);
    write_json(&cuentas::archivo(), &Value::Object(todas))?;
    Ok(id)
}

/// Agrega a una marca su cuenta de Facebook, Instagram o TikTok y la conecta con la clave que ya está guardada.
/// `falta` dice qué clave hay que renovar o pegar para terminar.
pub fn agregar(m: &str, red: &str, usuario: &str) -> Result<Value> {
    let c = cuentas::cuentas().get(m).cloned().ok_or_else(|| anyhow!("Esa marca no existe."))?;
    let usuario = usuario.trim().trim_start_matches('@');
    if !["facebook", "instagram", "tiktok"].contains(&red) || usuario.is_empty() {
        bail!("Escribe el usuario de la cuenta.");
    }
    let clave = cuentas::valor(if red == "tiktok" { "BUFFER_API_KEY" } else { "META_USER_TOKEN" });
    if red == "tiktok" && !clave.is_empty() {
        let n = tiktok::canal(&clave, usuario)?.2;
        if n.trim_start_matches('@').to_lowercase() != usuario.to_lowercase() {
            bail!("En Buffer todavía no está @{usuario}. Conéctala ahí y vuelve a intentar.");
        }
    }
    let mut d = c;
    d[red] = json!(usuario);
    guardar_marca(&d, m)?;
    if red != "tiktok" && !clave.is_empty() {
        // Si la clave ya no sirve o no ve la página, la cuenta queda guardada y se pide la clave
        let _ = cuentas::conectar_meta_cuentas(&clave);
    }
    let lista = cuentas::conectada(m, red);
    if lista {
        revisar(m, red);
        construye::soltar_espera();
    }
    Ok(json!({"ok": lista, "falta": if lista { "" } else if red == "tiktok" { "tiktok" } else { "meta" }}))
}

fn reintentando() -> bool {
    REINTENTO.lock().unwrap_or_else(|e| e.into_inner()).as_mut().is_some_and(|c| matches!(c.try_wait(), Ok(None)))
}

/// Vuelve a agendar lo que falló o quedó sin agendar.
pub fn reintentar() -> Result<bool> {
    if reintentando() {
        return Ok(false);
    }
    let f = logs().join("agendar-marcas.log");
    rm(&f);
    *REINTENTO.lock().unwrap_or_else(|e| e.into_inner()) = Some(lanzar(&mut args(&ps(&yo()), &sv!["agendar", "--todos"]), &f)?);
    Ok(true)
}

/// `trendverso conectar youtube <marca>` | `meta` | `tiktok` (solo comprueba)
pub fn main(a: &[String]) -> Result<()> {
    match a.first().map(String::as_str) {
        Some("youtube") => {
            let marcas: Vec<String> = match a.get(1) {
                Some(m) => vec![m.clone()],
                None => cuentas::cuentas().keys().filter(|m| tiene_canal(m)).cloned().collect(),
            };
            for m in marcas {
                match youtube::conectar(&m) {
                    Ok(c) => println!("CONECTADO: {}", vs(&c)),
                    Err(e) => println!("ERROR: {}", explicar(&e.to_string())),
                }
            }
        }
        Some("tiktok") => println!("TikTok por Buffer CONECTADO: {}", crate::tiktok::canal(&cuentas::valor("BUFFER_API_KEY"), "")?.2),
        Some("meta") => cuentas::conectar_meta_cuentas(&cuentas::valor("META_USER_TOKEN"))?.iter().for_each(|l| println!("{l}")),
        _ => bail!("Uso: trendverso conectar youtube [marca] | meta | tiktok"),
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn errores_claros_y_sin_claves() {
        assert!(explicar("HttpError 400: uploadLimitExceeded").contains("límite diario"));
        assert!(explicar("Error validating access token: Session has expired").contains("Clave de Meta"));
        assert!(explicar("Access token is not valid").contains("Buffer"));
        assert_eq!(explicar("falló https://x.y/z?access_token=abc123&b=1"), "falló https://x.y/z?access_token=…&b=1");
    }
}
