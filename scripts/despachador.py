"""Despachador de Trendverso (lo corre launchd cada hora de 7:00 a 22:00).
1) Publica en Facebook lo que toca de la cola.
2) Si no hay ningún video produciéndose, es entre 7:00 y 20:00 y hoy van menos de VIDEOS_POR_DIA (3):
   arranca el siguiente trabajo: primero los de logs/lanzar.txt (un .command de scripts/ por línea), si no, un video nuevo.
"""
import os, subprocess, sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOG = RAIZ / "logs" / "despachador.txt"


def log(msg):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(f"[{datetime.now():%Y-%m-%d %H:%M}] {msg}\n")
    print(msg, flush=True)


def tope():
    for l in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if l.startswith("VIDEOS_POR_DIA="):
            return int(l.split("=", 1)[1].strip() or 3)
    return 3


def produciendo():
    out = subprocess.run(["pgrep", "-f", "python.* -m trendverso"], capture_output=True, text=True).stdout.split()
    return [p for p in out if "python" in subprocess.run(["ps", "-o", "comm=", "-p", p], capture_output=True, text=True).stdout.lower()]


def main():
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "publicar_cola.py")])
    ahora = datetime.now()
    hechos = len(list((RAIZ / "logs").glob(f"corto-{ahora:%Y-%m-%d}-*.log"))) + \
             len(list((RAIZ / "logs").glob(f"rehacer*-{ahora:%Y-%m-%d}-*.log")))
    if not 0 <= ahora.hour < 24:   # el autor pidió producir también de noche (7 dic 2026)
        return log(f"Fuera de horario de producción; hoy van {hechos}.")
    if hechos >= tope():
        return log(f"Hoy ya van {hechos} videos (tope {tope()}).")
    vivos = produciendo()
    if vivos:
        return log(f"Hay un video produciéndose ({','.join(vivos)}); espero.")
    cola = RAIZ / "logs" / "lanzar.txt"
    lineas = [l.strip() for l in cola.read_text(encoding="utf-8").splitlines() if l.strip()] if cola.exists() else []
    if lineas:
        script = RAIZ / "scripts" / lineas[0]
        cola.write_text("\n".join(lineas[1:]) + ("\n" if lineas[1:] else ""), encoding="utf-8")
    else:
        if (RAIZ / "logs" / "esperar_revision.txt").exists():
            return log("En pausa: el autor revisa el último video antes de empezar otro (logs/esperar_revision.txt).")
        script = RAIZ / "scripts" / "Hacer video corto.command"
    if not script.exists():
        return log(f"No existe {script.name}.")
    subprocess.Popen(["/bin/bash", str(script)], cwd=RAIZ, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    log(f"Arranqué {script.name} (hoy van {hechos + 1} de {tope()}).")


if __name__ == "__main__":
    main()
