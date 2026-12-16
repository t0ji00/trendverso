"""Llamadas a Claude con salidas JSON validadas por esquema.

Dos formas de conectarse (LLM_BACKEND):
- "claude_code" (por defecto): usa el comando `claude` de Claude Code con tu suscripción de
  Claude (Pro/Max). No necesita clave de API ni saldo; consume del límite de tu plan.
- "api": usa la API de Anthropic con ANTHROPIC_API_KEY (se paga por uso).
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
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
) -> dict[str, Any]:
    """Pide a Claude una respuesta que cumpla `schema` y la devuelve como dict."""
    import os as _os
    if "haiku" in (model or "").lower() and _os.getenv("HAIKU_EFFORT"):
        effort = _os.getenv("HAIKU_EFFORT")   # Haiku siempre con este esfuerzo (p. ej. high)
    if settings.llm_backend == "api":
        return _ask_api(settings, system=system, prompt=prompt, schema=schema,
                        effort=effort, max_tokens=max_tokens)
    if settings.llm_backend == "claude_code":
        return _ask_claude_code(settings, system=system, prompt=prompt, schema=schema, effort=effort, tools=tools,
                                model=model)
    raise LLMError(f"LLM_BACKEND desconocido: {settings.llm_backend} (usa claude_code o api)")


# --- Claude Code (suscripción) ---------------------------------------------------
def _ask_claude_code(settings: Settings, *, system: str, prompt: str,
                     schema: dict[str, Any], effort: str, tools: str = "", model: str = "") -> dict[str, Any]:
    exe = shutil.which("claude")
    if not exe:
        raise LLMError("No encuentro el comando `claude`. Instala Claude Code o usa LLM_BACKEND=api.")
    cmd = [
        exe, "-p",
        "--output-format", "json",
        "--json-schema", json.dumps(schema),
        "--system-prompt", system,
        "--model", model or settings.claude_code_model,
        "--effort", effort,
        "--tools", tools,            # por defecto solo texto; los investigadores usan WebSearch/WebFetch
        "--no-session-persistence",
    ]
    # sin servidores MCP, salvo que se pidan herramientas MCP (p. ej. mcp__openmotion para los investigadores)
    if not any(t.strip().startswith("mcp__") for t in tools.split(",")):
        cmd.insert(cmd.index("--no-session-persistence"), "--strict-mcp-config")
    if tools:
        cmd += ["--allowedTools", tools]
    # Se ejecuta en una carpeta vacía para que no cargue CLAUDE.md ni ajustes de ningún proyecto.
    with tempfile.TemporaryDirectory() as workdir:
        proc = None
        for attempt, limit in enumerate((settings.claude_code_timeout, settings.claude_code_timeout * 2)):
            try:
                proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=workdir, timeout=limit)
                break
            except subprocess.TimeoutExpired as e:
                if attempt:
                    raise LLMError(f"Claude Code tardó más de {limit} s (dos intentos).") from e
                logging.getLogger(__name__).warning("Claude Code tardó más de %d s; reintento con más tiempo.", limit)

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        detail = (proc.stderr or proc.stdout).strip()[-500:]
        raise LLMError(f"Respuesta inesperada de Claude Code: {detail}") from e

    if data.get("is_error") or data.get("structured_output") is None:
        result = str(data.get("result", ""))
        if "not logged in" in result.lower() or "/login" in result:
            raise LLMError("Claude Code no tiene sesión iniciada. Ejecuta `claude` en la terminal, "
                           "escribe /login y entra con tu cuenta de Claude.")
        raise LLMError(f"Claude Code devolvió un error: {result[:500]}")
    return data["structured_output"]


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
