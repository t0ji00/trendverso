#!/usr/bin/env python3
"""Ejecutor independiente del programador de publicaciones (para cron o launchd).

Procesa trabajos locales pendientes (`scheduled_local`, como Instagram Reels) cuya hora ya llegó.
Uso: .venv/bin/python scripts/ejecutar_programador.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.social_scheduler import process_due_jobs  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    results = process_due_jobs()
    if not results:
        print("Sin publicaciones locales pendientes por ejecutar ahora.")
        return 0
    for r in results:
        print(f"{r['id']} ({r['platform']}) → {r['status']} | {r.get('remote_url') or r.get('detail')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
