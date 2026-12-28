//! My Marble World: videos de canicas. Una canción, un mundo nuevo y tres clips cortos.
//! `sat.c` calcula piezas, canicas y cámara; `herramientas/canicas` lo dibuja con Three.js.
use crate::config::*;
use crate::ia::Agente;
use crate::media::{dur, ff, poner_marca};
use crate::procesos::{abrir_studio, yo};
use crate::sat_musica::{self as musica, Partitura};
use crate::textos::{dumps, dumps_in, format as formato};
use crate::util::*;
use crate::{dato, log, medida, re, redes, sv, tx};
use anyhow::{Context, Result, anyhow, bail};
use chrono::Local;
use serde_json::{Value, json};
use sha1::{Digest, Sha1};
use std::path::{Path, PathBuf};

const TAGS: [&str; 5] = ["satisfying", "oddlysatisfying", "marblerun", "asmr", "animation"];
const PREGUNTAS: [&str; 4] = [
    "Which part was your favorite, and why?",
    "What place should we build next?",
    "Would you live in this little world?",
    "Where do you watch these: in bed, at work or on the bus?",
];

fn aqui() -> PathBuf {
    root("trendverso/satisfactorio")
}
fn taller() -> PathBuf {
    root("herramientas/canicas")
}
fn estado_dir() -> PathBuf {
    logs().join("satisfactorio")
}

// --- Biblioteca -----------------------------------------------------------------

fn historial_file() -> PathBuf {
    root("marca/satisfactorio_historial.json")
}

pub fn historial() -> Vec<Value> {
    read_json(&historial_file()).and_then(|v| v.as_array().cloned()).unwrap_or_default()
}

fn anotar(mut d: Value) -> Result<()> {
    let mut h = historial();
    h.retain(|x| x["musica"] != d["musica"]);
    d["fecha"] = json!(Local::now().format("%Y-%m-%dT%H:%M").to_string());
    h.push(d);
    write_atomic(&historial_file(), (dumps_in(&json!(h), 1) + "\n").as_bytes())
}

pub fn clave(n: &str) -> String {
    re!(r"[^a-z0-9]+").replace_all(&n.to_lowercase().replace('ü', "u"), "-").trim_matches('-').into()
}

pub struct Musica {
    pub clave: String,
    pub titulo: String,
    pub archivo: Option<PathBuf>,
    autor: String,
}

/// Canciones propias (las más antiguas primero) y después las clásicas; ninguna se repite.
pub fn musica_libre() -> Vec<Musica> {
    // Las construcciones salen en este mismo canal: sus canciones tampoco se repiten
    let usadas: Vec<String> = historial().iter().chain(&crate::construye::historial()).map(|x| gs(x, "musica")).collect();
    let mut f: Vec<PathBuf> =
        ls(&root("musica/satisfactorio")).into_iter().filter(|p| ["wav", "mp3", "m4a"].contains(&ext(p).as_str())).collect();
    f.sort_by(|a, b| mtime(a).total_cmp(&mtime(b)));
    let propias = f.into_iter().map(|p| Musica {
        clave: clave(&stem(&p)),
        titulo: redes::titular(&stem(&p).replace(['-', '_'], " ")),
        archivo: Some(p),
        autor: String::new(),
    });
    let clasicas = dato!("sat", "PIEZAS").as_object().unwrap().iter().map(|(k, p)| Musica {
        clave: k.clone(),
        titulo: gs(p, "titulo"),
        archivo: None,
        autor: gs(p, "autor"),
    });
    propias.chain(clasicas).filter(|m| !usadas.contains(&m.clave)).collect()
}

fn elegir(tema: &str) -> Option<Musica> {
    let mut v = musica_libre();
    let t = tema.to_lowercase();
    let i = v.iter().position(|m| t.contains(&m.titulo.to_lowercase())).unwrap_or(0);
    (!v.is_empty()).then(|| v.swap_remove(i))
}

/// Un dibujo hecho en C (`eNN_nombre.h`) con su ficha al lado.
struct Escena {
    k: i64,
    archivo: PathBuf,
    ficha: Value,
}

fn escenas() -> Vec<Escena> {
    let mut v: Vec<Escena> = ls(&aqui().join("escenas"))
        .into_iter()
        .filter_map(|f| {
            let k = re!(r"^e(\d+)_.*\.h$").captures(&fname(&f))?[1].parse().ok()?;
            let ficha = read_json(&f.with_extension("json")).unwrap_or(json!({}));
            Some(Escena { k, archivo: f, ficha })
        })
        .collect();
    v.sort_by(|a, b| fname(&a.archivo).cmp(&fname(&b.archivo)));
    v
}

fn mundos() -> Vec<Escena> {
    escenas().into_iter().filter(|e| gb(&e.ficha, "mundo")).collect()
}

fn lugares() -> Vec<String> {
    let viejos = dato!("sat", "LUGARES_VIEJOS").as_array().unwrap().iter().map(vs);
    viejos.chain(mundos().iter().map(|e| gs(&e.ficha, "lugar"))).filter(|l| !l.is_empty()).collect()
}

/// Mete un mundo en el motor: sus saltos siguen la melodía y cada voz de la partitura tiene su canica.
fn envolver(escena: &Path, destino: &Path) -> Result<()> {
    let m = ps(&taller().join("motor"));
    let cambios = ["hop", "spr", "gl", "alto"];
    let pone: String = cambios.iter().map(|x| format!("#define {x} ml_{x}\n")).collect();
    let quita: String = cambios.iter().map(|x| format!("#undef {x}\n")).collect();
    let t = format!(
        "static float datos[32];\n#include \"{m}/melodia.h\"\n{pone}#include \"{}\"\n{quita}#include \"{m}/voces_mundo.h\"\n\
         static void nueva(Esc e,float t,int s,int todo,float u){{vm_mundo(e,t,s,todo,u);}}\n",
        ps(&resolve(escena))
    );
    write_atomic(destino, t.as_bytes())
}

/// Compila `sat.c` (medidas) o un programa de `herramientas/canicas/motor` con el mundo ya envuelto.
fn compilar(fuente: &Path, nuevas: &Path, salida: &Path, op: &[String]) -> Result<Out> {
    let cc = find_bin("clang").or(find_bin("gcc")).unwrap_or("cc".into());
    let mut a = op.to_vec();
    a.extend(sv!["-w", format!("-I{}", ps(&aqui())), format!("-DNUEVAS=\"{}\"", ps(nuevas)), ps(fuente), "-o", ps(salida), "-lm"]);
    run(&mut args(&cc, &a), None, 180)
}

fn rapido() -> Vec<String> {
    sv!["-O3", "-ffast-math", if cfg!(target_os = "macos") { "-mcpu=native" } else { "-march=native" }]
}

/// Compila el exportador de un mundo: escribe lo que Three.js necesita de cada cuadro.
fn exportador(nuevas: &Path, salida: &Path) -> Result<()> {
    let r = compilar(&taller().join("motor/exporta.c"), nuevas, salida, &rapido())?;
    if !r.ok {
        bail!("No compila el motor de canicas: {}", tail(&r.stderr, 600));
    }
    Ok(())
}

/// Corre Remotion en uno de los talleres de dibujo (`herramientas/canicas`, `herramientas/construye`).
fn remotion(taller: &Path, a: &[String], secs: u64) -> Result<Out> {
    let mut v = sv!["remotion"];
    v.extend_from_slice(a);
    let npx = find_bin("npx").unwrap_or("/opt/homebrew/bin/npx".into());
    run(args(&npx, &v).current_dir(taller), None, secs)
}

/// El programa de dibujo empaquetado; se rehace solo si cambió su código.
fn paquete(taller: &Path) -> Result<PathBuf> {
    let (d, listo) = (taller.join("salidas/bundle"), taller.join("salidas/bundle/index.html"));
    let nuevo = ls(&taller.join("src")).iter().map(|f| mtime(f)).fold(0.0, f64::max);
    if !listo.is_file() || mtime(&listo) < nuevo {
        if !taller.join("node_modules/remotion").exists() {
            bail!("Falta instalar el dibujo: npm ci en herramientas/{}.", fname(taller));
        }
        let vacio = taller.join("salidas/vacio");
        std::fs::create_dir_all(&vacio)?;
        let o = remotion(
            taller,
            &sv!["bundle", "src/index.tsx", format!("--public-dir={}", ps(&vacio)), format!("--out-dir={}", ps(&d)), "--log=error"],
            600,
        )?;
        if !o.ok || !listo.is_file() {
            bail!("No se pudo preparar el dibujo de {}: {}", fname(taller), tail(&o.fallo(), 400));
        }
        std::fs::create_dir_all(d.join("public"))?;
    }
    Ok(d)
}

/// Dibuja con Three.js lo que hay en `cuadros`; la composición lleva el nombre del taller con mayúscula.
pub fn dibujar(taller: &Path, cuadros: &Path, salida: &Path, mut props: Value, op: &[String]) -> Result<Out> {
    let b = paquete(taller)?;
    let nombre = format!("v{}", std::process::id());
    let enlace = b.join("public").join(&nombre);
    let _ = std::fs::remove_file(&enlace);
    std::os::unix::fs::symlink(resolve(cuadros), &enlace)?;
    props["carpeta"] = json!(nombre);
    props["detalle"] = json!(1);
    let mut a = sv!["render", ps(&b), redes::titular(&fname(taller)), ps(salida), "--gl=angle", "--timeout=240000", "--log=error", format!("--props={}", dumps(&props))];
    a.extend_from_slice(op);
    let r = remotion(taller, &a, 7200);
    let _ = std::fs::remove_file(&enlace);
    r
}

// --- Mundos nuevos ----------------------------------------------------------------

const ETAPAS: usize = 7;

fn meta_puntos() -> i64 {
    mundos().last().map_or(320, |e| ((gf(&e.ficha, "puntos") * 1.05).max(320.0).round_ties_even() as i64).min(700))
}

fn parte(v: impl Iterator<Item = f64>, q: f64) -> f64 {
    let mut v: Vec<f64> = v.collect();
    v.sort_by(f64::total_cmp);
    v.get(((v.len() as f64 * q) as usize).min(v.len().max(1) - 1)).copied().unwrap_or(0.0)
}

/// Lo que dice el motor de cada cuadro: `f` lo dibujado, `m` cámara y canica principal.
struct Medidas {
    f: Vec<Vec<f64>>,
    m: Vec<Vec<f64>>,
}

impl Medidas {
    fn leer(t: &str) -> Result<Self> {
        let n = |l: &str| l.split_whitespace().filter_map(|x| x.parse().ok()).collect::<Vec<f64>>();
        let (m, f): (Vec<&str>, Vec<&str>) = t.lines().filter(|l| !l.is_empty()).partition(|l| l.starts_with('M'));
        let r = Medidas { f: f.into_iter().map(n).collect(), m: m.into_iter().map(|l| n(&l[1..])).collect() };
        if r.f.len() < 60 || r.f.len() != r.m.len() || r.f.iter().any(|x| x.len() < 7) || r.m.iter().any(|x| x.len() < 11) {
            bail!("El motor no dio las medidas de la escena.");
        }
        Ok(r)
    }

    /// Cuadro donde más salta la medida `i`.
    fn peor(&self, i: usize) -> usize {
        (1..self.m.len()).fold(1, |a, b| if self.m[b][i] > self.m[a][i] { b } else { a })
    }

    fn todas(&self, notas: &[f64], voces: &[f64]) -> Value {
        let (f, m, n) = (&self.f, &self.m, self.f.len());
        let max = |i: usize| f.iter().map(|x| x[i]).fold(0.0, f64::max);
        let nuevas: Vec<i64> = (0..ETAPAS).map(|e| m.iter().filter(|r| r[0] as usize == e).map(|r| r[1]).sum::<f64>() as i64).collect();
        let (a, b) = (self.peor(3), self.peor(4));
        let (cam, seg) = if m[a][3] >= m[b][4] { (m[a][3], a) } else { (m[b][4], b) };
        let c = self.peor(5);
        let movidas = parte(f.iter().map(|x| x[2]), 0.9);
        let mut r = json!({
            "piezas": max(1), "adornos": parte(f.iter().zip(m).map(|(x, q)| x[1] - q[7]), 0.5), "movidas": movidas, "bolas": max(3),
            "principal_a_la_vista": round(m.iter().map(|x| x[2]).sum::<f64>() / n as f64, 3), "rotas": f.iter().map(|x| x[6]).sum::<f64>(),
            "lugar_nuevo_por_etapa": nuevas, "salto_camara": cam, "seg_salto_camara": round(seg as f64 / 60.0, 2), "salto_canica": m[c][5],
            "seg_salto_canica": round(c as f64 / 60.0, 2),
            "alejarse_al_final": round(m[n - 1][6] / parte(m.iter().map(|x| x[6]), 0.4).max(0.01), 2),
            "puntos": (max(1) / 4.0 + movidas + 10.0 * parte(f.iter().map(|x| x[4]), 0.9)).round_ties_even() as i64,
        });
        for (k, v) in self.sincronia(notas, voces).as_object().unwrap() {
            r[k] = v.clone();
        }
        r
    }

    /// Cuántos rebotes de la canica principal caen en una nota, y cuántas notas toca alguna canica (`voces`: golpes de las otras dos).
    fn sincronia(&self, notas: &[f64], voces: &[f64]) -> Value {
        let v: Vec<[f64; 3]> = self.m.windows(2).map(|w| [8, 9, 10].map(|k| w[1][k] - w[0][k])).collect();
        let mut q = vec![0.0];
        q.extend(v.windows(2).map(|w| (0..3).map(|k| (w[1][k] - w[0][k]).powi(2)).sum::<f64>().sqrt()));
        // El golpe se reparte en los cuadros que dura el hundimiento: basta con el doble y medio de lo normal en el aire
        let lim = (2.5 * parte(q.iter().copied(), 0.5)).max(0.02);
        let golpes: Vec<f64> = (2..q.len() - 2)
            .filter(|i| q[*i] > lim && q[*i] >= q[i - 2..=i + 2].iter().copied().fold(0.0, f64::max))
            .map(|i| i as f64 / 60.0)
            .collect();
        // La canica toca en la nota y se hunde hasta 0.1 s con la pieza: el cambio de dirección se ve un poco después
        let va = |golpe: f64, nota: f64| (-0.034..=0.1).contains(&(golpe - nota));
        let (bien, mal): (Vec<f64>, Vec<f64>) = golpes.iter().copied().partition(|g| notas.iter().any(|n| va(*g, *n)));
        let oidas = notas.iter().filter(|n| golpes.iter().any(|g| va(*g, **n)) || voces.iter().any(|g| (g - **n).abs() <= 0.034)).count();
        json!({
            "rebotes": golpes.len(), "rebotes_en_nota": round(bien.len() as f64 / golpes.len().max(1) as f64, 3),
            "notas_con_rebote": round(oidas as f64 / notas.len().max(1) as f64, 3),
            "fuera": mal.iter().take(8).map(|t| round(*t, 2)).collect::<Vec<_>>(),
        })
    }
}

fn revisar_ficha(d: &Path) -> std::result::Result<Value, String> {
    let m = read_json(&d.join("escena.json")).unwrap_or_default();
    let paleta = m["paleta"].as_i64().filter(|p| (0..7).contains(p));
    let clips = arr(&m, "clips");
    let mut et: Vec<i64> = clips.iter().filter(|c| gb(c, "titulo")).map(|c| gi(c, "etapa")).filter(|e| (1..=ETAPAS as i64).contains(e)).collect();
    et.sort();
    et.dedup();
    let Some(p) = paleta.filter(|_| ["nombre", "lugar", "titulo"].iter().all(|k| gb(&m, k)) && clips.len() == 3 && et.len() == 3) else {
        return Err(tx!("creador.meta.t").into());
    };
    if mundos().last().is_some_and(|u| gi(&u.ficha, "paleta") == p) {
        return Err(format!("La paleta {p} es la del video anterior: usa otra."));
    }
    let l = gs(&m, "lugar");
    if lugares().iter().any(|x| clave(x) == clave(&l)) {
        return Err(format!("El lugar «{l}» ya se usó: inventa otro."));
    }
    if strs(&m, "nuevo").iter().filter(|x| !x.trim().is_empty()).count() < 2 {
        return Err("escena.json: faltan en \"nuevo\" las dos cosas que ningún mundo anterior tuvo y en qué etapa se ven.".into());
    }
    Ok(m)
}

/// Compila y mide la escena de una carpeta. Devuelve los problemas y las medidas.
fn probar(d: &Path) -> Result<(Vec<String>, Value)> {
    let malo = |t: String| Ok((vec![t], json!({})));
    let f = d.join("escena_nueva.h");
    let glsl = read_lossy(&d.join("escena_nueva.glsl")).unwrap_or_default();
    if !glsl.contains("vec3 piso(") || !glsl.contains("vec3 cielo(") {
        return malo("Falta escena_nueva.glsl con las funciones piso y cielo.".into());
    }
    let Some(t) = read_lossy(&f) else { return malo("Falta escena_nueva.h".into()) };
    let t = re!(r"(?s)/\*.*?\*/").replace_all(&t, "").into_owned();
    let t = re!(r"//.*").replace_all(&t, "").into_owned();
    if let Some(m) = re!(tx!("creador.prohibido").trim()).find(&t) {
        return malo(format!("No se permite «{}» en la escena (ni # ni funciones del sistema ni memoria dinámica).", m.as_str()));
    }
    if !t.contains("esc_nueva") {
        return malo("La función debe llamarse esc_nueva.".into());
    }
    let ficha = match revisar_ficha(d) {
        Ok(m) => m,
        Err(e) => return malo(e),
    };
    let nuevas = d.join("nuevas.h");
    envolver(&f, &nuevas)?;
    let cab = read_json(&d.join("cancion.json")).context("Falta cancion.json")?;
    let notas = std::fs::read_to_string(d.join("notas.txt"))?;
    let (total, sem) = (gf(&cab, "total"), gi(&cab, "semilla"));
    let otra = musica::clasica("minueto");
    let cabeza = |t: f64| format!("E 99 0 {t:.4} {}\n", gi(&ficha, "paleta"));
    write_atomic(&d.join("p.txt"), (cabeza(total) + &notas).as_bytes())?;
    write_atomic(&d.join("p2.txt"), (cabeza(otra.total()) + &otra.texto()).as_bytes())?;
    let mut seguro = true;
    for (sale, op) in [
        ("motor_seguro", sv!["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]),
        ("motor", rapido()),
    ] {
        let r = compilar(&aqui().join("sat.c"), &nuevas, &d.join(sale), &op)?;
        if !r.ok && sale == "motor_seguro" && r.stderr.contains("clang_rt") {
            seguro = false;
        } else if !r.ok {
            return malo(format!("No compila:\n{}", tail(&r.stderr, 1800)));
        }
    }
    let info = |motor: &str, p: &str, w: i64, h: i64, n: i64| {
        let mut c = args(&ps(&d.join(motor)), &sv![p, w, h, 0, n, 60, sem, "info"]);
        c.current_dir(d).env("ASAN_OPTIONS", "detect_leaks=0");
        run(&mut c, None, 600)
    };
    let n = (total * 60.0) as i64;
    for (p, nn, que) in [
        ("p.txt", n, "la canción"),
        ("p2.txt", (otra.total() * 60.0) as i64, "otra canción de prueba (protege los tamaños y los tiempos)"),
    ] {
        let r = info(if seguro { "motor_seguro" } else { "motor" }, p, 90, 160, nn)?;
        if !r.ok {
            return malo(format!("Error de memoria o de cálculo al correrla con {que}:\n{}", cut(&r.stderr, 1500)));
        }
    }
    let r = compilar(&taller().join("motor/comprueba_voces.c"), &nuevas, &d.join("voces"), &rapido())?;
    if !r.ok {
        return malo(format!("No compila la prueba de las canicas:\n{}", tail(&r.stderr, 1200)));
    }
    let o = run(args(&ps(&d.join("voces")), &sv!["p.txt", sem]).current_dir(d), None, 900)?;
    if !o.ok {
        return malo("La prueba de las canicas se cortó: revisa posiciones y tamaños de arreglos.".into());
    }
    let voces = o.text();
    let golpes: Vec<f64> = voces.lines().filter_map(|l| l.strip_prefix("GOLPES ")).flat_map(|l| l.split(' ')).filter_map(|x| x.parse().ok()).collect();
    let m = Medidas::leer(&info("motor", "p.txt", 1080, 1920, n)?.text())?.todas(&musica::segundos(&notas), &golpes);
    let pct = |k: &str| format!("{:.0}%", gf(&m, k) * 100.0);
    let v = |k: &str| gf(&m, k);
    let mut prob = vec![];
    let mut si = |mal: bool, t: String| if mal { prob.push(t) };
    si(v("rebotes_en_nota") < 0.92, tx!("creador.probar.t"; pct("rebotes_en_nota"), dumps(&m["fuera"])));
    si(v("notas_con_rebote") < 0.60, tx!("creador.probar.t2"; pct("notas_con_rebote")));
    si(v("rotas") > 0.0, format!("Hay {} piezas con posiciones inválidas.", v("rotas")));
    si(v("piezas") >= 4600.0, tx!("creador.probar.t3").into());
    si(v("bolas") < 1.0, "Falta la canica principal (la primera bola).".into());
    si(v("adornos") < 60.0, "Falta el lugar alrededor: llama adorno() y dibuja el decorado (mínimo 60 piezas a la vista).".into());
    si(
        v("principal_a_la_vista") < 0.93,
        format!("La canica principal solo se ve el {} del tiempo; mínimo 93%.", pct("principal_a_la_vista")),
    );
    si(v("salto_camara") > 0.38, tx!("creador.probar.t4"; v("seg_salto_camara"), v("salto_camara")));
    si(
        v("salto_canica") > 1.0,
        format!("La canica principal salta de sitio en el segundo {}: su recorrido tiene que ser continuo.", v("seg_salto_canica")),
    );
    let flojas: Vec<usize> =
        arr(&m, "lugar_nuevo_por_etapa").iter().enumerate().filter(|(_, x)| num(x).unwrap_or(0.0) < 7.0).map(|x| x.0 + 1).collect();
    si(!flojas.is_empty(), tx!("creador.probar.t5"; dumps(&json!(flojas))));
    si(v("alejarse_al_final") < 1.6, tx!("creador.probar.t6"; v("alejarse_al_final")));
    si(v("puntos") < meta_puntos() as f64, tx!("creador.probar.t7"; v("puntos"), meta_puntos()));
    prob.extend(voces.lines().filter_map(|l| l.strip_prefix("FALLA: ")).map(|l| format!("Canicas: {}.", l.trim())));
    if voces.contains("CANICAS: hay que corregir") && !voces.contains("FALLA: ") {
        prob.push("Las canicas no pasan la prueba: revisa choques y encuadre.".into());
    }
    // Dos hojas para que el agente y el revisor vean el resultado
    let leer = |c: char| notas.lines().filter(move |l| l.starts_with(c)).filter_map(|l| l[2..].trim().parse::<f64>().ok()).collect::<Vec<_>>();
    let (et, fin) = (leer('S'), leer('F').first().copied().unwrap_or(total));
    if et.len() < 4 {
        bail!("notas.txt no trae las etapas.");
    }
    let mut seg: Vec<f64> = et.windows(2).flat_map(|w| [0.25, 0.75].map(|x| w[0] + (w[1] - w[0]) * x)).collect();
    let u = et[et.len() - 1];
    seg.extend([u + (fin - u) * 0.5, (fin + 2.0).min(total - 0.1)]);
    let mut cuadros: Vec<i64> = seg.iter().map(|t| (t * 60.0) as i64).collect();
    let primeros = cuadros.len();
    let (a, b) = ((et[3] * 60.0) as i64 - 60, (fin * 60.0) as i64 - 120);
    cuadros.extend((0..5).map(|i| a + 24 * i).chain((0..5).map(|i| b + 48 * i)));
    cuadros.iter_mut().for_each(|c| *c = (*c).clamp(0, n - 1));
    let t = tempfile::tempdir()?;
    let (exp, bin, fotos) = (t.path().join("exporta"), t.path().join("cuadros"), t.path().join("fotos"));
    exportador(&nuevas, &exp)?;
    std::fs::create_dir_all(&bin)?;
    std::fs::write(bin.join("mundo.glsl"), &glsl)?;
    for c in &cuadros {
        let o = run(args(&ps(&exp), &sv!["p.txt", c, c + 1, 60, sem, ps(&bin)]).current_dir(d), None, 120)?;
        if !o.ok {
            return malo(format!("El motor no pudo calcular el cuadro {c}."));
        }
    }
    let o = dibujar(
        &taller(),
        &bin,
        &fotos,
        json!({"muestras": 4, "desde": 0, "cuadros": cuadros.len(), "lista": cuadros}),
        &sv!["--sequence", "--image-format=png", "--concurrency=1", "--scale=0.25"],
    )?;
    if !o.ok {
        let e = format!("{}\n{}", o.stderr, o.text());
        let l: Vec<String> = re!(r"ERROR: 0:(\d+)([^\n]{0,200})").captures_iter(&e).take(3).map(|c| format!("línea {}{}", &c[1], &c[2])).collect();
        if l.is_empty() {
            bail!("No se pudo dibujar la prueba: {}", tail(&e, 500));
        }
        prob.push(format!("escena_nueva.glsl no compila: {}", l.join(" | ")));
        return Ok((prob, m));
    }
    let fotos: Vec<PathBuf> = ls(&fotos).into_iter().filter(|f| ext(f) == "png").collect();
    if fotos.len() != cuadros.len() {
        bail!("La prueba dio {} fotos de {}.", fotos.len(), cuadros.len());
    }
    for (nombre, v, col) in [("hoja.png", &fotos[..primeros], 7), ("movimiento.png", &fotos[primeros..], 5)] {
        let c = t.path().join(nombre.trim_end_matches(".png"));
        std::fs::create_dir_all(&c)?;
        for (i, f) in v.iter().enumerate() {
            std::fs::rename(f, c.join(format!("c{i:02}.png")))?;
        }
        ff(&sv!["-i", ps(&c.join("c%02d.png")), "-frames:v", "1", "-vf", format!("tile={col}x{}", v.len().div_ceil(col)), ps(&d.join(nombre))])?;
    }
    Ok((prob, m))
}

/// `trendverso probar-mundo`: lo corre el agente dentro de su carpeta.
pub fn main_probar() -> Result<()> {
    let (p, m) = probar(&std::env::current_dir()?)?;
    println!("{}", dumps(&m));
    if p.is_empty() {
        println!("APROBADA");
    }
    p.iter().for_each(|x| println!("PROBLEMA: {x}"));
    Ok(())
}

const PIEZAS_MUNDO: [&str; 5] = ["escena_nueva.h", "escena_nueva.glsl", "escena.json", "hoja.png", "movimiento.png"];

/// Lo aprendido: las reglas fijas de los videos anteriores y lo que le faltó al último.
fn lecciones(fichas: &[Value]) -> String {
    let mut t = read_lossy(&root("marca/satisfactorio_lecciones.md")).unwrap_or_default().trim().to_string();
    let ya: Vec<String> = fichas.iter().flat_map(|f| [gs(f, "mejora")].into_iter().chain(strs(f, "nuevo"))).filter(|x| !x.is_empty()).collect();
    if !ya.is_empty() {
        t += &format!("\n- Ya se estrenó, y no cuenta como nuevo:\n  · {}", tail(&ya.join("\n  · "), 6000));
    }
    if let Some(f) = fichas.last() {
        strs(f, "por_mejorar").iter().for_each(|q| t += &format!("\n- Al último le faltó: {q}"));
    }
    if t.is_empty() { "(todavía no hay)".into() } else { t }
}

/// Un agente inventa un lugar nuevo; se queda la mejor de hasta tres versiones.
fn crear(s: &Settings, notas: &str, total: f64, semilla: i64) -> Result<i64> {
    let k = escenas().iter().map(|e| e.k).max().unwrap_or(0).max(6) + 1;
    let d = estado_dir().join(format!("mundo-{k:02}"));
    // Un mundo ya diseñado cuyo video se cortó antes de guardarlo: se comprueba en vez de empezar de cero
    let hecho = PIEZAS_MUNDO[..3].iter().all(|n| d.join(n).is_file());
    std::fs::create_dir_all(&d)?;
    for f in ["mundos.h", "mundo_ejemplo.h", "mundo_ejemplo.glsl"] {
        std::fs::copy(aqui().join(f), d.join(f))?;
    }
    std::fs::copy(aqui().join("sat.c"), d.join("motor.c"))?;
    write_atomic(&d.join("notas.txt"), notas.as_bytes())?;
    write_json(&d.join("cancion.json"), &json!({"total": round(total, 4), "semilla": semilla}))?;
    let ant = mundos().pop();
    if let Some(a) = &ant {
        std::fs::copy(&a.archivo, d.join("ejemplo_ultimo.h"))?;
        let _ = std::fs::copy(a.archivo.with_extension("glsl"), d.join("ejemplo_ultimo.glsl"));
    }
    if let Some(img) = ant.as_ref().map(|a| a.archivo.clone()).or(escenas().pop().map(|e| e.archivo)).map(|f| f.with_extension("png")) {
        let _ = std::fs::copy(img, d.join("anterior.png"));
    }
    let prueba = format!("{} probar-mundo", ps(&yo()));
    let permitido = format!("Read,Write,Edit,Glob,Grep,Bash({prueba}),Bash(ls:*)");
    let lug = lugares().join(", ");
    let lec = lecciones(&mundos().into_iter().map(|e| e.ficha).collect::<Vec<_>>());
    let revisar = || probar(&d).or_else(|e| {
        log!("satisfactorio", "La comprobación se cortó ({}); la repito una vez.", cut(&e.to_string(), 120));
        probar(&d)
    });
    let previo = if hecho { Some(revisar()?) } else { None };
    let mut fallas: Vec<String> = previo.as_ref().map(|x| x.0.clone()).unwrap_or_default();
    let mut previo = previo.filter(|x| x.0.is_empty());
    let mut mejor: Option<(f64, Value, Vec<String>, Vec<Vec<u8>>)> = None;
    for ronda in 1..=2 {
        let (f, m) = if let Some(x) = previo.take() {
            log!("satisfactorio", "Escena nueva {k}: retomo el mundo que ya estaba diseñado.");
            x
        } else {
            log!("satisfactorio", "Escena nueva {k}, ronda {ronda}: el agente diseña el mundo y lo prueba (40-90 min)…");
            let corrige = if fallas.is_empty() {
                String::new()
            } else {
                format!("YA HAY UNA VERSIÓN en esta carpeta. Corrige esto:\n- {}", fallas.join("\n- "))
            };
            let paleta = ant.as_ref().map(|a| format!(" No uses la {}: es la del video anterior.", gi(&a.ficha, "paleta"))).unwrap_or_default();
            let p = formato(
                tx!("creador.encargo"),
                &[
                    ("lugares", &lug),
                    ("lecciones", &lec),
                    ("total", &format!("{:.0}", total.round_ties_even())),
                    ("probar", &prueba),
                    ("puntos", &meta_puntos().to_string()),
                    ("ultimo", if ant.is_some() { " y ejemplo_ultimo.h (el último mundo publicado: hay que superarlo)" } else { "" }),
                    ("paleta", &paleta),
                    ("fallas", &corrige),
                ],
            );
            let mut a = Agente::new("creador_satisfactorio", &p, &d);
            (a.allowed, a.timeout, a.model) = (&permitido, 7200, "opus");
            if let Err(e) = a.run(s) {
                if !re!(r"(?i)tard[óo]|tiempo").is_match(&e.to_string()) {
                    return Err(e);
                }
                log!("satisfactorio", "El agente tardó demasiado; reviso lo que dejó.");
            }
            revisar()?
        };
        fallas = f;
        if !fallas.is_empty() {
            log!("satisfactorio", "Escena nueva {k}: {}", cut(&fallas[0], 200));
            continue;
        }
        let nuevo = strs(&read_json(&d.join("escena.json")).unwrap_or_default(), "nuevo").join("; ");
        let p = formato(tx!("creador.revision"), &[("lugares", &lug), ("carpeta", &ps(&resolve(&d))), ("nuevo", if nuevo.is_empty() { "nada" } else { &nuevo })]);
        let v = crate::ia::Pedido::new("revisor_visual", "Eres el revisor de My Marble World. Abre todas las imágenes con Read.", &p, dato!("sat", "REVISION"))
            .model("haiku")
            .effort("medium")
            .tools("Read")
            .json(s)
            .ok();
        let (nota, quejas) = v.map_or((7.0, vec![]), |v| (gf(&v, "nota"), strs(&v, "problemas")));
        log!("satisfactorio", "Escena nueva {k}: nota {nota}, {} puntos. {}", gi(&m, "puntos"), cut(&quejas.join("; "), 200));
        if mejor.as_ref().is_none_or(|x| nota > x.0) {
            let b = PIEZAS_MUNDO.iter().map(|n| std::fs::read(d.join(n))).collect::<std::io::Result<_>>()?;
            mejor = Some((nota, m, quejas.clone(), b));
        }
        if nota >= 7.0 {
            break;
        }
        fallas = if quejas.is_empty() { sv!["Hazlo más vistoso y mejor encuadrado."] } else { quejas };
    }
    let Some((nota, m, quejas, b)) = mejor.filter(|x| x.0 >= 6.0) else {
        bail!("No salió un mundo mejor que el anterior: {}", cut(fallas.first().map_or("", |x| x), 120));
    };
    for (n, b) in PIEZAS_MUNDO.iter().zip(b) {
        write_atomic(&d.join(n), &b)?;
    }
    log!("satisfactorio", "Me quedo con la mejor versión: nota {nota}.");
    guardar(&d, k, &m, &quejas)?;
    Ok(k)
}

fn guardar(d: &Path, k: i64, m: &Value, quejas: &[String]) -> Result<()> {
    let f = read_json(&d.join("escena.json")).context("Falta escena.json")?;
    let base = aqui().join("escenas").join(format!("e{k:02}_{}", cut(&clave(&gs(&f, "nombre")), 24)));
    let clips: Vec<Value> = arr(&f, "clips").iter().map(|c| json!({"etapa": gi(c, "etapa"), "titulo": cut(&gs(c, "titulo"), 80)})).collect();
    let ficha = json!({
        "mundo": true, "nombre": f["nombre"], "lugar": cut(&gs(&f, "lugar"), 80), "paleta": gi(&f, "paleta"),
        "titulo": cut(&gs(&f, "titulo"), 80), "clips": clips, "puntos": m["puntos"],
        "mejora": cut(&gs(&f, "mejora"), 300),
        "nuevo": strs(&f, "nuevo").iter().take(5).map(|x| cut(x, 250)).collect::<Vec<_>>(), "por_mejorar": quejas.iter().take(5).map(|x| cut(x, 200)).collect::<Vec<_>>(),
    });
    std::fs::copy(d.join("escena_nueva.glsl"), base.with_extension("glsl"))?;
    std::fs::copy(d.join("hoja.png"), base.with_extension("png"))?;
    write_atomic(&base.with_extension("json"), dumps(&ficha).as_bytes())?;
    // La escena va al final: solo cuenta cuando su ficha ya está
    write_atomic(&base.with_extension("h"), &std::fs::read(d.join("escena_nueva.h"))?)
}

// --- El video -----------------------------------------------------------------------

pub fn tema_file() -> Option<PathBuf> {
    Some(ROOT.join(env("TV_NICHO_FILE"))).filter(|p| p.is_file())
}

fn avisar(t: &str) {
    log!("satisfactorio", "{t}");
    redes::aviso_mac("My Marble World", &cut(t, 180));
}

/// Deja el tema en «pausados» y explica por qué no se hizo.
fn apartar(motivo: &str) -> Result<()> {
    if let Some(p) = tema_file() {
        let d = crate::estado::temas().join("pausados");
        std::fs::create_dir_all(&d)?;
        std::fs::copy(&p, d.join(fname(&p)))?;
    }
    avisar(motivo);
    Ok(())
}

fn carpeta(nombre: &str, titulo: &str, texto: &str, redes: Value, extra: &[(&str, String)]) -> Result<PathBuf> {
    let d = root("output").join(format!("{}-{nombre}", Local::now().format("%Y%m%d-%H%M%S")));
    std::fs::create_dir_all(&d)?;
    let mut desc = json!({"youtube_titulo": cut(&format!("{titulo} #satisfying"), 100)});
    desc.as_object_mut().unwrap().extend(redes.as_object().cloned().unwrap_or_default());
    let st = json!({"title": titulo, "caption": texto, "hashtags": TAGS, "scenes": []});
    let fijos = [
        ("plataforma.txt", "satisfactorio\n".to_string()),
        ("marca.txt", "satisfactorio\n".into()),
        ("story.json", dumps_in(&st, 1)),
        ("descripciones.json", dumps_in(&desc, 1)),
    ];
    for (n, t) in fijos.iter().chain(extra) {
        write_atomic(&d.join(n), t.as_bytes())?;
    }
    Ok(d)
}

/// Tamaño del dibujo: 1080x1920 a 60 cuadros por segundo; la prueba va a un tercio y con menos muestras.
/// Con el archivo `GRANDE` en `logs/satisfactorio`, el siguiente video se dibuja en 1440x2560 (YouTube) y de ahí sale el de 1080.
struct Tam {
    escala: f64,
    muestras: u32,
    ancho: u32,
}

fn grande() -> PathBuf {
    estado_dir().join("GRANDE")
}

/// Compresión del archivo que se sube: la mejor sin pasar de lo que aceptan las redes.
pub fn fina(ancho: u32) -> Vec<String> {
    let (t, b) = if ancho > 1080 { ("45M", "67M") } else { ("22M", "33M") };
    sv!["-preset", "medium", "-crf", "14", "-maxrate", t, "-bufsize", b]
}

fn tamano(prueba: bool) -> Tam {
    if prueba { Tam { escala: 1.0 / 3.0, muestras: 4, ancho: 1080 } } else { Tam { escala: 1.0, muestras: env_num("TV_SAT_MUESTRAS", 16) as u32, ancho: if grande().is_file() { 1440 } else { 1080 } } }
}

/// Dibuja el video por trozos de 600 cuadros; los ya hechos se conservan si se corta.
fn imagen(trab: &Path, t: &Tam, total: f64, semilla: i64) -> Result<Vec<PathBuf>> {
    let n = (total * 60.0) as usize;
    let cuadros = trab.join("cuadros");
    let mut partes = vec![];
    for a in (0..n).step_by(600) {
        let b = (a + 600).min(n);
        let dst = trab.join(format!("t{a:06}.mp4"));
        if !dst.is_file() {
            rm(&cuadros);
            std::fs::create_dir_all(&cuadros)?;
            std::fs::copy(trab.join("mundo.glsl"), cuadros.join("mundo.glsl"))?;
            let o = run(args(&ps(&trab.join("exporta")), &sv!["partitura.txt", a, b, 60, semilla % 9973, "cuadros"]).current_dir(trab), None, 1800)?;
            if !o.ok {
                bail!("El motor no pudo calcular el trozo {a}: {}", tail(&o.stderr, 300));
            }
            let tmp = trab.join("trozo.tmp.mp4");
            let o = dibujar(
                &taller(),
                &cuadros,
                &tmp,
                json!({"muestras": t.muestras, "desde": a, "cuadros": b - a, "ancho": t.ancho}),
                &sv!["--concurrency=2", "--crf=10", "--jpeg-quality=100", "--color-space=bt709", format!("--scale={}", t.escala)],
            )?;
            if !o.ok || !tmp.is_file() {
                bail!("Falló el trozo {a}: {}", tail(&format!("{}\n{}", o.stderr, o.text()), 500));
            }
            std::fs::rename(&tmp, &dst)?;
        }
        log!("satisfactorio", "Imagen: {b} de {n} cuadros");
        partes.push(dst);
    }
    rm(&cuadros);
    Ok(partes)
}

/// `trendverso partitura <canción o melodía> [salida.wav]`: lo que oye el motor, para probar una canción antes de usarla.
pub fn main_partitura(a: &[String]) -> Result<()> {
    let q = a.first().context("Uso: trendverso partitura <canción o melodía> [salida.wav]")?;
    let f = Path::new(q);
    let p = if f.is_file() { musica::de_cancion(&musica::escuchar(f)?) } else { musica::clasica(q) };
    print!("{}", p.texto());
    if let Some(o) = a.get(1) {
        if f.is_file() { musica::recortar(f, &p, Path::new(o))? } else { musica::sonar(&p, Path::new(o))? }
    }
    Ok(())
}

/// `trendverso satisfactorio`: el siguiente video de canicas de la cola.
pub fn main() -> i32 {
    abrir_studio();
    match hacer() {
        Ok(()) => 0,
        Err(e) => {
            log!("satisfactorio", "ERROR FATAL: {e:#}");
            1
        }
    }
}

fn hacer() -> Result<()> {
    let s = Settings::load();
    let prueba = env("TV_SAT_PRUEBA") == "1";
    let t = tamano(prueba);
    let tema = tema_file().and_then(|p| read_lossy(&p)).unwrap_or_default();
    let Some(mus) = elegir(&tema) else {
        return apartar("No quedan melodías sin usar. Agrega canciones de Flow Music en musica/satisfactorio.");
    };
    let par: Partitura = match &mus.archivo {
        Some(f) => {
            let o = musica::escuchar(f)?;
            log!("satisfactorio", "Canción a {} BPM con {} notas.", o.bpm, o.notas.len());
            musica::de_cancion(&o)
        }
        None => musica::clasica(&mus.clave),
    };
    let (total, fin, notas) = (par.total(), par.fin, par.texto());
    if total < 65.2 && !prueba {
        return apartar(&format!("La canción «{}» da un video de {total:.0} s y el mínimo es 65.", mus.titulo));
    }
    let sello = chrono::Local::now().format("%Y%m%d-%H%M%S").to_string();
    medida::empezar(&sello);
    let medido = estado_dir().join(format!("medida-{sello}"));
    std::fs::create_dir_all(&medido)?;
    let est = estado_dir().join(format!("{}.json", mus.clave));
    let plan = read_json(&est).filter(|p| mundos().iter().any(|m| json!(m.k) == p["mundo"]));
    let (semilla, k) = match plan {
        Some(p) => (gi(&p, "semilla"), gi(&p, "mundo")),
        None => {
            let h = Sha1::digest(mus.clave.as_bytes());
            let semilla = (h[0] as i64) << 16 | (h[1] as i64) << 8 | h[2] as i64;
            let usados: Vec<i64> = historial().iter().flat_map(|x| arr(x, "escenas").to_vec()).filter_map(|x| x.as_i64()).collect();
            let k = match mundos().iter().find(|m| !usados.contains(&m.k) && m.archivo.with_extension("glsl").is_file()) {
                Some(m) => m.k,
                None => match medida::etapa(&medido, "crear el mundo", || crear(&s, &notas, total, semilla % 9973)) {
                    Ok(k) => k,
                    // Sin cuota no es culpa del tema: la cola lo devuelve y espera
                    Err(e) if crate::ia::is_quota_error(&e.to_string()) => return Err(e),
                    Err(e) => return apartar(&cut(&e.to_string(), 170)),
                },
            };
            write_json(&est, &json!({"semilla": semilla, "mundo": k}))?;
            (semilla, k)
        }
    };
    let Escena { archivo, ficha: mundo, .. } = mundos().into_iter().find(|m| m.k == k).ok_or_else(|| anyhow!("No encuentro el mundo {k}"))?;
    let (lugar, paleta) = (gs(&mundo, "lugar"), gi(&mundo, "paleta"));
    let trab = estado_dir().join(format!("{}-{semilla}-{}-m{k}", mus.clave, if prueba { "prueba" } else if t.ancho > 1080 { "grande" } else { "fino" }));
    std::fs::create_dir_all(&trab)?;
    write_atomic(&trab.join("partitura.txt"), format!("E {k} 0 {total:.4} {paleta}\n{notas}").as_bytes())?;
    log!("satisfactorio", "Música: {} · {total:.1} s · un solo escenario: {lugar}", mus.titulo);
    let wav = trab.join("musica.wav");
    if !wav.is_file() {
        match &mus.archivo {
            Some(f) => musica::recortar(f, &par, &wav)?,
            None => musica::sonar(&par, &wav)?,
        }
    }
    log!("satisfactorio", "Música lista.");
    std::fs::copy(archivo.with_extension("glsl"), trab.join("mundo.glsl")).context("Ese mundo es del motor anterior y no trae su piso y cielo")?;
    envolver(&archivo, &trab.join("nuevas.h"))?;
    exportador(&trab.join("nuevas.h"), &trab.join("exporta"))?;
    let partes = medida::etapa(&medido, "dibujar", || imagen(&trab, &t, total, semilla))?;
    let lista: String = partes.iter().map(|p| format!("file '{}'\n", fname(p))).collect();
    write_atomic(&trab.join("lista.txt"), lista.as_bytes())?;
    let video = trab.join("video.mp4");
    ff(&sv![
        "-f", "concat", "-safe", "0", "-i", ps(&trab.join("lista.txt")), "-i", ps(&wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest",
        ps(&video),
    ])?;
    let d = dur(&video);
    if prueba {
        println!("Prueba en {} ({d:.1} s)", ps(&video));
        return Ok(());
    }
    if d < 65.0 {
        bail!("El video quedó en {d:.1} s y debe durar al menos 65.");
    }
    let tags = TAGS.map(|t| format!("#{t}")).join(" ");
    let clasica = mus.archivo.is_none();
    let de = if clasica { format!(" to {}", mus.titulo) } else { String::new() };
    let titulo = re!(r"(?m)^TITULO:[ \t]*(.{8,80})$").captures(&tema).map_or_else(|| gs(&mundo, "titulo"), |m| m[1].trim().to_string());
    let credito = if clasica {
        format!("Music: {} ({}), played by our own synth.", mus.titulo, mus.autor)
    } else {
        format!("Music: \"{}\", original.", mus.titulo)
    };
    let preg = PREGUNTAS[historial().len() % PREGUNTAS.len()];
    let texto = tx!("satisfactorio_main.main.texto"; de, preg, credito);
    let punto = if titulo.ends_with(['.', '?', '!']) { "" } else { "." };
    let corto = format!("{titulo}{punto} {preg} {tags}");
    let base = format!("tiny-{}", mus.clave);
    let ficha = json!({
        "musica": mus.clave, "semilla": semilla, "escenas": [k], "lugar": lugar, "colores": [paleta], "nueva": k, "duracion": round(d, 2),
    });
    let redes_ = json!({"youtube_descripcion": format!("{texto}\n\n{tags}"), "facebook": corto, "tiktok": corto});
    let out = carpeta(&base, &titulo, &texto, redes_, &[("satisfactorio.json", dumps_in(&ficha, 1))])?;
    let seg = format!("{:.2}", (fin + 1.7).min(total - 1.0));
    ff(&sv!["-ss", seg, "-i", ps(&video), "-frames:v", "1", ps(&out.join("miniatura_vertical.png"))])?;
    let retener = estado_dir().join("REVISAR").is_file();
    if retener {
        write_atomic(&out.join("retener.txt"), "el autor lo revisa antes de publicar.\n".as_bytes())?;
    }
    // La marca va en la copia que se publica y de ahí salen los clips; la miniatura ya se tomó del video limpio
    let video = {
        let copia = out.join("video.mp4");
        // Solo en el cielo: más abajo roza las canicas
        let marcar = |v: &Path, ancho| poner_marca("marca_canicas.png", v, 0.8, 0.3, &fina(ancho));
        if t.ancho > 1080 {
            let yt = out.join("video_youtube.mp4");
            std::fs::copy(&video, &yt)?;
            marcar(&yt, t.ancho);
            ff(&sv![
                "-i", ps(&video), "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "8", "-pix_fmt",
                "yuv420p", "-c:a", "copy", ps(&copia)
            ])?;
            marcar(&copia, 1080);
            yt
        } else {
            std::fs::copy(&video, &copia)?;
            marcar(&copia, 1080);
            copia
        }
    };
    let mut salidas = vec![out.clone()];
    let clips = &arr(&mundo, "clips")[..arr(&mundo, "clips").len().min(3)];
    for (n, c) in clips.iter().enumerate() {
        let et = gi(c, "etapa").clamp(1, par.etapas.len() as i64) as usize;
        let ultima = et == par.etapas.len();
        let (mut a, mut b) = par.etapas[et - 1];
        if ultima {
            b = fin + 2.5;
            a = a.max(b - 15.0);
        }
        let largo = (b - a).min(15.0);
        let ti = cut(&gs(c, "titulo"), 80);
        let tx_ = format!(
            "{ti}. Every bounce lands on the beat{de}. Full video on My Marble World.\n\n{credito} Animation made with code.\n\n{tags}"
        );
        let info = dumps_in(&json!({"de": fname(&out), "escena": k, "etapa": et, "desde": round(a, 2)}), 1);
        // La carpeta lleva la hora en el nombre: un segundo de diferencia evita que coincidan
        std::thread::sleep(std::time::Duration::from_millis(1100));
        let extra = [("clip.json", info), ("solo_red.txt", "youtube\n".into())];
        let cl = carpeta(&format!("{base}-clip{}", n + 1), &ti, &tx_, json!({"youtube_descripcion": tx_}), &extra)?;
        if retener {
            write_atomic(&cl.join("retener.txt"), "Espera al video completo.\n".as_bytes())?;
        }
        let mut c = sv![
            "-ss", format!("{a:.3}"), "-i", ps(&video), "-t", format!("{largo:.3}"), "-af",
            format!("afade=t=in:d=0.02,afade=t=out:st={:.3}:d=0.30", largo - 0.30), "-c:v", "libx264"
        ];
        c.extend(fina(t.ancho));
        c.extend(sv!["-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", ps(&cl.join("video.mp4"))]);
        ff(&c)?;
        salidas.push(cl);
    }
    anotar(json!({
        "musica": mus.clave, "titulo": titulo, "escenas": [k], "lugar": lugar, "nueva": k,
        "clips": clips.iter().map(|c| c["etapa"].clone()).collect::<Vec<_>>(), "carpeta": fname(&out),
    }))?;
    // Con el mundo se guardan sus notas y tiempos, para poder volver a dibujarlo en otro formato (video de 10 mundos, 27 dic 2026)
    std::fs::copy(trab.join("partitura.txt"), archivo.with_extension("partitura.txt"))?;
    write_json(&archivo.with_extension("plan.json"), &json!({"musica": mus.clave, "semilla": semilla, "mundo": k}))?;
    partes.iter().for_each(|p| rm(p));
    if t.ancho > 1080 {
        rm(&grande());
    }
    log!("satisfactorio", "Video listo: {d:.1} s");
    for o in &salidas {
        for j in redes::agendar_nuevo(o)? {
            log!("satisfactorio", "Agenda: {} {} {} {}", &fname(o)[16..], gs(&j, "platform"), gs(&j, "scheduled_at"), gs(&j, "status"));
        }
    }
    let quedan = musica_libre().iter().filter(|m| m.archivo.is_some()).count();
    if quedan < 2 {
        avisar(&format!("Quedan {quedan} canciones propias sin usar para los próximos videos."));
    }
    let _ = std::fs::rename(medido.join("etapas.json"), out.join("etapas.json"));
    let _ = std::fs::remove_dir_all(&medido);
    medida::resumen(&out, &sello);
    println!("\nResultado en: {}", ps(&out));
    Ok(())
}
