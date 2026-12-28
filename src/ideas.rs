//! Ideas originales para los videos: las escribe un agente, y un banco fijo cubre cuando no hay.
use crate::config::*;
use crate::estado::{archivo_viejo, falla, temas};
use crate::ia::Pedido;
use crate::util::*;
use crate::{construye, dato, re, sat, tx};
use anyhow::Result;
use chrono::Local;
use serde_json::{Value, json};
use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::Mutex;
use unicode_normalization::UnicodeNormalization;

static IO: Mutex<()> = Mutex::new(());
static GENERANDO: Mutex<Vec<String>> = Mutex::new(vec![]);

pub fn es_red(r: &str) -> bool {
    ["facebook", "youtube", "instagram"].contains(&r)
}

/// Todo lo que se puede producir: las tres redes con ideas propias, más las canicas, las construcciones y TikTok.
pub fn es_nicho(r: &str) -> bool {
    es_red(r) || ["satisfactorio", construye::MARCA, "tiktok"].contains(&r)
}

/// Minúsculas, sin tildes ni signos.
pub fn normal(t: &str) -> String {
    let s: String = t.nfkd().filter(|c| !unicode_normalization::char::is_combining_mark(*c)).collect();
    re!(r"[^a-z0-9\s]+").replace_all(&s.to_lowercase(), " ").split_whitespace().collect::<Vec<_>>().join(" ")
}

fn palabras(t: &str) -> HashSet<String> {
    let vacias = dato!("idea_generator", "_VACIAS").as_array().unwrap();
    normal(t).split(' ').filter(|w| w.len() > 2 && !vacias.iter().any(|v| v == w)).map(|w| cut(w, 6)).collect()
}

/// Dos títulos que cuentan lo mismo con otras palabras.
fn parecidos(a: &str, b: &str) -> bool {
    let (x, y) = (palabras(a), palabras(b));
    let c = x.intersection(&y).count() as f64;
    c >= 2.0 && (c / x.union(&y).count() as f64 >= 0.45 || c / x.len().min(y.len()) as f64 >= 0.75)
}

fn archivo(red: &str) -> PathBuf {
    logs().join(format!("ideas/{red}.json"))
}

fn leer(red: &str) -> Vec<Value> {
    read_json(&archivo(red)).and_then(|v| v.as_array().cloned()).unwrap_or_default()
}

/// Películas y series sobre casos reales: tienen prioridad en las sugerencias de cine.
fn caso_real(t: &str) -> bool {
    t.to_lowercase().contains("hechos reales")
}

/// Las ideas sin usar, de la más nueva a la más vieja y con los casos reales primero.
pub fn nuevas(red: &str) -> Vec<Value> {
    let mut v: Vec<Value> = leer(red).into_iter().rev().filter(|i| gs(i, "estado") == "nueva").collect();
    v.sort_by_key(|i| !caso_real(&gs(i, "formato")));
    for i in &mut v {
        let (t, p) = sin_prefijo(&gs(i, "title"));
        i["sin_voz"] = json!(p || gb(i, "sin_voz"));
        i["title"] = json!(t);
    }
    v
}

/// Una al azar; dos de cada tres veces sale un caso real, si hay.
fn preferida<'a>(v: &[&'a Value], campo: &str) -> &'a Value {
    let reales: Vec<&Value> = v.iter().copied().filter(|i| caso_real(&gs(i, campo))).collect();
    let de = if !reales.is_empty() && azar(3) < 2 { &reales } else { v };
    de[azar(de.len())]
}

/// Cambia el estado de las ideas que cumplan; dice si tocó alguna.
fn cambiar(red: &str, estado: &str, cual: impl Fn(&Value) -> bool) -> Result<bool> {
    let _l = IO.lock().unwrap_or_else(|e| e.into_inner());
    let mut v = leer(red);
    let mut n = 0;
    for i in v.iter_mut().filter(|i| cual(i)) {
        i["estado"] = json!(estado);
        n += 1;
    }
    if n > 0 {
        write_json(&archivo(red), &json!(v))?;
    }
    Ok(n > 0)
}

pub fn descartar(red: &str, id: &str) -> Result<bool> {
    cambiar(red, "descartada", |i| gs(i, "id") == id)
}

pub fn marcar_usada(red: &str, titulo: &str) -> Result<()> {
    if es_red(red) {
        let t = normal(&sin_prefijo(titulo).0);
        cambiar(red, "usada", |i| gs(i, "estado") == "nueva" && normal(&sin_prefijo(&gs(i, "title")).0) == t)?;
    }
    Ok(())
}

/// Quita «Sin narrador:» del título y dice si lo llevaba.
fn sin_prefijo(titulo: &str) -> (String, bool) {
    match re!(r"(?i)^sin (?:narrador|voz):\s*(.+)").captures(titulo.trim()) {
        Some(m) => (m[1].to_string(), true),
        None => (titulo.trim().to_string(), false),
    }
}

/// Primera línea de un tema de la cola. `sin_voz` pide el video de frases en pantalla; vale en las marcas con narrador.
pub fn encabezado(red: &str, titulo: &str, sin_voz: bool) -> String {
    let (t, p) = sin_prefijo(titulo);
    let que = if (sin_voz || p) && es_red(red) { "SIN NARRADOR" } else { "TEMA FIJO" };
    format!("[{}] {que}: {}.", red.to_uppercase(), t.trim_end_matches('.'))
}

/// El mismo tema con voz o sin voz. None si ese tema no se puede cambiar (los Tiny, o la segunda parte de un video).
pub fn cambiar_voz(tema: &str, sin_voz: bool) -> Option<String> {
    let c = re!(r"(?i)^\s*\[(FACEBOOK|INSTAGRAM|YOUTUBE)\] *(?:TEMA FIJO|SIN NARRADOR): *").captures(tema)?;
    if tema.contains("PARTE 2 DE:") {
        return None;
    }
    Some(format!("[{}] {}: {}", c[1].to_uppercase(), if sin_voz { "SIN NARRADOR" } else { "TEMA FIJO" }, &tema[c[0].len()..]))
}

/// Títulos de los temas en cola y ya hechos: (fecha, título, red en mayúsculas).
fn de_la_cola() -> Vec<(f64, String, String)> {
    [temas(), temas().join("hechos")]
        .iter()
        .flat_map(|d| ls(d))
        .filter(|f| ext(f) == "txt")
        .filter_map(|f| {
            let t = read_lossy(&f)?;
            let m = re!(r"(?i)(?:TEMA FIJO|SIN NARRADOR):\s*(.+)").captures(&t)?[1].trim().trim_end_matches('.').to_string();
            Some((mtime(&f), m, t.to_uppercase()))
        })
        .collect()
}

fn salidas() -> Vec<PathBuf> {
    [Some(root("output")), archivo_viejo()].into_iter().flatten().flat_map(|b| ls(&b)).collect()
}

fn previos(red: &str) -> Vec<String> {
    let mut filas: Vec<(f64, String)> = salidas()
        .iter()
        .filter_map(|r| {
            let st = r.join("story.json");
            let t = gs(&read_json(&st)?, "title");
            let otra = read_lossy(&r.join("plataforma.txt")).is_some_and(|p| p.trim().to_lowercase() != red);
            (!otra && !t.is_empty()).then(|| (mtime(&st), t))
        })
        .collect();
    let marca = format!("[{}]", red.to_uppercase());
    filas.extend(de_la_cola().into_iter().filter(|x| x.2.contains(&marca)).map(|x| (x.0, x.1)));
    filas.sort_by(|a, b| b.0.total_cmp(&a.0));
    let propuestas = leer(red).into_iter().rev().take(60).map(|i| gs(&i, "title"));
    let mut vistos = HashSet::new();
    propuestas.chain(filas.into_iter().map(|x| x.1)).filter(|t| !normal(t).is_empty() && vistos.insert(normal(t))).collect()
}

fn azar(n: usize) -> usize {
    random::<8>().map(|b| (u64::from_le_bytes(b) % n.max(1) as u64) as usize).unwrap_or(0)
}

fn barajar<T>(v: &mut [T]) {
    for i in (1..v.len()).rev() {
        v.swap(i, azar(i + 1));
    }
}

/// Barajados, y los usados hace poco al final.
fn mezcla(v: Vec<(String, String)>, usados: &HashSet<String>) -> Vec<(String, String)> {
    let (mut viejos, mut frescos): (Vec<_>, Vec<_>) = v.into_iter().partition(|x| usados.contains(&x.1));
    barajar(&mut frescos);
    barajar(&mut viejos);
    frescos.extend(viejos);
    frescos
}

fn combinaciones(red: &str, n: usize) -> Vec<Value> {
    let todas = leer(red);
    let usados = |k: &str, c: usize| todas.iter().rev().take(c).map(|i| gs(i, k)).collect::<HashSet<_>>();
    let subs = dato!("idea_generator", "SUBTEMAS")[red].as_array().unwrap().iter().map(|x| (vs(&x[0]), vs(&x[1]))).collect();
    let mut grupos: Vec<(String, Vec<String>)> = vec![];
    for (g, s) in mezcla(subs, &usados("subtema", 16)) {
        match grupos.iter_mut().find(|x| x.0 == g) {
            Some(x) => x.1.push(s),
            None => grupos.push((g, vec![s])),
        }
    }
    let mut turnos: Vec<String> = grupos.iter().map(|g| g.0.clone()).collect();
    barajar(&mut turnos);
    if red == "instagram" {
        turnos = ["marvel", "anime", "marvel"].map(String::from).to_vec();
    }
    let formas: Vec<String> = mezcla(strs(dato!("idea_generator", "FORMATOS"), red).into_iter().map(|f| (String::new(), f)).collect(), &usados("formato", 8))
        .into_iter()
        .map(|x| x.1)
        .collect();
    let tipo = |f: &str| match f {
        f if f.starts_with("decisión grande") => "decision",
        f if re!("riesgo|quincena|familiar").is_match(f) => "riesgo",
        _ => "cifra",
    };
    let mut van: HashMap<String, usize> = HashMap::new();
    (0..n)
        .map(|i| {
            let g = &turnos[i % turnos.len()];
            let lote = &grupos.iter().find(|x| x.0 == *g).unwrap().1;
            let k = van.entry(g.clone()).or_default();
            // En finanzas, el formato tiene que ser del mismo tipo que el subtema
            let f: Vec<&String> = formas.iter().filter(|f| red != "facebook" || tipo(f) == g).collect();
            // En cine, una de cada tres es una historia real sin narrador; de las películas, la mitad son casos reales
            let (mudas, f): (Vec<&String>, Vec<&String>) = f.into_iter().partition(|f| f.starts_with("sin narrador"));
            let (reales, otras): (Vec<&String>, Vec<&String>) = f.into_iter().partition(|f| red == "youtube" && caso_real(f));
            let forma = if !mudas.is_empty() && i % 3 == 2 {
                mudas[i / 3 % mudas.len()]
            } else if reales.is_empty() {
                otras[if red == "facebook" { *k } else { i } % otras.len()]
            } else {
                let de = if i % 2 == 0 { &reales } else { &otras };
                de[i / 2 % de.len()]
            };
            let c = json!({"style": g, "subtema": lote[*k % lote.len()], "formato": forma});
            *k += 1;
            c
        })
        .collect()
}

pub fn generar(red: &str, n: i64, inspiracion: &str) -> Result<Value> {
    if !es_red(red) {
        return falla(400, "El generador funciona para Facebook, YouTube e Instagram.");
    }
    {
        let mut g = GENERANDO.lock().unwrap_or_else(|e| e.into_inner());
        if g.iter().any(|x| x == red) {
            return falla(503, "No se pudieron generar las ideas: Ya se están generando ideas para esa red; espera a que terminen.");
        }
        g.push(red.into());
    }
    let r = pedir(red, n.clamp(3, 12) as usize, inspiracion.trim());
    GENERANDO.lock().unwrap_or_else(|e| e.into_inner()).retain(|x| x != red);
    r.or_else(|e| falla(503, format!("No se pudieron generar las ideas: {}", cut(&e.to_string(), 250))))
}

fn pedir(red: &str, n: usize, inspiracion: &str) -> Result<Value> {
    let previos = previos(red);
    let combos = combinaciones(red, n);
    let lista: Vec<String> =
        combos.iter().enumerate().map(|(k, c)| format!("{}. {} — formato: {}", k + 1, gs(c, "subtema"), gs(c, "formato"))).collect();
    let gana = read_lossy(&root("marca/formatos_ganadores.md")).map_or(String::new(), |t| {
        format!("\n\nLo que mejor ha funcionado en el canal (aprende del gancho, no copies el tema):\n{}", cut(&t, 1500))
    });
    let extra = if inspiracion.is_empty() { String::new() } else { tx!("idea_generator.generar_ideas.extra"; cut(inspiracion, 400)) };
    let regla = if red == "facebook" {
        // La guía se lee cada vez: el autor la cambia desde el Studio
        tx!("idea_generator.t"; read_lossy(&root("marca/guia_finanzas.md")).unwrap_or_default().trim())
    } else {
        gs(dato!("idea_generator", "REGLAS"), red)
    };
    let sys = tx!("idea_generator.generar_ideas.system"; regla, if red == "facebook" { "" } else { "\nHaz como máximo 6 búsquedas y entrega." });
    let ya = if previos.is_empty() { "(nada todavía)".into() } else { previos[..previos.len().min(90)].join("\n- ") };
    let p = tx!("idea_generator.generar_ideas.prompt"; Local::now().format("%d/%m/%Y"), n, lista.join("\n"), extra, ya, gana);
    let data = Pedido::new("generador_ideas", &sys, &p, dato!("idea_generator", "SCHEMA"))
        .model("claude-sonnet-5-6")
        .effort("medium")
        .max_tokens(8000)
        .tools(if red == "facebook" { "" } else { "WebSearch" })
        .json(&Settings::load())?;
    let (mut ok, mut repetidas) = (vec![], 0);
    for it in arr(&data, "ideas") {
        let t = gs(it, "title").split_whitespace().collect::<Vec<_>>().join(" ").trim_end_matches('.').to_string();
        let obra = gs(it, "obra").trim().to_string();
        if t.is_empty() {
            continue;
        }
        let hechos: Vec<String> = previos.iter().cloned().chain(ok.iter().map(|a| gs(a, "title"))).collect();
        let repe = if red == "youtube" {
            let o = normal(&obra);
            let con = |t: &str| format!(" {} ", normal(t)).contains(&format!(" {o} "));
            o.is_empty() || !normal(&t).contains(&o) || hechos.iter().any(|h| con(h))
        } else {
            hechos.iter().any(|h| parecidos(&t, h))
        };
        if repe {
            repetidas += 1;
            continue;
        }
        let c = combos.get((gi(it, "combo") - 1).max(-1) as usize).cloned().unwrap_or(json!({"style": "", "subtema": "", "formato": ""}));
        let (t, sin_voz) = sin_prefijo(&t);
        let id: String = random::<5>()?.iter().map(|b| format!("{b:02x}")).collect();
        let s = |k: &str| gs(it, k).trim().to_string();
        ok.push(json!({
            "id": id, "platform": red, "title": t, "prompt": s("prompt"), "cierre": s("cierre"), "por_que": s("por_que"), "obra": obra,
            "style": c["style"], "subtema": c["subtema"], "formato": c["formato"], "estado": "nueva", "sin_voz": sin_voz,
            "creada": Local::now().format("%Y-%m-%dT%H:%M:%S").to_string(), "voice_mode": if red == "youtube" { "normal" } else { "default" },
        }));
    }
    let _l = IO.lock().unwrap_or_else(|e| e.into_inner());
    let mut v = leer(red);
    v.extend(ok.iter().cloned());
    v.drain(..v.len().saturating_sub(400));
    write_json(&archivo(red), &json!(v))?;
    Ok(json!({"ok": true, "platform": red, "ideas": ok, "repetidas": repetidas, "pendientes": nuevas(red).len()}))
}

fn etiqueta(red: &str) -> String {
    gs(dato!("random_topics", "NICHE_LABELS"), red)
}

/// Un tema al azar: primero las ideas guardadas, después el banco fijo.
pub fn al_azar(red: &str, menos: &str, sin_voz: bool) -> Value {
    let banco = dato!("random_topics", "TOPIC_BANK");
    let red = red.trim().to_lowercase();
    if red == "satisfactorio" {
        return cancion(menos);
    }
    if red == construye::MARCA {
        return obra();
    }
    let red = if banco[&red].is_array() { red } else { "facebook".into() };
    let ex = normal(menos);
    if es_red(&red) {
        let v = nuevas(&red);
        let mut libres: Vec<&Value> = v.iter().filter(|i| normal(&gs(i, "title")) != ex && (sin_voz || !gb(i, "sin_voz"))).collect();
        // Para un video sin voz, primero las ideas pensadas así
        if sin_voz && libres.iter().any(|i| gb(i, "sin_voz")) {
            libres.retain(|i| gb(i, "sin_voz"));
        }
        if !libres.is_empty() {
            let i = preferida(&libres, "formato");
            return json!({
                "ok": true, "platform": red, "niche": format!("{} · idea original", etiqueta(&red)), "style": gs(i, "style"),
                "title": i["title"], "prompt": i["prompt"], "cierre": i["cierre"], "voice_mode": i["voice_mode"],
                "pool_size": v.len() + arr(banco, &red).len(), "available_count": v.len(),
            });
        }
    }
    let banco = arr(banco, &red);
    let mut hechos: HashSet<String> = de_la_cola().iter().map(|x| normal(&x.1)).collect();
    for r in salidas() {
        for f in ["story.json", "debate.json"] {
            let Some(d) = read_json(&r.join(f)) else { continue };
            hechos.insert(normal(&gsd(&d, "title", &gs(&d, "topic"))));
            hechos.insert(normal(&gs(&d[gs(&d["juez"], "winner")], "title")));
        }
    }
    hechos.remove("");
    let usado = |t: &str| t == ex || hechos.iter().any(|h| t == h || (t.chars().count() > 16 && (h.contains(t) || t.contains(h.as_str()))));
    let mut v: Vec<&Value> = banco.iter().filter(|i| !usado(&normal(&gs(i, "title")))).collect();
    if v.is_empty() {
        v = banco.iter().filter(|i| normal(&gs(i, "title")) != ex).collect();
    }
    let i = preferida(&v, "title");
    let st = gs(i, "style");
    let nicho = match (red.as_str(), st.as_str()) {
        ("facebook", "cifra") => "Finanzas · Cifra en el tiempo · 60-70s".into(),
        ("facebook", "riesgo") => "Finanzas · Escena de riesgo · 60-70s".into(),
        ("facebook", "decision") => "Finanzas · Decisión grande · 60-70s".into(),
        _ => etiqueta(&red),
    };
    json!({
        "ok": true, "platform": red, "niche": nicho, "style": st, "title": i["title"], "prompt": gs(i, "prompt"), "cierre": gs(i, "cierre"),
        "voice_mode": if red == "youtube" { "normal" } else { "default" }, "pool_size": banco.len(), "available_count": v.len(),
    })
}

/// Título que se muestra cuando no queda ninguna canción libre.
pub const SIN_MUSICA: &str = "Falta música nueva";

fn cancion(menos: &str) -> Value {
    let cola: String = ls(&temas()).iter().filter(|p| ext(p) == "txt").filter_map(|p| read_lossy(p)).collect::<String>().to_lowercase();
    let libres: Vec<String> = sat::musica_libre().into_iter().map(|m| m.titulo).filter(|t| !cola.contains(&t.to_lowercase())).collect();
    let t = libres.iter().find(|t| *t != menos).or(libres.first());
    let p = if t.is_some() {
        tx!("random_topics.pick_random_topic.t")
    } else {
        "Agrega canciones de Flow Music en musica/satisfactorio: ninguna melodía se repite."
    };
    json!({
        "ok": true, "platform": "satisfactorio", "niche": etiqueta("satisfactorio"), "style": "", "title": t.map_or(SIN_MUSICA, |t| t),
        "cierre": "", "voice_mode": "default", "pool_size": libres.len(), "available_count": libres.len(), "prompt": p,
    })
}

/// Tema de una construcción: la isla que toca, en el orden del mundo. La canción se elige sola entre las libres.
fn obra() -> Value {
    let cola: String = [temas(), construye::esperando()]
        .iter()
        .flat_map(|d| ls(d))
        .filter(|p| ext(p) == "txt")
        .filter_map(|p| read_lossy(&p))
        .collect::<String>()
        .to_lowercase();
    let libres: Vec<String> = construye::pendientes().into_iter().filter(|t| !cola.contains(&t.to_lowercase())).collect();
    let t = libres.first().filter(|_| !construye::musica_libre().is_empty());
    let p = if t.is_some() {
        "Una isla nueva del mismo mundo que se construye sola: el inicio no revela qué es, cada pieza cae en una nota y las islas ya hechas se ven alrededor."
    } else if libres.is_empty() {
        "Las 10 islas ya tienen su video o su tema en la cola."
    } else {
        "Agrega canciones en musica/construcciones: ninguna melodía se repite."
    };
    json!({
        "ok": true, "platform": construye::MARCA, "niche": etiqueta(construye::MARCA), "style": "", "title": t.map_or(SIN_MUSICA, |t| t),
        "cierre": "", "voice_mode": "default", "pool_size": libres.len(), "available_count": libres.len(), "prompt": p,
    })
}

/// Instrucciones fijas del nicho que acompañan a cada tema.
pub fn plantilla(red: &str) -> String {
    let n = gs(dato!("random_topics", "TEMPLATE_FILES"), &red.trim().to_lowercase());
    if n.is_empty() {
        return n;
    }
    ["marca/plantillas_temas", "logs/temas_plantillas"]
        .iter()
        .find_map(|b| read_lossy(&root(b).join(&n)))
        .map(|t| t.trim().to_string())
        .unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn titulos_que_se_repiten() {
        assert_eq!(normal("¿Cuánto JUNTAS, en 1 año?"), "cuanto juntas en 1 ano");
        assert!(parecidos("Si pagas solo el mínimo de la tarjeta, ¿cuándo terminas?", "Pagas el mínimo de tu tarjeta: cuándo terminas de verdad"));
        assert!(!parecidos("Kraven ganó, y por eso perdió", "El villano de Thor que hizo una pregunta difícil"));
    }

    #[test]
    fn encabezado_sin_narrador() {
        assert_eq!(encabezado("youtube", "Sin narrador: La nadadora.", false), "[YOUTUBE] SIN NARRADOR: La nadadora.");
        assert_eq!(encabezado("facebook", "x", true), "[FACEBOOK] SIN NARRADOR: x.");
        assert_eq!(encabezado("instagram", "x", false), "[INSTAGRAM] TEMA FIJO: x.");
        assert_eq!(encabezado("satisfactorio", "x", true), "[SATISFACTORIO] TEMA FIJO: x.");
        let t = "[FACEBOOK] TEMA FIJO: Ahorrar.\nVOZ: normal\n";
        let s = cambiar_voz(t, true).unwrap();
        assert_eq!(s, "[FACEBOOK] SIN NARRADOR: Ahorrar.\nVOZ: normal\n");
        assert_eq!(cambiar_voz(&s, false).unwrap(), t, "ida y vuelta queda igual");
        assert!(cambiar_voz("[YOUTUBE] TEMA FIJO: x (Parte 2).\nPARTE 2 DE: y", true).is_none() && cambiar_voz("[SATISFACTORIO] TEMA FIJO: x.", true).is_none());
    }

    #[test]
    fn combinaciones_completas() {
        for r in ["facebook", "youtube", "instagram"] {
            let c = combinaciones(r, 12);
            let con = |t: &str| c.iter().filter(|x| gs(x, "formato").to_lowercase().contains(t)).count();
            assert!(r != "youtube" || (con("hechos reales") == 4 && con("sin narrador") == 4));
            assert!(r != "facebook" || c.iter().filter(|x| gs(x, "style") == "decision" && gs(x, "formato").starts_with("decisión grande")).count() == 4);
            assert!(c.len() == 12 && c.iter().all(|x| !gs(x, "subtema").is_empty() && !gs(x, "formato").is_empty()), "{r}");
        }
    }
}
