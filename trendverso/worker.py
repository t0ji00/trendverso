"""Trabajador de Trendverso: un solo proceso que hace los videos de la cola, uno detrás de otro.

Lo arranca launchd (servicio com.trendverso.worker) al encender la Mac y lo reinicia si se cae.
- Lee la cola de marca/temas.txt (una línea por video: «tema || cierre»; «@HH:MM tema» = no antes de esa hora;
  «(libre)» = tema que elijan los investigadores).
- Cada video corre en su propio proceso, con su propio log, y con caffeinate para que la Mac no se duerma.
- Mantiene vivo el panel (http://localhost:8765).
- Nunca publica: siempre --until review.
- Control por archivos en run/: «parar» (termina el video actual y se detiene), «parar_ya» (corta ya).
"""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "marca" / "temas.txt"
RUN = ROOT / "run"
LOGS = ROOT / "logs"
PY = ROOT / ".venv" / "bin" / "python"
STATE = RUN / "estado.json"


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)


def save_state(**kw) -> None:
    RUN.mkdir(exist_ok=True)
    data = {"pid": os.getpid(), "updated": datetime.now().isoformat(timespec="seconds"), **kw}
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def ensure_panel() -> None:
    with socket.socket() as so:
        so.settimeout(0.5)
        if so.connect_ex(("127.0.0.1", 8765)) == 0:
            return
    with open(LOGS / "panel.txt", "ab") as fh:
        subprocess.Popen([str(PY), str(ROOT / "scripts" / "panel.py")], cwd=ROOT, stdout=fh,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    log("Panel arrancado en http://localhost:8765")


def pending() -> list[str]:
    if not QUEUE.exists():
        return []
    return [l for l in QUEUE.read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]


def not_before(line: str) -> datetime | None:
    m = re.match(r"\s*@(\d{1,2}):(\d{2})\s", line)
    if not m:
        return None
    now = datetime.now()
    at = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
    if at < now - timedelta(hours=12):
        at += timedelta(days=1)
    return at


def flag(name: str) -> bool:
    return (RUN / name).exists()


def clear(name: str) -> None:
    try:
        (RUN / name).unlink()
    except FileNotFoundError:
        pass


def run_one(first: str) -> int:
    LOGS.mkdir(exist_ok=True)
    logf = LOGS / f"corto-{datetime.now():%Y-%m-%d-%H%M%S}.log"
    env = {**os.environ, "TV_WORKER": "1", "PYTHONUNBUFFERED": "1"}
    cmd = ["/usr/bin/caffeinate", "-ims", str(PY), "-m", "trendverso", "--live", "--until", "review"]
    tema = re.sub(r"^\s*@\d{1,2}:\d{2}\s+", "", first).split("||")[0].strip()
    log(f"Empiezo video: {tema[:90]}  → logs/{logf.name}")
    with open(logf, "ab") as fh:
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True)
    save_state(status="trabajando", tema=tema, log=logf.name, child=proc.pid,
               started=datetime.now().isoformat(timespec="seconds"))
    while proc.poll() is None:
        if flag("parar_ya"):
            log("Parada inmediata pedida: corto el video actual.")
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                time.sleep(5)
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            break
        ensure_panel()
        time.sleep(10)
    code = proc.wait()
    log(f"Video terminado (código {code}).")
    return code


def main() -> int:
    RUN.mkdir(exist_ok=True)
    clear("parar_ya")
    log(f"Trabajador de Trendverso en marcha (pid {os.getpid()}).")
    while True:
        try:
            ensure_panel()
        except Exception as e:
            log(f"No pude abrir el panel: {e}")
        if flag("parar") or flag("parar_ya"):
            clear("parar")
            clear("parar_ya")
            save_state(status="detenido")
            log("Detenido a pedido (tv stop). Me quedo esperando a «tv start».")
            while not flag("seguir"):
                time.sleep(10)
            clear("seguir")
            log("Reanudo (tv start).")
        cola = pending()
        if not cola:
            save_state(status="esperando", cola=0)
            time.sleep(20)
            continue
        at = not_before(cola[0])
        if at and at > datetime.now():
            save_state(status="programado", tema=cola[0][:120], hora=at.isoformat(timespec="minutes"), cola=len(cola))
            time.sleep(min(60, (at - datetime.now()).total_seconds()))
            continue
        run_one(cola[0])
        time.sleep(5)


if __name__ == "__main__":
    sys.exit(main())
