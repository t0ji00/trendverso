"""Uso:
    python -m trendverso                 # corre todo (publicación en modo prueba)
    python -m trendverso --until story   # se detiene tras escribir la historia
    python -m trendverso --live          # usa los servicios reales (necesita .env)
    python -m trendverso --live --publish  # además sube el video a las redes
"""

from __future__ import annotations

import argparse
import logging
import sys

from .config import load_settings
from .llm import LLMError
from .pipeline import ALIAS, STEPS, run_pipeline


def _pending_run():
    """Último video que quedó a medias (tiene guion y voz pero no video) en las últimas 48 h."""
    import time
    from pathlib import Path
    runs = sorted(p for p in Path("output").glob("20[0-9][0-9]*-*") if p.is_dir())
    for run in runs[-6:]:              # primero los videos que pediste rehacer (del más viejo al más nuevo)
        redo = run / "rehacer.txt"
        if redo.exists():
            start = redo.read_text().strip() or "video"
            redo.unlink()
            return run, start
    for run in reversed(runs[-3:]):
        if (run / "video.mp4").exists():
            return None
        if (run / "story.json").exists() and (run / "audio").is_dir() and time.time() - run.stat().st_mtime < 48 * 3600:
            # sin mezcla terminada no se anima: se retoma desde la voz
            return run, ("video" if (run / "audio" / "mix.wav").exists() else "voices")
    return None


def _start_panel() -> None:
    """Abre Trendverso Studio (http://localhost:8766) si no está corriendo."""
    import os
    import socket
    import subprocess
    from pathlib import Path
    port = int(os.getenv("STUDIO_PORT", "8766"))
    with socket.socket() as so:
        so.settimeout(0.5)
        if so.connect_ex(("127.0.0.1", port)) == 0:
            return
    root = Path(__file__).resolve().parent.parent
    (root / "logs").mkdir(parents=True, exist_ok=True)
    with open(root / "logs" / "studio.log", "ab") as fh:
        subprocess.Popen([str(root / ".venv" / "bin" / "python"), str(root / "studio" / "server.py")], cwd=root,
                         stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)


def _others_running() -> list[str]:
    """PIDs de otras ejecuciones de Trendverso (corto o largo) que siguen trabajando en esta Mac."""
    import os
    import subprocess
    try:
        out = subprocess.run(["pgrep", "-f", "python.* -m trendverso"], capture_output=True, text=True).stdout
    except Exception:
        return []
    me = {str(os.getpid()), str(os.getppid())}
    # solo cuentan los que empezaron antes que yo (así varios en cola no se esperan entre sí)
    return [p for p in out.split() if p not in me and int(p) < os.getpid()]


def _wait_turn() -> None:
    """Si ya hay un video haciéndose, espera en cola a que termine (no se pisan entre sí)."""
    import os, time
    # el autor (9 dic 2026): UN video a la vez (TV_MAX_PARALELO=1 por defecto; no subirlo sin que él lo pida).
    maximo = max(1, int(os.getenv("TV_MAX_PARALELO", "1")))
    if len(_others_running()) < maximo:
        return
    logging.info("En cola: ya hay %d videos en producción; empiezo en cuanto termine uno…", maximo)
    while len(_others_running()) >= maximo:
        time.sleep(30)
    logging.info("Turno: el video anterior terminó, empiezo este.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trendverso", description="Pipeline multiagente de Trendverso")
    parser.add_argument("--live", action="store_true", help="usar servicios reales en vez del modo simulado")
    parser.add_argument("--publish", action="store_true", help="publicar de verdad (sin esto es solo prueba)")
    parser.add_argument("--until", choices=list(STEPS) + list(ALIAS), default="publish", help="último paso a ejecutar")
    parser.add_argument("--resume", metavar="CARPETA", help="retomar una ejecución de output/ (con --from)")
    parser.add_argument("--from", dest="start", default="video", help="paso desde el que retomar")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(name)-26s %(message)s", datefmt="%H:%M:%S")
    settings = load_settings()
    try:
        _start_panel()
    except Exception:
        pass
    import os as _os
    worker = _os.getenv("TV_WORKER") == "1"  # lo lanzó el servicio «tv»: él ya lleva la cola
    if args.live and not worker:
        _wait_turn()
    if args.live:
        settings.mode = "live"
    if args.publish:
        settings.publish_dry_run = False

    try:
        pending = None if (args.resume or settings.mode != "live") else _pending_run()
        if pending:
            args.from_pending = True
            run, args.start = pending
            logging.info("Hay un video pendiente (%s): lo termino desde '%s' antes de empezar uno nuevo.", run.name, args.start)
            args.resume = str(run)
        if args.resume and args.start.startswith("frases:"):
            import json as _json
            from pathlib import Path
            from .agents.voice_generator import VoiceGenerator
            from .models import RunContext, Story
            ctx = RunContext(run_dir=Path(args.resume))
            ctx.story = Story.from_dict(_json.loads((ctx.run_dir / "story.json").read_text(encoding="utf-8")))
            VoiceGenerator(settings).rerecord(ctx, {int(x) for x in args.start[7:].split(",") if x.strip()})
            print("\nFrases regrabadas en:", ctx.run_dir / "audio")
            return 0
        if args.resume:
            from pathlib import Path
            from .pipeline import resume_pipeline
            ctx = resume_pipeline(settings, Path(args.resume), start=args.start, until=args.until)
        else:
            _tema_fijo()
            ctx = run_pipeline(settings, until=args.until)
    except LLMError as e:
        logging.error("%s", e)
        _devolver_tema()
        if settings.mode == "live" and (not args.resume or getattr(args, "from_pending", False)) and not worker:
            _siguiente_tema(args)
        return 1
    try:
        from .agents.crew import Improver
        Improver(settings).run(ctx)
    except Exception as e:
        logging.warning("Mejora: no pude actualizar las lecciones (%s)", e)
    if settings.mode == "live" and args.until == "review":
        try:
            from .programar import programar
            programar(ctx.run_dir)
        except Exception as e:
            logging.warning("Programar: %s", e)
    _limpiar(ctx.run_dir)
    print(f"\nResultado en: {ctx.run_dir}")
    if ctx.video_path:
        print(f"Video: {ctx.video_path}")
    if settings.mode == "live" and (not args.resume or getattr(args, "from_pending", False)) and not worker:
        _siguiente_tema(args)
    return 0


def _limpiar(run) -> None:
    """Borra lo que ya no se usa cuando el video está listo: tomas de voz descartadas y binarios de trabajo de Lemo."""
    import shutil
    from pathlib import Path
    run = Path(run)
    if not (run / "video.mp4").exists():
        return
    freed = 0
    for p in list(run.glob("audio/*_t[12].wav")) + [
            p for p in (run / "lemo").rglob("*") if p.is_file() and p.suffix.lower() in
            (".mp4", ".png", ".jpg", ".jpeg", ".wav", ".webm", ".mov")] if (run / "lemo").exists() else list(run.glob("audio/*_t[12].wav")):
        try:
            freed += p.stat().st_size
            p.unlink()
        except OSError:
            pass
    nm = run / "lemo" / "node_modules"
    if nm.exists():
        shutil.rmtree(nm, ignore_errors=True)
    logging.info("Limpieza: liberados %.0f MB de archivos de trabajo.", freed / 1e6)


def _devolver_tema() -> None:
    """Si el video con tema pedido falló, el tema vuelve a la lista para el próximo turno."""
    import os
    from pathlib import Path
    tema = os.getenv("TEMA_FIJO", "").strip()
    if not tema or tema.endswith("(reintento)"):
        return
    tema += " (reintento)"
    f = Path(__file__).resolve().parent.parent / "marca" / "temas.txt"
    cierre = os.getenv("CIERRE_FIJO", "").strip()
    line = tema + (f" || {cierre}" if cierre else "")
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    first = next((i for i, l in enumerate(lines) if l.strip() and not l.lstrip().startswith("#")), len(lines))
    lines.insert(first, line)  # vuelve al principio de la cola, para no romper el orden (series)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logging.info("El video falló: devuelvo el tema a la lista para reintentarlo → %s", tema[:60])


def _siguiente_tema(args) -> None:
    """Si quedan temas en marca/temas.txt y nadie más está en cola, arranca solo el siguiente video."""
    import os
    import subprocess
    from datetime import datetime
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    f = root / "marca" / "temas.txt"
    try:
        pend = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
    except Exception:
        return
    if not pend:
        return
    if (root / "logs" / "esperar_revision.txt").exists():
        logging.info("Siguiente tema: en pausa hasta que el autor revise el último video.")
        return
    hoy = datetime.now()
    tope = int(os.getenv("VIDEOS_POR_DIA", "3"))
    hechos = len(list((root / "logs").glob(f"corto-{hoy:%Y-%m-%d}-*.log"))) + len(list((root / "logs").glob(f"rehacer*-{hoy:%Y-%m-%d}-*.log")))
    if hechos >= tope or not 7 <= hoy.hour < 20:
        logging.info("Siguiente tema: hoy ya van %d de %d videos o es fuera de horario (7:00-20:00); lo arranca el despachador.", hechos, tope)
        return
    try:
        out = subprocess.run(["pgrep", "-f", "python.* -m trendverso"], capture_output=True, text=True).stdout.split()
    except Exception:
        out = []
    me, pid = set(), os.getpid()
    for _ in range(6):  # yo y mis padres (caffeinate, el lanzador de .venv…)
        me.add(str(pid))
        try:
            pid = int(subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True).stdout.strip() or 0)
        except Exception:
            break
        if pid <= 1:
            break
    others = [p for p in out if p not in me]
    # solo cuentan los procesos de Python vivos (no el lanzador caffeinate ni procesos colgados sin log reciente)
    try:
        vivos = []
        for p in others:
            cmd = subprocess.run(["ps", "-o", "comm=", "-p", p], capture_output=True, text=True).stdout.strip().lower()
            if "python" in cmd:
                vivos.append(p)
        recientes = [l for l in (root / "logs").glob("corto-*.log")
                     if (datetime.now().timestamp() - l.stat().st_mtime) < 45 * 60]
        others = vivos if len(recientes) > 1 else []
    except Exception:
        pass
    if others:
        logging.info("Siguiente tema: ya hay otro video en cola (%s); no lanzo otro.", ",".join(others))
        return
    log = root / "logs" / f"corto-{datetime.now():%Y-%m-%d-%H%M}-auto.log"
    py = root / ".venv" / "bin" / "python"
    cmd = ["caffeinate", "-dimsu", str(py), "-m", "trendverso", "--live", "--until", args.until]
    with open(log, "ab") as fh:
        subprocess.Popen(cmd, cwd=root, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         start_new_session=True)
    logging.info("Siguiente tema en cola (%s): arrancó solo → logs/%s", pend[0][:60], log.name)


def _tema_fijo() -> None:
    """marca/temas.txt: una línea por video, «tema || pregunta de cierre». Se usa la primera y se quita."""
    import os
    from pathlib import Path
    f = Path(__file__).resolve().parent.parent / "marca" / "temas.txt"
    if not f.exists():
        return
    lines = f.read_text(encoding="utf-8").splitlines()
    idx = next((i for i, l in enumerate(lines) if l.strip() and not l.lstrip().startswith("#")), None)
    if idx is None:
        return
    import re
    import time
    from datetime import datetime, timedelta
    m = re.match(r"\s*@(\d{1,2}):(\d{2})\s+(.*)", lines[idx])
    if m:  # «@04:20 tema»: no empezar antes de esa hora
        now = datetime.now()
        at = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
        if at < now - timedelta(hours=12):
            at += timedelta(days=1)
        if at > now:
            logging.info("Siguiente tema programado: espero hasta las %s para empezar.", at.strftime("%I:%M %p"))
            while datetime.now() < at:  # en trozos: si la Mac se duerme, no se retrasa
                time.sleep(min(30, max(1, (at - datetime.now()).total_seconds())))
        lines = f.read_text(encoding="utf-8").splitlines()
        idx = next((i for i, l in enumerate(lines) if l.strip() and not l.lstrip().startswith("#")), None)
        if idx is None:
            return
        lines[idx] = re.sub(r"^\s*@\d{1,2}:\d{2}\s+", "", lines[idx])
    tema, _, cierre = lines.pop(idx).partition("||")
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if tema.strip().lower() in ("(libre)", "libre"):
        logging.info("Tema libre: lo eligen los investigadores.")
        return
    os.environ["TEMA_FIJO"] = tema.strip()
    if cierre.strip():
        os.environ["CIERRE_FIJO"] = cierre.strip()
    logging.info("Tema pedido por ti: %s%s", tema.strip(), f" (cierre: {cierre.strip()})" if cierre.strip() else "")


if __name__ == "__main__":
    sys.exit(main())
