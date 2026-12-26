//! Cambios sobre un video ya hecho: una frase, la mezcla, un clip de Veo o volver a dibujarlo.
use crate::animacion::{KIT, Kit, npx_remotion, plan_video};
use crate::config::*;
use crate::media::*;
use crate::textos::{dumps, dumps_in};
use crate::util::*;
use crate::voz::Voz;
use crate::{flujo, partes, re, sonido, sv, tx, wav};
use anyhow::{Context, Result, bail};
use chrono::Local;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

const SR: f64 = 48000.0;

fn de(a: &str) -> PathBuf {
    resolve(&ROOT.join(a))
}

fn copiar(a: &Path, b: &Path, menos: &dyn Fn(&str) -> bool) -> Result<()> {
    std::fs::create_dir_all(b)?;
    for f in ls(a).iter().filter(|f| !menos(&fname(f))) {
        let d = b.join(fname(f));
        if f.is_dir() {
            copiar(f, &d, menos)?;
        } else {
            std::fs::copy(f, d)?;
        }
    }
    Ok(())
}

// --- Clips de Veo -----------------------------------------------------------------------------

/// Pone un clip en lugar de una toma 3D y encola el video para volver a dibujarlo.
pub fn veo(run: &Path, clip: &Path, n: u32, prueba: bool) -> Result<String> {
    let mut d = resolve(run);
    let clip = resolve(clip);
    let slug = |d: &Path| cut(&fname(d), 40);
    let runs = KIT.join("public/runs");
    let mut publ = runs.join(slug(&d));
    let toma = format!("toma3d_{n}.mp4");
    let mut orig = publ.join(&toma);
    if !orig.exists() {
        bail!("no existe {}", ps(&orig));
    }
    if prueba {
        let corto = partes::slug(&fname(&d).chars().skip(16).collect::<String>(), 24);
        let d2 = root("output/_pruebas").join(format!("{}-veo-{corto}", Local::now().format("%Y%m%d-%H%M%S")));
        copiar(&d, &d2, &|n| n.starts_with("video_antes_"))?;
        let p2 = runs.join(slug(&d2));
        copiar(&publ, &p2, &|_| false)?;
        for f in ls(&d2.join("libre_src")).iter().filter(|f| ext(f).starts_with("ts")) {
            if let Some(t) = read_lossy(f).filter(|t| t.contains(&slug(&d))) {
                std::fs::write(f, t.replace(&slug(&d), &slug(&d2)))?;
            }
        }
        (d, publ) = (d2, p2);
    } else {
        // La toma de Blender queda guardada para poder volver
        let r = publ.join(format!("toma3d_{n}.blender.mp4"));
        if !r.exists() {
            std::fs::copy(&orig, &r)?;
        }
        orig = r;
    }
    let destino = publ.join(&toma);
    let i = ffprobe(&sv!["-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", ps(&orig)])?;
    let i: Value = serde_json::from_str(&i)?;
    let i = &i["streams"][0];
    let (w, h, fps) = (gi(i, "width"), gi(i, "height"), gs(i, "r_frame_rate"));
    let (dt, dc) = (duration(&orig)?, duration(&clip)?);
    let mut vf = tx!("veo_montar.main.vf"; fps, w, h, w, h);
    if dc < dt {
        vf += &format!(",tpad=stop_mode=clone:stop_duration={:.2}", dt - dc + 0.1);
    }
    let tmp = destino.with_extension("nueva.mp4");
    ff(&sv![
        "-i", ps(&clip), "-t", format!("{dt:.3}"), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt",
        "yuv420p", "-movflags", "+faststart", ps(&tmp),
    ])?;
    std::fs::rename(&tmp, &destino)?;
    std::fs::create_dir_all(d.join("veo"))?;
    let copia = d.join("veo").join(format!("veo_toma{n}.{}", ext(&clip)));
    if copia != clip {
        std::fs::copy(&clip, &copia)?;
    }
    let ficha = json!({
        "toma": n, "clip": fname(&clip), "duracion_toma": dt, "duracion_clip": dc, "fps": fps, "tam": format!("{w}x{h}"),
        "prueba": prueba, "fecha": Local::now().format("%Y-%m-%d %H:%M").to_string(),
    });
    std::fs::write(d.join("veo/montaje.json"), dumps_in(&ficha, 1))?;
    let rel = d.strip_prefix(&*ROOT).map_or(ps(&d), ps);
    write_atomic(&logs().join("rerender").join(format!("veo-{}.txt", cut(&fname(&d), 30))), format!("{rel}\n").as_bytes())?;
    Ok(format!("Toma lista: {}\nEn cola para re-render: {rel}", ps(&destino)))
}

/// `trendverso veo <carpeta> <clip> [--toma N] [--prueba]`
pub fn main_veo(a: &[String]) -> Result<()> {
    let (Some(d), Some(c)) = (a.first(), a.get(1)) else { bail!("Uso: trendverso veo <carpeta> <clip> [--toma N] [--prueba]") };
    let n = a.iter().position(|x| x == "--toma").and_then(|i| a.get(i + 1)?.parse().ok()).unwrap_or(1);
    println!("{}", veo(&de(d), Path::new(c), n, a.iter().any(|x| x == "--prueba"))?);
    Ok(())
}

// --- Volver a dibujar -----------------------------------------------------------------------------

/// `trendverso rerender <carpeta>`: vuelve a dibujar la animación guardada, sin el agente.
pub fn main_rerender(a: &[String]) -> Result<()> {
    let ctx = flujo::cargar(&de(a.first().context("Uso: trendverso rerender <carpeta>")?))?;
    let k = Kit::new(&ctx)?;
    plan_video(&ctx, &k)?;
    let src = KIT.join("src/libre");
    std::fs::create_dir_all(&src)?;
    for f in ls(&ctx.dir.join("libre_src")).iter().filter(|f| ext(f).starts_with("ts") && !fname(f).contains(".antes_")) {
        std::fs::copy(f, src.join(fname(f)))?;
    }
    let tmp = KIT.join(format!("out/{}_rerender.mp4", k.slug));
    rm(&tmp);
    let p = format!("--props={}", k.props());
    let r = npx_remotion(&sv!["render", "src/index.ts", "Libre", ps(&tmp), p, "--concurrency=3", "--log=error"], 5400);
    std::fs::write(src.join("Actual.tsx"), tx!("libre.plantilla"))?;
    let r = r?;
    if !r.ok || !tmp.exists() {
        bail!("El dibujo falló: {}", tail(&r.stderr, 2000));
    }
    let v = ctx.dir.join("video.mp4");
    std::fs::rename(&tmp, &v)?;
    watermark(&ctx.dir, &v);
    normalize_loudness(&v, -14.0)?;
    let _ = ff(&sv!["-i", ps(&v), "-vf", "fps=1/4,scale=216:384,tile=8x3", "-frames:v", "1", ps(&ctx.dir.join("hoja_contacto.jpg"))]);
    println!("RERENDER LISTO {}", ps(&v));
    Ok(())
}

// --- Frases ------------------------------------------------------------------------------------------

/// Cifras y nombres de una frase: si cambian, la imagen también tiene que cambiar.
fn datos(t: &str) -> Vec<String> {
    let r = re!(concat!(
        r"\d[\d.,]*|\b(?:un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+|",
        r"treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien\w*|\w*cient[oa]s|mil|mill[oó]n\w*)\b|[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+"
    ));
    // Una mayúscula después de un punto no es un nombre
    let vale = |m: &regex::Match| {
        !m.as_str().starts_with(char::is_uppercase) || m.start() == 0 || re!(r"[\w,;:] $").is_match(&t[..m.start()])
    };
    r.find_iter(t).filter(vale).map(|m| m.as_str().to_string()).collect()
}

fn regrabar(f: &Path, s: &Settings) -> Result<()> {
    let j = read_json(f).with_context(|| format!("No puedo leer {}", ps(f)))?;
    let (texto, out) = (gs(&j, "texto"), ROOT.join(gs(&j, "salida")));
    let viejo = read_lossy(&out.with_extension("texto")).unwrap_or_default().trim().to_string();
    if !viejo.is_empty() && datos(&viejo) != datos(&texto) && env("IMAGEN_CORREGIDA") != "1" {
        bail!(
            "NO regrabo: cambian cifras o nombres y la imagen se quedaría con lo de antes.\n  antes: {viejo}\n  ahora: {texto}\n\
             Corrige también la animación y repite con IMAGEN_CORREGIDA=1."
        );
    }
    if let Some(d) = out.parent() {
        std::fs::create_dir_all(d)?;
    }
    if out.exists() {
        std::fs::rename(&out, out.with_extension("viejo.mp3"))?;
    }
    let p = Voz::new(s)?.con_contexto(gs(&j, "antes"), gs(&j, "despues")).decir(&texto, &gs(&j, "voz"), &out)?;
    println!("OK {}", std::fs::metadata(p)?.len());
    Ok(())
}

/// `trendverso frase <trabajo.json>` o `--pendientes`: graba frases sueltas ({voz, texto, antes, despues, salida}).
pub fn main_frase(a: &[String]) -> Result<()> {
    let mut s = Settings::load();
    s.mode = "live".into();
    if a.first().is_none_or(|x| x != "--pendientes") {
        return regrabar(&de(a.first().context("Uso: trendverso frase <trabajo.json> | --pendientes")?), &s);
    }
    let d = root("output/_parche_pendiente");
    std::fs::create_dir_all(d.join("hechos"))?;
    for f in ls(&d).iter().filter(|f| ext(f) == "json") {
        match regrabar(f, &s) {
            Ok(()) => std::fs::rename(f, d.join("hechos").join(fname(f)))?,
            Err(e) => println!("FALLO {}: {e}", fname(f)),
        }
    }
    println!("PARCHE LISTO");
    Ok(())
}

fn fuerza(x: &[f32]) -> f64 {
    let v: Vec<f64> = x.iter().filter(|v| v.abs() > 0.01).map(|v| (*v as f64).powi(2)).collect();
    if v.is_empty() { 1.0 } else { (v.iter().sum::<f64>() / v.len() as f64).sqrt() }
}

struct Corte {
    ini: f64,
    fin: f64,
    /// Cuánto más dura la frase nueva.
    mas: f64,
    escena: i64,
    linea: i64,
}

/// Segundo nuevo que corresponde a uno viejo; dentro de una frase cambiada se estira en proporción.
fn mover(cortes: &[Corte], t: f64) -> f64 {
    let mut suma = 0.0;
    for c in cortes {
        if t >= c.fin - 1e-6 {
            suma += c.mas;
        } else if t > c.ini {
            return t + suma + c.mas * (t - c.ini) / (c.fin - c.ini);
        }
    }
    t + suma
}

/// Reparte las palabras de la frase nueva según su largo.
fn palabras(texto: &str, ini: f64, dura: f64, c: &Corte) -> Vec<Value> {
    let v: Vec<&str> = texto.split_whitespace().collect();
    let total: usize = v.iter().map(|p| p.chars().count() + 2).sum();
    let mut t = ini + 0.03;
    v.iter()
        .map(|p| {
            let d = (dura - 0.15).max(0.1) * (p.chars().count() + 2) as f64 / total.max(1) as f64;
            t += d;
            json!({"w": p, "t0": round(t - d, 3), "t1": round(t - 0.08 * d, 3), "scene": c.escena, "line": c.linea})
        })
        .collect()
}

/// Cambia frases en voz.wav con los audios de `audio/fix`, corre los tiempos y rehace la mezcla.
/// Con `rotular`, los subtítulos toman el texto nuevo de story.json.
fn cambiar(d: &Path, cuales: &[(i64, i64)], marca: &str, rotular: bool) -> Result<Vec<Corte>> {
    let a = d.join("audio");
    let antes = |f: &str| a.join(f.replacen('.', &format!("_antes_{marca}."), 1));
    for f in ["voz.wav", "timing.json", "mix.wav", "sound_report.json"] {
        if !antes(f).exists() {
            std::fs::copy(a.join(f), antes(f)).with_context(|| format!("Falta audio/{f}"))?;
        }
    }
    let v = d.join(format!("video_antes_{marca}.mp4"));
    if !v.exists() {
        std::fs::copy(d.join("video.mp4"), v)?;
    }
    // Siempre se parte de la copia: repetir el arreglo no lo aplica dos veces
    let voz = wav::decodificar(&antes("voz.wav"), SR as u32, 1, 0.0)?;
    let mut t = read_json(&antes("timing.json")).context("Falta audio/timing.json")?;
    let st = read_json(&d.join("story.json")).context("Falta story.json")?;
    let mut nuevas = vec![];
    for (e, n) in cuales {
        let l = arr(&t, "lines").iter().find(|l| gi(l, "scene") == *e && gi(l, "line") == *n);
        let l = l.with_context(|| format!("No existe la frase {e}:{n}"))?;
        let f = a.join("fix").join(format!("scene{e:02}_line{n:02}.mp3"));
        let limpio = tempfile::Builder::new().suffix(".wav").tempfile()?;
        ff(&sv!["-i", ps(&f), "-af", LIMPIA, "-ac", "1", "-ar", "48000", ps(limpio.path())])?;
        let mut x = wav::leer(limpio.path())?.x;
        let (ini, fin) = (gf(l, "start"), gf(l, "end"));
        let g = fuerza(&voz[((ini * SR) as usize).min(voz.len())..((fin * SR) as usize).min(voz.len())]) / fuerza(&x);
        x.iter_mut().for_each(|v| *v *= g as f32);
        let c = Corte { ini, fin, mas: x.len() as f64 / SR - (fin - ini), escena: *e, linea: *n };
        nuevas.push((c, x));
    }
    nuevas.sort_by(|p, q| p.0.ini.total_cmp(&q.0.ini));
    let (mut y, mut cur) = (vec![], 0);
    for (c, x) in &nuevas {
        y.extend_from_slice(&voz[cur..(c.ini * SR) as usize]);
        y.extend_from_slice(x);
        cur = ((c.fin * SR) as usize).min(voz.len());
        println!("escena {} línea {}: {:.2} s → {:.2} s", c.escena, c.linea, c.fin - c.ini, c.fin - c.ini + c.mas);
    }
    y.extend_from_slice(&voz[cur..]);
    let cortes: Vec<Corte> = nuevas.into_iter().map(|x| x.0).collect();
    let corre = |x: &mut Value, k: &str| x[k] = json!(round(mover(&cortes, gf(x, k)), 3));
    for (k, ini, fin) in [("scenes", "start", "end"), ("lines", "start", "end"), ("words", "t0", "t1")] {
        for x in t[k].as_array_mut().into_iter().flatten() {
            corre(x, ini);
            corre(x, fin);
        }
    }
    corre(&mut t, "duration");
    if rotular {
        for c in &cortes {
            let texto = arr(&st, "scenes").iter().find(|e| gi(e, "index") == c.escena).map(|e| gs(&e["lines"][c.linea as usize], "text"));
            let texto = texto.unwrap_or_default();
            let es = |x: &Value| gi(x, "scene") == c.escena && gi(x, "line") == c.linea;
            if let Some(l) = t["lines"].as_array_mut().and_then(|v| v.iter_mut().find(|l| es(l))) {
                l["text"] = json!(texto);
            }
            if let Some(w) = t["words"].as_array_mut() {
                w.retain(|w| !es(w));
                w.extend(palabras(&texto, mover(&cortes, c.ini), c.fin - c.ini + c.mas, c));
                w.sort_by(|p, q| gf(p, "t0").total_cmp(&gf(q, "t0")));
            }
        }
    }
    wav::escribir(&a.join("voz.wav"), &wav::Wav { sr: SR as u32, ch: 1, x: y })?;
    write_atomic(&a.join("timing.json"), dumps(&t).as_bytes())?;
    mezclar(d, &antes("sound_report.json"))?;
    Ok(cortes)
}

const LIMPIA: &str = "silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.05,areverse,\
    silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.1,areverse,\
    silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-58dB:stop_silence=0.3";

/// Rehace la mezcla con la misma música que dice el informe.
fn mezclar(d: &Path, informe: &Path) -> Result<()> {
    let r = read_json(informe).context("Falta audio/sound_report.json")?;
    let pista = gs(&r, "track").rsplit('/').next().unwrap_or("").to_string();
    let m = json!({"energy": r["energy"], "bpm": num(&r["bpm"]).unwrap_or(100.0) as i64, "genre": gs(&r, "genre")});
    sonido::mezclar(d, &m, Some(&pista).filter(|p| !p.is_empty()).map(|p| p.as_str()))
}

/// `trendverso cambiar <carpeta> 3:0 4:1…`: cambia frases y deja el video listo para `rerender`.
pub fn main_cambiar(a: &[String]) -> Result<()> {
    let par = |x: &String| x.split_once(':').and_then(|(e, n)| Some((e.parse().ok()?, n.parse().ok()?)));
    let v: Option<Vec<(i64, i64)>> = a.iter().skip(1).map(par).collect();
    let (Some(d), Some(v)) = (a.first(), v.filter(|v| !v.is_empty())) else { bail!("Uso: trendverso cambiar <carpeta> <escena>:<línea>…") };
    let d = de(d);
    let c = cambiar(&d, &v, "gancho", true)?;
    println!("LISTO: {} frases; ahora corre `trendverso rerender {}`", c.len(), ps(&d));
    Ok(())
}

/// `trendverso parche <carpeta>`: cambia las frases de audio/fix sin volver a dibujar; la imagen se congela o se recorta.
pub fn main_parche(a: &[String]) -> Result<()> {
    let d = de(a.first().context("Uso: trendverso parche <carpeta>")?);
    let v: Vec<(i64, i64)> = ls(&d.join("audio/fix"))
        .iter()
        .filter_map(|f| {
            let n = fname(f);
            let m = re!(r"^scene(\d+)_line(\d+)\.mp3$").captures(&n)?;
            Some((m[1].parse().ok()?, m[2].parse().ok()?))
        })
        .collect();
    if v.is_empty() {
        bail!("No hay frases nuevas en audio/fix.");
    }
    let c = cambiar(&d, &v, "parche", false)?;
    let vid = d.join("video_antes_parche.mp4");
    let (mut f, mut prev) = (vec![], 0.0);
    for (n, c) in c.iter().enumerate() {
        let alarga = if c.mas > 0.0 { format!(",tpad=stop_mode=clone:stop_duration={:.3}", c.mas) } else { String::new() };
        f.push(format!("[0:v]trim={prev}:{:.3},setpts=PTS-STARTPTS{alarga}[v{n}]", c.fin + c.mas.min(0.0)));
        prev = c.fin;
    }
    let n = c.len() + 1;
    f.push(format!("[0:v]trim={prev}:{},setpts=PTS-STARTPTS[v{}]", duration(&vid)?, c.len()));
    f.push(format!("{}concat=n={n}:v=1:a=0,fps=30,format=yuv420p[v]", (0..n).map(|i| format!("[v{i}]")).collect::<String>()));
    let tmp = d.join("video_tmp.mp4");
    ff(&sv![
        "-i", ps(&vid), "-i", ps(&d.join("audio/mix.wav")), "-filter_complex", f.join(";"), "-map", "[v]", "-map", "1:a", "-c:v",
        "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest", "-movflags", "+faststart", ps(&tmp),
    ])?;
    std::fs::rename(&tmp, d.join("video.mp4"))?;
    println!("LISTO {}", ps(&d.join("video.mp4")));
    Ok(())
}

/// `trendverso mezclar <carpeta>`: rehace solo el sonido y lo pone en el video, sin tocar la imagen.
pub fn main_mezclar(a: &[String]) -> Result<()> {
    let d = de(a.first().context("Uso: trendverso mezclar <carpeta>")?);
    let v = d.join("video_antes_remezcla.mp4");
    if !v.exists() {
        std::fs::copy(d.join("video.mp4"), &v)?;
    }
    mezclar(&d, &d.join("audio/sound_report.json"))?;
    let tmp = d.join("video_tmp.mp4");
    ff(&sv![
        "-i", ps(&v), "-i", ps(&d.join("audio/mix.wav")), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", ps(&tmp),
    ])?;
    std::fs::rename(&tmp, d.join("video.mp4"))?;
    println!("LISTO {}", ps(&d.join("video.mp4")));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cifras_y_nombres() {
        assert_eq!(datos("A los 25, Ana ahorra mil pesos."), ["25,", "Ana", "mil"]);
        assert_eq!(datos("Hoy ahorra Luis"), ["Hoy", "Luis"]);
        assert_ne!(datos("Ana tiene 25"), datos("Ana tiene 26"));
    }

    #[test]
    fn corre_los_tiempos() {
        let c = |ini, fin, mas| Corte { ini, fin, mas, escena: 1, linea: 0 };
        let v = [c(2.0, 4.0, 1.0), c(6.0, 7.0, -0.5)];
        assert_eq!([1.0, 3.0, 4.0, 5.0, 7.0, 9.0].map(|t| mover(&v, t)), [1.0, 3.5, 5.0, 6.0, 7.5, 9.5]);
        let p = palabras("hola mundo", 1.0, 1.15, &v[0]);
        assert_eq!((gf(&p[0], "t0"), p.len()), (1.03, 2));
        assert!(gf(&p[1], "t1") < 2.05);
    }
}
