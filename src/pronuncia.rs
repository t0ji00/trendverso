//! Cómo se lee en voz alta: números, siglas, marcas y nombres propios (marca/pronunciacion.txt manda).
use crate::config::root;
use crate::util::*;
use crate::{dato, re};
use regex::Captures;
use serde_json::Value;

fn t(k: &str, i: usize) -> &'static str {
    let v = dato!("pronounce", k);
    let v = if v.is_array() { &v[i] } else { &v[i.to_string()] };
    v.as_str().unwrap_or("")
}

fn esta(k: &str, w: &str) -> bool {
    dato!("pronounce", k).as_array().is_some_and(|a| a.iter().any(|x| x == w))
}

fn small(n: u64) -> String {
    let n = n as usize;
    match n {
        0..30 => t("_U", n).into(),
        30..100 => t("_T", n / 10).to_string() + &if n % 10 > 0 { format!(" y {}", t("_U", n % 10)) } else { String::new() },
        100 => "cien".into(),
        _ => t("_H", n / 100).to_string() + &if n % 100 > 0 { format!(" {}", small(n as u64 % 100)) } else { String::new() },
    }
}

fn un(w: &str) -> String {
    match w.strip_suffix("uno") {
        _ if w == "veintiuno" => "veintiún".into(),
        Some(b) => format!("{b}un"),
        None => w.into(),
    }
}

pub fn number_words(n: u64) -> String {
    if n < 1000 {
        return small(n);
    }
    let (d, uno, varios) = if n < 1_000_000 { (1000, "mil", "mil") } else { (1_000_000, "un millón", "millones") };
    let (k, r) = (n / d, n % d);
    let head = if k == 1 { uno.to_string() } else { format!("{} {varios}", un(&number_words(k))) };
    if r > 0 { format!("{head} {}", number_words(r)) } else { head }
}

fn nw(s: &str) -> String {
    s.parse().map(number_words).unwrap_or(s.into())
}

/// "veintiuno días" → "veintiún días"; "veintiuno toneladas" → "veintiuna toneladas"
fn apocope(txt: &str) -> String {
    let antes = re!(r"(?i)(?:n[úu]mero|turno|puesto|nivel|lugar|el|la)\s+$");
    re!(r"\b((?:[Vv]eintiuno|[Uu]no))\s+([a-záéíóúñA-ZÁÉÍÓÚÑ]+)\b")
        .replace_all(txt, |m: &Captures| {
            let (num, nxt) = (&m[1], &m[2]);
            let w = nxt.to_lowercase();
            if antes.is_match(&txt[..m.get(0).unwrap().start()]) || esta("_NO_SUST", &w) {
                return m[0].to_string();
            }
            let fem = esta("_FEM", &w)
                || (["a", "as", "ción", "ciones", "dad", "dades"].iter().any(|s| w.ends_with(s)) && !esta("_MASC_A", &w));
            let raiz = &num[..num.len() - 1];
            let mut base = if fem {
                format!("{raiz}a")
            } else if num.to_lowercase() == "veintiuno" {
                "veintiún".into()
            } else {
                raiz.into()
            };
            if num.starts_with(char::is_uppercase) {
                base = base[..1].to_uppercase() + &base[1..];
            }
            format!("{base} {nxt}")
        })
        .into_owned()
}

fn propias() -> Vec<(String, String)> {
    read_lossy(&root("marca/pronunciacion.txt"))
        .unwrap_or_default()
        .lines()
        .filter(|l| !l.trim().starts_with('#'))
        .filter_map(|l| l.split_once('='))
        .map(|(a, b)| (a.trim().to_string(), b.trim().to_string()))
        .collect()
}

fn letra(c: Option<char>) -> bool {
    c.is_some_and(|c| c.is_alphanumeric() || c == '_')
}

/// Cambia `a` por `b` solo cuando es palabra entera.
pub fn palabra(txt: &str, a: &str, b: &str) -> String {
    let mut o = String::with_capacity(txt.len());
    let mut i = 0;
    while let Some(p) = txt[i..].find(a).filter(|_| !a.is_empty()) {
        let (s, e) = (i + p, i + p + a.len());
        if letra(txt[..s].chars().next_back()) || letra(txt[e..].chars().next()) {
            let paso = a.chars().next().unwrap().len_utf8();
            o.push_str(&txt[i..s + paso]);
            i = s + paso;
        } else {
            o.push_str(&txt[i..s]);
            o.push_str(b);
            i = e;
        }
    }
    o + &txt[i..]
}

fn base(txt: &str, custom: &[(String, String)]) -> String {
    let ord = |s: &str| s.parse().ok().map(|n| t("ORD", n)).filter(|x| !x.is_empty()).map_or(s.to_string(), String::from);
    let mut x = re!(r"(?:US)?\$\s?(\d[\d.,]*)(\s?(?:millones|mil))?")
        .replace_all(txt, |m: &Captures| {
            let u = m.get(2).map_or("", |u| u.as_str());
            format!("{}{u}{} dólares", &m[1], if u.contains("millones") { " de" } else { "" })
        })
        .into_owned();
    let mut sub = |r: &regex::Regex, f: &dyn Fn(&Captures) -> String| x = r.replace_all(&x, |m: &Captures| f(m)).into_owned();
    sub(re!(r"\b(\d{1,2}):(\d{2})\b"), &|m| {
        nw(&m[1]) + &if &m[2] == "00" { " en punto".into() } else { format!(" y {}", nw(&m[2])) }
    });
    sub(re!(r"\b(\d{1,2})[ºo°]\b"), &|m| ord(&m[1]));
    sub(re!(r"\b(\d{1,2})[ªa]\b"), &|m| {
        let mut o = ord(&m[1]);
        o.pop();
        o + "a"
    });
    sub(re!(r"\b(?:los )?(?:19)?([2-9]0)s\b"), &|m| format!("los {}", nw(&m[1])));
    sub(re!(r"[+#]"), &|m| if &m[0] == "+" { " más ".into() } else { " número ".into() });
    sub(re!(r"\b\d{1,3}(?:[.,]\d{3})+\b"), &|m| m[0].replace(['.', ','], ""));
    sub(re!(r"\b(\d+(?:[.,]\d+)?)\s?M\b"), &|m| format!("{} millones", &m[1]));
    sub(re!(r"\b(\d+)[.,]5 millones"), &|m| format!("{} millones y medio", nw(&m[1])));
    sub(re!(r"\b(\d+)[.,](\d+)\b"), &|m| format!("{} coma {}", nw(&m[1]), nw(&m[2])));
    sub(re!(r"\b\d+\b"), &|m| if m[0].chars().count() <= 12 { nw(&m[0]) } else { m[0].into() });
    x = apocope(&x);

    // primero las frases largas ("Star Wars"); lo ya cambiado se guarda aparte para no cambiarlo dos veces
    let mut words: Vec<(String, String)> =
        dato!("pronounce", "DEFAULT").as_object().unwrap().iter().map(|(k, v)| (k.clone(), vs(v))).collect();
    for (a, b) in custom {
        match words.iter_mut().find(|w| w.0 == *a) {
            Some(w) => w.1 = b.clone(),
            None => words.push((a.clone(), b.clone())),
        }
    }
    words.sort_by_key(|w| std::cmp::Reverse(w.0.chars().count()));
    for (i, (a, _)) in words.iter().enumerate() {
        let marca = format!("QQDIC{i}QQ");
        x = if re!(r"^[\w-]+(?: [\w-]+)*$").is_match(a) { palabra(&x, a, &marca) } else { x.replace(a.as_str(), &marca) };
    }
    x = re!(r"QQDIC(\d+)QQ").replace_all(&x, |m: &Captures| words[m[1].parse::<usize>().unwrap()].1.clone()).into_owned();

    let siglas: Vec<(usize, usize)> = re!(r"[A-ZÑ]+")
        .find_iter(&x)
        .filter(|m| (2..=5).contains(&m.as_str().chars().count()))
        .filter(|m| !letra(x[..m.start()].chars().next_back()) && !letra(x[m.end()..].chars().next()))
        .map(|m| (m.start(), m.end()))
        .collect();
    for (s, e) in siglas.into_iter().rev() {
        let w = &x[s..e];
        let n = if let Some(v) = dato!("pronounce", "_SPELL_SPECIAL").get(w).and_then(Value::as_str) {
            v.to_string()
        } else if esta("WORD_ACRONYMS", w) {
            w.chars().take(1).chain(w.chars().skip(1).flat_map(char::to_lowercase)).collect()
        } else {
            w.chars().map(|c| gs(dato!("pronounce", "_LETTERS"), &c.to_string())).collect::<Vec<_>>().join(" ")
        };
        x.replace_range(s..e, &n);
    }
    let x = x.replace('…', ", ").replace("...", ", ");
    x.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// Texto listo para la voz. Lo marcado [[en:…]] se deja como está para que la voz clonada lo diga en inglés.
pub fn spoken(txt: &str) -> String {
    let custom = propias();
    let mut keep = vec![];
    let x = re!(r"\[\[en:.*?\]\]").replace_all(txt, |m: &Captures| {
        if let Some(c) = custom.iter().rev().find(|c| c.0 == m[0]) {
            return format!(" {} ", c.1);
        }
        keep.push(m[0].to_string());
        format!(" QQEN{}QQ ", keep.len() - 1)
    });
    let x = base(&x, &custom);
    let x = re!(r"\s*QQEN(\d+)QQ\s*").replace_all(&x, |m: &Captures| format!(" {} ", keep[m[1].parse::<usize>().unwrap()]));
    let x = re!(r"\s{2,}").replace_all(&x, " ");
    re!(r"\s+([,.;:?!])").replace_all(x.trim(), "$1").into_owned()
}

pub fn sin_marcas(t: &str) -> String {
    re!(r"\[\[en:(.*?)\]\]").replace_all(t, "$1").into_owned()
}

/// Marcas de actuación del guion y cómo se le piden a Eleven v4.
const TONOS: [(&str, &str); 8] = [
    ("susurro", "whispering"),
    ("fuerte", "strong, serious voice"),
    ("curioso", "curious, intrigued voice"),
    ("animado", "excited, brighter voice"),
    ("serio", "low, serious voice"),
    ("calido", "warm, conversational voice"),
    ("alarma", "voice rising, alarmed"),
    ("broma", "amused voice"),
];

pub fn sin_tonos(t: &str) -> String {
    let t = re!(r"\{[^{}]*\}|\*").replace_all(t, " ");
    let t = re!(r"\s{2,}").replace_all(&t, " ");
    re!(r"\s+([,.;:?!])").replace_all(t.trim(), "$1").into_owned()
}

/// "{susurro} ¿Aceptas?" → "[whispering] ¿Aceptas?"; "*cinco* años" → "CINCO años". Lo desconocido se quita.
pub fn con_tonos(t: &str) -> String {
    let (mut o, mut i) = (vec![], 0);
    let limpio = |x: &str| sin_marcas(&spoken(x));
    for m in re!(r"\{([^{}]*)\}|\*([^*]+)\*").captures_iter(t) {
        let g = m.get(0).unwrap();
        o.push(limpio(&t[i..g.start()]));
        if let Some(p) = m.get(2) {
            o.push(limpio(p.as_str()).to_uppercase());
        } else if let Some(x) = TONOS.iter().find(|x| x.0 == m[1].trim().to_lowercase()) {
            o.push(format!("[{}]", x.1));
        }
        i = g.end();
    }
    o.push(limpio(&t[i..]));
    let o = o.into_iter().filter(|x| !x.trim().is_empty()).collect::<Vec<_>>().join(" ").replace('*', "");
    re!(r"\s+([,.;:?!])").replace_all(o.trim(), "$1").into_owned()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tonos() {
        let t = "{serio} Pagas *cinco* años. {susurro} ¿Aceptas? {raro} Con [[en:Spider-Man]], no.";
        assert_eq!(con_tonos(t), "[low, serious voice] Pagas CINCO años. [whispering] ¿Aceptas? Con Spider-Man, no.");
        assert_eq!(sin_tonos(t), "Pagas cinco años. ¿Aceptas? Con [[en:Spider-Man]], no.");
        let mut l = crate::modelos::Line { speaker: String::new(), text: "Hola".into(), say: "Hola, tú".into(), tono: "{susurro} Hola, *tú*".into() };
        assert_eq!(l.actuada(), "{susurro} Hola, *tú*");
        l.say = "Otra cosa".into();
        assert_eq!(l.actuada(), "Otra cosa");
    }

    #[test]
    fn numeros() {
        assert_eq!(number_words(21_000), "veintiún mil");
        assert_eq!(number_words(1_231_501), "un millón doscientos treinta y un mil quinientos uno");
        assert_eq!(base("Pasaron 21 días y 21 toneladas", &[]), "Pasaron veintiún días y veintiuna toneladas");
        assert_eq!(base("US$2.5 millones a las 3:00", &[]), "dos millones y medio de dólares a las tres en punto");
        assert_eq!(base("La NASA y la NBA en 1.500 km", &[]), "La Nasa y la ene be a en mil quinientos kilómetros");
    }

    #[test]
    fn enteras() {
        assert_eq!(palabra("fan fanático fan", "fan", "x"), "x fanático x");
    }
}
