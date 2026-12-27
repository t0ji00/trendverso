//! Voz del video: proveedores (ElevenLabs, voz clonada, Edge), el oído que la revisa y los tiempos de cada palabra.
use crate::config::*;
use crate::crew::{asegurar, plano, romanos_en_palabras as rom};
use crate::dif::{Dif, Op};
use crate::http;
use crate::media::*;
use crate::modelos::*;
use crate::pronuncia::{con_tonos, number_words, sin_marcas, sin_tonos, spoken};
use crate::textos::dumps;
use crate::util::*;
use crate::wav;
use crate::{log, re, sv, tx};
use anyhow::{Result, anyhow, bail};
use serde_json::{Map, Value, json};
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};

const EDGE: [[&str; 3]; 2] = [
    ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-CO-GonzaloNeural"],
    ["es-DO-RamonaNeural", "es-MX-DaliaNeural", "es-ES-ElviraNeural"],
];

/// Modelos que obedecen marcas como [whispering].
pub fn modelo_actua(m: &str) -> bool {
    ["eleven_v4", "eleven_v3"].iter().any(|x| m.starts_with(x))
}

fn genero(estilo: &str) -> &'static str {
    let s = estilo.to_lowercase();
    let f = ["mujer", "niña", "chica", "señora", "femen", "woman", "girl", "female"].iter().any(|h| s.contains(h));
    if f { "female" } else { "male" }
}

fn libre(pool: &[String], usadas: &HashSet<String>) -> String {
    pool.iter().find(|v| !usadas.contains(*v)).or(pool.first()).cloned().unwrap_or_default()
}

fn job_py(script: &str, job: &Value, secs: u64) -> Result<Out> {
    use std::io::Write;
    let mut f = tempfile::Builder::new().suffix(".json").tempfile()?;
    f.write_all(dumps(job).as_bytes())?;
    let a = sv![ps(&root(script)), ps(f.path())];
    run(&mut args(&ps(&py_voz()), &a), None, secs)
}

fn edge(text: &str, voice: &str, out: &Path) -> Result<()> {
    use msedge_tts::tts::{SpeechConfig, client::connect};
    let cfg = SpeechConfig {
        voice_name: voice.into(),
        audio_format: "audio-24khz-48kbitrate-mono-mp3".into(),
        pitch: 0,
        rate: 0,
        volume: 0,
    };
    let (tx, rx) = std::sync::mpsc::channel();
    let text = text.to_string();
    std::thread::spawn(move || {
        let r = connect().and_then(|mut c| c.synthesize(&text, &cfg)).map(|a| a.audio_bytes).map_err(|e| anyhow!("{e:?}"));
        let _ = tx.send(r);
    });
    let a = rx.recv_timeout(std::time::Duration::from_secs(90)).map_err(|_| anyhow!("Edge no respondió en 90 s"))??;
    if a.len() < 1000 {
        bail!("Edge no devolvió audio");
    }
    write_atomic(out, &a)
}

#[derive(Clone, Copy, PartialEq)]
enum Tipo {
    Simulada,
    Edge,
    Eleven,
    Clon,
}

pub struct Voz<'a> {
    tipo: Tipo,
    s: &'a Settings,
    pools: Value,
    contexto: (String, String),
    estable: bool,
    hechas: HashSet<PathBuf>,
    informe: Map<String, Value>,
}

impl<'a> Voz<'a> {
    pub fn new(s: &'a Settings) -> Result<Self> {
        let tipo = match s.voice_provider.as_str() {
            _ if s.is_mock() => Tipo::Simulada,
            "mock" => Tipo::Simulada,
            "edge" => Tipo::Edge,
            "chatterbox" => {
                if !Path::new(&s.voice_sample).exists() {
                    bail!("No encuentro la grabación de tu voz: {}", s.voice_sample);
                }
                Tipo::Clon
            }
            "elevenlabs" => Tipo::Eleven,
            x => bail!("VOICE_PROVIDER desconocido: {x}"),
        };
        let pools: Value = serde_json::from_str(&env_or("ELEVENLABS_VOICES", "{}"))?;
        if tipo == Tipo::Eleven && !truthy(Some(&pools)) {
            bail!("Define ELEVENLABS_VOICES con los IDs de voces.");
        }
        Ok(Voz { tipo, s, pools, contexto: Default::default(), estable: false, hechas: HashSet::new(), informe: Map::new() })
    }

    /// Lo que se dice antes y después, para que la entonación encaje.
    pub fn con_contexto(mut self, antes: String, despues: String) -> Self {
        self.contexto = (antes, despues);
        self
    }

    fn ext(&self) -> &'static str {
        if matches!(self.tipo, Tipo::Simulada | Tipo::Clon) { "wav" } else { "mp3" }
    }

    fn voz_para(&self, estilo: &str, usadas: &HashSet<String>) -> String {
        let g = genero(estilo);
        match self.tipo {
            Tipo::Simulada => format!("mock-{g}-{}", usadas.len()),
            Tipo::Eleven => {
                let mut p = strs(&self.pools, g);
                if p.is_empty() {
                    p = ["male", "female"].iter().flat_map(|k| strs(&self.pools, k)).collect();
                }
                libre(&p, usadas)
            }
            _ => libre(&EDGE[(g == "female") as usize].map(String::from), usadas),
        }
    }

    /// Solo Eleven v4 (y v3) actúa las marcas de tono; las demás voces reciben la frase limpia.
    fn actua(&self) -> bool {
        self.tipo == Tipo::Eleven && modelo_actua(&self.s.elevenlabs_model)
    }

    pub fn decir(&self, text: &str, voz: &str, out: &Path) -> Result<PathBuf> {
        let limpio = if self.actua() { text.to_string() } else { sin_tonos(text) };
        let text = limpio.as_str();
        match self.tipo {
            Tipo::Simulada => {
                wav::silencio(out, (text.split_whitespace().count() as f64 / 2.6).max(1.0))?;
                Ok(out.into())
            }
            Tipo::Eleven => self.eleven(text, voz, &out.with_extension("mp3")),
            Tipo::Clon if voz.starts_with("clone:") => {
                let out = out.with_extension("wav");
                if self.hechas.contains(&resolve(&out)) {
                    return Ok(out);
                }
                self.clonar(&[json!({"text": spoken(text), "out": ps(&resolve(&out))})])?;
                if !out.exists() {
                    bail!("Chatterbox falló: no dejó {}", fname(&out));
                }
                Ok(out)
            }
            _ => {
                let out = out.with_extension("mp3");
                edge(text, voz, &out)?;
                Ok(out)
            }
        }
    }

    fn eleven(&self, text: &str, voz: &str, out: &Path) -> Result<PathBuf> {
        let v4 = self.actua();
        let mut text = if v4 { con_tonos(text) } else { sin_marcas(&spoken(text)).trim().to_string() };
        if !text.is_empty() && !text.ends_with(['.', '!', '?', '…']) {
            text.push('.');
        }
        let lado = out.with_extension("texto");
        if std::fs::metadata(out).is_ok_and(|m| m.len() > 2000) {
            if !lado.exists() {
                std::fs::write(&lado, &text)?;
            }
            if read_lossy(&lado).as_deref() == Some(&text) {
                return Ok(out.into());
            }
            for v in [out.to_path_buf(), out.with_file_name(format!("{}_rec.wav", stem(out)))] {
                if v.exists() {
                    std::fs::rename(&v, v.with_file_name(format!("{}.viejo.{}", stem(&v), ext(&v))))?;
                }
            }
        }
        let (st, sty) = if self.estable { (0.75, 0.0) } else { (0.55, 0.15) };
        let mut body = json!({
            "text": text, "model_id": self.s.elevenlabs_model, "language_code": "es",
            "voice_settings": {"stability": st, "similarity_boost": 0.8, "style": sty, "use_speaker_boost": true, "speed": 1.0},
        });
        if v4 {
            let st = if self.estable { 0.75 } else { 0.5 };
            body["voice_settings"] = json!({"stability": st, "similarity_boost": 0.8, "use_speaker_boost": true, "clone_strength": 0.0});
        }
        for (k, v) in [("previous_text", &self.contexto.0), ("next_text", &self.contexto.1)] {
            if !v.is_empty() {
                body[k] = json!(sin_marcas(&sin_tonos(v)));
            }
        }
        let url = format!("https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format=mp3_44100_192");
        let key = env("ELEVENLABS_API_KEY");
        for i in 0..3 {
            let r = http::post_json(&url, &[("xi-api-key", &key), ("Accept", "audio/mpeg")], &body, 120)?;
            if r.ok() {
                write_atomic(out, &r.body)?;
                std::fs::write(&lado, &text)?;
                return Ok(out.into());
            }
            let msg = cut(&r.text(), 300);
            if r.code == 400 && msg.contains("language_code") && body.get("language_code").is_some() {
                body.as_object_mut().unwrap().remove("language_code");
                continue;
            }
            if i == 2 || matches!(r.code, 401 | 402) {
                bail!("ElevenLabs {}: {msg}", r.code);
            }
            std::thread::sleep(std::time::Duration::from_secs(3 * (i + 1)));
        }
        bail!("ElevenLabs no devolvió el audio")
    }

    fn clonar(&self, items: &[Value]) -> Result<()> {
        if !py_voz().exists() {
            bail!("Falta el entorno de voz: corre scripts/instalar_mac.sh");
        }
        let job = json!({
            "sample": ps(&resolve(Path::new(&self.s.voice_sample))), "language": cut(&self.s.language, 2),
            "exaggeration": self.s.chatterbox_exaggeration, "cfg": self.s.chatterbox_cfg, "items": items,
        });
        let o = job_py("scripts/voz_chatterbox.py", &job, 6 * 3600)?;
        if !o.ok {
            bail!("Chatterbox falló: {}", tail(&o.stderr, 400));
        }
        Ok(())
    }

    /// Varias tomas por frase; el oído elige la mejor y pide repetir las que no se entienden.
    fn tanda(&mut self, jobs: &[(String, PathBuf, String)]) -> Result<()> {
        const TOMAS: [[(f64, f64); 2]; 3] = [[(0.7, 0.4), (0.8, 0.35)], [(0.55, 0.5), (0.6, 0.45)], [(0.55, 0.5), (0.6, 0.45)]];
        let mut tomas: Vec<Vec<PathBuf>> = vec![vec![]; jobs.len()];
        let mut nota: HashMap<PathBuf, (f64, String)> = HashMap::new();
        let mut faltan: Vec<usize> = (0..jobs.len()).collect();
        let mejor = |ts: &[PathBuf], nota: &HashMap<PathBuf, (f64, String)>| {
            ts.iter().filter_map(|t| nota.get(t)).map(|n| n.0).fold(None, |a: Option<f64>, b| Some(a.map_or(b, |a| a.max(b))))
        };
        for (r, cfgs) in TOMAS.iter().enumerate() {
            if faltan.is_empty() {
                break;
            }
            let mut items = vec![];
            for &j in &faltan {
                for (k, (ex, cfg)) in cfgs.iter().enumerate() {
                    let f = resolve(&jobs[j].1).with_file_name(format!("{}_t{}.wav", stem(&jobs[j].1), r * 2 + k + 1));
                    items.push(json!({"text": spoken(&jobs[j].0), "out": ps(&f), "ex": ex, "cfg": cfg}));
                    tomas[j].push(f);
                }
            }
            log!("voice_generator", "Ronda {}: grabando {} tomas…", r + 1, items.len());
            self.clonar(&items)?;
            let nuevas: Vec<PathBuf> = items.iter().map(|i| PathBuf::from(gs(i, "out"))).filter(|p| p.exists()).collect();
            let textos = oido_textos(&nuevas, &self.s.whisper_model);
            if textos.is_empty() {
                break;
            }
            faltan.retain(|&j| {
                for t in &tomas[j] {
                    if t.exists() && !nota.contains_key(t) {
                        let h = textos.get(&ps(t)).cloned().unwrap_or_default();
                        nota.insert(t.clone(), (similitud(&h, &[&jobs[j].0, &jobs[j].2]), h));
                    }
                }
                mejor(&tomas[j], &nota).is_none_or(|n| n < self.s.ear_min_score)
            });
            if !faltan.is_empty() {
                log!("voice_generator", "El oído pidió repetir {} frase(s).", faltan.len());
            }
        }
        for (j, (say, out, orig)) in jobs.iter().enumerate() {
            let c: Vec<&PathBuf> = tomas[j].iter().filter(|t| t.exists()).collect();
            if c.is_empty() {
                bail!("No se generó audio para: {}", cut(say, 40));
            }
            let espera = (spoken(say).split_whitespace().count() as f64 / 2.4).max(1.0);
            let habla: HashMap<&PathBuf, (f64, f64)> = c.iter().map(|t| (*t, habla(t))).collect();
            let lejos = |t: &PathBuf| (habla[t].0 - espera).abs();
            let b = if c.iter().any(|t| nota.contains_key(*t)) {
                let n = |t: &PathBuf| nota.get(t).map_or(0.0, |x| round(x.0, 2));
                c.iter().max_by(|a, b| n(a).total_cmp(&n(b)).then(lejos(b).total_cmp(&lejos(a))))
            } else {
                let ok: Vec<&&PathBuf> =
                    c.iter().filter(|t| habla[**t].0 > 0.6 * espera && habla[**t].0 < 1.8 * espera && habla[**t].1 < 0.9).collect();
                let min = |v: Vec<&'_ &PathBuf>| v.into_iter().min_by(|a, b| lejos(a).total_cmp(&lejos(b))).map(|x| fname(x));
                let n = min(if ok.is_empty() { c.iter().collect() } else { ok });
                c.iter().find(|t| Some(fname(t)) == n)
            }
            .unwrap();
            let v: f64 = env_num("VOICE_SPEED", 1.1);
            let mut af = tx!("voices.trim_silence.af").to_string();
            if (v - 1.0).abs() > 0.01 {
                af += &format!(",atempo={v:.3}");
            }
            ff(&sv!["-i", ps(b), "-af", af, ps(out)])?;
            let (n, h) = nota.get(*b).cloned().unwrap_or((-1.0, String::new()));
            self.informe.insert(ps(out), json!({"texto": orig, "dicho": h, "parecido": round(n, 2), "toma": fname(b)}));
            self.hechas.insert(resolve(out));
        }
        Ok(())
    }

    /// Lo que rodea a la frase i, para que la entonación sea continua.
    fn rodear(&mut self, h: &[String], i: usize) {
        self.contexto = (h[i.saturating_sub(2)..i].join(" "), h[(i + 1).min(h.len())..(i + 3).min(h.len())].join(" "));
    }

    fn eleven_con_oido(&mut self, st: &Story, voces: &HashMap<String, String>, dir: &Path) -> Result<()> {
        let todas: Vec<(&Scene, usize, &Line)> =
            st.scenes.iter().flat_map(|s| s.lines.iter().enumerate().map(move |(n, l)| (s, n, l))).collect();
        let h: Vec<String> = todas.iter().map(|x| rom(x.2.voz())).collect();
        let act: Vec<String> = todas.iter().map(|x| rom(x.2.actuada())).collect();
        let mut arch = vec![];
        for (i, (s, n, l)) in todas.iter().enumerate() {
            self.rodear(&h, i);
            arch.push(self.decir(&act[i], &voces[&l.speaker], &dir.join(format!("scene{:02}_line{n:02}.mp3", s.index)))?);
        }
        self.contexto = Default::default();
        let oido = match oido_varios(&arch, &self.s.whisper_model) {
            Ok(o) => o,
            Err(e) => {
                log!("voice_generator", "Sin oído para revisar la voz ({}).", cut(&e.to_string(), 120));
                return Ok(());
            }
        };
        let dicho = |o: &Value, f: &Path| arr(o, &ps(f)).iter().map(|w| gs(w, "w")).collect::<Vec<_>>().join(" ");
        let max: usize = env_num("MAX_REGRABAR", 3);
        let (mut inf, mut hechas) = (Map::new(), 0);
        for (i, f) in arch.iter().enumerate() {
            let oyo = dicho(&oido, f);
            let sc = parecido(&h[i], &oyo);
            let mut r = json!({"guion": h[i], "oido": oyo, "parecido": sc});
            if sc < 0.85 && norma(&h[i]).len() > 3 {
                if hechas >= max {
                    log!("voice_generator", "Límite de regrabaciones alcanzado; «{}» queda para revisar.", cut(&h[i], 50));
                } else {
                    hechas += 1;
                    log!("voice_generator", "La voz no dijo bien «{}» ({:.0}%): la regrabo más estable.", cut(&h[i], 60), sc * 100.0);
                    let viejo = f.with_file_name(format!("{}_toma1.{}", stem(f), ext(f)));
                    std::fs::rename(f, &viejo)?;
                    self.rodear(&h, i);
                    self.estable = true;
                    let otra = self
                        .decir(&act[i], &voces[&todas[i].2.speaker], f)
                        .and_then(|_| oido_varios(std::slice::from_ref(f), &self.s.whisper_model))
                        .map(|o| dicho(&o, f));
                    match otra {
                        Ok(o2) => {
                            let s2 = parecido(&h[i], &o2);
                            if s2 < sc {
                                std::fs::rename(&viejo, f)?;
                            }
                            r["oido_toma2"] = json!(o2);
                            r["parecido_toma2"] = json!(s2);
                        }
                        Err(e) => {
                            log!("voice_generator", "No pude regrabar: {}", cut(&e.to_string(), 120));
                            if !f.exists() {
                                std::fs::rename(&viejo, f)?;
                            }
                        }
                    }
                    self.estable = false;
                    self.contexto = Default::default();
                }
            }
            inf.insert(fname(f), r);
        }
        let malas: Vec<&str> =
            inf.iter().filter(|(_, v)| gf(v, "parecido").max(gf(v, "parecido_toma2")) < 0.85).map(|(k, _)| k.as_str()).collect();
        let rev = if malas.is_empty() { String::new() } else { format!(" (revisar: {})", malas.join(", ")) };
        log!("voice_generator", "Oído de la voz: {}/{} frases bien{rev}.", inf.len() - malas.len(), inf.len());
        write_json(&dir.join("ear.json"), &Value::Object(inf))
    }

    fn narrador(&self, dir: Option<&Path>) -> Result<String> {
        match self.tipo {
            Tipo::Clon => Ok(format!("clone:{}", self.s.voice_sample)),
            Tipo::Edge => Ok(self.s.narrator_voice.clone()),
            Tipo::Eleven if !self.s.elevenlabs_narrator_voice_id.is_empty() => {
                let id = &self.s.elevenlabs_narrator_voice_id;
                if let Some(d) = dir {
                    std::fs::write(d.join("voz_narrador.json"), dumps(&json!({"tipo": "fija", "id": id})))?;
                }
                log!("voice_generator", "Narrador de ElevenLabs: voz fija {id}.");
                Ok(id.clone())
            }
            Tipo::Eleven => match read_json(&root("marca/eleven/voces.json")) {
                Some(cfg) => narrador_eleven(&cfg, dir),
                None => Ok(self.voz_para("narrador hombre", &HashSet::new())),
            },
            Tipo::Simulada => Ok(self.voz_para("narrador hombre", &HashSet::new())),
        }
    }
}

fn narrador_eleven(cfg: &Value, dir: Option<&Path>) -> Result<String> {
    let j = |f: &str| dir.and_then(|d| read_json(&d.join(f))).unwrap_or_default();
    let look = gs(&j("art.json"), "look");
    let energia = gs(&j("debate.json")["music"], "energy");
    let narr = cfg["narradores"].as_object().ok_or_else(|| anyhow!("marca/eleven/voces.json no tiene narradores"))?;
    let mut op: Vec<String> = vec![];
    for x in strs(&cfg["por_look"], &look).into_iter().chain(strs(&cfg["por_energia"], &energia)) {
        if !op.contains(&x) {
            op.push(x);
        }
    }
    if op.is_empty() {
        op = narr.keys().cloned().collect();
    }
    let pf = strs(cfg, "personaje_autor");
    if narr.contains_key("brian") {
        op = vec!["brian".into()];
    } else if !pf.is_empty() {
        op.retain(|o| pf.contains(o));
        let resto: Vec<String> = pf.into_iter().filter(|o| !op.contains(o)).collect();
        op.extend(resto);
    }
    let rf = root("marca/eleven/recientes.json");
    let mut rec: Vec<String> = read_json(&rf).and_then(|v| serde_json::from_value(v).ok()).unwrap_or_default();
    let ult = &rec[rec.len().saturating_sub(3)..];
    let tipo = op.iter().find(|o| op.len() == 1 || !ult.contains(o)).or(op.first()).cloned().unwrap_or_default();
    let mut v = narr.get(&tipo).cloned().ok_or_else(|| anyhow!("no existe el narrador {tipo}"))?;
    rec.push(tipo.clone());
    std::fs::write(rf, dumps(&json!(rec[rec.len().saturating_sub(10)..])))?;
    v["tipo"] = json!(tipo);
    if let Some(d) = dir {
        std::fs::write(d.join("voz_narrador.json"), dumps(&v))?;
    }
    let q = |s: String| if s.is_empty() { "?".into() } else { s };
    log!("voice_generator", "Narrador de ElevenLabs: {} ({tipo}) — look {}, energía {}.", gs(&v, "nombre"), q(look), q(energia));
    Ok(gs(&v, "id"))
}

// --- El oído ------------------------------------------------------------------------

fn silencios(p: &Path) -> Vec<f64> {
    let e = ff_info(&sv!["-i", ps(p), "-af", "silencedetect=n=-35dB:d=0.25", "-f", "null", "-"]);
    medidas(&e, "silence_duration")
}

/// (segundos hablados, pausa interna más larga)
fn habla(p: &Path) -> (f64, f64) {
    let s = silencios(p);
    let hueco = if s.len() > 2 { s[1..s.len() - 1].iter().copied().fold(0.0, f64::max) } else { 0.0 };
    ((dur(p) - s.iter().sum::<f64>()).max(0.0), hueco)
}

fn norm(t: &str) -> Vec<String> {
    let t = plano(&t.to_lowercase());
    re!(r"[^a-z0-9ñ ]+").replace_all(&t, " ").split_whitespace().map(String::from).collect()
}

pub fn similitud(oido: &str, refs: &[&str]) -> f64 {
    if oido.trim().is_empty() {
        return 0.0;
    }
    let hs = [norm(oido), norm(&sin_marcas(&spoken(oido)))];
    let rs: Vec<Vec<String>> = refs.iter().map(|r| sin_marcas(r)).flat_map(|r| [norm(&r), norm(&sin_marcas(&spoken(&r)))]).collect();
    hs.iter()
        .flat_map(|h| rs.iter().map(move |r| if h.is_empty() || r.is_empty() { 0.0 } else { Dif::new(h, r, true).ratio() }))
        .fold(0.0, f64::max)
}

fn oido(job: Value) -> Result<Value> {
    asegurar(&["faster-whisper"])?;
    // En los núcleos de bajo consumo tarda diez veces más (medido: 108 s contra 10) y el video espera
    let o = job_py("scripts/voz_oido.py", &job, 5400)?;
    if !o.ok {
        bail!("{}", tail(&o.stderr, 400));
    }
    Ok(serde_json::from_str(o.text().trim().lines().last().unwrap_or_default())?)
}

pub fn oido_textos(f: &[PathBuf], modelo: &str) -> HashMap<String, String> {
    match oido(json!({"model": modelo, "mode": "texts", "files": f.iter().map(|p| ps(p)).collect::<Vec<_>>()})) {
        Ok(v) => v.as_object().into_iter().flatten().map(|(k, v)| (k.clone(), if v.is_object() { gs(v, "texto") } else { vs(v) })).collect(),
        Err(e) => {
            log!("oido", "El oído no está disponible ({}); uso control por duración.", cut(&e.to_string(), 200));
            HashMap::new()
        }
    }
}

pub fn oido_varios(f: &[PathBuf], modelo: &str) -> Result<Value> {
    oido(json!({"model": modelo, "mode": "words_multi", "files": f.iter().map(|p| ps(p)).collect::<Vec<_>>()}))
}

fn norma(t: &str) -> Vec<String> {
    let t = sin_marcas(t);
    let t = re!(r"\d+").replace_all(&t, |m: &regex::Captures| format!(" {} ", m[0].parse().map(number_words).unwrap_or_default()));
    let t = plano(&t.to_lowercase());
    re!(r"[a-zñ]+").find_iter(&t).map(|m| m.as_str().to_string()).collect()
}

/// Qué parte del guion se oyó (sin contar los nombres en inglés).
fn parecido(guion: &str, oido: &str) -> f64 {
    let a: Vec<char> = norma(&re!(r"\[\[en:.*?\]\]").replace_all(guion, " ")).join(" ").chars().collect();
    let b: Vec<char> = norma(oido).join(" ").chars().collect();
    if a.is_empty() { 1.0 } else { round(Dif::new(&a, &b, true).iguales() as f64 / a.len() as f64, 3) }
}

// --- Pista de voz -------------------------------------------------------------------

/// Quita silencios largos y el golpecito que a veces queda al final.
fn sin_colas(p: &Path) -> PathBuf {
    let out = p.with_file_name(format!("{}_rec.wav", stem(p)));
    if out.exists() && mtime(&out) >= mtime(p) {
        return out;
    }
    if ff(&sv!["-i", ps(p), "-af", tx!("voice_generator.sin_colas.af"), ps(&out)]).is_err() || !out.exists() {
        return p.into();
    }
    if read_lossy(&p.with_extension("texto")).is_some_and(|t| t.contains("[whispering]")) {
        let _ = nivelar(&out);
    }
    let _ = sin_golpe(&out);
    seguido(&out);
    out
}

/// Deja las frases seguidas: acorta los huecos que hace la voz al hablar (el autor, 26 dic 2026).
/// Va después de sin_golpe(), que necesita esos huecos para encontrar el golpe.
fn seguido(p: &Path) {
    let tmp = p.with_file_name(format!("{}_seguido.wav", stem(p)));
    if ff(&sv!["-i", ps(p), "-af", tx!("voice_generator.seguido.af"), ps(&tmp)]).is_ok() && dur(&tmp) > 0.3 {
        let _ = std::fs::rename(&tmp, p);
    } else {
        let _ = std::fs::remove_file(&tmp);
    }
}

/// Sube los susurros, que salen unos 15 dB por debajo, hasta que se oigan con música y en un teléfono.
fn nivelar(p: &Path) -> Result<()> {
    const META: f32 = -24.0;
    let mut a = wav::leer(p)?;
    let w = (a.sr as usize / 50) * a.ch;
    let pot: Vec<f32> = a.x.chunks(w).map(|c| c.iter().map(|v| v * v).sum::<f32>() / c.len() as f32).collect();
    let db = |x: f32| 10.0 * (x + 1e-10).log10();
    // Nivel de cada momento: media de medio segundo, contando solo donde hay voz
    let gan: Vec<f32> = (0..pot.len())
        .map(|i| {
            let v: Vec<f32> = pot[i.saturating_sub(12)..(i + 13).min(pot.len())].iter().copied().filter(|x| db(*x) > -52.0).collect();
            if v.len() < 4 { 0.0 } else { (META - db(v.iter().sum::<f32>() / v.len() as f32)).clamp(0.0, 15.0) }
        })
        .collect();
    let suave: Vec<f32> =
        (0..gan.len()).map(|i| { let v = &gan[i.saturating_sub(4)..(i + 5).min(gan.len())]; v.iter().sum::<f32>() / v.len() as f32 }).collect();
    for (i, c) in a.x.chunks_mut(w).enumerate() {
        let (g0, g1, n) = (suave[i], suave[(i + 1).min(suave.len() - 1)], c.len() as f32);
        for (k, v) in c.iter_mut().enumerate() {
            *v = (*v * 10f32.powf((g0 + (g1 - g0) * k as f32 / n) / 20.0)).clamp(-0.97, 0.97);
        }
    }
    wav::escribir(p, &a)
}

fn sin_golpe(p: &Path) -> Result<()> {
    let mut a = wav::leer(p)?;
    let sr = a.sr as f64;
    let w = (sr * 0.02) as usize;
    let voz: Vec<bool> = a.x.chunks_exact(w * a.ch).map(|c| c.iter().any(|v| v.abs() > 0.01)).collect();
    if voz.len() < 20 {
        return Ok(());
    }
    let atras = |mut i: usize, v: bool| {
        while i > 0 && voz[i] != v {
            i -= 1;
        }
        i
    };
    let i = atras(voz.len() - 1, true);
    let j = atras(i, false);
    let k = atras(j, true);
    let (golpe, hueco) = ((i - j) as f64 * 0.02, (j - k) as f64 * 0.02);
    if golpe > 0.0 && golpe <= 0.12 && hueco >= 0.25 && k > 0 {
        let total = a.x.len() / a.ch;
        let fin = total.min((k + 1) * w + (sr * 0.12) as usize);
        a.x.truncate(fin * a.ch);
        let n = ((sr * 0.08) as usize).min(fin);
        for f in 0..n {
            for c in 0..a.ch {
                a.x[(fin - n + f) * a.ch + c] *= 1.0 - f as f32 / (n - 1).max(1) as f32;
            }
        }
        wav::escribir(p, &a)?;
    }
    Ok(())
}

fn intro(dir: &Path) -> Result<Vec<(PathBuf, f64)>> {
    let s: f64 = env_num("INTRO_SECONDS", 0.4);
    if s <= 0.0 {
        return Ok(vec![]);
    }
    let f = dir.join("intro_silencio.wav");
    if !f.exists() {
        ff(&sv!["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", format!("{s:.2}"), "-c:a", "pcm_s16le", ps(&f)])?;
    }
    Ok(vec![(f, s)])
}

fn montar(segs: &[(PathBuf, f64)], out: &Path) -> Result<()> {
    let (mut a, mut f) = (vec![], vec![]);
    for (i, (p, d)) in segs.iter().enumerate() {
        a.extend(sv!["-i", ps(p)]);
        f.push(format!("[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad,atrim=0:{d:.3}[a{i}]"));
    }
    let c: String = (0..segs.len()).map(|i| format!("[a{i}]")).collect();
    f.push(format!("{c}concat=n={}:v=0:a=1[out]", segs.len()));
    a.extend(sv!["-filter_complex", f.join(";"), "-map", "[out]", "-c:a", "pcm_s16le", ps(out)]);
    ff(&a)
}

/// Coloca las escenas una tras otra y arma voz.wav. Devuelve el total.
fn colocar(st: &mut Story, audios: &[(i64, PathBuf)], dir: &Path, pausa: f64) -> Result<f64> {
    let mut segs = intro(dir)?;
    let mut t: f64 = segs.iter().map(|s| s.1).sum();
    for (k, (idx, p)) in audios.iter().enumerate() {
        let d = duration(p)?;
        let mut gap = if k + 1 < audios.len() { pausa } else { 1.2 };
        if k == 0 && audios.len() > 1 {
            gap = env_num("TV_PAUSA_GANCHO", gap);
        }
        if let Some(s) = st.scenes.iter_mut().find(|s| s.index == *idx) {
            (s.audio_path, s.start, s.duration) = (ps(p), round(t, 3), round(d + gap, 3));
        }
        segs.push((p.clone(), d + gap));
        t += d + gap;
    }
    montar(&segs, &dir.join("voz.wav"))?;
    Ok(t)
}

pub fn generar(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let dir = ctx.dir.join("audio");
    std::fs::create_dir_all(&dir)?;
    let mut v = Voz::new(s)?;
    let narr = v.narrador(Some(&ctx.dir))?;
    let mut st = ctx.story.take().ok_or_else(|| anyhow!("No hay historia."))?;
    let mut voces: HashMap<String, String> = HashMap::from([("Narrador".into(), narr.clone())]);
    let mut usadas = HashSet::from([narr.clone()]);
    for c in &mut st.characters {
        if s.single_voice || c.name.trim().to_lowercase() == "narrador" {
            c.voice_id = narr.clone();
            continue;
        }
        c.voice_id = v.voz_para(&c.voice_style, &usadas);
        voces.insert(c.name.clone(), c.voice_id.clone());
        usadas.insert(c.voice_id.clone());
    }
    for l in st.scenes.iter().flat_map(|e| &e.lines) {
        voces.entry(l.speaker.clone()).or_insert(narr.clone());
    }
    log!("voice_generator", "Voces: {voces:?}");
    let r = grabar(ctx, s, &mut v, &mut st, &voces, &dir);
    ctx.story = Some(st);
    r?;
    ctx.save_story()
}

fn grabar(ctx: &Ctx, s: &Settings, v: &mut Voz, st: &mut Story, voces: &HashMap<String, String>, dir: &Path) -> Result<()> {
    let grab = ctx.dir.join("grabacion");
    if grab.is_dir() {
        for f in ls(&grab).iter().filter(|f| re!(r"^scene.*_line.*\.wav$").is_match(&fname(f))) {
            let d = dir.join(fname(f));
            std::fs::copy(f, &d)?;
            v.hechas.insert(resolve(&d));
        }
        log!("voice_generator", "Voz grabada por ti: {} frases (el resto, si falta, con tu voz clonada).", v.hechas.len());
    }
    let archivo = |e: &Scene, n: usize, x: &str| dir.join(format!("scene{:02}_line{n:02}.{x}", e.index));
    if v.tipo == Tipo::Clon {
        let mut jobs = vec![];
        for e in &st.scenes {
            for (n, l) in e.lines.iter().enumerate() {
                let f = archivo(e, n, "wav");
                if voces[&l.speaker].starts_with("clone:") && !v.hechas.contains(&resolve(&f)) {
                    jobs.push((rom(l.voz()), f, l.text.clone()));
                }
            }
        }
        log!("voice_generator", "Grabando {} frases con tu voz (2 tomas cada una, verificadas por el oído)…", jobs.len());
        v.tanda(&jobs)?;
        ctx.save("audio/ear.json", &v.informe)?;
        let mal = v.informe.values().filter(|x| (0.0..s.ear_min_score).contains(&gf(x, "parecido"))).count();
        if mal > 0 {
            log!("voice_generator", "{mal} frase(s) siguen sin coincidir del todo con el guion (ver audio/ear.json).");
        }
    }
    if v.tipo == Tipo::Eleven {
        v.eleven_con_oido(st, voces, dir)?;
    }
    let mut audios = vec![];
    for e in &st.scenes {
        let mut partes = vec![];
        for (n, l) in e.lines.iter().enumerate() {
            partes.push(sin_colas(&v.decir(&rom(l.actuada()), &voces[&l.speaker], &archivo(e, n, v.ext()))?));
        }
        if !partes.is_empty() {
            audios.push((e.index, concat_audio(&partes, &dir.join(format!("scene{:02}", e.index)), s.line_pause)?));
        }
    }
    let t = colocar(st, &audios, dir, s.scene_pause)?;
    log!("voice_generator", "Audio listo: {t:.1} s en total (pausa de {:.1} s entre escenas)", s.scene_pause);
    Ok(())
}

/// Graba otra vez solo esas escenas.
pub fn regrabar(ctx: &Ctx, s: &Settings, escenas: &[i64]) -> Result<()> {
    let mut v = Voz::new(s)?;
    let voz = v.narrador(None)?;
    let dir = ctx.dir.join("audio");
    let st = ctx.story()?;
    let el: Vec<&Scene> = st.scenes.iter().filter(|e| escenas.contains(&e.index)).collect();
    let x = v.ext();
    let archivo = |e: &Scene, n: usize| dir.join(format!("scene{:02}_line{n:02}.{x}", e.index));
    if v.tipo == Tipo::Clon {
        let jobs: Vec<_> =
            el.iter().flat_map(|e| e.lines.iter().enumerate().map(|(n, l)| (rom(l.voz()), archivo(e, n), l.text.clone()))).collect();
        v.tanda(&jobs)?;
    }
    for e in el {
        let p = e.lines.iter().enumerate().map(|(n, l)| v.decir(&rom(l.actuada()), &voz, &archivo(e, n))).collect::<Result<Vec<_>>>()?;
        concat_audio(&p, &dir.join(format!("scene{:02}", e.index)), s.line_pause)?;
        log!("voice_generator", "Escena {} grabada de nuevo.", e.index);
    }
    Ok(())
}

// --- Tiempos -------------------------------------------------------------------------

struct Frase {
    escena: i64,
    n: usize,
    f: PathBuf,
    t0: f64,
    d: f64,
    texto: String,
}

/// Dónde empieza y termina el sonido de una frase.
fn sonido(f: &Path) -> Option<(f64, f64)> {
    let e = ff_info(&sv!["-i", ps(f), "-af", "silencedetect=noise=-45dB:d=0.15", "-f", "null", "-"]);
    let (d, ini, fin) = (dur(f), medidas(&e, "silence_start"), medidas(&e, "silence_end"));
    let a = match (ini.first(), fin.first()) {
        (Some(i), Some(f)) if *i <= 0.02 => *f,
        _ => 0.0,
    };
    let mut b = d;
    if let Some(u) = ini.last() {
        if ini.len() > fin.len() || (fin.last().is_some_and(|x| *x >= d - 0.05) && *u > a) {
            b = *u;
        }
    }
    (b > a).then_some((a, b))
}

/// Recorta el silencio de más de cada frase y rearma la pista.
fn apretar(ctx: &mut Ctx, s: &Settings, ls: Vec<Frase>, oido: &mut Value) -> Result<Vec<Frase>> {
    let dir = ctx.dir.join("audio");
    let mut n = 0;
    for l in &ls {
        let ws = arr(oido, &ps(&l.f)).to_vec();
        if ws.is_empty() {
            continue;
        }
        let ini = ws.iter().map(|w| gf(w, "t0")).fold(f64::MAX, f64::min);
        let fin = ws.iter().map(|w| gf(w, "t1")).fold(0.0, f64::max);
        let (mut a, mut b) = ((ini - 0.12).max(0.0), l.d.min(fin + 0.45));
        if let Some((x, y)) = sonido(&l.f) {
            a = a.min((x - 0.08).max(0.0));
            b = b.max(l.d.min(y + 0.25));
        }
        if a > 0.2 || l.d - b > 0.3 {
            let tmp = l.f.with_file_name(format!("{}_cut.{}", stem(&l.f), ext(&l.f)));
            ff(&sv![
                "-i", ps(&l.f), "-ss", format!("{a:.3}"), "-to", format!("{b:.3}"), "-af",
                "afade=t=in:d=0.02,areverse,afade=t=in:d=0.12,areverse", ps(&tmp),
            ])?;
            std::fs::rename(tmp, &l.f)?;
            let mv = |w: &Value, k: &str| json!(round(gf(w, k) - a, 3));
            oido[ps(&l.f)] = ws.iter().map(|w| json!({"w": w["w"], "t0": mv(w, "t0"), "t1": mv(w, "t1")})).collect();
            n += 1;
        }
    }
    if n == 0 {
        return Ok(ls);
    }
    let mut st = ctx.story.take().ok_or_else(|| anyhow!("No hay historia."))?;
    let r = (|| {
        let mut audios = vec![];
        for e in &st.scenes {
            let p: Vec<PathBuf> = ls.iter().filter(|l| l.escena == e.index).map(|l| l.f.clone()).collect();
            if !p.is_empty() {
                audios.push((e.index, concat_audio(&p, &dir.join(format!("scene{:02}", e.index)), s.line_pause)?));
            }
        }
        colocar(&mut st, &audios, &dir, s.scene_pause)
    })();
    ctx.story = Some(st);
    log!("tiempos", "Recorté silencios en {n} frases; la pista queda en {:.1} s.", r?);
    ctx.save_story()?;
    frases(ctx, s)
}

fn frases(ctx: &Ctx, s: &Settings) -> Result<Vec<Frase>> {
    let dir = ctx.dir.join("audio");
    let mut o = vec![];
    for e in &ctx.story()?.scenes {
        let mut t = e.start;
        for (n, l) in e.lines.iter().enumerate() {
            let b = dir.join(format!("scene{:02}_line{n:02}", e.index));
            let c = [b.with_extension("wav"), b.with_extension("mp3")];
            let Some(f) = c.into_iter().find(|p| p.exists()) else { continue };
            // La misma toma recortada con la que se armó la pista
            let rec = dir.join(format!("{}_rec.wav", stem(&f)));
            let f = if rec.exists() && mtime(&rec) >= mtime(&f) { rec } else { f };
            let d = duration(&f)?;
            o.push(Frase { escena: e.index, n, f, t0: t, d, texto: l.text.clone() });
            t += d + s.line_pause;
        }
    }
    Ok(o)
}

/// Las palabras del guion con los tiempos que midió el oído.
fn ortografia(ws: &[Value], texto: &str) -> Vec<(String, f64, f64)> {
    let toks: Vec<&str> = texto.split_whitespace().collect();
    if ws.is_empty() || toks.is_empty() {
        return vec![];
    }
    let n = |x: &str| re!(r"[^0-9a-záéíóúñü]").replace_all(&x.to_lowercase(), "").to_string();
    let a: Vec<String> = ws.iter().map(|w| n(&gs(w, "w"))).collect();
    let b: Vec<String> = toks.iter().map(|t| n(t)).collect();
    let (t0, t1) = (|i: usize| gf(&ws[i], "t0"), |i: usize| gf(&ws[i], "t1"));
    let mut o = vec![];
    for (op, i1, i2, j1, j2) in Dif::new(&a, &b, false).ops() {
        if op == Op::Igual || (op == Op::Cambia && i2 - i1 == j2 - j1) {
            o.extend((i1..i2).zip(j1..j2).map(|(i, j)| (toks[j].to_string(), t0(i), t1(i))));
        } else if op != Op::Quita {
            let x = if i1 < ws.len() { t0(i1) } else { t1(ws.len() - 1) };
            let mut y = if i2 > i1 { t1(i2 - 1) } else if i1 < ws.len() { t0(i1) } else { x + 0.3 };
            let k = (j2 - j1) as f64;
            if y <= x {
                y = x + 0.12 * k;
            }
            o.extend((j1..j2).enumerate().map(|(q, j)| {
                let q = q as f64;
                (toks[j].to_string(), round(x + (y - x) * q / k, 3), round(x + (y - x) * (q + 1.0) / k, 3))
            }));
        }
    }
    o.sort_by(|p, q| p.1.total_cmp(&q.1));
    o
}

pub fn tiempos(ctx: &mut Ctx, s: &Settings) -> Result<()> {
    let mut ls = frases(ctx, s)?;
    let mut o = json!({});
    if !s.is_mock() {
        match oido_varios(&ls.iter().map(|l| l.f.clone()).collect::<Vec<_>>(), &s.whisper_model) {
            Ok(v) => o = v,
            Err(e) => log!("tiempos", "Sin tiempos del oído ({}); reparto por longitud.", cut(&e.to_string(), 150)),
        }
    }
    if truthy(Some(&o)) {
        ls = apretar(ctx, s, ls, &mut o)?;
    }
    let (mut pal, mut medidas) = (vec![], 0);
    for l in &ls {
        let mut ws = ortografia(arr(&o, &ps(&l.f)), &l.texto);
        if ws.is_empty() {
            let mut t: Vec<&str> = l.texto.split_whitespace().collect();
            if t.is_empty() {
                t = vec!["…"];
            }
            let k = l.d / t.len() as f64;
            ws = t.iter().enumerate().map(|(i, w)| (w.to_string(), k * i as f64, k * (i + 1) as f64)).collect();
        } else {
            medidas += 1;
        }
        pal.extend(ws.into_iter().map(|(w, a, b)| {
            json!({"w": w, "t0": round(l.t0 + a, 3), "t1": round(l.t0 + b, 3), "scene": l.escena, "line": l.n})
        }));
    }
    let hueco = pal.windows(2).filter(|w| w[0]["scene"] == w[1]["scene"]).map(|w| gf(&w[1], "t0") - gf(&w[0], "t1"));
    if let Some(h) = hueco.max_by(f64::total_cmp) {
        log!("tiempos", "Pausa más larga dentro de una escena: {h:.2} s");
    }
    let st = ctx.story()?;
    let r3 = |x| round(x, 3);
    let t = json!({
        "duration": r3(st.scenes.iter().map(|e| e.duration).sum()),
        "scenes": st.scenes.iter().map(|e| json!({"index": e.index, "start": e.start, "end": r3(e.start + e.duration)})).collect::<Vec<_>>(),
        "lines": ls.iter().map(|l| json!({"scene": l.escena, "line": l.n, "start": r3(l.t0), "end": r3(l.t0 + l.d), "text": l.texto}))
            .collect::<Vec<_>>(),
        "words": pal,
    });
    ctx.save("audio/timing.json", &t)?;
    log!("tiempos", "Tiempos: {} palabras ({medidas}/{} frases medidas por el oído).", pal.len(), ls.len());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn oye_bien() {
        assert_eq!(parecido("Tiene 3 casas", "tiene tres casas"), 1.0);
        assert!(parecido("La herencia tiene deudas", "la herencia") < 0.6);
        assert!(similitud("hola que tal", &["Hola, ¿qué tal?"]) > 0.99);
    }

    #[test]
    fn palabras_del_guion() {
        let ws = [json!({"w": "ola", "t0": 0.0, "t1": 0.4}), json!({"w": "mundo", "t0": 0.5, "t1": 1.0})];
        let r = ortografia(&ws, "Hola, mundo cruel");
        assert_eq!(r[0], ("Hola,".into(), 0.0, 0.4));
        assert_eq!(r[1].0, "mundo");
        assert_eq!(r[2], ("cruel".into(), 1.0, 1.3));
    }
}
