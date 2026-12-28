//! YouTube Data API v3: subir, programar, comentarios y permisos de cada canal. Nunca muestra los accesos.
//! Los accesos se guardan en credentials/ con el mismo formato que usaba la versión en Python.
use crate::config::*;
use crate::util::*;
use crate::{cuentas, http, log, sv};
use anyhow::{Context, Result, anyhow, bail};
use base64::Engine;
use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use chrono::{Duration, NaiveDateTime, Utc};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

const SCOPES: [&str; 3] = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
];
const API: &str = "https://www.googleapis.com/youtube/v3";
const SUBIR: &str = "https://www.googleapis.com/upload/youtube/v3";

pub fn client_secret() -> Option<PathBuf> {
    let p = cuentas::valor("YOUTUBE_CLIENT_SECRETS");
    [ROOT.join(if p.is_empty() { "credentials/youtube_client_secret.json".into() } else { p }), root("credentials/youtube_client_secret.json")]
        .into_iter()
        .find(|p| p.is_file())
}

fn vencido(e: &str) -> bool {
    let e = e.trim_end_matches('Z').split('.').next().unwrap_or("");
    // Se renueva un poco antes, para que no venza a mitad de una subida
    NaiveDateTime::parse_from_str(e, "%Y-%m-%dT%H:%M:%S").is_ok_and(|e| Utc::now().naive_utc() > e - Duration::seconds(225))
}

fn vence(r: &Value) -> String {
    (Utc::now().naive_utc() + Duration::seconds(gi(r, "expires_in").max(0))).format("%Y-%m-%dT%H:%M:%SZ").to_string()
}

fn pedir_token(url: &str, p: &[(&str, &str)]) -> Result<Value> {
    if !url.starts_with("https://") {
        bail!("La dirección de Google no es segura.");
    }
    let r = http::post(url, &[("Content-Type", "application/x-www-form-urlencoded")], http::form(p).as_bytes(), 60)?;
    let j = r.json().unwrap_or_default();
    if !r.ok() || !gb(&j, "access_token") {
        bail!("Google no renovó el acceso ({} {})", gsd(&j, "error", &r.code.to_string()), gs(&j, "error_description"));
    }
    Ok(j)
}

/// El motivo (uploadLimitExceeded, quotaExceeded…) va en el mensaje: de él dependen los avisos.
fn check(r: http::Resp) -> Result<Value> {
    if r.ok() {
        return r.json();
    }
    let e = r.json().map(|j| j["error"].clone()).unwrap_or_default();
    let why: Vec<String> = arr(&e, "errors").iter().map(|x| gs(x, "reason")).filter(|x| !x.is_empty()).collect();
    bail!("YouTube HTTP {}: {} [{}]", r.code, gsd(&e, "message", "sin detalle"), why.join(", "))
}

/// Canal con su acceso.
pub struct Yt {
    archivo: PathBuf,
}

pub struct Subida<'a> {
    pub video: &'a Path,
    pub titulo: &'a str,
    pub texto: &'a str,
    pub tags: Vec<String>,
    pub privacidad: &'a str,
    /// Fecha UTC si va programado
    pub fecha: Option<String>,
}

fn estado_video(privacidad: &str, fecha: Option<&str>) -> Value {
    let mut st = json!({"privacyStatus": privacidad, "selfDeclaredMadeForKids": false, "containsSyntheticMedia": true});
    if let Some(f) = fecha {
        st["privacyStatus"] = json!("private");
        st["publishAt"] = json!(f);
    }
    st
}

impl Yt {
    pub fn de(marca: &str) -> Result<Yt> {
        let archivo = cuentas::token_youtube(marca).with_context(|| format!("El canal de YouTube de {marca} no está conectado todavía."))?;
        Ok(Yt { archivo })
    }

    pub fn permisos(&self) -> Vec<String> {
        strs(&read_json(&self.archivo).unwrap_or_default(), "scopes")
    }

    /// Puede ver y responder comentarios, y poner subtítulos.
    pub fn completo(&self) -> bool {
        self.permisos().iter().any(|p| p == SCOPES[2])
    }

    /// Acceso vigente; lo renueva y lo guarda si venció.
    fn auth(&self) -> Result<String> {
        static L: Mutex<()> = Mutex::new(());
        let _g = L.lock().unwrap_or_else(|e| e.into_inner());
        let mut t = read_json(&self.archivo).context("No pude leer el acceso de YouTube.")?;
        if vencido(&gs(&t, "expiry")) || !gb(&t, "token") {
            let r = pedir_token(
                &gsd(&t, "token_uri", "https://oauth2.googleapis.com/token"),
                &[
                    ("grant_type", "refresh_token"),
                    ("refresh_token", &gs(&t, "refresh_token")),
                    ("client_id", &gs(&t, "client_id")),
                    ("client_secret", &gs(&t, "client_secret")),
                ],
            )?;
            t["token"] = r["access_token"].clone();
            t["expiry"] = json!(vence(&r));
            if gb(&r, "refresh_token") {
                t["refresh_token"] = r["refresh_token"].clone();
            }
            write_secret(&self.archivo, t.to_string().as_bytes())?;
        }
        Ok(format!("Bearer {}", gs(&t, "token")))
    }

    pub fn get(&self, que: &str, p: &[(&str, &str)]) -> Result<Value> {
        check(http::get(&format!("{API}/{que}?{}", http::form(p)), &[("Authorization", &self.auth()?)], 60)?)
    }

    pub fn canal(&self) -> Result<Option<Value>> {
        Ok(arr(&self.get("channels", &[("part", "snippet"), ("mine", "true")])?, "items").first().cloned())
    }

    pub fn subir(&self, s: &Subida) -> Result<String> {
        let size = std::fs::metadata(s.video)?.len().to_string();
        let auth = self.auth()?;
        let body = json!({
            "snippet": {"title": cut(s.titulo, 100), "description": s.texto, "tags": s.tags, "categoryId": "24"},
            "status": estado_video(s.privacidad, s.fecha.as_deref()),
        });
        let ini = http::post_json(
            &format!("{SUBIR}/videos?uploadType=resumable&part=snippet%2Cstatus"),
            &[("Authorization", &auth), ("X-Upload-Content-Type", "video/mp4"), ("X-Upload-Content-Length", &size)],
            &body,
            60,
        )?;
        let a = ini.location.clone();
        check(ini)?;
        if !a.starts_with("https://") {
            bail!("YouTube no abrió la subida.");
        }
        let h = [("Authorization", auth.as_str()), ("Content-Type", "video/mp4"), ("Content-Length", size.as_str())];
        let id = gs(&check(http::put_file(&a, &h, s.video, 3600)?)?, "id");
        if id.is_empty() {
            bail!("YouTube no confirmó el video.");
        }
        Ok(id)
    }

    pub fn miniatura(&self, id: &str, img: &[u8], tipo: &str) -> Result<()> {
        let url = format!("{SUBIR}/thumbnails/set?uploadType=media&videoId={}", http::quote(id));
        check(http::post(&url, &[("Authorization", &self.auth()?), ("Content-Type", tipo)], img, 300)?).map(|_| ())
    }

    pub fn subtitulos(&self, id: &str, srt: &Path) -> Result<()> {
        let info = json!({"snippet": {"videoId": id, "language": "es", "name": "Español", "isDraft": false}});
        let b = format!("trendverso{}", epoch() as u64);
        let mut d = format!("--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{info}\r\n--{b}\r\nContent-Type: application/octet-stream\r\n\r\n").into_bytes();
        d.extend(std::fs::read(srt)?);
        d.extend(format!("\r\n--{b}--\r\n").bytes());
        let h = [("Authorization", self.auth()?), ("Content-Type", format!("multipart/related; boundary={b}"))];
        let h: Vec<(&str, &str)> = h.iter().map(|x| (x.0, x.1.as_str())).collect();
        check(http::post(&format!("{SUBIR}/captions?uploadType=multipart&part=snippet"), &h, &d, 300)?).map(|_| ())
    }

    fn put(&self, que: &str, body: &Value) -> Result<Value> {
        let h = [("Authorization", self.auth()?)];
        check(http::put(&format!("{API}/{que}"), &[("Authorization", &h[0].1), ("Content-Type", "application/json")], body.to_string().as_bytes(), 60)?)
    }

    /// Cambia la fecha (en UTC) de un video que todavía está programado.
    pub fn mover_fecha(&self, id: &str, utc: &str) -> Result<()> {
        let ver = || -> Result<Value> {
            let r = self.get("videos", &[("part", "status"), ("id", id)])?;
            Ok(arr(&r, "items").first().context("Ese video ya no está en YouTube.")?["status"].clone())
        };
        let st = ver()?;
        if gs(&st, "privacyStatus") != "private" || !gb(&st, "publishAt") {
            bail!("Ese video ya no está programado en YouTube.");
        }
        let nuevo = json!({
            "privacyStatus": "private", "publishAt": utc, "selfDeclaredMadeForKids": gb(&st, "selfDeclaredMadeForKids"),
            "license": st["license"], "embeddable": st["embeddable"], "publicStatsViewable": st["publicStatsViewable"],
            // Lo que no se manda se pierde: la marca de contenido hecho con IA se conserva
            "containsSyntheticMedia": st["containsSyntheticMedia"].as_bool().unwrap_or(true),
        });
        self.put("videos?part=status", &json!({"id": id, "status": nuevo}))?;
        for _ in 0..6 {
            if gs(&ver()?, "publishAt") == utc {
                return Ok(());
            }
            std::thread::sleep(std::time::Duration::from_secs(5));
        }
        bail!("YouTube no confirmó la fecha nueva.")
    }

    /// Quita la fecha a un video programado y lo deja privado. Falso si ya es público.
    pub fn quitar_fecha(&self, id: &str) -> Result<Option<bool>> {
        let ver = || -> Result<Value> {
            let r = self.get("videos", &[("part", "status"), ("id", id)])?;
            Ok(arr(&r, "items").first().context("Ese video ya no está en YouTube.")?["status"].clone())
        };
        let st = ver()?;
        if gs(&st, "privacyStatus") != "private" {
            return Ok(None);
        }
        let nuevo = json!({"privacyStatus": "private", "selfDeclaredMadeForKids": gb(&st, "selfDeclaredMadeForKids")});
        self.put("videos?part=status", &json!({"id": id, "status": nuevo}))?;
        // YouTube tarda unos segundos en mostrar el cambio
        for _ in 0..6 {
            if ver()?.get("publishAt").is_none() {
                return Ok(Some(true));
            }
            std::thread::sleep(std::time::Duration::from_secs(5));
        }
        Ok(Some(false))
    }

    pub fn borrar(&self, id: &str) -> Result<()> {
        let u = format!("{API}/videos?id={}", http::quote(id));
        let r = http::delete(&u, &[("Authorization", &self.auth()?)], 60)?;
        if r.ok() { Ok(()) } else { check(r).map(|_| ()) }
    }

    pub fn responder(&self, a: &str, texto: &str) -> Result<()> {
        let b = json!({"snippet": {"parentId": a, "textOriginal": texto}});
        check(http::post_json(&format!("{API}/comments?part=snippet"), &[("Authorization", &self.auth()?)], &b, 60)?).map(|_| ())
    }
}

// --- Permiso --------------------------------------------------------------------------------

fn azar() -> Result<String> {
    Ok(URL_SAFE_NO_PAD.encode(random::<48>()?))
}

/// Espera la vuelta de Google en esta Mac y devuelve el código.
fn esperar(srv: std::net::TcpListener, state: &str) -> Result<String> {
    srv.set_nonblocking(true)?;
    let t0 = epoch();
    while epoch() - t0 < 1500.0 {
        let mut c = match srv.accept() {
            Ok((c, _)) => c,
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => {
                std::thread::sleep(std::time::Duration::from_millis(200));
                continue;
            }
            Err(e) => return Err(e.into()),
        };
        c.set_nonblocking(false)?;
        c.set_read_timeout(Some(std::time::Duration::from_secs(10)))?;
        let mut l = String::new();
        if BufReader::new(&c).read_line(&mut l).is_err() {
            continue;
        }
        let q = http::consulta(l.split_whitespace().nth(1).and_then(|p| p.split_once('?')).map_or("", |p| p.1));
        let mia = q.get("state").map(String::as_str) == Some(state);
        let msg = if mia && q.contains_key("code") {
            "Listo. YouTube quedó autorizado; ya puedes cerrar esta ventana."
        } else {
            "No se completó la conexión."
        };
        let _ = write!(
            c,
            "HTTP/1.1 200 OK\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{msg}",
            msg.len()
        );
        if mia {
            return q.get("code").cloned().ok_or_else(|| anyhow!("Google no dio el permiso: {}", q.get("error").cloned().unwrap_or_default()));
        }
    }
    bail!("Se cerró la espera de Google.")
}

/// Pide permiso en el navegador y guarda el acceso, solo si el canal es el de esa marca.
pub fn conectar(marca: &str) -> Result<Value> {
    let mut todas = cuentas::todas();
    if !todas.contains_key(marca) {
        bail!("No existe la marca {marca}.");
    }
    let raw = read_json(&client_secret().context("Falta credentials/youtube_client_secret.json")?).context("youtube_client_secret.json no se puede leer.")?;
    let app = raw.get("installed").or(raw.get("web")).context("youtube_client_secret.json no es de una app de escritorio.")?;
    let (id, secreto) = (gs(app, "client_id"), gs(app, "client_secret"));
    let token_uri = gsd(app, "token_uri", "https://oauth2.googleapis.com/token");
    let srv = std::net::TcpListener::bind("127.0.0.1:0")?;
    let vuelta = format!("http://localhost:{}/", srv.local_addr()?.port());
    let (state, ver) = (azar()?, azar()?);
    let url = format!(
        "{}?{}",
        gsd(app, "auth_uri", "https://accounts.google.com/o/oauth2/auth"),
        http::form(&[
            ("response_type", "code"),
            ("client_id", &id),
            ("redirect_uri", &vuelta),
            ("scope", &SCOPES.join(" ")),
            ("state", &state),
            ("code_challenge", &URL_SAFE_NO_PAD.encode(Sha256::digest(ver.as_bytes()))),
            ("code_challenge_method", "S256"),
            ("access_type", "offline"),
            ("prompt", "select_account consent"),
        ])
    );
    println!("ABRIR: {url}");
    if env("TV_OAUTH_URL") != "1" {
        let _ = run(&mut args("open", &sv![url]), None, 20);
    }
    let code = esperar(srv, &state)?;
    let r = pedir_token(
        &token_uri,
        &[
            ("grant_type", "authorization_code"),
            ("code", &code),
            ("redirect_uri", &vuelta),
            ("client_id", &id),
            ("client_secret", &secreto),
            ("code_verifier", &ver),
        ],
    )?;
    let t = json!({
        "token": r["access_token"], "refresh_token": r["refresh_token"], "token_uri": token_uri, "client_id": id, "client_secret": secreto,
        "scopes": gs(&r, "scope").split_whitespace().collect::<Vec<_>>(), "universe_domain": "googleapis.com", "account": "", "expiry": vence(&r),
    });
    let auth = format!("Bearer {}", gs(&t, "token"));
    let c = check(http::get(&format!("{API}/channels?part=snippet&mine=true"), &[("Authorization", &auth)], 60)?)?;
    let ch = arr(&c, "items").first().cloned().unwrap_or_default();
    let (canal, nombre) = (gs(&ch, "id"), gs(&ch["snippet"], "title"));
    if canal.is_empty() {
        bail!("Esa cuenta de Google no tiene canal de YouTube. No guardé nada.");
    }
    let esperado = gs(&todas[marca], "youtube");
    // El usuario lo da el propio canal: no hay que escribirlo antes
    if !gb(&todas[marca], "youtube_usuario") {
        todas[marca]["youtube_usuario"] = json!(gsd(&ch["snippet"], "customUrl", &nombre).trim_start_matches('@'));
    }
    if esperado.is_empty() {
        if let Some(c) = todas.values().find(|c| gs(c, "youtube") == canal) {
            bail!("Ese canal ya es de {}. No guardé nada.", gs(c, "nombre"));
        }
        todas[marca]["youtube"] = json!(canal);
        write_json(&cuentas::archivo(), &Value::Object(todas))?;
    } else if canal != esperado {
        bail!("Se autorizó el canal «{nombre}», no el de {marca}. No guardé nada.");
    }
    let f = if marca == "marvel" { "youtube_token_live.json".into() } else { format!("youtube_token_{marca}.json") };
    write_secret(&root("credentials").join(f), t.to_string().as_bytes())?;
    log!("social", "YouTube de {marca} conectado: {nombre}");
    Ok(json!({"connected": true, "channel_id": canal, "channel_title": nombre}))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn vencimiento() {
        assert!(vencido("2020-01-01T00:00:00.123456Z"));
        assert!(!vencido("2999-01-01T00:00:00Z") && !vencido(""));
    }

    #[test]
    fn programado_siempre_privado() {
        let s = estado_video("public", Some("2030-01-01T12:00:00Z"));
        assert_eq!((gs(&s, "privacyStatus"), gs(&s, "publishAt")), ("private".into(), "2030-01-01T12:00:00Z".into()));
        assert!(estado_video("public", None).get("publishAt").is_none());
    }
}
