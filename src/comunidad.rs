//! Pantalla Comunidad: comentarios, vistas y consejos. Nada se responde sin que lo envíe una persona.
use crate::conexiones::explicar;
use crate::config::*;
use crate::cuentas;
use crate::ia::Pedido;
use crate::textos::dumps;
use crate::util::*;
use crate::{dato, log, meta, re, redes, tx, youtube};
use anyhow::{Result, bail};
use chrono::{DateTime, Duration};
use serde_json::{Map, Value, json};
use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::{Mutex, MutexGuard};

const TOPE: usize = 1500;

static IO: Mutex<()> = Mutex::new(());
/// Tarea en marcha (vacío si no hay) y último intento de leer.
static TAREA: Mutex<(String, String)> = Mutex::new((String::new(), String::new()));

fn io() -> MutexGuard<'static, ()> {
    IO.lock().unwrap_or_else(|e| e.into_inner())
}
fn tarea() -> MutexGuard<'static, (String, String)> {
    TAREA.lock().unwrap_or_else(|e| e.into_inner())
}

fn archivo() -> PathBuf {
    logs().join("comunidad.json")
}

fn datos() -> Value {
    let d = read_json(&archivo()).unwrap_or_default();
    let u = |k: &str, v: Value| if truthy(d.get(k)) { d[k].clone() } else { v };
    json!({
        "comentarios": u("comentarios", json!({})), "videos": u("videos", json!({})), "cuentas": u("cuentas", json!({})),
        "revisado": gs(&d, "revisado"), "aviso": gs(&d, "aviso"), "recomendaciones": u("recomendaciones", json!([])),
        "recomendado": gs(&d, "recomendado"),
    })
}

fn guardar(d: &mut Value) -> Result<()> {
    if let Some(m) = d["comentarios"].as_object_mut().filter(|m| m.len() > TOPE) {
        let mut v: Vec<(String, Value)> = std::mem::take(m).into_iter().collect();
        v.sort_by_key(|x| gs(&x.1, "fecha"));
        v.drain(..v.len() - TOPE);
        m.extend(v);
    }
    write_secret(&archivo(), crate::textos::dumps_in(d, 1).as_bytes())
}

/// Cambia los datos sin que otra tarea se meta en medio.
fn con<T>(f: impl FnOnce(&mut Value) -> Result<T>) -> Result<T> {
    let _l = io();
    let mut d = datos();
    let r = f(&mut d)?;
    guardar(&mut d)?;
    Ok(r)
}

fn ahora() -> String {
    redes::corta(redes::ahora())
}
fn hace(d: Duration) -> String {
    redes::corta(redes::ahora() - d)
}

fn iso(s: &str) -> String {
    let s = re!(r"([+-]\d\d)(\d\d)$").replace(s, "$1:$2");
    DateTime::parse_from_rfc3339(&s).map_or(String::new(), |d| redes::corta(d.with_timezone(&redes::zona())))
}

fn linea(t: &str) -> String {
    cut(t.split('\n').next().unwrap_or(""), 120)
}

struct Leido {
    com: Vec<Value>,
    videos: Vec<Value>,
    cuenta: Value,
}

fn leer_youtube(m: &str, c: &Value) -> Result<Leido> {
    let y = youtube::Yt::de(m)?;
    let canal = gs(c, "youtube");
    let lista = format!("UU{}", canal.get(2..).unwrap_or(""));
    let est = y.get("channels", &[("part", "statistics"), ("id", &canal)])?;
    let seg = gi(&est["items"][0]["statistics"], "subscriberCount");
    let (mut ids, mut pag) = (vec![], String::new());
    for _ in 0..2 {
        let mut p = vec![("part", "contentDetails"), ("playlistId", lista.as_str()), ("maxResults", "50")];
        if !pag.is_empty() {
            p.push(("pageToken", &pag));
        }
        let r = y.get("playlistItems", &p)?;
        ids.extend(arr(&r, "items").iter().map(|i| gs(&i["contentDetails"], "videoId")));
        pag = gs(&r, "nextPageToken");
        if pag.is_empty() {
            break;
        }
    }
    let mut videos = vec![];
    for l in ids.chunks(50) {
        for v in arr(&y.get("videos", &[("part", "snippet,statistics,status"), ("id", &l.join(","))])?, "items") {
            if gs(&v["status"], "privacyStatus") == "public" {
                let s = &v["statistics"];
                videos.push(json!({
                    "id": v["id"], "titulo": v["snippet"]["title"], "fecha": iso(&gs(&v["snippet"], "publishedAt")),
                    "enlace": format!("https://www.youtube.com/watch?v={}", gs(v, "id")), "vistas": gi(s, "viewCount"),
                    "likes": gi(s, "likeCount"), "comentarios": gi(s, "commentCount"),
                }));
            }
        }
    }
    if !y.completo() {
        let falta = "Reconecta el canal en Conexiones y acepta el permiso para ver y responder comentarios.";
        return Ok(Leido { com: vec![], videos, cuenta: json!({"seguidores": seg, "leer": false, "responder": false, "falta": falta}) });
    }
    let (mut com, mut pag) = (vec![], String::new());
    for _ in 0..3 {
        let mut p = vec![
            ("part", "snippet,replies"),
            ("allThreadsRelatedToChannelId", canal.as_str()),
            ("order", "time"),
            ("maxResults", "100"),
            ("textFormat", "plainText"),
        ];
        if !pag.is_empty() {
            p.push(("pageToken", &pag));
        }
        let r = y.get("commentThreads", &p)?;
        let mio = |s: &Value| gs(&s["authorChannelId"], "value") == canal;
        for h in arr(&r, "items") {
            let (t, vid) = (&h["snippet"]["topLevelComment"], gs(&h["snippet"], "videoId"));
            let s = &t["snippet"];
            com.push(json!({
                "rid": t["id"], "video": videos.iter().find(|v| gs(v, "id") == vid).map_or("Canal".into(), |v| gs(v, "titulo")),
                "enlace": format!("https://www.youtube.com/watch?v={vid}&lc={}", gs(t, "id")), "autor": gs(s, "authorDisplayName"),
                "propio": mio(s), "texto": gs(s, "textDisplay"), "fecha": iso(&gs(s, "publishedAt")), "likes": gi(s, "likeCount"),
                "contestado": arr(&h["replies"], "comments").iter().any(|x| mio(&x["snippet"])),
            }));
        }
        pag = gs(&r, "nextPageToken");
        if pag.is_empty() {
            break;
        }
    }
    Ok(Leido { com, videos, cuenta: json!({"seguidores": seg, "leer": true, "responder": true, "falta": ""}) })
}

fn lista(ruta: &str, tok: &str, p: &[(&str, &str)]) -> Result<Vec<Value>> {
    Ok(arr(&meta::get(ruta, tok, p)?, "data").to_vec())
}

/// Permisos de la clave y seguidores de la cuenta.
fn cuenta_meta(red: &str, id: &str, tok: &str) -> Result<Value> {
    let u = cuentas::valor("META_USER_TOKEN");
    let hay = strs(&meta::revisar_clave(tok, if u.is_empty() { tok } else { &u })?, "scopes");
    let need = &dato!("comunidad", "PERMISOS_META")[red];
    let tiene = |k: &str| hay.contains(&gs(need, k));
    let mut falta: Vec<String> = ["leer", "responder"].iter().filter(|k| !tiene(k)).map(|k| gs(need, k)).collect();
    falta.sort();
    falta.dedup();
    let seg = meta::get(id, tok, &[("fields", "followers_count")]).map_or(0, |r| gi(&r, "followers_count"));
    let falta = if falta.is_empty() { String::new() } else { format!("Falta el permiso {} en la clave de Meta.", falta.join(" y ")) };
    Ok(json!({
        "leer": tiene("leer"), "responder": tiene("responder"), "falta": falta,
        "insights": hay.iter().any(|h| h == "instagram_manage_insights"), "seguidores": seg,
    }))
}

fn leer_facebook(m: &str, _: &Value) -> Result<Leido> {
    let (page, tok, _) = cuentas::creds_meta(m, "facebook")?;
    let cuenta = cuenta_meta("facebook", &page, &tok)?;
    // Un video programado se creó antes de salir: vale la hora en que se publicó
    let salio: HashMap<String, String> = redes::trabajos()
        .iter()
        .filter(|j| gs(j, "platform") == "facebook")
        .map(|j| (gs(j, "remote_id"), cut(&gs(j, "scheduled_at"), 16)))
        .collect();
    let total = |v: &Value, k: &str| gi(&v[k]["summary"], "total_count");
    let videos: Vec<Value> = lista(&format!("{page}/videos"), &tok, &[("fields", tx!("comunidad.leer_facebook.campos")), ("limit", "40")])?
        .iter()
        .filter(|v| v["published"] != json!(false))
        .map(|v| {
            let id = gs(v, "id");
            let e = gs(v, "permalink_url");
            json!({
                "id": id, "titulo": linea(&gsd(v, "title", &gsd(v, "description", "Video"))),
                "fecha": iso(&gs(v, "created_time")).max(salio.get(&id).cloned().unwrap_or_default()),
                "enlace": if e.starts_with('/') { format!("https://www.facebook.com{e}") } else { e }, "vistas": gi(v, "views"),
                "likes": total(v, "likes"), "comentarios": total(v, "comments"),
            })
        })
        .collect();
    let mut com = vec![];
    for v in videos.iter().filter(|v| gb(&cuenta, "leer") && gi(v, "comentarios") > 0) {
        let p = [
            ("fields", "id,message,created_time,from,like_count,permalink_url,comments.limit(25){from}"),
            ("filter", "toplevel"),
            ("order", "reverse_chronological"),
            ("limit", "100"),
        ];
        for x in lista(&format!("{}/comments", gs(v, "id")), &tok, &p)? {
            com.push(json!({
                "rid": x["id"], "video": v["titulo"], "enlace": gsd(&x, "permalink_url", &gs(v, "enlace")),
                "autor": gsd(&x["from"], "name", "Persona de Facebook"), "propio": gs(&x["from"], "id") == page, "texto": gs(&x, "message"),
                "fecha": iso(&gs(&x, "created_time")), "likes": gi(&x, "like_count"),
                "contestado": arr(&x["comments"], "data").iter().any(|r| gs(&r["from"], "id") == page),
            }));
        }
    }
    Ok(Leido { com, videos, cuenta })
}

fn leer_instagram(m: &str, c: &Value) -> Result<Leido> {
    let (_, tok, ig) = cuentas::creds_meta(m, "instagram")?;
    let cuenta = cuenta_meta("instagram", &ig, &tok)?;
    let yo = gs(c, "instagram").to_lowercase();
    let (mut com, mut videos) = (vec![], vec![]);
    let campos = "id,caption,permalink,timestamp,like_count,comments_count";
    for v in lista(&format!("{ig}/media"), &tok, &[("fields", campos), ("limit", "40")])? {
        let (id, fecha) = (gs(&v, "id"), iso(&gs(&v, "timestamp")));
        // Las vistas se piden una por una: solo las de los últimos días
        let vistas = if videos.len() < 12 || fecha >= hace(Duration::days(9)) {
            meta::get(&format!("{id}/insights"), &tok, &[("metric", "views")]).map_or(0, |r| gi(&r["data"][0]["values"][0], "value"))
        } else {
            0
        };
        let f = json!({
            "id": id, "titulo": linea(&gsd(&v, "caption", "Reel")), "fecha": fecha, "enlace": gs(&v, "permalink"), "vistas": vistas,
            "likes": gi(&v, "like_count"), "comentarios": gi(&v, "comments_count"),
        });
        if gb(&cuenta, "leer") && gi(&f, "comentarios") > 0 {
            let p = [("fields", "id,text,username,timestamp,like_count,replies{username}"), ("limit", "50")];
            for x in lista(&format!("{id}/comments"), &tok, &p)? {
                com.push(json!({
                    "rid": x["id"], "video": f["titulo"], "enlace": f["enlace"], "autor": gsd(&x, "username", "Persona de Instagram"),
                    "propio": gs(&x, "username").to_lowercase() == yo, "texto": gs(&x, "text"), "fecha": iso(&gs(&x, "timestamp")),
                    "likes": gi(&x, "like_count"),
                    "contestado": arr(&x["replies"], "data").iter().any(|r| gs(r, "username").to_lowercase() == yo),
                }));
            }
        }
        videos.push(f);
    }
    Ok(Leido { com, videos, cuenta })
}

/// Une lo leído con lo guardado: conserva el estado y el borrador de cada comentario.
fn mezclar(d: &mut Value, m: &str, red: &str, l: Leido) {
    let corte = hace(Duration::days(60));
    for mut x in l.com {
        let o = x.as_object_mut().unwrap();
        let (propio, contestado) = (o.remove("propio") == Some(json!(true)), o.remove("contestado") == Some(json!(true)));
        let t = gs(&x, "texto");
        if propio || t.trim().is_empty() || gs(&x, "fecha") < corte {
            continue;
        }
        let k = format!("{red}:{}", gs(&x, "rid"));
        x["texto"] = json!(cut(&t, 2000));
        x["marca"] = json!(m);
        x["red"] = json!(red);
        let viejo = d["comentarios"].get(&k).cloned();
        let mut n = viejo.unwrap_or(json!({"estado": "nuevo", "tipo": "", "sugerencia": "", "idea": ""}));
        poner(&mut n, x);
        if contestado && gs(&n, "estado") == "nuevo" {
            n["estado"] = json!("respondido");
        }
        d["comentarios"][k] = n;
    }
    d["videos"][format!("{m}/{red}")] = json!(l.videos);
    let mut c = l.cuenta;
    poner(&mut c, json!({"error": "", "fecha": ahora()}));
    d["cuentas"][format!("{m}/{red}")] = c;
}

fn poner(a: &mut Value, b: Value) {
    if let (Some(a), Value::Object(b)) = (a.as_object_mut(), b) {
        a.extend(b);
    }
}

fn leer_todo() -> Result<()> {
    for (m, c) in cuentas::cuentas() {
        for red in ["youtube", "facebook", "instagram"] {
            if !gb(&c, red) || !cuentas::conectada(&m, red) {
                continue;
            }
            let r = match red {
                "youtube" => leer_youtube(&m, &c),
                "facebook" => leer_facebook(&m, &c),
                _ => leer_instagram(&m, &c),
            };
            con(|d| {
                match r {
                    Ok(l) => mezclar(d, &m, red, l),
                    Err(e) => {
                        let e = explicar(&e.to_string());
                        d["cuentas"][format!("{m}/{red}")] = json!({"leer": false, "responder": false, "falta": "", "error": e, "fecha": ahora()});
                    }
                }
                Ok(())
            })?;
        }
    }
    con(|d| {
        d["revisado"] = json!(ahora());
        Ok(())
    })
}

fn modelo() -> String {
    env_or("MODEL_COMUNIDAD", "sonnet")
}

/// Escribe borradores de respuesta para los comentarios nuevos (o los que se pidan).
fn sugerir(ids: &[String]) -> Result<()> {
    let todos = {
        let _l = io();
        datos()["comentarios"].take()
    };
    let toca = |k: &String, c: &Value| if ids.is_empty() { gs(c, "estado") == "nuevo" && !gb(c, "tipo") } else { ids.contains(k) };
    let mut v: Vec<(&String, &Value)> = todos.as_object().into_iter().flatten().filter(|(k, c)| toca(k, c)).collect();
    v.sort_by_key(|x| std::cmp::Reverse(gs(x.1, "fecha")));
    let mut marcas: Vec<String> = vec![];
    v.iter().map(|x| gs(x.1, "marca")).for_each(|m| if !marcas.contains(&m) { marcas.push(m) });
    let s = Settings::load();
    for m in marcas {
        let mios: Vec<_> = v.iter().filter(|x| gs(x.1, "marca") == m).take(60).collect();
        for lote in mios.chunks(20) {
            let sys = tx!("comunidad.sugerir.system"; gsd(dato!("comunidad", "VOZ"), &m, "Responde con amabilidad y sin inventar datos."));
            let l: Vec<Value> = lote
                .iter()
                .enumerate()
                .map(|(j, (_, c))| json!({"n": j, "video": cut(&gs(c, "video"), 120), "comentario": cut(&gs(c, "texto"), 600)}))
                .collect();
            let p = format!("COMENTARIOS (JSON):\n{}", dumps(&json!(l)));
            let r = Pedido::new("comunidad", &sys, &p, dato!("comunidad", "ESQUEMA")).model(&modelo()).effort("low").json(&s)?;
            con(|d| {
                for x in arr(&r, "respuestas") {
                    let Some((k, _)) = x["n"].as_u64().and_then(|n| lote.get(n as usize)) else { continue };
                    let c = &mut d["comentarios"][k.as_str()];
                    if gs(c, "estado") == "nuevo" {
                        let (t, resp) = (gs(x, "tipo"), gs(x, "respuesta"));
                        let malo = t == "spam" || t == "delicado" || re!(r"https?://|www\.").is_match(&resp);
                        c["tipo"] = json!(t);
                        c["sugerencia"] = json!(if malo { String::new() } else { cut(resp.trim(), 400) });
                        c["idea"] = json!(cut(gs(x, "idea").trim(), 240));
                    }
                }
                Ok(())
            })?;
        }
    }
    Ok(())
}

/// Vuelve a leer si pasaron dos horas desde la última vez.
pub fn al_dia() {
    let corte = hace(Duration::hours(2));
    let ultima = gs(&datos(), "revisado").max(tarea().1.clone());
    if ultima <= corte && en_segundo_plano("leer", vec![]) {
        tarea().1 = ahora();
    }
}

pub fn en_segundo_plano(que: &'static str, ids: Vec<String>) -> bool {
    {
        let mut t = tarea();
        if !t.0.is_empty() {
            return false;
        }
        t.0 = que.into();
    }
    std::thread::spawn(move || {
        let r = std::panic::catch_unwind(|| match que {
            "leer" => leer_todo(),
            "recomendar" => recomendar(),
            _ => sugerir(&ids),
        });
        let aviso = match r {
            Ok(Ok(())) => String::new(),
            Ok(Err(e)) => explicar(&e.to_string()),
            Err(_) => "Algo falló por dentro. Inténtalo otra vez.".into(),
        };
        let _ = con(|d| {
            d["aviso"] = json!(aviso);
            Ok(())
        });
        tarea().0.clear();
    });
    true
}

/// Cambia un comentario; falla si ya no está.
fn uno(k: &str, f: impl FnOnce(&mut Value) -> Result<()>) -> Result<Value> {
    con(|d| {
        let Some(c) = d["comentarios"].get_mut(k) else { bail!("Ese comentario ya no está en la lista.") };
        f(c)?;
        Ok(c.clone())
    })
}

pub fn responder(k: &str, texto: &str) -> Result<Value> {
    let texto = re!(r"[ \t]+").replace_all(texto, " ").trim().to_string();
    if texto.is_empty() || texto.chars().count() > 1000 {
        bail!("Escribe la respuesta (máximo 1000 letras).");
    }
    let mut antes = String::new();
    let c = uno(k, |c| {
        antes = gs(c, "estado");
        if antes == "respondido" || antes == "enviando" {
            bail!("Ese comentario ya tiene respuesta.");
        }
        c["estado"] = json!("enviando");
        Ok(())
    })?;
    let (m, red, rid) = (gs(&c, "marca"), gs(&c, "red"), gs(&c, "rid"));
    let r = (|| {
        if red == "youtube" {
            let y = youtube::Yt::de(&m)?;
            if !y.completo() {
                bail!("Falta el permiso para responder: reconecta el canal en Conexiones.");
            }
            return y.responder(&rid, &texto);
        }
        let (_, tok, _) = cuentas::creds_meta(&m, &red)?;
        meta::post(&format!("{rid}/{}", if red == "instagram" { "replies" } else { "comments" }), &tok, &[("message", &texto)]).map(|_| ())
    })();
    if let Err(e) = r {
        // Si se cortó a mitad, puede que sí llegara: no se reintenta a ciegas
        let duda = re!(r"(?i)timed out|timeout|tiempo de espera|Connection|io:").is_match(&e.to_string());
        uno(k, |c| {
            c["estado"] = json!(if duda { "revisar" } else { &antes });
            Ok(())
        })?;
        bail!("{}", if duda { "No sé si la respuesta llegó: ábrelo en la red antes de reintentar.".into() } else { explicar(&e.to_string()) });
    }
    uno(k, |c| {
        poner(c, json!({"estado": "respondido", "respuesta": texto, "respondido": ahora()}));
        Ok(())
    })
}

pub fn marcar(k: &str, estado: &str) -> Result<Value> {
    if !["nuevo", "ignorado", "respondido"].contains(&estado) {
        bail!("Estado no válido.");
    }
    uno(k, |c| {
        c["estado"] = json!(estado);
        Ok(())
    })
}

/// Añade una línea al final de su sección de marca/comentarios.md.
fn en_seccion(s: &str, sec: &str, t: &str) -> String {
    let (cab, nueva) = (format!("## {sec}"), format!("- {t}"));
    if s.lines().any(|l| l == nueva) {
        return s.into();
    }
    let mut l: Vec<&str> = s.trim_end().lines().collect();
    let Some(i) = l.iter().position(|x| x.trim_end() == cab) else {
        return format!("{}\n\n{cab}\n{nueva}\n", s.trim_end());
    };
    let fin = l[i + 1..].iter().position(|x| x.starts_with("## ")).map_or(l.len(), |j| i + 1 + j);
    let ult = (i..fin).rev().find(|j| !l[*j].trim().is_empty()).unwrap_or(i);
    l.insert(ult + 1, &nueva);
    l.join("\n") + "\n"
}

/// Guarda la idea de un comentario para el Guionista, sin datos de la persona.
pub fn al_guionista(k: &str, texto: &str) -> Result<Value> {
    let c = uno(k, |_| Ok(()))?;
    let sec = gs(dato!("comunidad", "GUION"), &gs(&c, "marca"));
    if sec.is_empty() {
        bail!("My Marble World no lleva guion.");
    }
    let t = if texto.is_empty() { gsd(&c, "idea", &gs(&c, "texto")) } else { texto.into() };
    let t = re!(r"https?://\S+|\S+@\S+|@[\w.\-]+|\+?\d[\d\s().-]{7,}\d").replace_all(&t, "");
    let t = cut(t.split_whitespace().collect::<Vec<_>>().join(" ").trim_matches([' ', '-', '#']), 220);
    if t.is_empty() {
        bail!("No quedó texto para guardar.");
    }
    let f = root("marca/comentarios.md");
    {
        let _l = io();
        let s = read_lossy(&f).unwrap_or("# Comentarios reales para usar en los videos\n".into());
        write_atomic(&f, en_seccion(&s, &sec, &t).as_bytes())?;
    }
    uno(k, |c| {
        c["guion"] = json!(true);
        Ok(())
    })
}

fn de_tiktok(m: &str) -> Vec<Value> {
    let t = ahora();
    redes::trabajos()
        .iter()
        .filter(|j| gs(j, "platform") == "tiktok" && cuentas::marca_de(j, "") == m)
        .filter(|j| ["published", "scheduled_native"].contains(&gs(j, "status").as_str()) && cut(&gs(j, "scheduled_at"), 16) <= t)
        .map(|j| {
            json!({
                "id": j["id"], "titulo": gs(j, "title"), "fecha": cut(&gs(j, "scheduled_at"), 16), "enlace": "", "vistas": null,
                "likes": null, "comentarios": null,
            })
        })
        .collect()
}

fn mediana(mut v: Vec<i64>) -> i64 {
    v.sort();
    let n = v.len();
    match n {
        0 => 0,
        _ if n % 2 == 1 => v[n / 2],
        _ => (v[n / 2 - 1] + v[n / 2]) / 2,
    }
}

fn por_fecha(v: &[Value]) -> Vec<Value> {
    let mut v = v.to_vec();
    v.sort_by_key(|x| std::cmp::Reverse(gs(x, "fecha")));
    v
}

fn resumen(d: &Value) -> Vec<Value> {
    let desde = hace(Duration::days(7));
    let vistas = |v: &[Value]| v.iter().filter(|x| !x["vistas"].is_null()).map(|x| gi(x, "vistas")).collect::<Vec<_>>();
    cuentas::cuentas()
        .into_iter()
        .map(|(m, c)| {
            let (mut cs, mut sem) = (vec![], vec![]);
            for (red, k) in cuentas::REDES {
                let usuario = gsd(&c, k, &gs(&c, red));
                if usuario.is_empty() {
                    continue;
                }
                let k = format!("{m}/{red}");
                let v = por_fecha(&if red == "tiktok" { de_tiktok(&m) } else { arr(&d["videos"], &k).to_vec() });
                for x in v.iter().filter(|x| gs(x, "fecha") >= desde && !x["vistas"].is_null()) {
                    let mut x = x.clone();
                    x["red"] = json!(red);
                    sem.push(x);
                }
                let e = &d["cuentas"][&k];
                cs.push(json!({
                    "red": red, "usuario": usuario, "seguidores": gi(e, "seguidores"), "error": gs(e, "error"),
                    "normal": mediana(vistas(&v[..v.len().min(20)])), "ultimos": v[..v.len().min(5)],
                }));
            }
            sem.sort_by_key(|x| std::cmp::Reverse((gi(x, "vistas"), gi(x, "likes") + 3 * gi(x, "comentarios"))));
            let suma = |k: &str| sem.iter().map(|x| gi(x, k)).sum::<i64>();
            json!({
                "marca": m, "videos": sem.len(), "vistas": suma("vistas"), "likes": suma("likes"), "comentarios": suma("comentarios"),
                "mejor": sem.first().filter(|x| gb(x, "vistas")), "cuentas": cs,
            })
        })
        .collect()
}

fn cifras(t: &str) -> HashSet<String> {
    re!(r"\d+(?:[.,]\d{3})*").find_iter(t).map(|m| m.as_str().replace(['.', ','], "")).collect()
}

/// Pide consejos con los datos reales; los que citan una cifra que no está en ellos se descartan.
fn recomendar() -> Result<()> {
    let d = {
        let _l = io();
        datos()
    };
    let t = ahora();
    let mut v = vec![];
    for r in resumen(&d) {
        for c in arr(&r, "cuentas") {
            let vs_ = por_fecha(arr(&d["videos"], &format!("{}/{}", gs(&r, "marca"), gs(c, "red"))));
            let ult = arr(c, "ultimos");
            let corto = |v: &Value| json!({"titulo": v["titulo"], "fecha": v["fecha"], "vistas": v["vistas"], "likes": v["likes"], "comentarios": v["comentarios"]});
            let mut mas = vs_.clone();
            mas.sort_by_key(|x| std::cmp::Reverse(gi(x, "vistas")));
            let rec = if vs_.is_empty() { ult } else { &vs_[..vs_.len().min(12)] };
            v.push(json!({
                "marca": r["marca"], "red": c["red"], "seguidores": c["seguidores"],
                "videos_publicados": if vs_.is_empty() { ult.len() } else { vs_.len() }, "vistas_normales": c["normal"],
                "recientes": rec.iter().map(corto).collect::<Vec<_>>(), "mas_vistos": mas.iter().take(4).map(corto).collect::<Vec<_>>(),
            }));
        }
    }
    let texto = dumps(&json!(v));
    let mut lista: Vec<Value> =
        arr(&d, "recomendaciones").iter().filter(|x| ["hecha", "descartada"].contains(&gs(x, "estado").as_str())).cloned().collect();
    lista.drain(..lista.len().saturating_sub(20));
    let ya: Vec<String> = lista.iter().map(|x| gs(x, "titulo")).collect();
    let p = format!("AHORA: {t}\nYA HECHAS O DESCARTADAS: {}\nCUENTAS (JSON):\n{texto}", dumps(&json!(ya)));
    let mut esq = dato!("comunidad", "ESQ_REC").clone();
    // La marca va con su clave («marvel»), no con el nombre que ve la gente («Comics»)
    esq["properties"]["recomendaciones"]["items"]["properties"]["marca"]["enum"] = cuentas::cuentas().keys().map(|k| json!(k)).collect();
    let r = Pedido::new("recomendaciones", tx!("comunidad.recomendar.system"), &p, &esq)
        .model(&modelo())
        .effort("medium")
        .json(&Settings::load())?;
    let (hay, marcas, antes) = (cifras(&texto), cuentas::cuentas(), lista.len());
    for (i, x) in arr(&r, "recomendaciones").iter().take(9).enumerate() {
        let inventa = cifras(&gs(x, "por_que")).iter().any(|n| n.len() > 2 && !hay.contains(n));
        if inventa || !marcas.contains_key(&gs(x, "marca")) || gs(x, "titulo").trim().is_empty() || gs(x, "que_hacer").trim().is_empty() {
            log!("comunidad", "Recomendación descartada ({}): {} — {}", if inventa { "cifras que no están en los datos" } else { "incompleta" }, gs(x, "titulo"), cut(&gs(x, "por_que"), 300));
            continue;
        }
        let mut o: Map<String, Value> = Map::new();
        o.insert("id".into(), json!(format!("{t}-{i}")));
        o.insert("estado".into(), json!("nueva"));
        o.extend(x.as_object().into_iter().flatten().map(|(k, v)| (k.clone(), json!(cut(vs(v).trim(), 500)))));
        lista.push(Value::Object(o));
    }
    if lista.len() == antes {
        bail!("Las recomendaciones no salieron con datos comprobables. Inténtalo otra vez.");
    }
    con(|d| {
        d["recomendaciones"] = json!(lista);
        d["recomendado"] = json!(t);
        Ok(())
    })
}

pub fn marcar_recomendacion(k: &str, estado: &str) -> Result<Value> {
    if !["nueva", "hecha", "descartada"].contains(&estado) {
        bail!("Estado no válido.");
    }
    con(|d| {
        let x = d["recomendaciones"].as_array_mut().and_then(|v| v.iter_mut().find(|x| gs(x, "id") == k));
        let Some(x) = x else { bail!("Esa recomendación ya no está.") };
        x["estado"] = json!(estado);
        Ok(x.clone())
    })
}

pub fn estado() -> Value {
    let d = datos();
    let cs = cuentas::cuentas();
    let mut com: Vec<Value> = d["comentarios"]
        .as_object()
        .into_iter()
        .flatten()
        .map(|(k, c)| {
            let mut x = json!({"id": k});
            poner(&mut x, c.clone());
            x
        })
        .collect();
    com.sort_by_key(|x| std::cmp::Reverse(gs(x, "fecha")));
    com.truncate(600);
    let ctas: Vec<Value> = d["cuentas"]
        .as_object()
        .into_iter()
        .flatten()
        .filter_map(|(k, v)| {
            let (m, red) = k.split_once('/').filter(|x| cs.contains_key(x.0))?;
            let mut x = json!({"marca": m, "red": red});
            poner(&mut x, v.clone());
            Some(x)
        })
        .collect();
    let guion = dato!("comunidad", "GUION");
    json!({
        "marcas": cs.iter().map(|(m, c)| json!({"id": m, "nombre": c["nombre"], "guion": guion.get(m).is_some()})).collect::<Vec<_>>(),
        "comentarios": com, "cuentas": ctas, "resumen": resumen(&d), "recomendaciones": d["recomendaciones"],
        "recomendado": d["recomendado"], "revisado": d["revisado"], "aviso": d["aviso"], "haciendo": tarea().0.clone(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn secciones_del_guion() {
        let s = "# T\n\n## Finanzas\n- uno\n\n## Cine\n";
        assert_eq!(en_seccion(s, "Finanzas", "dos"), "# T\n\n## Finanzas\n- uno\n- dos\n\n## Cine\n");
        assert_eq!(en_seccion(s, "Cine", "x"), "# T\n\n## Finanzas\n- uno\n\n## Cine\n- x\n");
        assert_eq!(en_seccion(s, "Comics", "x"), "# T\n\n## Finanzas\n- uno\n\n## Cine\n\n## Comics\n- x\n");
        assert_eq!(en_seccion(s, "Finanzas", "uno"), s);
    }

    #[test]
    fn conserva_lo_ya_escrito() {
        let mut d = json!({"comentarios": {"youtube:1": {"estado": "respondido", "respuesta": "hola"}}, "videos": {}, "cuentas": {}});
        let c = |id: &str, propio: bool| json!({"rid": id, "texto": "buen video", "fecha": ahora(), "propio": propio, "contestado": false});
        mezclar(&mut d, "cine", "youtube", Leido { com: vec![c("1", false), c("2", false), c("3", true)], videos: vec![], cuenta: json!({}) });
        assert_eq!(gs(&d["comentarios"]["youtube:1"], "respuesta"), "hola");
        assert_eq!(gs(&d["comentarios"]["youtube:2"], "estado"), "nuevo");
        assert!(d["comentarios"].get("youtube:3").is_none() && cifras("1,200 y 45").contains("1200"));
        assert_eq!((mediana(vec![3, 1, 2]), mediana(vec![4, 1, 2, 3])), (2, 2));
    }
}
