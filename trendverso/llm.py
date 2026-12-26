"""Llamadas a LLM con salidas JSON validadas por esquema (Claude Code, Antigravity `agy` o API).

Delega en `providers_router.ask_json_routed`, que soporta asignación por agente
(`studio/agents_config.json`) y failover automático cuando un proveedor llega a su límite.
"""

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
    tools: str = "",
    model: str = "",
    role: str = "",
) -> dict[str, Any]:
    """Pide una respuesta estructurada según `schema` al proveedor configurado para `role`."""
    import os as _os
    if "haiku" in (model or "").lower() and _os.getenv("HAIKU_EFFORT"):
        effort = _os.getenv("HAIKU_EFFORT")
    from .providers_router import RouterError, ask_json_routed

    try:
        return ask_json_routed(
            settings,
            system=system,
            prompt=prompt,
            schema=schema,
            effort=effort,
            max_tokens=max_tokens,
            tools=tools,
            model=model,
            role=role,
        )
    except RouterError as e:
        raise LLMError(str(e)) from e


# --- API de Anthropic (pago por uso) ---------------------------------------------
def _ask_api(settings: Settings, *, system: str, prompt: str, schema: dict[str, Any],
             effort: str, max_tokens: int) -> dict[str, Any]:
    """Structured outputs (output_config.format) garantiza JSON válido, y el fallback del
    servidor pasa una negativa del modelo a otro modelo en la misma llamada."""
    import anthropic  # import diferido: solo hace falta con LLM_BACKEND=api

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
