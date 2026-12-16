#!/bin/bash
cd "$(dirname "$0")/.."
.venv-voz/bin/python scripts/_oido_video.py "output/20261215-011340-si-en-tu-san-te-tocó-el-último-número-es" > logs/oido_san.log 2>&1
echo FIN >> logs/oido_san.log
