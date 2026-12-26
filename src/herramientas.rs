//! Herramientas sueltas: sonidos y música de ElevenLabs, música libre, chat del en vivo y medidas del canal.
use crate::config::*;
use crate::media::ff;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::{dato, http, re, sv, youtube};
use anyhow::{Context, Result, bail};
use chrono::{DateTime, Utc};
use serde_json::{Map, Value, json};
use std::path::PathBuf;
use std::time::Duration;

fn dormir(s: u64) {
    std::thread::sleep(Duration::from_secs(s));
}

fn elige(v: &Value, k: &[&str]) -> Value {
    Value::Object(k.iter().map(|k| (k.to_string(), v[*k].clone())).collect())
}

// --- ElevenLabs ---------------------------------------------------------------------------------------

fn el(ruta: &str, body: Option<&Value>, secs: u64) -> Result<http::Resp> {
    let k = env("ELEVENLABS_API_KEY");
    if k.is_empty() {
        bail!("Falta ELEVENLABS_API_KEY en .env");
    }
    let u = format!("https://api.elevenlabs.io{ruta}");
    let h = [("xi-api-key", k.as_str())];
    let r = match body {
        Some(b) => http::post_json(&u, &h, b, secs)?,
        None => http::get(&u, &h, secs)?,
    };
    if !r.ok() {
        bail!("ElevenLabs {}: {}", r.code, cut(&r.text(), 300));
    }
    Ok(r)
}

/// Crea los sonidos que falten; los que ya existen no se vuelven a pagar.
fn pistas(tabla: &Value, base: PathBuf, ms: u64) -> Result<()> {
    for (n, p) in tabla.as_object().into_iter().flatten() {
        let f = base.join(format!("{n}.mp3"));
        if f.exists() {
            continue;
        }
        let b = json!({"prompt": p, "music_length_ms": ms, "force_instrumental": true});
        match el("/v1/music?output_format=mp3_44100_192", Some(&b), 600).and_then(|r| write_atomic(&f, &r.body)) {
            Ok(()) => println!("música {}", fname(&f)),
            Err(e) => println!("música falló {n}: {e}"),
        }
    }
    Ok(())
}

fn cuenta(d: &std::path::Path) -> Result<()> {
    let s = el("/v1/user/subscription", None, 60).and_then(|r| r.json()).unwrap_or_else(|e| json!({"status": e.to_string()}));
    let c = [
        "tier", "status", "character_count", "character_limit", "voice_slots_used", "voice_limit", "professional_voice_limit",
        "next_character_count_reset_unix", "can_use_instant_voice_cloning",
    ];
    write_json(&d.join("cuenta.json"), &elige(&s, &c))?;
    let mias = el("/v2/voices?page_size=100", None, 60)?.json()?;
    let mias: Vec<Value> = arr(&mias, "voices").iter().map(|v| elige(v, &["voice_id", "name", "category", "labels"])).collect();
    write_json(&d.join("mis_voces.json"), &json!(mias))?;
    let c = [
        "public_owner_id", "voice_id", "name", "gender", "age", "accent", "descriptive", "use_case", "category", "language", "locale",
        "description", "preview_url", "cloned_by_count", "usage_character_count_1y", "free_users_allowed",
    ];
    let mut v: Vec<Value> = vec![];
    for q in ["", "&use_cases=narrative_story", "&use_cases=social_media", "&use_cases=characters_animation"] {
        for p in 0..2 {
            let r = el(&format!("/v1/shared-voices?page_size=100&language=es&page={p}{q}"), None, 60)?.json()?;
            for x in arr(&r, "voices") {
                if !v.iter().any(|y| y["voice_id"] == x["voice_id"]) {
                    v.push(elige(x, &c));
                }
            }
            if !gb(&r, "has_more") {
                break;
            }
        }
    }
    write_json(&d.join("candidatas.json"), &json!(v))?;
    println!("ok: {} candidatas, {} mías", v.len(), mias.len());
    Ok(())
}

/// `trendverso eleven info | agregar dueño:voz:nombre… | sfx | musica | musica_nueva | lofi | todo`
pub fn eleven(a: &[String]) -> Result<()> {
    load_dotenv(&root(".env"));
    let d = root("marca/eleven");
    std::fs::create_dir_all(&d)?;
    let t = |k: &str| dato!("eleven", k);
    let por_estado = |k: &str, ms: u64| -> Result<()> {
        t(k).as_object().into_iter().flatten().try_for_each(|(e, v)| pistas(v, root("musica").join(e), ms))
    };
    let efectos = || -> Result<()> {
        for (k, v) in t("SFX").as_object().into_iter().flatten() {
            for n in 1..=2 {
                let f = d.join(format!("sfx/{k}_{n}.mp3"));
                if !f.exists() {
                    let b = json!({"text": v[0], "duration_seconds": v[1], "prompt_influence": 0.5});
                    write_atomic(&f, &el("/v1/sound-generation", Some(&b), 300)?.body)?;
                    println!("efecto {}", fname(&f));
                }
            }
        }
        Ok(())
    };
    match a.first().map_or("info", |x| x) {
        "info" => cuenta(&d),
        "agregar" => {
            for x in &a[1..] {
                let p: Vec<&str> = x.splitn(3, ':').collect();
                let [o, v, n] = p[..] else { bail!("Se espera dueño:voz:nombre") };
                let r = el(&format!("/v1/voices/add/{}/{}", http::quote(o), http::quote(v)), Some(&json!({"new_name": n})), 60)?;
                println!("{}", r.text());
            }
            Ok(())
        }
        "sfx" => efectos(),
        "musica" => por_estado("MUSICA", 90_000),
        "musica_nueva" => por_estado("MUSICA_NUEVA", 45_000),
        "lofi" => pistas(t("LOFI"), root("musica/lofi"), 120_000),
        "todo" => efectos().and_then(|_| por_estado("MUSICA", 90_000)).and_then(|_| cuenta(&d)),
        x => bail!("No conozco «{x}»: info, agregar, sfx, musica, musica_nueva, lofi o todo"),
    }
}

// --- Música de otros sitios ---------------------------------------------------------------------------------

/// Baja las canciones propias de Flow Music de `logs/flow_canciones.json` ({título: id}).
pub fn flow() -> Result<()> {
    let l = read_json(&logs().join("flow_canciones.json")).context("Falta logs/flow_canciones.json")?;
    for (t, id) in l.as_object().into_iter().flatten() {
        let n = format!("{}.m4a", t.replace('/', "-"));
        let f = root("musica/_flow_nuevas").join(&n);
        if f.exists() || root("musica/satisfactorio").join(&n).exists() {
            continue;
        }
        let r = http::get(&format!("https://media.flowmusic.app/clips/{}.m4a", http::quote(&vs(id))), &[("User-Agent", "Mozilla/5.0")], 60);
        match r {
            Ok(r) if r.ok() => {
                write_atomic(&f, &r.body)?;
                println!("OK {t} {}", r.body.len());
            }
            Ok(r) => println!("FALLO {t} HTTP {}", r.code),
            Err(e) => println!("FALLO {t} {}", cut(&e.to_string(), 120)),
        }
    }
    println!("FIN");
    Ok(())
}

/// `trendverso openverse musica|sfx "búsqueda" [cuántas]`: solo licencias que permiten uso comercial; guarda los créditos.
pub fn openverse(a: &[String]) -> Result<()> {
    const LIC: [&str; 3] = ["by", "cc0", "pdm"];
    let (Some(tipo), Some(q)) = (a.first(), a.get(1)) else { bail!("Uso: trendverso openverse musica|sfx \"búsqueda\" [cuántas]") };
    let n = a.get(2).and_then(|x| x.parse().ok()).unwrap_or(3);
    let mus = tipo == "musica";
    let d = root(if mus { "musica/openverse" } else { "marca/openverse_sfx" });
    std::fs::create_dir_all(&d)?;
    let lic = LIC.join(",");
    let mut p = vec![("q", q.as_str()), ("license", &lic), ("category", if mus { "music" } else { "sound_effect" }), ("page_size", "20")];
    if mus {
        p.push(("length", "medium,long"));
    }
    let ua = [("User-Agent", "Trendverso/2.0")];
    let r = http::get(&format!("https://api.openverse.org/v1/audio/?{}", http::form(&p)), &ua, 60)?.json()?;
    let fc = d.join("creditos.json");
    let mut cred: Map<String, Value> = read_json(&fc).and_then(|v| v.as_object().cloned()).unwrap_or_default();
    let sirve = |r: &&Value| LIC.contains(&gs(r, "license").as_str()) && gs(r, "url").starts_with("https://");
    for r in arr(&r, "results").iter().filter(sirve).take(n) {
        let t = gsd(r, "title", &gs(r, "id")).to_lowercase();
        let t = cut(&re!(r"[^a-z0-9]+").replace_all(&t, "-"), 40);
        let f = d.join(format!("{}{}.mp3", if mus { "cine-ov-" } else { "" }, t.trim_matches('-')));
        if f.exists() {
            continue;
        }
        let tmp = tempfile::NamedTempFile::new()?;
        let baja = http::get(&gs(r, "url"), &ua, 60).and_then(|x| if x.ok() { Ok(std::fs::write(tmp.path(), &x.body)?) } else { bail!("HTTP {}", x.code) });
        // El mezclador solo lee mp3
        if let Err(e) = baja.and_then(|_| ff(&sv!["-i", ps(tmp.path()), "-vn", "-b:a", "192k", ps(&f)])) {
            println!("falló {}: {e}", gs(r, "title"));
            continue;
        }
        let l = format!("CC {} {}", gs(r, "license").to_uppercase(), gs(r, "license_version")).trim().to_string();
        println!("ok {} {l} - {}", fname(&f), gs(r, "creator"));
        cred.insert(fname(&f), json!({
            "titulo": r["title"], "autor": r["creator"], "licencia": l, "fuente": r["source"], "pagina": r["foreign_landing_url"],
            "atribucion": r["attribution"],
        }));
    }
    write_atomic(&fc, dumps_in(&Value::Object(cred), 1).as_bytes())
}

// --- YouTube ----------------------------------------------------------------------------------------------------

/// Lee el chat del en vivo y lo deja en `logs/vivo_chat.jsonl`. Solo lectura.
pub fn chat() -> Result<()> {
    use std::io::Write;
    let y = youtube::Yt::de("live").or_else(|_| youtube::Yt::de("finanzas"))?;
    let (vid, sala) = loop {
        let r = y.get("liveBroadcasts", &[("part", "snippet"), ("broadcastStatus", "active"), ("broadcastType", "all")])?;
        if let Some(b) = arr(&r, "items").first().filter(|b| gb(&b["snippet"], "liveChatId")) {
            break (gs(b, "id"), gs(&b["snippet"], "liveChatId"));
        }
        println!("No hay un en vivo activo; reviso de nuevo en 60 s…");
        dormir(60);
    };
    println!("Leyendo el chat del en vivo {vid}");
    let metas = || -> Result<()> {
        let f = logs().join("vivo_metas.json");
        let mut m = read_json(&f).unwrap_or(json!({"meta_likes": 100, "meta_subs": 25}));
        let c = y.get("channels", &[("part", "statistics"), ("mine", "true")])?;
        m["subs"] = json!(gi(&c["items"][0]["statistics"], "subscriberCount"));
        if m.get("subs_inicio").is_none() {
            m["subs_inicio"] = m["subs"].clone();
        }
        let v = y.get("videos", &[("part", "statistics"), ("id", &vid)])?;
        m["likes"] = json!(gi(&v["items"][0]["statistics"], "likeCount"));
        write_json(&f, &m)
    };
    let (mut pag, mut ultima) = (String::new(), 0.0);
    loop {
        let mut p = vec![("liveChatId", sala.as_str()), ("part", "snippet,authorDetails")];
        if !pag.is_empty() {
            p.push(("pageToken", &pag));
        }
        match y.get("liveChat/messages", &p) {
            Ok(r) => {
                let mut f = std::fs::OpenOptions::new().create(true).append(true).open(logs().join("vivo_chat.jsonl"))?;
                for i in arr(&r, "items").iter().filter(|i| gb(&i["snippet"], "displayMessage")) {
                    let x = json!({
                        "id": i["id"], "autor": gs(&i["authorDetails"], "displayName"), "texto": i["snippet"]["displayMessage"], "t": epoch(),
                    });
                    writeln!(f, "{}", dumps(&x))?;
                }
                if epoch() - ultima > 60.0 {
                    let _ = metas();
                    ultima = epoch();
                }
                // Cada 15 s: el permiso gratis de YouTube alcanza para todo el directo
                dormir((gi(&r, "pollingIntervalMillis") / 1000).max(15) as u64);
                pag = gs(&r, "nextPageToken");
            }
            Err(e) if re!(r"(?i)liveChatEnded|forbidden").is_match(&e.to_string()) => {
                println!("El en vivo terminó.");
                return Ok(());
            }
            Err(e) => {
                println!("Error: {}", cut(&e.to_string(), 200));
                dormir(30);
            }
        }
    }
}

/// `trendverso reemplazar <id viejo> <carpeta>`: sube el video nuevo con los datos y la hora de uno programado y borra el viejo.
pub fn reemplazar(a: &[String]) -> Result<()> {
    let (Some(viejo), Some(c)) = (a.first(), a.get(1)) else { bail!("Uso: trendverso reemplazar <id del video> <carpeta>") };
    let run = resolve(&ROOT.join(c));
    let m = crate::cuentas::marca_de_run(&run);
    let y = youtube::Yt::de(&m)?;
    let r = y.get("videos", &[("part", "snippet,status"), ("id", viejo)])?;
    let v = arr(&r, "items").first().context("Ese video no está en el canal.")?;
    let (sn, hora) = (&v["snippet"], gs(&v["status"], "publishAt"));
    if gs(&v["status"], "privacyStatus") != "private" || hora.is_empty() {
        bail!("Solo se reemplazan videos programados.");
    }
    let nuevo = y.subir(&youtube::Subida {
        video: &run.join("video.mp4"),
        titulo: &gs(sn, "title"),
        texto: &gs(sn, "description"),
        tags: strs(sn, "tags"),
        privacidad: "private",
        fecha: Some(hora.clone()),
    })?;
    println!("nuevo: {nuevo}, sale {hora}");
    if let Some(f) = ["miniaturas/miniatura_youtube.png", "miniatura.png"].iter().map(|f| run.join(f)).find(|f| f.exists()) {
        if let Err(e) = y.miniatura(&nuevo, &std::fs::read(f)?, "image/png") {
            println!("miniatura falló: {e}");
        }
    }
    y.borrar(viejo)?;
    println!("borrado el viejo: {viejo}");
    // La agenda del Studio sigue al video nuevo
    crate::redes::cambiar_trabajos(|t| {
        for j in t.iter_mut().filter(|j| gs(j, "remote_id") == *viejo) {
            j["remote_id"] = json!(nuevo);
        }
    })?;
    let f = logs().join("yt_reemplazos.json");
    let mut l = read_json(&f).and_then(|v| v.as_array().cloned()).unwrap_or_default();
    l.push(json!({"viejo": viejo, "nuevo": nuevo, "carpeta": c, "publishAt": hora}));
    write_json(&f, &json!(l))
}

fn sin_adornos(t: &str) -> String {
    let t = re!(r"#\w+").replace_all(&t.to_lowercase(), "").into_owned();
    let t = t.split('|').next().unwrap_or("").to_string();
    cut(re!(r"[^a-z0-9áéíóúñü ]").replace_all(&t, "").trim(), 45)
}

/// Compara las vistas por día de cada video con las normales del canal y guarda los formatos que ganaron.
pub fn ganadores() -> Result<()> {
    let y = youtube::Yt::de("live").or_else(|_| youtube::Yt::de("finanzas"))?;
    let c = y.get("channels", &[("part", "contentDetails"), ("mine", "true")])?;
    let subidas = gs(&c["items"][0]["contentDetails"]["relatedPlaylists"], "uploads");
    let (mut ids, mut pag) = (vec![], String::new());
    while ids.len() < 200 {
        let mut p = vec![("part", "contentDetails"), ("playlistId", subidas.as_str()), ("maxResults", "50")];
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
    let ahora = Utc::now();
    let mut v: Vec<Value> = vec![];
    for l in ids.chunks(50) {
        for x in arr(&y.get("videos", &[("part", "snippet,statistics,status"), ("id", &l.join(","))])?, "items") {
            let Ok(f) = DateTime::parse_from_rfc3339(&gs(&x["snippet"], "publishedAt")) else { continue };
            if gs(&x["status"], "privacyStatus") != "public" {
                continue;
            }
            let h = ((ahora - f.with_timezone(&Utc)).num_seconds() as f64 / 3600.0).max(1.0);
            let (s, vis) = (&x["statistics"], gi(&x["statistics"], "viewCount"));
            v.push(json!({
                "id": x["id"], "titulo": x["snippet"]["title"], "horas": h.round() as i64, "vistas": vis, "likes": gi(s, "likeCount"),
                "comentarios": gi(s, "commentCount"), "vistas_hora_48h": (h <= 48.0).then(|| round(vis as f64 / h, 1)),
                "vistas_dia": round(vis as f64 / (h / 24.0), 1),
            }));
        }
    }
    let mut d: Vec<f64> = v.iter().map(|x| gf(x, "vistas_dia")).collect();
    d.sort_by(f64::total_cmp);
    let med = if d.is_empty() { 0.0 } else { (d[(d.len() - 1) / 2] + d[d.len() / 2]) / 2.0 };
    for x in &mut v {
        let r = if med > 0.0 { round(gf(x, "vistas_dia") / med, 1) } else { 0.0 };
        x["x_mediana"] = json!(r);
        x["estado"] = json!(if r >= 3.0 { "VIRAL" } else if r >= 1.5 { "arriba" } else if r >= 0.6 { "normal" } else { "bajo" });
    }
    v.sort_by(|a, b| gf(b, "x_mediana").total_cmp(&gf(a, "x_mediana")));
    let f = json!({"fecha": ahora.to_rfc3339(), "mediana_vistas_dia": med, "videos": v});
    write_atomic(&logs().join("viralidad_real.json"), dumps_in(&f, 1).as_bytes())?;
    println!("Mediana del canal: {med:.0} vistas/día");
    for x in v.iter().take(25) {
        println!("{:7} {:>5}x  {:>7} vistas  {}", gs(x, "estado"), gf(x, "x_mediana"), gi(x, "vistas"), cut(&gs(x, "titulo"), 60));
    }
    let runs: Vec<(String, PathBuf, Value)> = ls(&root("output"))
        .into_iter()
        .filter(|p| fname(p).starts_with('2'))
        .filter_map(|p| read_json(&p.join("story.json")).map(|s| (sin_adornos(&gs(&s, "title")), p, s)))
        .collect();
    let g: Vec<String> = v
        .iter()
        .filter(|x| ["VIRAL", "arriba"].contains(&gs(x, "estado").as_str()))
        .filter_map(|x| {
            let t = sin_adornos(&gs(x, "titulo"));
            let (_, p, s) = runs.iter().find(|r| r.0 == t)?;
            let i = read_json(&p.join("investigacion.json")).unwrap_or_default();
            Some(format!(
                "- {} ({}x, {} vistas): «{}» formato: {} — gancho: {} — idea: {}",
                gs(x, "estado"), gf(x, "x_mediana"), gi(x, "vistas"), gs(x, "titulo"), gsd(&i, "formato_viral", &gs(s, "format")),
                cut(&gs(s, "hook"), 120), cut(&gs(s, "synopsis"), 200)
            ))
        })
        .take(15)
        .collect();
    if !g.is_empty() {
        let t = format!("# Formatos que funcionaron en NUESTRO canal (actualizado por `trendverso ganadores`)\n{}\n", g.join("\n"));
        write_atomic(&root("marca/formatos_ganadores.md"), t.as_bytes())?;
        println!("\nFormatos ganadores guardados: {}", g.len());
    }
    Ok(())
}
