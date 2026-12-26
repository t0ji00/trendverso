//! Textos largos (instrucciones de los agentes) y tablas: viven en `textos/` y `datos/` y se incluyen al compilar.
use serde_json::Value;

/// Texto fijo de `textos/`.
#[macro_export]
macro_rules! tx {
    ($n:literal) => {
        include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/textos/", $n, ".txt"))
    };
    ($n:literal; $($a:expr),+ $(,)?) => {
        $crate::textos::fill(tx!($n), &[$(&($a).to_string()),+])
    };
}

/// Tabla o esquema de `datos/`.
#[macro_export]
macro_rules! dato {
    ($m:literal, $k:expr) => {{
        static D: std::sync::LazyLock<serde_json::Value> = std::sync::LazyLock::new(|| {
            serde_json::from_str(include_str!(concat!(env!("CARGO_MANIFEST_DIR"), "/datos/", $m, ".json"))).unwrap()
        });
        &D[$k]
    }};
}

/// Cambia cada hueco ‹n› por su valor, sin volver a mirar dentro de lo que ya puso.
pub fn fill(t: &str, a: &[&str]) -> String {
    let mut o = String::with_capacity(t.len() + a.iter().map(|x| x.len()).sum::<usize>());
    let mut rest = t;
    while let Some(i) = rest.find('‹') {
        o.push_str(&rest[..i]);
        let after = &rest[i + '‹'.len_utf8()..];
        match after.find('›').and_then(|j| Some((j, after[..j].parse::<usize>().ok()?))) {
            Some((j, n)) if n >= 1 && n <= a.len() => {
                o.push_str(a[n - 1]);
                rest = &after[j + '›'.len_utf8()..];
            }
            _ => {
                o.push('‹');
                rest = after;
            }
        }
    }
    o.push_str(rest);
    o
}

/// `str.format` de Python: {nombre} y llaves dobles.
pub fn format(t: &str, a: &[(&str, &str)]) -> String {
    let mut o = String::new();
    let mut it = t.char_indices().peekable();
    while let Some((i, c)) = it.next() {
        match c {
            '{' if t[i + 1..].starts_with('{') => {
                it.next();
                o.push('{');
            }
            '}' => {
                if t[i + 1..].starts_with('}') {
                    it.next();
                }
                o.push('}');
            }
            '{' => {
                let end = t[i..].find('}').map_or(t.len(), |e| i + e);
                let k = &t[i + 1..end];
                match a.iter().find(|x| x.0 == k) {
                    Some(x) => o.push_str(x.1),
                    None => o.push_str(&t[i..(end + 1).min(t.len())]),
                }
                while it.peek().is_some_and(|x| x.0 <= end) {
                    it.next();
                }
            }
            c => o.push(c),
        }
    }
    o
}

/// `json.dumps(v, ensure_ascii=False)`: mismos espacios que Python, para que los agentes lean lo mismo.
pub fn dumps(v: &Value) -> String {
    let mut o = String::new();
    put(v, &mut o, None, 0);
    o
}

pub fn dumps_in(v: &Value, indent: usize) -> String {
    let mut o = String::new();
    put(v, &mut o, Some(indent), 0);
    o
}

fn put(v: &Value, o: &mut String, ind: Option<usize>, lvl: usize) {
    let nl = |o: &mut String, l: usize| {
        if let Some(n) = ind {
            o.push('\n');
            o.push_str(&" ".repeat(n * l));
        }
    };
    let sep = if ind.is_some() { "," } else { ", " };
    match v {
        Value::Array(a) if !a.is_empty() => {
            o.push('[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 {
                    o.push_str(sep);
                }
                nl(o, lvl + 1);
                put(x, o, ind, lvl + 1);
            }
            nl(o, lvl);
            o.push(']');
        }
        Value::Object(m) if !m.is_empty() => {
            o.push('{');
            for (i, (k, x)) in m.iter().enumerate() {
                if i > 0 {
                    o.push_str(sep);
                }
                nl(o, lvl + 1);
                o.push_str(&Value::String(k.clone()).to_string());
                o.push_str(": ");
                put(x, o, ind, lvl + 1);
            }
            nl(o, lvl);
            o.push('}');
        }
        x => o.push_str(&x.to_string()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn huecos() {
        assert_eq!(fill("a ‹1› b ‹2› ‹x›", &["‹2›", "z"]), "a ‹2› b z ‹x›");
        assert_eq!(format("{{a}} {b} {c}", &[("b", "1")]), "{a} 1 {c}");
    }

    #[test]
    fn como_python() {
        assert_eq!(dumps(&json!({"a": [1, 2.0, "ñ"], "b": {}})), r#"{"a": [1, 2.0, "ñ"], "b": {}}"#);
        assert_eq!(dumps_in(&json!({"a": [1]}), 1), "{\n \"a\": [\n  1\n ]\n}");
    }
}
