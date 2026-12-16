#!/bin/bash
# 15 dic 2026 (Freddy): «sán» con tilde y «número uno» (no «una»). Regraba 2 frases del video del san y parchea la voz sin re-animar.
cd "$(dirname "$0")/.."
.venv/bin/python - <<'PY'
import json, subprocess
for j in json.load(open("output/_regrabar_san.json", encoding="utf-8")):
    open("output/_regrabar.json", "w", encoding="utf-8").write(json.dumps(j, ensure_ascii=False))
    subprocess.run([".venv/bin/python", "scripts/_regrabar_linea.py", "output/_regrabar.json"], check=True)
PY
.venv/bin/python scripts/parche_voz.py "output/20261215-011340-si-en-tu-san-te-tocó-el-último-número-es" > logs/arreglo_san.txt 2>&1
tail -5 logs/arreglo_san.txt; echo "LISTO"; sleep 3
