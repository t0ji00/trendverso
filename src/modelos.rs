//! Datos que pasan de un agente a otro.
use crate::util::*;
use anyhow::Result;
use serde::{Deserialize, Deserializer, Serialize, de::DeserializeOwned};
use serde_json::Value;
use std::path::{Path, PathBuf};

/// null cuenta como vacío
fn n<'de, D: Deserializer<'de>, T: DeserializeOwned + Default>(d: D) -> Result<T, D::Error> {
    Ok(Option::<T>::deserialize(d)?.unwrap_or_default())
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Trend {
    #[serde(deserialize_with = "n")]
    pub title: String,
    #[serde(deserialize_with = "n")]
    pub source: String,
    #[serde(deserialize_with = "n")]
    pub url: String,
    #[serde(deserialize_with = "n")]
    pub region: String,
    #[serde(deserialize_with = "n")]
    pub score: f64,
    #[serde(deserialize_with = "n")]
    pub summary: String,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Pick {
    pub trend: Trend,
    #[serde(deserialize_with = "n")]
    pub angle: String,
    #[serde(deserialize_with = "n")]
    pub why_it_works: String,
    #[serde(deserialize_with = "n")]
    pub audience: String,
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Character {
    pub name: String,
    pub description: String,
    pub voice_style: String,
    #[serde(deserialize_with = "n")]
    pub voice_id: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Line {
    pub speaker: String,
    pub text: String,
    #[serde(default, deserialize_with = "n")]
    pub say: String,
    /// La misma frase de `say` con marcas de actuación: {susurro}, {fuerte}, *palabra*…
    #[serde(default, deserialize_with = "n", skip_serializing_if = "String::is_empty")]
    pub tono: String,
}

impl Line {
    /// La frase con sus marcas; si la frase cambió después de marcarla, va sin marcas.
    pub fn actuada(&self) -> &str {
        if self.marcada() { &self.tono } else { self.voz() }
    }

    /// ¿Las marcas corresponden a la frase de ahora?
    pub fn marcada(&self) -> bool {
        let igual = |a: &str, b: &str| {
            let f = |t: &str| t.to_lowercase().chars().filter(|c| c.is_alphanumeric()).collect::<String>();
            f(a) == f(b)
        };
        !self.tono.is_empty() && igual(&crate::pronuncia::sin_tonos(&self.tono), self.voz())
    }


    /// Lo que se lee en voz alta
    pub fn voz(&self) -> &str {
        if self.say.is_empty() { &self.text } else { &self.say }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Scene {
    pub index: i64,
    pub visual_prompt: String,
    pub lines: Vec<Line>,
    #[serde(default, deserialize_with = "n")]
    pub on_screen_text: String,
    #[serde(default, deserialize_with = "n")]
    pub beat: String,
    #[serde(default, deserialize_with = "n")]
    pub chapter: String,
    #[serde(default, deserialize_with = "n")]
    pub step: String,
    #[serde(default, deserialize_with = "n")]
    pub keyword: String,
    #[serde(default, deserialize_with = "n")]
    pub image_path: String,
    #[serde(default, deserialize_with = "n")]
    pub audio_path: String,
    #[serde(default, deserialize_with = "n")]
    pub duration: f64,
    #[serde(default, deserialize_with = "n")]
    pub start: f64,
}

fn historia() -> String {
    "historia".into()
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Story {
    pub title: String,
    pub hook: String,
    pub synopsis: String,
    pub art_style: String,
    pub characters: Vec<Character>,
    pub scenes: Vec<Scene>,
    pub caption: String,
    pub hashtags: Vec<String>,
    #[serde(default, deserialize_with = "n")]
    pub source_trend: String,
    #[serde(default = "historia")]
    pub format: String,
    #[serde(default, deserialize_with = "n")]
    pub hook_type: String,
    #[serde(default, deserialize_with = "n")]
    pub promise: String,
    #[serde(default, deserialize_with = "n")]
    pub recap: String,
    #[serde(default, deserialize_with = "n")]
    pub topic: String,
}

impl Story {
    pub fn from_value(v: &Value) -> Result<Story> {
        Ok(Story::deserialize(v)?)
    }
    pub fn largo(&self) -> bool {
        self.format == "largo"
    }
}

#[derive(Clone, Debug, Serialize)]
pub struct Published {
    pub platform: String,
    pub ok: bool,
    pub dry_run: bool,
    pub url: String,
    pub detail: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Review {
    pub approved: bool,
    pub quality_score: i64,
    pub summary: String,
    pub issues: Vec<Value>,
    pub checks: Value,
}

/// Lo que lleva un video mientras se hace.
#[derive(Default)]
pub struct Ctx {
    pub dir: PathBuf,
    pub trends: Vec<Trend>,
    pub pick: Option<Pick>,
    pub story: Option<Story>,
    pub video: Option<PathBuf>,
    pub published: Vec<Published>,
    pub review: Option<Review>,
}

impl Ctx {
    pub fn new(dir: &Path) -> Self {
        Ctx { dir: dir.to_path_buf(), ..Default::default() }
    }
    pub fn save<T: Serialize>(&self, name: &str, v: &T) -> Result<()> {
        write_atomic(&self.dir.join(name), serde_json::to_string_pretty(v)?.as_bytes())
    }
    pub fn json(&self, name: &str) -> Option<Value> {
        read_json(&self.dir.join(name))
    }
    pub fn story(&self) -> Result<&Story> {
        self.story.as_ref().ok_or_else(|| anyhow::anyhow!("No hay historia."))
    }
    pub fn save_story(&self) -> Result<()> {
        self.save("story.json", self.story()?)
    }
    pub fn resumen(&self) -> &str {
        self.pick.as_ref().map_or("", |p| &p.trend.summary)
    }
    pub fn nombre(&self) -> String {
        fname(&self.dir)
    }
    /// Red del video (plataforma.txt)
    pub fn red(&self) -> String {
        red_de(&self.dir)
    }
}

pub fn red_de(dir: &Path) -> String {
    read_lossy(&dir.join("plataforma.txt")).unwrap_or_default().trim().to_string()
}
