"""Cliente de Claude con salidas JSON validadas por esquema."""

from __future__ import annotations

import json
import logging
from typing import Any

from .config import Settings

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


def ask_json(
    settings: Settings,
    *,
    system: str,
    prompt: str,
    schema: dict[str, Any],
    effort: str = "medium",
    max_tokens: int = 16000,
) -> dict[str, Any]:
    """Pide a Claude una respuesta que cumpla `schema` y la devuelve como dict.

    Usa structured outputs (output_config.format) para garantizar JSON válido y
    el fallback del servidor para que una negativa del modelo pase a otro modelo
    en la misma llamada en lugar de cortar el pipeline.
    """
    import anthropic  # import diferido: el modo mock no necesita el SDK

    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=settings.claude_model,
            max_tokens=max_tokens,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": schema},
            },
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AuthenticationError as e:
        raise LLMError("Clave de Anthropic inválida o ausente (ANTHROPIC_API_KEY).") from e
    except anthropic.RateLimitError as e:
        raise LLMError("Límite de uso de la API alcanzado; reintenta más tarde.") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"Error de la API de Claude ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LLMError("No se pudo conectar con la API de Claude.") from e

    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None) if response.stop_details else None
        raise LLMError(f"Claude rechazó la petición (categoría: {category}). Prueba con otra tendencia.")
    if response.stop_reason == "max_tokens":
        raise LLMError("La respuesta se cortó por max_tokens; súbelo o pide una historia más corta.")

    text = next((b.text for b in response.content if b.type == "text"), "")
    log.debug("Claude request id: %s", getattr(response, "_request_id", "?"))
    return json.loads(text)
