//! Trendverso: agentes que investigan, escriben, animan y publican videos.
mod adelanto;
mod animacion;
mod arreglos;
mod blender;
mod compases;
mod comunidad;
mod conexiones;
mod construye;
mod config;
mod crew;
mod cuentas;
mod dif;
mod duracion;
mod draw;
mod equipo;
mod estado;
mod flujo;
mod fuentes;
mod google;
mod guion;
mod herramientas;
mod http;
mod ia;
mod ideas;
mod imagenes;
mod instagram;
mod media;
mod medida;
mod meta;
mod modelos;
mod montaje;
mod partes;
mod procesos;
mod programar;
mod pronuncia;
mod publicar;
mod redes;
mod sat;
mod sat_musica;
mod sinvoz;
mod sonido;
mod studio;
mod tarjetas;
mod textos;
mod tiktok;
mod util;
mod video3d;
mod viral;
mod voz;
mod wav;
mod youtube;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let resto = a.get(1..).unwrap_or_default();
    std::process::exit(match a.first().map(String::as_str) {
        Some("viralidad") => salida(viral::main(resto)),
        Some("tarjeta") => salida(tarjetas::main(resto)),
        Some("programador") => salida(redes::main_programador()),
        Some("agendar") => salida(redes::main_agendar(resto)),
        Some("retirar") => salida(redes::main_retirar(resto)),
        Some("mover") => salida(redes::main_mover(resto)),
        Some("cambiar-programado") => salida(redes::main_cambiar_programado(resto)),
        Some("publicaciones") => salida(redes::main_ver()),
        Some("partes") => partes::main(),
        Some("adelanto") => salida(adelanto::main(resto)),
        Some("satisfactorio") => sat::main(),
        Some("construye") => construye::main(),
        Some("sinvoz") => sinvoz::main(),
        Some("ritmo") => salida(sinvoz::main_ritmo(resto)),
        Some("probar-obra") => salida(construye::main_probar()),
        Some("marca-builds") => salida(construye::main_marca(resto)),
        Some("mundo-largo") => salida(construye::main_largo(resto)),
        Some("partitura") => salida(sat::main_partitura(resto)),
        Some("probar-mundo") => salida(sat::main_probar()),
        Some("studio") => salida(studio::main(resto)),
        Some("conectar") => salida(conexiones::main(resto)),
        Some("frase") => salida(arreglos::main_frase(resto)),
        Some("cambiar") => salida(arreglos::main_cambiar(resto)),
        Some("parche") => salida(arreglos::main_parche(resto)),
        Some("mezclar") => salida(arreglos::main_mezclar(resto)),
        Some("rerender") => salida(arreglos::main_rerender(resto)),
        Some("veo") => salida(arreglos::main_veo(resto)),
        Some("eleven") => salida(herramientas::eleven(resto)),
        Some("flow") => salida(herramientas::flow()),
        Some("openverse") => salida(herramientas::openverse(resto)),
        Some("chat") => salida(herramientas::chat()),
        Some("reemplazar") => salida(herramientas::reemplazar(resto)),
        Some("ganadores") => salida(herramientas::ganadores()),
        _ => flujo::main(&a),
    });
}

fn salida(r: anyhow::Result<()>) -> i32 {
    match r {
        Ok(()) => 0,
        Err(e) => {
            eprintln!("{e:#}");
            1
        }
    }
}
