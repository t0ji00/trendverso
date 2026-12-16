#!/bin/bash
cd "$(dirname "$0")/.."
.venv/bin/python scripts/_regrabar_linea.py output/_regrabar.json > logs/regrabar.txt 2>&1
cat logs/regrabar.txt; sleep 3
