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
from .pipeline import STEPS, run_pipeline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trendverso", description="Pipeline multiagente de Trendverso")
    parser.add_argument("--live", action="store_true", help="usar servicios reales en vez del modo simulado")
    parser.add_argument("--publish", action="store_true", help="publicar de verdad (sin esto es solo prueba)")
    parser.add_argument("--until", choices=list(STEPS), default="publish", help="último paso a ejecutar")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(name)-26s %(message)s", datefmt="%H:%M:%S")
    settings = load_settings()
    if args.live:
        settings.mode = "live"
    if args.publish:
        settings.publish_dry_run = False

    try:
        ctx = run_pipeline(settings, until=args.until)
    except LLMError as e:
        logging.error("%s", e)
        return 1
    print(f"\nResultado en: {ctx.run_dir}")
    if ctx.video_path:
        print(f"Video: {ctx.video_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
