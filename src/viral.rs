//! Medir videos: el viral de referencia, el nuestro ya terminado y su índice de viralidad.
use crate::config::*;
use crate::crew::asegurar;
use crate::media::*;
use crate::modelos::{Story, red_de};
use crate::util::*;
use crate::voz::oido_textos;
use crate::{dato, log, re, sv, tx};
use anyhow::{Result, anyhow, bail};
use serde_json::{Value, json};
use std::io::Write;
use std::path::{Path, PathBuf};

fn avisar(dir: &Path, fallos: &[String]) {
    let _ = std::fs::create_dir_all(logs());
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(logs().join("avisos_ytdlp.md")) {
        let l: String = fallos.iter().map(|x| format!("- {x}\n")).collect();
        let _ = writeln!(f, "## {} — {}\n{l}", chrono::Local::now().format("%Y-%m-%d %H:%M"), fname(dir));
    }
    if env_si("TV_AVISAR_YTDLP") {
        let _ = run(&mut args("osascript", &sv!["-e", tx!("viral_ref.avisar.t")]), None, 10);
    }
}

pub fn descargar(url: &str, dst: &Path) -> Result<PathBuf> {
    asegurar(&["yt-dlp"])?;
    let refs = || ls(dst).into_iter().filter(|p| fname(p).starts_with("ref.") && ext(p) != "part").collect::<Vec<_>>();
    refs().iter().for_each(|p| rm(p));
    let deno = find_bin("deno").or_else(|| {
        let d = Path::new(&env("HOME")).join(".deno/bin/deno");
        d.exists().then(|| ps(&d))
    });
    let mut a = sv!["-m", "yt_dlp", "--no-warnings", "--no-progress", "--no-playlist", "--max-filesize", "150M"];
    if let Some(d) = &deno {
        a.extend(sv!["--js-runtimes", format!("deno:{d}"), "--remote-components", "ejs:github"]);
    }
    a.extend(sv![
        "--download-sections", "*0:00-01:30", "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4", "-o",
        ps(&dst.join("ref.%(ext)s")), "--", url,
    ]);
    let o = run(&mut args(&ps(&py_voz()), &a), None, 180)?;
    match refs().first() {
        Some(f) if o.ok => Ok(f.clone()),
        _ => {
            let t = format!("{}\n{}", o.stderr, o.text());
            let l = t.lines().filter(|l| l.contains("ERROR")).next_back().map_or(tail(t.trim(), 240), |l| cut(l, 240));
            bail!("{l}{}", if deno.is_none() { " [sin deno: ejecuta scripts/_Instalar deno.command]" } else { "" })
        }
    }
}

/// Descarga el primer enlace que funcione y mide su ritmo.
pub fn analizar(dir: &Path, urls: &[String]) -> Result<String> {
    if matches!(env("TV_DESCARGAR_VIRAL").to_lowercase().as_str(), "0" | "false" | "no" | "off") {
        log!("viral_ref", "Video viral: descarga desactivada por TV_DESCARGAR_VIRAL=0.");
        return Ok(String::new());
    }
    let dst = dir.join("viral_ref");
    std::fs::create_dir_all(&dst)?;
    let es = regex::Regex::new(tx!("viral_ref.analizar._video"))?;
    let (si, no): (Vec<&String>, Vec<&String>) = urls.iter().filter(|u| u.starts_with("http")).partition(|u| es.is_match(u));
    if !no.is_empty() {
        let l = no.iter().map(|s| s.as_str()).collect::<Vec<_>>().join(", ");
        log!("viral_ref", "Video viral: descarto {} enlace(s) que no son de un video: {}", no.len(), cut(&l, 300));
    }
    if si.is_empty() {
        log!("viral_ref", "Video viral: el investigador no dejó enlaces para analizar.");
    }
    let mut fallos = vec![];
    for url in si.into_iter().take(3) {
        let f = match descargar(url, &dst) {
            Ok(f) => f,
            Err(e) => {
                log!("viral_ref", "yt-dlp FALLÓ con {url} ({e})");
                fallos.push(format!("{url}: {e}"));
                continue;
            }
        };
        let d = dur(&f);
        let c: Vec<f64> = cortes(&f, 0.20).into_iter().map(|x| round(x, 2)).collect();
        let plano = if d > 0.0 { round(d / (c.len() + 1) as f64, 2) } else { 0.0 };
        let en3 = c.iter().filter(|x| **x <= 3.0).count();
        let _ = ff(&sv!["-i", ps(&f), "-vf", "fps=1/2,scale=180:320,tile=8x4", "-frames:v", "1", ps(&dst.join("hoja_viral.jpg"))]);
        let w = dst.join("ref.wav");
        let mut t = String::new();
        if ff(&sv!["-i", ps(&f), "-ac", "1", "-ar", "16000", ps(&w)]).is_ok() {
            t = cut(&oido_textos(std::slice::from_ref(&w), "small").into_values().collect::<Vec<_>>().join(" "), 700);
        }
        write_json(&dst.join("analisis.json"), &json!({
            "url": url, "duracion": round(d, 1), "cortes": c, "plano_medio_s": plano, "cortes_primeros_3s": en3, "transcripcion": t,
        }))?;
        rm(&f);
        log!("viral_ref", "Video viral analizado: {url} — {d:.0} s, {} cortes (uno cada {plano:.1} s), {en3} en los 3 primeros s.", c.len());
        let l: Vec<String> = c.iter().take(40).map(f64::to_string).collect();
        let dice = if t.is_empty() { t } else { format!(". Lo que dice: «{}»", cut(&t, 500)) };
        return Ok(tx!("viral_ref.analizar.t"; url, format!("{d:.0}"), c.len(), format!("{plano:.1}"), en3, l.join(", "), dice));
    }
    if !fallos.is_empty() {
        avisar(dir, &fallos);
    }
    Ok(String::new())
}

fn cortes(v: &Path, umbral: f64) -> Vec<f64> {
    let f = format!("select='gt(scene,{umbral:.2})',showinfo");
    medidas(&ff_info(&sv!["-i", ps(v), "-vf", f, "-an", "-f", "null", "-"]), "pts_time")
}

/// Cuántas veces cambia de verdad la imagen (2 cuadros por segundo).
fn cambios(v: &Path) -> usize {
    let n = 48 * 85;
    let a = sv!["-v", "error", "-i", ps(v), "-vf", "fps=2,scale=48:85,format=gray", "-f", "rawvideo", "-"];
    let raw = run(&mut args(&ffmpeg(), &a), None, 600).map(|o| o.stdout).unwrap_or_default();
    let f: Vec<&[u8]> = raw.chunks_exact(n).collect();
    f.windows(2).filter(|w| w[0].iter().zip(w[1]).map(|(a, b)| a.abs_diff(*b) as u64).sum::<u64>() as f64 / n as f64 > 10.0).count()
}

/// Tramos con la imagen congelada; sin final si llega hasta el fin del video.
pub fn congelados(v: &Path, seg: f64) -> Vec<(f64, Option<f64>)> {
    let e = ff_info(&sv!["-i", ps(v), "-vf", format!("scale=270:-2,freezedetect=n=0.003:d={seg}"), "-an", "-f", "null", "-"]);
    let (a, b) = (medidas(&e, "freeze_start"), medidas(&e, "freeze_end"));
    a.into_iter().enumerate().map(|(i, x)| (x, b.get(i).copied())).collect()
}

/// Índice de viralidad de 0 a 100 con lo que se puede medir.
pub fn predecir(r: &Path) -> Result<Option<Value>> {
    let v = r.join("video.mp4");
    if !v.exists() {
        return Ok(None);
    }
    let j = |f: &str| read_json(&r.join(f)).unwrap_or_default();
    let red = Some(red_de(r)).filter(|r| !r.is_empty()).unwrap_or("youtube".into());
    let d = duration(&v)?;
    let ct = cortes(&v, 0.12);
    let qu: Vec<(f64, f64)> = congelados(&v, 2.0).into_iter().filter_map(|(a, b)| Some((a, b?))).collect();
    let refe = j("viral_ref/analisis.json");
    let primera = gs(&j("story.json")["scenes"][0]["lines"][0], "text");
    let n = primera.split_whitespace().count();
    let mut notas = vec![];
    let g1 = if ct.iter().any(|c| *c <= 1.5) || !qu.iter().any(|q| q.0 < 1.5) { 10 } else { 4 };
    let mut g2: i64 = match n { 1..=14 => 10, 0 | 15..=20 => 6, _ => 2 };
    if re!(r"\b(tú|tu|te|si |¿)").is_match(&primera.to_lowercase()) {
        g2 = (g2 + 2).min(10);
    }
    if g2 < 8 {
        notas.push(format!("gancho largo ({n} palabras): «{}»", cut(&primera, 70)));
    }
    let plano = if d > 0.0 { d / (ct.len().max(cambios(&v)) + 1) as f64 } else { 99.0 };
    let obj = num(&refe["plano_medio_s"]).filter(|x| *x > 0.0).unwrap_or(2.5);
    let des = (plano - obj).abs() / obj.max(0.5);
    if des > 0.5 {
        let q = if refe.is_object() { " del viral real" } else { "" };
        notas.push(format!("ritmo: un corte cada {plano:.1} s (objetivo {obj:.1} s{q})"));
    }
    let quieto: f64 = qu.iter().map(|q| q.1 - q.0).sum();
    if !qu.is_empty() {
        notas.push(format!("imagen quieta: {}", qu.iter().take(4).map(|q| format!("{:.0}-{:.0} s", q.0, q.1)).collect::<Vec<_>>().join(", ")));
    }
    let ideal = &dato!("viralidad", "IDEAL")[&red];
    let (lo, hi) = (num(&ideal[0]).unwrap_or(30.0), num(&ideal[1]).unwrap_or(60.0));
    let pd = if (lo..=hi).contains(&d) { 10 } else if (lo * 0.8..=hi * 1.25).contains(&d) { 6 } else { 2 };
    if pd < 10 {
        notas.push(format!("duración {d:.0} s (ideal en {red}: {lo}-{hi} s)"));
    }
    let nota = |f: &str| (1.5 * Some(gi(&j(f), "nota")).filter(|n| *n > 0).unwrap_or(6) as f64).round_ties_even() as i64;
    let tec = arr(&j("evaluacion.json"), "mejoras").iter().any(|m| gs(m, "agente") == "Técnico");
    let pts = json!({
        "gancho": g1 + g2, "ritmo": (20.0 - des * 14.0).max(0.0).round() as i64, "movimiento": (15.0 - quieto * 2.0).max(0.0).round() as i64,
        "duracion": pd, "guion": nota("revision_guion.json"), "animacion": nota("revision_animacion.json"), "tecnico": if tec { 0 } else { 5 },
    });
    let tot: i64 = pts.as_object().unwrap().values().filter_map(Value::as_i64).sum();
    let res = json!({
        "indice": tot, "plataforma": red, "duracion": round(d, 1), "cortes": ct.len(), "plano_medio_s": round(plano, 2),
        "quieto_s": round(quieto, 1), "puntos": pts, "a_mejorar": notas,
        "veredicto": if tot >= 75 { "alto" } else if tot >= 55 { "medio" } else { "bajo" },
    });
    write_json(&r.join("viralidad.json"), &res)?;
    Ok(Some(res))
}

// --- Control técnico --------------------------------------------------------------------

/// Lo que haría inservible el archivo: sin pistas, negros, silencios, saturación.
pub fn chequeo(r: &Path) -> Result<Vec<String>> {
    let v = r.join("video.mp4");
    if !v.exists() {
        return Ok(vec!["no existe video.mp4".into()]);
    }
    let Some(i) = ffprobe(&sv!["-show_entries", "stream=codec_type:format=duration", "-of", "json", ps(&v)])
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
    else {
        return Ok(vec!["ffprobe no puede leer el video (archivo dañado)".into()]);
    };
    let hay = |t: &str| arr(&i, "streams").iter().any(|s| gs(s, "codec_type") == t);
    let d = num(&i["format"]["duration"]).unwrap_or(0.0);
    let mut f: Vec<String> = vec![];
    for (t, n) in [("video", "sin pista de video"), ("audio", "sin pista de audio")] {
        if !hay(t) {
            f.push(n.into());
        }
    }
    if d < 10.0 {
        f.push(format!("dura solo {d:.1} s"));
    }
    let mide = |a: &str, x: &str, y: &str| ff_info(&sv!["-i", ps(&v), a, x, y, "-f", "null", "-"]);
    let n = |c: &regex::Captures, i: usize| c[i].parse::<f64>().unwrap_or(0.0);
    for c in re!(r"black_start:([\d.]+) black_end:([\d.]+)").captures_iter(&mide("-vf", "blackdetect=d=0.5:pix_th=0.08", "-an")) {
        // Un plano oscuro con algo claro (una tarjeta de título) no es un fallo
        let a = sv![
            "-v", "error", "-ss", format!("{:.2}", (n(&c, 1) + n(&c, 2)) / 2.0), "-i", ps(&v), "-frames:v", "1", "-vf",
            "scale=270:480,format=gray", "-f", "rawvideo", "-",
        ];
        let raw = run(&mut args(&ffmpeg(), &a), None, 60).map(|o| o.stdout).unwrap_or_default();
        if raw.iter().filter(|p| **p > 100).count() as f64 <= raw.len() as f64 * 0.002 {
            f.push(format!("pantalla negra {:.1}-{:.1} s", n(&c, 1), n(&c, 2)));
        }
    }
    if hay("audio") {
        let e = mide("-af", "silencedetect=n=-45dB:d=1.2", "-vn");
        for (a, b) in medidas(&e, "silence_start").into_iter().zip(medidas(&e, "silence_end")) {
            if a < d - 1.5 {
                f.push(format!("silencio {a:.1}-{b:.1} s (posible corte de sonido)"));
            }
        }
        if let Some(m) = medidas(&mide("-af", "volumedetect", "-vn"), "max_volume").first().filter(|m| **m >= -0.1) {
            f.push(format!("audio saturado (pico {m:.1} dB)"));
        }
    }
    if read_json(&r.join("audio/timing.json")).is_some_and(|t| arr(&t, "words").is_empty() && arr(&t, "lines").is_empty()) {
        f.push("sin tiempos de palabras: los subtítulos no se pueden mostrar".into());
    }
    Ok(f)
}

fn obs(sev: &str, area: &str, problema: String, arreglo: &str) -> Value {
    json!({"severity": sev, "area": area, "problem": problema, "fix": arreglo})
}

/// Duración, formato, textos y congelados. Devuelve (observaciones, medidas).
pub fn tecnicos(st: &Story, video: Option<&Path>, redes: &[String], exige: bool) -> (Vec<Value>, Value) {
    let largo = st.largo();
    let (mut lo, hi) = if largo { (240.0, 660.0) } else { (60.0, 150.0) };
    let (mut o, mut ck) = (vec![], json!({}));
    match video.filter(|v| v.exists()) {
        None if exige => o.push(obs("alta", "video", "No hay video renderizado.".into(), "Revisa el paso de video y ffmpeg.")),
        None => {}
        Some(v) => {
            let dir = v.parent().unwrap_or(Path::new("."));
            let mut pausa = Value::Null;
            if !largo {
                if read_json(&dir.join("parte.json")).is_some_and(|p| gb(&p, "parte")) {
                    lo = 50.0;
                }
                let k = crate::animacion::KIT.join("public/runs").join(cut(&fname(dir), 40)).join("plan.json");
                pausa = read_json(&k).map(|p| p["pausa"].clone()).unwrap_or_default();
            }
            let i = ffprobe(&sv!["-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", ps(v)])
                .ok()
                .and_then(|t| serde_json::from_str::<Value>(&t).ok());
            if let Some(i) = i {
                let (w, h, d) = (gi(&i["streams"][0], "width"), gi(&i["streams"][0], "height"), num(&i["format"]["duration"]).unwrap_or(0.0));
                ck["video"] = json!({"width": w, "height": h, "duration": d});
                if d < lo || d > hi {
                    o.push(obs("alta", "video", format!("Dura {d:.0} s; debe estar entre {lo} y {hi} s."), "Ajusta TARGET_SECONDS o acorta escenas."));
                }
                if w > 0 && !largo && h <= w {
                    o.push(obs("alta", "video", format!("No es vertical ({w}x{h})."), "Usa 1080x1920."));
                }
                if w > 0 && largo && w <= h {
                    o.push(obs("alta", "video", format!("El video largo debe ser horizontal ({w}x{h})."), "Usa 1920x1080."));
                }
            }
            for (a, b) in congelados(v, 4.5) {
                if pausa.is_object() && a >= gf(&pausa, "t0") - 1.0 && b.unwrap_or(1e9) <= gf(&pausa, "t1") + 1.0 {
                    continue;
                }
                let t = b.map_or(format!("desde {a:.0} s hasta el final"), |b| format!("{a:.0}-{b:.0} s"));
                o.push(obs("alta", "video", format!("Imagen congelada en {t}: el video se ve estático."), "Animar esa escena o acortarla."));
            }
            if std::fs::metadata(v).is_ok_and(|m| m.len() < 50_000) {
                o.push(obs("alta", "video", "El archivo es demasiado pequeño; probablemente está vacío.".into(), "Vuelve a generar el video."));
            }
        }
    }
    let n = crate::publicar::texto(st).chars().count();
    ck["caption_chars"] = json!(n);
    for p in redes {
        let l = gi(dato!("reviewer", "CAPTION_LIMITS"), p) as usize;
        if l > 0 && n > l {
            o.push(obs("alta", p, format!("El texto tiene {n} caracteres; {p} permite {l}."), "Acorta el caption."));
        }
    }
    let hay = |r: &str| redes.iter().any(|x| x == r);
    if hay("youtube") && st.title.chars().count() + if largo { 0 } else { 8 } > 100 {
        o.push(obs("baja", "youtube", "El título se cortará en YouTube.".into(), "Usa un título más corto."));
    }
    if hay("instagram") && st.hashtags.len() > 30 {
        o.push(obs("alta", "instagram", format!("{} hashtags; Instagram permite 30.", st.hashtags.len()), "Quita hashtags."));
    }
    for e in st.scenes.iter().filter(|e| e.lines.is_empty()) {
        o.push(obs("media", &format!("escena {}", e.index), "La escena no tiene diálogo ni narración.".into(), "Agrega una línea."));
    }
    (o, ck)
}

/// Lo que el oído no entendió, silencios dentro de una escena y falta de efectos.
pub fn de_audio(r: &Path, minimo: f64) -> Vec<Value> {
    let j = |f: &str| read_json(&r.join("audio").join(f)).unwrap_or_default();
    let mut o = vec![];
    for v in j("ear.json").as_object().into_iter().flat_map(|e| e.values()) {
        let p = num(&v["parecido_toma2"]).unwrap_or(0.0).max(num(&v["parecido"]).unwrap_or(1.0));
        if (0.0..minimo).contains(&p) {
            let (d, t) = (gsd(v, "dicho", &gs(v, "oido")), gsd(v, "texto", &gs(v, "guion")));
            o.push(obs("media", "pronunciación", format!("Se oye «{}» en vez de «{}».", cut(&d, 80), cut(&t, 80)),
                "Regrabar esa frase (frases:N) o ajustar su pronunciación."));
        }
    }
    let t = j("timing.json");
    for s in arr(&t, "scenes") {
        let ws: Vec<&Value> = arr(&t, "words").iter().filter(|w| (gf(s, "start")..gf(s, "end")).contains(&gf(w, "t0"))).collect();
        for w in ws.windows(2) {
            let h = gf(w[1], "t0") - gf(w[0], "t1");
            if h > 1.0 {
                o.push(obs("alta", "voz cortada", format!("Silencio de {h:.1} s dentro de la escena {} (segundo {:.1}).", gs(s, "index"), gf(w[0], "t1")),
                    "Regrabar esa escena."));
            }
        }
    }
    let s = j("sound_report.json");
    if s.is_object() && gi(&s, "sfx") == 0 {
        o.push(obs("baja", "sonido", "El video no tiene efectos de sonido.".into(), "Revisar storyboard.sfx."));
    }
    o
}

/// `trendverso viralidad CARPETA`
pub fn main(a: &[String]) -> Result<()> {
    let d = a.first().ok_or_else(|| anyhow!("Uso: trendverso viralidad CARPETA"))?;
    println!("{}", crate::textos::dumps_in(&predecir(Path::new(d))?.unwrap_or_default(), 1));
    Ok(())
}
