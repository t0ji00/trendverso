//! Saber qué videos se están haciendo y arrancar procesos que siguen vivos al cerrar el que los lanzó.
use crate::config::*;
use crate::sv;
use crate::util::*;
use anyhow::Result;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};

/// Un video en producción, con este programa o con el anterior en Python.
pub const EN_PRODUCCION: &str = r"python.* -m trendverso|trendverso (--live|satisfactorio|construye|partes|sinvoz)";

pub fn yo() -> PathBuf {
    std::env::current_exe().unwrap_or("trendverso".into())
}

/// Procesos cuyo comando encaja (pgrep no se cuenta a sí mismo ni a quien lo llamó).
pub fn buscar(patron: &str) -> Vec<i32> {
    run(&mut args("pgrep", &sv!["-f", patron]), None, 15)
        .map(|o| o.text().split_whitespace().filter_map(|p| p.parse().ok()).collect())
        .unwrap_or_default()
}

/// Solo los programas de verdad, sin los `bash` y `caffeinate` que los envuelven.
pub fn videos() -> Vec<i32> {
    buscar(EN_PRODUCCION)
        .into_iter()
        .filter(|p| {
            let c = run(&mut args("ps", &sv!["-o", "comm=", "-p", p]), None, 10).map(|o| o.text()).unwrap_or_default();
            let c = fname(Path::new(c.trim())).to_lowercase();
            c.contains("python") || c.contains("trendverso")
        })
        .collect()
}

pub fn escucha(puerto: u16) -> bool {
    std::net::TcpStream::connect_timeout(&([127, 0, 0, 1], puerto).into(), std::time::Duration::from_millis(500)).is_ok()
}

/// Arranca un comando en su propio grupo, con la salida en un registro.
pub fn lanzar(c: &mut Command, registro: &Path) -> Result<Child> {
    use std::os::unix::process::CommandExt;
    if let Some(d) = registro.parent() {
        std::fs::create_dir_all(d)?;
    }
    let f = std::fs::OpenOptions::new().create(true).append(true).open(registro)?;
    // SAFETY: setsid no toca memoria del proceso padre
    unsafe {
        c.pre_exec(|| {
            libc::setsid();
            Ok(())
        });
    }
    Ok(c.current_dir(&*ROOT).stdin(Stdio::null()).stdout(f.try_clone()?).stderr(f).spawn()?)
}

/// Este mismo programa, sin dejar dormir la Mac mientras trabaja.
pub fn despierto(a: &[String]) -> Command {
    let yo = ps(&yo());
    match find_bin("caffeinate") {
        Some(c) => {
            let mut v = sv!["-dimsu", yo];
            v.extend_from_slice(a);
            args(&c, &v)
        }
        None => args(&yo, a),
    }
}

pub fn abrir_studio() {
    if !escucha(env_num("STUDIO_PORT", 8766)) {
        let _ = lanzar(&mut args(&ps(&yo()), &sv!["studio"]), &logs().join("studio.log"));
    }
}
