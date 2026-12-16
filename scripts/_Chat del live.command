#!/bin/bash
# Lee el chat del en vivo de YouTube para la pantalla /vivo (la primera vez abre Google para autorizar).
cd "$(dirname "$0")/.."
.venv/bin/python scripts/chat_live.py "$@"
