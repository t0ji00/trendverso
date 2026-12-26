"""Hace un video satisfactorio para My Marble World (canal en inglés, sin voz): UN SOLO escenario que se va extendiendo con la música.

Música: las canciones propias de musica/satisfactorio/ (Flow Music) y, de reserva, obras clásicas con nuestro sintetizador. Ninguna se repite.
Imagen: cada video estrena un mundo que inventa un agente (creador.py), en un lugar que nunca se ha usado: un solo sitio, sin cortes, que crece en siete etapas
y al final se ve entero (el autor, 24 dic 2026). Además salen clips cortos para YouTube.

Uso (lo llama la cola): python -m trendverso.satisfactorio   con TV_NICHO_FILE=archivo del tema «[SATISFACTORIO] TEMA FIJO: Canon in D.»
Lo que ya está dibujado se guarda, así que si se corta sigue donde iba.
Pruebas: TV_SAT_PRUEBA=1 lo hace pequeño y no lo agenda.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent.parent
log = logging.getLogger("trendverso.satisfactorio")

TAGS = ["satisfying", "oddlysatisfying", "marblerun", "asmr", "animation"]
CLIPS = 3   # clips cortos por video, solo para YouTube


def tema() -> str:
    f = os.getenv("TV_NICHO_FILE", "")
    p = Path(f) if Path(f).is_absolute() else ROOT / f
    return p.read_text(encoding="utf-8", errors="ignore") if f and p.is_file() else ""


def avisar(txt: str) -> None:
    log.warning(txt)
    try:
        subprocess.run(["osascript", "-e", f'display notification "{txt[:180]}" with title "My Marble World"'], capture_output=True, timeout=5)
    except Exception:
        pass


def apartar(motivo: str) -> int:
    """No se hace el video: el tema queda en pausados y la cola sigue con el siguiente."""
    f = os.getenv("TV_NICHO_FILE", ""); p = Path(f) if Path(f).is_absolute() else ROOT / f
    if f and p.is_file():
        d = ROOT / "logs" / "temas" / "pausados"; d.mkdir(parents=True, exist_ok=True); shutil.copy(p, d / p.name)
    avisar(motivo)
    return 0


def carpeta(nombre: str, titulo: str, texto: str, redes: dict[str, str], extra: dict) -> Path:
    out = ROOT / "output" / f"{datetime.now():%Y%m%d-%H%M%S}-{nombre}"
    out.mkdir(parents=True)
    (out / "plataforma.txt").write_text("satisfactorio\n", encoding="utf-8")
    (out / "marca.txt").write_text("satisfactorio\n", encoding="utf-8")
    (out / "story.json").write_text(json.dumps({"title": titulo, "caption": texto, "hashtags": TAGS, "scenes": []}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "descripciones.json").write_text(json.dumps({"youtube_titulo": f"{titulo} #satisfying"[:100], **redes}, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, d in extra.items(): (out / n).write_text(d if isinstance(d, str) else json.dumps(d, indent=1), encoding="utf-8")
    return out


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)-26s %(message)s", datefmt="%H:%M:%S")
    try:
        import numpy  # noqa: F401
    except ImportError:
        log.info("Instalo numpy (una sola vez)…")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "numpy"], check=True)
    from . import biblioteca as B, musica as M

    prueba = os.getenv("TV_SAT_PRUEBA") == "1"
    W, H, FPS = (360, 640, 30) if prueba else (1080, 1920, 60)
    if os.getenv("TV_SAT_TAM"): W, H, FPS = map(int, os.environ["TV_SAT_TAM"].split("x"))   # solo para pruebas del flujo completo
    mus = B.elegir_musica(tema())
    if not mus:
        return apartar("No quedan melodías sin usar. Agrega canciones de Flow Music en musica/satisfactorio.")
    estado = ROOT / "logs" / "satisfactorio" / f"{mus['clave']}.json"   # si se corta, sigue con el mismo plan
    marcas, vis, aud, fin, ini, oido = M.para_mundo(mus); total = marcas[-1][2]
    if oido: log.info("Canción a %s BPM con %d notas.", oido["bpm"], len(oido["notas"]))
    if total < 65.2 and not prueba:
        return apartar(f"La canción «{mus['titulo']}» da un video de {total:.0f} s y el mínimo es 65.")
    notas = M.texto_notas(marcas, vis, fin); semilla = int(hashlib.sha1(mus["clave"].encode()).hexdigest()[:6], 16)
    try:
        plan = json.loads(estado.read_text(encoding="utf-8")); assert plan.get("mundo") in B.mundos()
    except Exception:
        usados = {k for x in B.historial() for k in x.get("escenas", [])}
        k = next((k for k in B.mundos() if k not in usados), None)   # un mundo ya hecho y sin estrenar
        if k is None:
            from ..config import load_settings
            from .creador import crear
            try:
                k = crear(load_settings(), notas, total, semilla % 9973)
            except RuntimeError as e:
                if "ímite de uso" in str(e) or "limit" in str(e).lower():
                    raise   # la cola devuelve el tema y espera
                return apartar(f"No salió un mundo mejor que el anterior: {str(e)[:120]}")
        plan = {"semilla": semilla, "mundo": k}
        estado.parent.mkdir(parents=True, exist_ok=True); estado.write_text(json.dumps(plan), encoding="utf-8")
    semilla, k = plan["semilla"], plan["mundo"]; mundo = B.mundos()[k]
    trab = ROOT / "logs" / "satisfactorio" / f"{mus['clave']}-{semilla}-{W}-m{k}"
    trab.mkdir(parents=True, exist_ok=True)
    part = trab / "partitura.txt"
    part.write_text(f"E {k} 0 {total:.4f} {mundo['paleta']}\n" + notas, encoding="utf-8")
    log.info("Música: %s · %.1f s · un solo escenario: %s", mus["titulo"], total, mundo["lugar"])
    if not (trab / "musica.wav").is_file():
        (M.sobre_cancion(mus["archivo"], aud, ini, total, trab / "m.tmp.wav") if mus["archivo"] else M.sonar(aud, total, trab / "m.tmp.wav")); (trab / "m.tmp.wav").replace(trab / "musica.wav")
    log.info("Música lista.")
    motor = trab / "motor"
    cc = shutil.which("clang") or shutil.which("gcc") or "cc"
    subprocess.run([cc, "-O3", "-march=native" if sys.platform != "darwin" else "-mcpu=native", "-ffast-math", "-w", f'-DNUEVAS="{B.unir(trab / "nuevas.h")}"', str(AQUI / "sat.c"), "-o", str(motor), "-lm"], check=True)

    n, TR = int(total * FPS), 120
    trozos = [(i, min(i + TR, n)) for i in range(0, n, TR)]
    hechos = [0]

    def trozo(ab: tuple[int, int]) -> Path:
        a, b = ab; dst = trab / f"t{a:06d}.mp4"
        if not dst.is_file():
            tmp = trab / f"t{a:06d}.tmp.mp4"
            r = subprocess.Popen([str(motor), str(part), str(W), str(H), str(a), str(b), str(FPS), str(semilla % 9973)], stdout=subprocess.PIPE)
            e = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-threads", "2",
                                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "60000", str(tmp)], stdin=r.stdout)
            if r.wait() or e.returncode:
                raise RuntimeError(f"Falló el trozo {a}")
            tmp.replace(dst)
        hechos[0] += 1
        log.info("Imagen: %d de %d partes", hechos[0], len(trozos))
        return dst

    with ThreadPoolExecutor(int(os.getenv("TV_SAT_HILOS") or max(2, (os.cpu_count() or 4) - 2))) as ex:
        partes = list(ex.map(trozo, trozos))
    (trab / "lista.txt").write_text("".join(f"file '{p.name}'\n" for p in partes), encoding="utf-8")
    video = trab / "video.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(trab / "lista.txt"), "-i", str(trab / "musica.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "256k",
                    "-movflags", "+faststart", "-shortest", str(video)], check=True, cwd=trab)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True).stdout)
    if dur < 65:
        raise RuntimeError(f"El video quedó en {dur:.1f} s y debe durar al menos 65.")
    if prueba:
        print("Prueba en", video); return 0

    # Carpetas finales: se crean al terminar, para que nadie intente retomarlas a medias.
    tags = " ".join("#" + t for t in TAGS); clasica = not mus["archivo"]; de = f" to {mus['titulo']}" if clasica else ""
    fijo = re.search(r"^TITULO:[ \t]*(.{8,80})$", tema(), re.M)      # título pedido en el tema
    titulo = fijo[1].strip() if fijo else mundo["titulo"]
    credito = f"Music: {mus['titulo']} ({mus['autor']}), played by our own synth." if clasica else f"Music: \"{mus['titulo']}\", original."
    # 24 dic 2026 (el autor): comunidad en cada red; la pregunta cambia en cada video
    PREG = ("Which part was your favorite, and why?", "What place should we build next?", "Would you live in this little world?", "Where do you watch these: in bed, at work or on the bus?")
    preg = PREG[len(B.historial()) % len(PREG)]
    texto = f"One little world that keeps growing, and every bounce lands on the beat{de}. {preg} Follow My Marble World for more oddly satisfying little worlds.\n\n{credito} Animation made with code."
    corto = f"{titulo if titulo[-1] in '.?!' else titulo + '.'} {preg} {tags}"
    base = f"tiny-{mus['clave']}"
    ficha = {"musica": mus["clave"], "semilla": semilla, "escenas": [k], "lugar": mundo["lugar"], "colores": [mundo["paleta"]], "nueva": k, "duracion": round(dur, 2)}
    out = carpeta(base, titulo, texto, {"youtube_descripcion": f"{texto}\n\n{tags}", "facebook": corto, "tiktok": corto}, {"satisfactorio.json": ficha})
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{min(fin + 1.7, total - 1):.2f}", "-i", str(video), "-frames:v", "1", str(out / "miniatura_vertical.png")], check=True)   # el mundo entero, ya terminado
    retener = (ROOT / "logs" / "satisfactorio" / "REVISAR").is_file()   # si existe, el autor lo ve antes de agendarlo
    if retener: (out / "retener.txt").write_text("el autor lo revisa antes de publicar.\n", encoding="utf-8")
    shutil.copy2(video, out / "video.mp4")
    salidas = [out]
    for n, c in enumerate(mundo["clips"][:CLIPS], 1):   # clips cortos: una etapa del mismo mundo cada uno, solo para YouTube (el autor, 23 dic 2026)
        et = max(1, min(len(marcas), int(c["etapa"]))); _, a, b = marcas[et - 1]; b = fin + 2.5 if et == len(marcas) else b
        if b - a > 15 and et == len(marcas): a = b - 15   # la última muestra siempre el final
        largo = min(b - a, 15.0); t = str(c["titulo"])[:80]
        tx = f"{t}. Every bounce lands on the beat{de}. Full video on My Marble World.\n\n{credito} Animation made with code.\n\n{tags}"
        time.sleep(1.1)   # cada carpeta lleva su propia hora
        cl = carpeta(f"{base}-clip{n}", t, tx, {"youtube_descripcion": tx}, {"clip.json": {"de": out.name, "escena": k, "etapa": et, "desde": round(a, 2)}, "solo_red.txt": "youtube\n"})
        if retener: (cl / "retener.txt").write_text("Espera al video completo.\n", encoding="utf-8")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{largo:.3f}", "-af", f"afade=t=in:d=0.02,afade=t=out:st={largo - .30:.3f}:d=0.30",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(cl / "video.mp4")], check=True)
        salidas.append(cl)
    B.anotar({"musica": mus["clave"], "titulo": titulo, "escenas": [k], "lugar": mundo["lugar"], "nueva": k, "clips": [c["etapa"] for c in mundo["clips"][:CLIPS]], "carpeta": out.name})
    for p in partes: p.unlink(missing_ok=True)
    log.info("Video listo: %.1f s", dur)
    sys.path.insert(0, str(ROOT))
    from studio import social_scheduler as S
    for o in salidas:
        for j in S.auto_schedule_run(o):
            log.info("Agenda: %s %s %s %s", o.name[16:], j.get("platform"), j.get("scheduled_at"), j.get("status"))
    quedan = sum(1 for m in B.musica_libre() if m["archivo"])
    if quedan < 2: avisar(f"Quedan {quedan} canciones propias sin usar para los próximos videos.")
    print("\nResultado en:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
