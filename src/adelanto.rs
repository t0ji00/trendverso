//! Mientras un video se dibuja, el siguiente adelanta investigación, guion, pronunciación y voz (el autor, 27 dic 2026).
//! Trabaja aparte, en logs/adelantos/, y el tema sigue en la cola: si algo falla, ese video se hace completo como siempre.
//! Se apaga creando logs/SIN_ADELANTO.
use crate::config::*;
use crate::modelos::Ctx;
use crate::util::*;
use crate::{flujo, log, partes};
use anyhow::{Context, Result, bail};
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

/// Lo más que la cola espera a que termine un adelanto en marcha.
const ESPERA: u64 = 600;

fn base() -> PathBuf {
    logs().join("adelantos")
}

/// Fichas de los adelantos: {tema, estado, pid, carpeta, segundos}.
fn fichas(base: &Path) -> Vec<(PathBuf, Value)> {
    ls(base).into_iter().filter(|p| ext(p) == "json").filter_map(|p| Some((p.clone(), read_json(&p)?))).collect()
}

/// Se reconoce por el texto del tema y no por el archivo, que cambia de nombre al reordenar la cola.
fn de_tema(base: &Path, tema: &str) -> Option<(PathBuf, Value)> {
    fichas(base).into_iter().find(|(_, f)| gs(f, "tema").trim() == tema.trim())
}

fn es_voz(tema: &str) -> bool {
    let l = tema.lines().next().unwrap_or_default();
    ["[FACEBOOK]", "[INSTAGRAM]", "[YOUTUBE]"].iter().any(|r| l.contains(r)) && !crate::sinvoz::es(tema)
}

/// El primer tema con voz de la cola, si todavía no se adelantó (las canicas y las construcciones no llevan guion ni voz).
fn elegir(temas: &[(String, String)], base: &Path) -> Option<(String, String)> {
    temas.iter().find(|t| es_voz(&t.1)).filter(|t| de_tema(base, &t.1).is_none()).cloned()
}

fn siguiente() -> Result<Option<PathBuf>> {
    let hay_lista = read_lossy(&root("marca/temas.txt")).unwrap_or_default().lines().any(flujo::es_tema);
    if logs().join("SIN_ADELANTO").exists() || logs().join("PAUSA").exists() || hay_lista {
        return Ok(None);
    }
    let mut v: Vec<(String, String)> = ls(&logs().join("temas"))
        .into_iter()
        .filter(|p| ext(p) == "txt")
        .filter_map(|p| Some((fname(&p), read_lossy(&p)?)))
        .collect();
    v.sort();
    // La parte 2 entra de primera en la cola cuando termina la 1, que ya tiene su guion definitivo
    if let Some(t) = partes::por_venir() {
        v.insert(0, t);
    }
    let Some((n, t)) = elegir(&v, &base()) else { return Ok(None) };
    let f = logs().join("nichos").join(n);
    write_atomic(&f, t.as_bytes())?;
    Ok(Some(f))
}

fn limpiar(base: &Path) {
    let viejo = |p: &Path| epoch() - mtime(p) > 7.0 * 86400.0;
    for p in ls(base).iter().filter(|p| viejo(p)) {
        if p.is_dir() {
            let _ = std::fs::remove_dir_all(p);
        } else {
            rm(p);
        }
    }
}

fn completo(d: &Path) -> bool {
    ["story.json", "revision_guion.json", "audio/voz.wav", "audio/timing.json"].iter().all(|f| d.join(f).exists())
}

fn hacer() -> Result<()> {
    let nf = PathBuf::from(env("TV_NICHO_FILE"));
    let tema = read_lossy(&nf).context("no encuentro el tema")?;
    let b = base();
    std::fs::create_dir_all(&b)?;
    limpiar(&b);
    if de_tema(&b, &tema).is_some() {
        return Ok(());
    }
    let f = b.join(format!("{}.json", stem(&nf)));
    let t = std::time::Instant::now();
    let ficha = |estado: &str, d: Option<&Path>| {
        json!({"tema": tema, "estado": estado, "pid": std::process::id(), "carpeta": d.map(fname), "segundos": t.elapsed().as_secs()})
    };
    write_json(&f, &ficha("haciendo", None))?;
    set_env("TV_SOLO_VOZ", "1");
    let r = (|| -> Result<Ctx> {
        let mut s = Settings::load();
        s.mode = "live".into();
        s.output_dir = b.clone();
        let ctx = if partes::es_segunda(&tema) {
            let d = partes::adelantar(&nf, &b)?;
            flujo::retomar(&mut s, &d, "productor", "editor")?
        } else {
            flujo::nuevo(&mut s, "editor")?
        };
        if !completo(&ctx.dir) {
            bail!("faltan archivos de la voz");
        }
        Ok(ctx)
    })();
    match r {
        Ok(c) => {
            write_json(&f, &ficha("listo", Some(&c.dir)))?;
            log!("adelanto", "Guion y voz del siguiente video listos en {:.0} min.", t.elapsed().as_secs_f64() / 60.0);
            Ok(())
        }
        Err(e) => {
            write_json(&f, &ficha("fallo", None))?;
            Err(e.context("el adelanto falló; ese video se hará completo en su turno"))
        }
    }
}

/// Pasa un adelanto a output/ y corrige las rutas guardadas dentro.
fn mover(de: &Path, a: &Path) -> Result<()> {
    if a.exists() {
        bail!("ya existe {}", fname(a));
    }
    std::fs::rename(de, a)?;
    for f in ls(a).into_iter().chain(ls(&a.join("audio"))).filter(|p| ext(p) == "json") {
        if let Some(t) = read_lossy(&f).filter(|t| t.contains(&ps(de))) {
            write_atomic(&f, t.replace(&ps(de), &ps(a)).as_bytes())?;
        }
    }
    Ok(())
}

/// Entrega el adelanto de este tema, si lo hay y sirve. Cualquier problema devuelve None y el video se hace completo.
fn usar(nf: &Path, b: &Path, salida: &Path) -> Result<Option<PathBuf>> {
    let Some(tema) = read_lossy(nf) else { return Ok(None) };
    let t = std::time::Instant::now();
    let (f, x) = loop {
        let Some((f, x)) = de_tema(b, &tema) else { return Ok(None) };
        let sigue = gs(&x, "estado") == "haciendo" && crate::estado::vivo(gi(&x, "pid"));
        if !sigue {
            break (f, x);
        }
        if t.elapsed().as_secs() > ESPERA {
            return Ok(None);
        }
        std::thread::sleep(std::time::Duration::from_secs(5));
    };
    rm(&f);
    let n = gs(&x, "carpeta");
    let d = b.join(&n);
    if gs(&x, "estado") != "listo" || n.is_empty() || !completo(&d) {
        return Ok(None);
    }
    let a = salida.join(&n);
    mover(&d, &a)?;
    write_json(&a.join("adelanto.json"), &json!({"segundos": x["segundos"], "espera": t.elapsed().as_secs()}))?;
    partes::anotar_segunda(&a)?;
    Ok(Some(a))
}

/// `trendverso adelanto [siguiente | usar TEMA]`: la salida la lee «_Video con tema.command».
pub fn main(a: &[String]) -> Result<()> {
    let r = match a.first().map(String::as_str) {
        None => return hacer(),
        Some("siguiente") => siguiente(),
        Some("usar") => usar(Path::new(a.get(1).context("falta el tema")?), &resolve(&base()), &resolve(&root("output"))),
        Some(x) => bail!("No conozco «{x}»: siguiente o usar TEMA"),
    }?;
    if let Some(p) = r {
        println!("{}", ps(&p));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn carpeta(n: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("tv-adelanto-{n}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(d.join("b/20261227-1-x/audio")).unwrap();
        std::fs::create_dir_all(d.join("output")).unwrap();
        d
    }

    #[test]
    fn elige_el_primero_con_voz() {
        let d = carpeta("elige");
        let t = |n: &str, x: &str| (n.to_string(), x.to_string());
        let v = [t("1.txt", "[SATISFACTORIO] a"), t("15.txt", "[YOUTUBE] SIN NARRADOR: z"), t("2.txt", "[YOUTUBE] b"), t("3.txt", "[FACEBOOK] c")];
        assert_eq!(elegir(&v, &d.join("b")).unwrap().0, "2.txt");
        // Ya adelantado, aunque le cambien el nombre: no se repite ni se salta al siguiente
        write_json(&d.join("b/viejo.json"), &json!({"tema": "[YOUTUBE] b\n", "estado": "fallo"})).unwrap();
        assert!(elegir(&v, &d.join("b")).is_none());
        let _ = std::fs::remove_dir_all(&d);
    }

    #[test]
    fn entrega_solo_lo_que_sirve() {
        let d = carpeta("usa");
        let (b, o, nf) = (d.join("b"), d.join("output"), d.join("t.txt"));
        let c = b.join("20261227-1-x");
        std::fs::write(&nf, "[FACEBOOK] tema").unwrap();
        assert!(usar(&nf, &b, &o).unwrap().is_none(), "sin adelanto");
        let ficha = |tema: &str, e: &str| write_json(&b.join("t.json"), &json!({"tema": tema, "estado": e, "pid": 0, "carpeta": "20261227-1-x"})).unwrap();
        ficha("[FACEBOOK] tema", "fallo");
        assert!(usar(&nf, &b, &o).unwrap().is_none(), "falló");
        ficha("[FACEBOOK] tema", "listo");
        assert!(usar(&nf, &b, &o).unwrap().is_none(), "incompleto");
        for f in ["revision_guion.json", "audio/voz.wav", "audio/timing.json"] {
            std::fs::write(c.join(f), "{}").unwrap();
        }
        std::fs::write(c.join("story.json"), json!({"audio_path": ps(&c.join("audio/scene01.m4a"))}).to_string()).unwrap();
        ficha("[FACEBOOK] otro tema", "listo");
        assert!(usar(&nf, &b, &o).unwrap().is_none(), "el tema cambió");
        ficha("[FACEBOOK] tema", "listo");
        let r = usar(&nf, &b, &o).unwrap().unwrap();
        assert_eq!(gs(&read_json(&r.join("story.json")).unwrap(), "audio_path"), ps(&o.join("20261227-1-x/audio/scene01.m4a")));
        assert!(!c.exists() && usar(&nf, &b, &o).unwrap().is_none(), "se usa una sola vez");
        let _ = std::fs::remove_dir_all(&d);
    }
}
