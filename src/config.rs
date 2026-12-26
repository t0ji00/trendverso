//! Ajustes de Trendverso: se leen del .env y de variables de entorno.
use crate::util::*;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

/// Carpeta del proyecto (TV_ROOT o la primera carpeta de arriba que tenga el Studio).
pub static ROOT: LazyLock<PathBuf> = LazyLock::new(|| {
    if let Some(r) = std::env::var_os("TV_ROOT").filter(|r| !r.is_empty()) {
        return resolve(Path::new(&r));
    }
    let exe = std::env::current_exe().map(|e| resolve(&e)).unwrap_or_default();
    let cwd = std::env::current_dir().unwrap_or_default();
    exe.ancestors()
        .skip(1)
        .chain(cwd.ancestors())
        .find(|d| d.join("studio/web").is_dir() && d.join("marca").is_dir())
        .map_or(cwd.clone(), Path::to_path_buf)
});

pub fn root(p: &str) -> PathBuf {
    ROOT.join(p)
}

pub fn logs() -> PathBuf {
    root("logs")
}

pub fn env(k: &str) -> String {
    std::env::var(k).unwrap_or_default().trim().to_string()
}

pub fn env_or(k: &str, d: &str) -> String {
    let v = env(k);
    if v.is_empty() { d.into() } else { v }
}

pub fn env_num<T: std::str::FromStr>(k: &str, d: T) -> T {
    env(k).parse().unwrap_or(d)
}

/// 1, si, sí…
pub fn env_si(k: &str) -> bool {
    matches!(env(k).to_lowercase().as_str(), "1" | "si" | "sí" | "true" | "yes" | "on")
}

pub fn set_env(k: &str, v: &str) {
    std::env::set_var(k, v);
}

/// Carga un archivo .env sin pisar lo que ya venga del entorno.
pub fn load_dotenv(p: &Path) {
    for (k, v) in parse_env_text(&read_lossy(p).unwrap_or_default()) {
        if std::env::var_os(&k).is_none() {
            std::env::set_var(k, v);
        }
    }
}

pub fn find_bin(name: &str) -> Option<String> {
    let home = std::env::var("HOME").unwrap_or_default();
    let extra = [format!("{home}/.local/bin"), format!("{home}/.antigravity/bin"), "/opt/homebrew/bin".into(), "/usr/local/bin".into()];
    let path = std::env::var("PATH").unwrap_or_default();
    path.split(':')
        .map(String::from)
        .chain(extra)
        .filter(|d| !d.is_empty())
        .map(|d| Path::new(&d).join(name))
        .find(|p| {
            use std::os::unix::fs::PermissionsExt;
            std::fs::metadata(p).is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
        })
        .map(|p| ps(&p))
}

/// Python con las librerías de voz (faster-whisper, chatterbox, yt-dlp).
pub fn py_voz() -> PathBuf {
    root(".venv-voz/bin/python")
}

#[derive(Clone, Debug)]
pub struct Settings {
    pub mode: String,
    pub output_dir: PathBuf,
    pub language: String,
    pub trend_geos: Vec<String>,
    pub youtube_api_key: String,
    pub llm_backend: String,
    pub claude_code_model: String,
    pub claude_code_timeout: u64,
    pub claude_model: String,
    pub target_seconds: i64,
    pub video_format: String,
    pub image_provider: String,
    pub pollinations_model: String,
    pub pollinations_token: String,
    pub openai_image_model: String,
    pub video_width: u32,
    pub video_height: u32,
    pub animator: String,
    pub single_voice: bool,
    pub voice_provider: String,
    pub narrator_voice: String,
    pub elevenlabs_model: String,
    pub elevenlabs_narrator_voice_id: String,
    pub voice_sample: String,
    pub chatterbox_exaggeration: f64,
    pub chatterbox_cfg: f64,
    pub platforms: Vec<String>,
    pub publish_dry_run: bool,
    pub model_scout: String,
    pub model_editor: String,
    pub model_writer: String,
    pub model_verify: String,
    pub model_pronounce: String,
    pub model_art: String,
    pub model_director: String,
    pub model_review: String,
    pub scene_pause: f64,
    pub line_pause: f64,
    pub whisper_model: String,
    pub ear_min_score: f64,
}

fn list(k: &str, d: &str) -> Vec<String> {
    env_or(k, d).split(',').map(|x| x.trim().to_string()).filter(|x| !x.is_empty()).collect()
}

pub const LONG_MINUTES: (i64, i64) = (5, 10);

impl Settings {
    pub fn is_mock(&self) -> bool {
        self.mode == "mock"
    }

    pub fn load() -> Self {
        load_dotenv(&root(".env"));
        let low = |k: &str, d: &str| env_or(k, d).to_lowercase();
        Settings {
            mode: low("TRENDVERSO_MODE", "mock"),
            output_dir: match env("OUTPUT_DIR").as_str() {
                "" => root("output"),
                o => ROOT.join(o),
            },
            language: env_or("CONTENT_LANGUAGE", "es"),
            trend_geos: list("TREND_GEOS", "DO,US,MX"),
            youtube_api_key: env("YOUTUBE_API_KEY"),
            llm_backend: low("LLM_BACKEND", "auto"),
            claude_code_model: env_or("CLAUDE_CODE_MODEL", "opus"),
            claude_code_timeout: env_num("CLAUDE_CODE_TIMEOUT", 600),
            claude_model: env_or("CLAUDE_MODEL", "claude-opus-5-5"),
            target_seconds: env_num("TARGET_SECONDS", 66).min(70),
            video_format: low("VIDEO_FORMAT", "auto"),
            image_provider: low("IMAGE_PROVIDER", "pollinations"),
            pollinations_model: env_or("POLLINATIONS_MODEL", "flux"),
            pollinations_token: env("POLLINATIONS_TOKEN"),
            openai_image_model: env_or("OPENAI_IMAGE_MODEL", "gpt-image-1"),
            video_width: 1080,
            video_height: 1920,
            animator: low("ANIMATOR", "auto"),
            single_voice: matches!(low("SINGLE_VOICE", "true").as_str(), "1" | "true" | "si" | "sí" | "yes"),
            voice_provider: low("VOICE_PROVIDER", "edge"),
            narrator_voice: env_or("NARRATOR_VOICE", "es-DO-EmilioNeural"),
            elevenlabs_model: env_or("ELEVENLABS_MODEL", "eleven_multilingual_v2"),
            elevenlabs_narrator_voice_id: env("ELEVENLABS_NARRATOR_VOICE_ID"),
            voice_sample: env_or("VOICE_SAMPLE", &ps(&root("marca/mi_voz.wav"))),
            chatterbox_exaggeration: env_num("CHATTERBOX_EXAGGERATION", 0.5),
            chatterbox_cfg: env_num("CHATTERBOX_CFG", 0.5),
            platforms: list("PUBLISH_PLATFORMS", "youtube,tiktok,instagram,facebook"),
            publish_dry_run: env("PUBLISH_DRY_RUN").is_empty() || env_si("PUBLISH_DRY_RUN"),
            model_scout: env_or("MODEL_SCOUT", "haiku"),
            model_editor: env_or("MODEL_EDITOR", "sonnet"),
            model_writer: env_or("MODEL_WRITER", "sonnet"),
            model_verify: env_or("MODEL_VERIFY", "haiku"),
            model_pronounce: env_or("MODEL_PRONOUNCE", "haiku"),
            model_art: env_or("MODEL_ART", "haiku"),
            model_director: env_or("MODEL_DIRECTOR", "sonnet"),
            model_review: env_or("MODEL_REVIEW", "haiku"),
            scene_pause: env_num("SCENE_PAUSE", 0.6),
            line_pause: env_num("LINE_PAUSE", 0.22),
            whisper_model: env_or("WHISPER_MODEL", "small"),
            ear_min_score: env_num("EAR_MIN_SCORE", 0.8),
        }
    }
}

// --- Registro ----------------------------------------------------------------

/// Una línea con hora y agente, igual que siempre: el Studio lee estos textos para saber por dónde va un video.
pub fn registro(quien: &str, m: std::fmt::Arguments) {
    use std::io::Write;
    let l = format!("{} {:<26} {}\n", chrono::Local::now().format("%H:%M:%S"), if quien.is_empty() { "trendverso".into() } else { format!("trendverso.{quien}") }, m);
    let _ = std::io::stderr().lock().write_all(l.as_bytes());
}

#[macro_export]
macro_rules! log {
    ($q:expr, $($a:tt)*) => { $crate::config::registro($q, format_args!($($a)*)) };
}
