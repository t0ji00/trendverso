#!/usr/bin/env python3
"""Publica en Facebook e Instagram lo que toca según logs/cola_publicacion.json.

Cada entrada: {"cuando": "2026-12-05 12:00", "carpeta": "videos/...", "redes": ["facebook", "instagram"]}
Publica todo lo que ya tocaba y no está en logs/publicados.json (si la Mac estuvo dormida, se pone al día).
YouTube no pasa por aquí: se programa en YouTube Studio.
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
COLA = RAIZ / "logs" / "cola_publicacion.json"
REG = RAIZ / "logs" / "publicados.json"


def main() -> int:
    cola = json.loads(COLA.read_text(encoding="utf-8"))
    reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else {}
    ahora = datetime.now()
    hizo = False
    for item in sorted(cola, key=lambda x: x["cuando"]):
        if datetime.strptime(item["cuando"], "%Y-%m-%d %H:%M") > ahora:
            continue
        hechos = reg.get(item["carpeta"], {})
        for red in item["redes"]:
            if red in hechos or red == "youtube":
                continue
            hizo = True
            print(f"\n[{ahora:%Y-%m-%d %H:%M}] {item['carpeta']} → {red}", flush=True)
            subprocess.run([sys.executable, str(RAIZ / "scripts" / "publicar_meta.py"),
                            str(RAIZ / item["carpeta"]), "--publicar", "--solo", red] + (["--forzar"] if item.get("forzar") else []))
            reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else {}
    if not hizo:
        print(f"[{ahora:%Y-%m-%d %H:%M}] Nada pendiente.")
    pend = [f"{i['cuando']}  {Path(i['carpeta']).name}  {','.join(r for r in i['redes'] if r not in reg.get(i['carpeta'], {}))}"
            for i in sorted(cola, key=lambda x: x["cuando"])
            if any(r not in reg.get(i["carpeta"], {}) for r in i["redes"])]
    print("\nPróximos:\n  " + ("\n  ".join(pend) if pend else "(cola vacía)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
