from __future__ import annotations

import logging

from ..config import Settings
from ..models import RunContext


class Agent:
    """Un paso del pipeline. Lee y escribe en el RunContext compartido."""

    name = "agent"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.log = logging.getLogger(f"trendverso.{self.name}")

    def run(self, ctx: RunContext) -> None:  # pragma: no cover - interfaz
        raise NotImplementedError
