//! Marcas y sus cuentas: cada marca publica solo en las suyas (studio/cuentas.json y credentials/).
use crate::config::*;
use crate::util::*;
use crate::{dato, meta};
use anyhow::{Result, bail};
use serde_json::{Map, Value, json};
use std::path::{Path, PathBuf};

/// (red, clave del usuario en cuentas.json)
pub const REDES: [(&str, &str); 4] =
    [("youtube", "youtube_usuario"), ("facebook", "facebook"), ("instagram", "instagram"), ("tiktok", "tiktok")];

pub fn archivo() -> PathBuf {
    root("studio/cuentas.json")
}

/// Todas las marcas del archivo, también las ocultas. Quien reescribe `cuentas.json` parte de aquí para no borrar ninguna.
pub fn todas() -> Map<String, Value> {
    match read_json(&archivo()) {
        Some(Value::Object(m)) => m,
        _ => Map::new(),
    }
}

/// Las marcas en uso. Una con `"oculta": true` no sale en el Studio ni publica, pero sus datos se quedan guardados.
pub fn cuentas() -> Map<String, Value> {
    visibles(todas())
}

fn visibles(mut m: Map<String, Value>) -> Map<String, Value> {
    m.retain(|_, c| !gb(c, "oculta"));
    m
}

/// Valor del .env (siempre el de ahora, aunque el Studio lleve días abierto) o del entorno.
pub fn valor(k: &str) -> String {
    parse_env_text(&read_lossy(&root(".env")).unwrap_or_default())
        .into_iter()
        .rev()
        .find(|x| x.0 == k)
        .map_or_else(|| env(k), |x| x.1)
}

fn meta_file() -> PathBuf {
    root("credentials/meta_cuentas.json")
}

pub fn meta_guardada() -> Value {
    read_json(&meta_file()).unwrap_or(json!({}))
}

pub fn marca_de_run(d: &Path) -> String {
    let leer = |n: &str| read_lossy(&d.join(n)).map(|t| t.trim().to_lowercase());
    let todas = cuentas();
    let por = dato!("cuentas", "MARCA_POR_ORIGEN");
    let vale = |v: &String| todas.contains_key(v) || por.as_object().unwrap().values().any(|x| x == v.as_str());
    leer("marca.txt").filter(vale).or_else(|| leer("plataforma.txt").map(|p| gsd(por, &p, &p)).filter(vale)).unwrap_or_default()
}

/// Marca de un trabajo; los de antes de tener varias marcas no la llevan.
pub fn marca_de(x: &Value, red: &str) -> String {
    let red = if red.is_empty() { gs(x, "platform") } else { red.into() };
    gsd(x, "marca", &gs(dato!("cuentas", "MARCA_LEGADO"), &red))
}

/// Archivo de acceso de YouTube de una marca.
pub fn token_youtube(marca: &str) -> Option<PathBuf> {
    let c = root("credentials");
    let ops = if marca == "marvel" || marca.is_empty() {
        let otro = valor("YOUTUBE_TOKEN_FILE");
        let mut v = if otro.is_empty() { vec![] } else { vec![ROOT.join(otro)] };
        v.extend([c.join("youtube_token_live.json"), c.join("youtube_token.json")]);
        v
    } else {
        vec![c.join(format!("youtube_token_{marca}.json"))]
    };
    ops.into_iter().find(|p| p.is_file())
}

/// Página, clave e Instagram de una marca.
pub fn creds_meta(marca: &str, platform: &str) -> Result<(String, String, String)> {
    let red = if platform == "instagram" { "instagram" } else { "facebook" };
    let todas = meta_guardada();
    let c = &todas[red][marca];
    if gb(c, "token") && gb(c, "page_id") {
        return Ok((gs(c, "page_id"), gs(c, "token"), gs(c, "ig_id")));
    }
    if matches!((red, marca), ("facebook", "finanzas") | ("instagram", "marvel")) {
        let (p, t, ig) = (valor("META_PAGE_ID"), valor("META_PAGE_ACCESS_TOKEN"), valor("INSTAGRAM_USER_ID"));
        if !p.is_empty() && !t.is_empty() && (red == "facebook" || !ig.is_empty()) {
            return Ok((p, t, ig));
        }
    }
    bail!("{} de {marca} no está conectado todavía.", if red == "instagram" { "Instagram" } else { "Facebook" })
}

pub fn conectada(marca: &str, red: &str) -> bool {
    match red {
        "tiktok" => cuentas().get(marca).is_some_and(|c| gb(c, "tiktok")) && !valor("BUFFER_API_KEY").is_empty(),
        "youtube" => marca == "marvel" || token_youtube(marca).is_some(),
        _ => creds_meta(marca, red).is_ok(),
    }
}

/// Busca en Meta las páginas de cada marca y guarda sus claves. Devuelve qué quedó conectado y qué falta.
pub fn conectar_meta_cuentas(token: &str) -> Result<Vec<String>> {
    let r = meta::get("me/accounts", token, &[("limit", "100"), ("fields", "id,name,username,access_token,instagram_business_account{id,username}")])?;
    let datos = arr(&r, "data");
    let es = |p: &Value, k: &str, u: &str| gs(p, k).to_lowercase() == u;
    let mut out = json!({"facebook": {}, "instagram": {}});
    let antes = meta_guardada();
    for red in ["facebook", "instagram"] {
        if antes[red].is_object() {
            out[red] = antes[red].clone();
        }
    }
    let mut lineas = vec![];
    for (marca, c) in cuentas() {
        let fb = gs(&c, "facebook").to_lowercase();
        if !fb.is_empty() {
            match datos.iter().find(|p| es(p, "username", &fb)).or_else(|| datos.iter().find(|p| es(p, "name", &fb))) {
                Some(p) => {
                    out["facebook"][&marca] = json!({"page_id": p["id"], "nombre": p["name"], "token": p["access_token"]});
                    lineas.push(format!("Facebook  {marca}: CONECTADA ({})", gs(p, "name")));
                }
                None => lineas.push(format!("Facebook  {marca}: FALTA autorizar la página {}", gs(&c, "facebook"))),
            }
        }
        let ig = gs(&c, "instagram").to_lowercase();
        if !ig.is_empty() {
            match datos.iter().find(|p| es(&p["instagram_business_account"], "username", &ig)) {
                Some(p) => {
                    out["instagram"][&marca] =
                        json!({"page_id": p["id"], "token": p["access_token"], "ig_id": p["instagram_business_account"]["id"]});
                    lineas.push(format!("Instagram {marca}: CONECTADO (por la página {})", gs(p, "name")));
                }
                None => lineas.push(format!("Instagram {marca}: FALTA vincular @{} a su página", gs(&c, "instagram"))),
            }
        }
    }
    if gb(&out, "facebook") || gb(&out, "instagram") {
        write_secret(&meta_file(), serde_json::to_string_pretty(&out)?.as_bytes())?;
    }
    Ok(lineas)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn una_marca_oculta_no_se_ve() {
        let m = json!({"a": {"nombre": "A"}, "b": {"nombre": "B", "oculta": true}});
        let v = visibles(m.as_object().unwrap().clone());
        assert_eq!(v.keys().collect::<Vec<_>>(), ["a"]);
    }

    #[test]
    fn las_construcciones_salen_con_las_canicas() {
        let t = tempfile::tempdir().unwrap();
        std::fs::write(t.path().join("plataforma.txt"), "construcciones\n").unwrap();
        std::fs::write(t.path().join("marca.txt"), "satisfactorio\n").unwrap();
        assert_eq!(marca_de_run(t.path()), "satisfactorio");
        std::fs::remove_file(t.path().join("marca.txt")).unwrap();
        assert_eq!(marca_de_run(t.path()), "satisfactorio");
        assert_eq!(crate::redes::redes_de(&crate::redes::origen(t.path())), crate::redes::redes_de("satisfactorio"));
        std::fs::write(t.path().join("solo_red.txt"), "youtube\n").unwrap();
        assert!(crate::redes::permitida(t.path(), "youtube") && !crate::redes::permitida(t.path(), "tiktok"));
    }
}
