"""Router multi-proveedor para los agentes de Trendverso (Claude Code + Antigravity `agy` + API).

Permite:
1. Asignar por rol qué proveedor y modelo usa cada uno de los 14 agentes (`studio/agents_config.json`).
2. Failover automático cuando un proveedor alcanza su límite de cuota (`hit your limit`, `rate limit`, `429`, etc.).
3. Registrar telemetría ligera en `logs/telemetry.jsonl` para el panel Trendverso Studio.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import ROOT, Settings

log = logging.getLogger("trendverso.router")

CONFIG_PATH = ROOT / "studio" / "agents_config.json"
TELEMETRY_PATH = ROOT / "logs" / "telemetry.jsonl"
_TELEMETRY_LOCK = threading.Lock()

QUOTA_PATTERN = re.compile(
    r"hit your .{0,25}limit|usage limit|rate limit|quota exceeded|quota reached|individual quota|resource_exhausted|"
    r"usage credits|too many requests|\b429\b|límite de uso del modelo|at capacity|over capacity|insufficient_quota|resets \d{1,2}(?::\d{2})?\s*[ap]m",
    re.I,
)
AUTH_PATTERN = re.compile(r"not logged in|/login|authentication|unauthorized|sign in", re.I)
# 22 dic 2026: el modelo nuevo no está o está saturado → se prueba el otro modelo del mismo proveedor.
MODEL_PATTERN = re.compile(
    r"issue with the selected model|model_not_found|not_found_error|model .{0,60}(?:not found|does not exist|not available|not exist)|"
    r"invalid model|unknown model|overloaded|\b529\b",
    re.I,
)

CLAUDE_MODEL_MAP = {
    "opus": "opus",
    "sonnet": "sonnet",
    "haiku": "haiku",
}

AGY_EFFORT_VALUES = {"none", "low", "medium", "high", "xhigh", "max"}
CLAUDE_EFFORT_VALUES = {"low", "medium", "high", "max"}


class RouterError(RuntimeError):
    """Error unificado de ejecución de proveedor LLM / agente."""


@dataclass
class RoutePlan:
    role: str
    primary_provider: str
    primary_model: str
    effort: str
    fallback_provider: str
    fallback_model: str
    auto_failover: bool


def find_claude() -> str | None:
    """Devuelve la ruta del binario `claude` si está disponible."""
    hit = shutil.which("claude")
    if hit:
        return hit
    for cand in (Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude"), Path.home() / ".local/bin/claude"):
        if cand.exists() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def find_agy() -> str | None:
    """Devuelve la ruta del binario `agy` (Antigravity CLI) si está disponible."""
    hit = shutil.which("agy")
    if hit:
        return hit
    for cand in (
        Path.home() / ".local" / "bin" / "agy",
        Path.home() / ".antigravity" / "bin" / "agy",
        Path("/opt/homebrew/bin/agy"),
        Path("/usr/local/bin/agy"),
    ):
        if cand.exists() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def is_quota_error(text: str) -> bool:
    """Detecta errores de cuota o límite de tasa en Claude Code o Antigravity."""
    return bool(text and QUOTA_PATTERN.search(text))


def is_auth_error(text: str) -> bool:
    """Detecta falta de sesión o autenticación."""
    return bool(text and AUTH_PATTERN.search(text))


def is_model_error(text: str) -> bool:
    """Detecta que el modelo elegido no existe, no está disponible o está saturado."""
    return bool(text and MODEL_PATTERN.search(text))


def _debe_cambiar(route: "RoutePlan", err_txt: str) -> bool:
    """¿Este error justifica pasar al respaldo? Con el mismo proveedor solo sirve si cambia el modelo (22 dic 2026)."""
    if not (route.auto_failover and route.fallback_provider and _provider_available(route.fallback_provider)):
        return False
    if route.fallback_provider == route.primary_provider:
        return route.fallback_model != route.primary_model and (is_model_error(err_txt) or is_quota_error(err_txt))
    return (is_quota_error(err_txt) or is_auth_error(err_txt) or is_model_error(err_txt)
            or "No encuentro el comando" in err_txt)


def default_agents_config() -> dict[str, Any]:
    return {
        "auto_failover": True,
        "default_primary": "claude_code",
        "default_fallback": "agy",
        "legacy_output_dir": "../Redes Sociales/output",
        "roles": {},
    }


def load_agents_config() -> dict[str, Any]:
    """Carga `studio/agents_config.json` con valores seguros por defecto."""
    if not CONFIG_PATH.exists():
        return default_agents_config()
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            base = default_agents_config()
            base.update(data)
            return base
    except Exception as e:
        log.warning("No pude leer %s (%s); uso valores por defecto.", CONFIG_PATH, e)
    return default_agents_config()


def save_agents_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Guarda `studio/agents_config.json` de forma atómica."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(CONFIG_PATH)
    return cfg


def normalize_effort(effort: str, provider: str) -> str:
    val = (effort or "medium").strip().lower()
    if provider == "agy":
        return val if val in AGY_EFFORT_VALUES else "medium"
    if val == "xhigh":
        return "high"
    return val if val in CLAUDE_EFFORT_VALUES else "medium"


def _provider_available(provider: str) -> bool:
    if provider == "claude_code":
        return find_claude() is not None
    if provider == "agy":
        return find_agy() is not None
    if provider == "api":
        return bool(os.getenv("ANTHROPIC_API_KEY", "").strip())
    return False


def _default_model_for(provider: str, settings: Settings, explicit_model: str = "") -> str:
    if provider == "agy":
        if explicit_model and (explicit_model.startswith("gemini-") or explicit_model.startswith("claude-")):
            return explicit_model
        return "gemini-4-carbon-high"
    if provider == "api":
        return settings.claude_model
    return explicit_model or settings.claude_code_model or "sonnet"


def resolve_route(
    role: str,
    settings: Settings,
    explicit_model: str = "",
    explicit_effort: str = "",
) -> RoutePlan:
    """Resuelve proveedor primario, modelo, esfuerzo y fallback para un rol."""
    cfg = load_agents_config()
    auto_failover = bool(cfg.get("auto_failover", True))
    default_primary = cfg.get("default_primary", "claude_code")
    default_fallback = cfg.get("default_fallback", "agy")

    if settings.llm_backend == "api":
        return RoutePlan(
            role=role or "default",
            primary_provider="api",
            primary_model=settings.claude_model,
            effort=normalize_effort(explicit_effort or "medium", "claude_code"),
            fallback_provider="agy" if (auto_failover and find_agy()) else "",
            fallback_model="gemini-4-neon-high",
            auto_failover=auto_failover,
        )

    roles = cfg.get("roles") or {}
    entry = roles.get(role) if (role and isinstance(roles.get(role), dict)) else None

    if entry:
        primary = (entry.get("provider") or default_primary).strip().lower()
        if primary == "auto":
            primary = default_primary
        primary_model = (entry.get("model") or "").strip() or _default_model_for(primary, settings, explicit_model)
        effort = (entry.get("effort") or explicit_effort or "medium").strip().lower()
        fallback = (entry.get("fallback_provider") or default_fallback).strip().lower()
        fallback_model = (entry.get("fallback_model") or "").strip() or _default_model_for(fallback, settings)
    else:
        backend = (settings.llm_backend or "claude_code").strip().lower()
        primary = default_primary if backend == "auto" else backend
        primary_model = _default_model_for(primary, settings, explicit_model)
        effort = explicit_effort or "medium"
        fallback = default_fallback if primary != default_fallback else ("claude_code" if primary == "agy" else "agy")
        fallback_model = _default_model_for(fallback, settings)

    # Si el backend global fuerza un proveedor no configurado por rol (ej. pruebas)
    if not entry and settings.llm_backend in ("claude_code", "agy"):
        primary = settings.llm_backend
        primary_model = _default_model_for(primary, settings, explicit_model)

    if fallback == primary and fallback_model == primary_model:
        fallback = ""
        fallback_model = ""

    return RoutePlan(
        role=role or "default",
        primary_provider=primary,
        primary_model=primary_model,
        effort=effort,
        fallback_provider=fallback,
        fallback_model=fallback_model,
        auto_failover=auto_failover,
    )


def record_telemetry(
    *,
    role: str,
    provider: str,
    model: str,
    duration_s: float,
    status: str,
    kind: str = "json",
    fallback_from: str = "",
    usage: dict[str, Any] | None = None,
    error: str = "",
) -> None:
    """Agrega un evento a `logs/telemetry.jsonl` sin exponer prompts ni secretos."""
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "role": role or "default",
        "provider": provider,
        "model": model,
        "kind": kind,
        "duration_s": round(duration_s, 2),
        "status": status,
        "fallback_from": fallback_from or None,
        "usage": usage or {},
        "error": error[:240] if error else None,
    }
    try:
        TELEMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        with _TELEMETRY_LOCK:
            with open(TELEMETRY_PATH, "a", encoding="utf-8") as fh:
                fh.write(line)
    except Exception:
        pass


def _strip_json_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _parse_json_relaxed(text: str) -> Any:
    cleaned = _strip_json_fences(text)
    if not cleaned:
        raise ValueError("Respuesta vacía")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        dec = json.JSONDecoder()
        for idx, ch in enumerate(cleaned):
            if ch in "{[":
                try:
                    obj, _ = dec.raw_decode(cleaned[idx:])
                    return obj
                except json.JSONDecodeError:
                    continue
        raise


def extract_json_payload(raw_stdout: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Extrae `(structured_dict, usage_dict)` desde la salida JSON de Claude Code o Antigravity `agy`."""
    outer = _parse_json_relaxed(raw_stdout)
    if not isinstance(outer, dict):
        raise ValueError("La salida CLI no es un objeto JSON.")

    usage = outer.get("usage") if isinstance(outer.get("usage"), dict) else {}

    # Error explícito de Claude Code o agy
    if outer.get("is_error") or str(outer.get("status", "")).upper() in ("ERROR", "FAILED"):
        msg = str(outer.get("result") or outer.get("error") or outer.get("response") or outer)
        raise RouterError(msg[:600])

    # 1. `structured_output` directo (Claude Code y agy --json-schema)
    if isinstance(outer.get("structured_output"), dict):
        return outer["structured_output"], usage

    # 2. `response` (agy) o `result` (claude) como JSON serializado
    for key in ("response", "result"):
        val = outer.get(key)
        if isinstance(val, dict):
            return val, usage
        if isinstance(val, str) and val.strip():
            parsed = _parse_json_relaxed(val)
            if isinstance(parsed, dict):
                return parsed, usage

    # 3. Si el objeto raíz ya cumple sin envoltorio
    if "conversation_id" not in outer and "session_id" not in outer and "type" not in outer:
        return outer, usage

    msg = str(outer.get("result") or outer.get("response") or "Sin structured_output")
    raise RouterError(msg[:500])


def build_claude_json_cmd(
    exe: str,
    *,
    system: str,
    schema: dict[str, Any],
    model: str,
    effort: str,
    tools: str = "",
) -> list[str]:
    cmd = [
        exe,
        "-p",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema),
        "--system-prompt",
        system,
        "--model",
        model,
        "--effort",
        normalize_effort(effort, "claude_code"),
        "--tools",
        tools,
        "--no-session-persistence",
    ]
    if not any(t.strip().startswith("mcp__") for t in tools.split(",")):
        cmd.insert(cmd.index("--no-session-persistence"), "--strict-mcp-config")
    if tools:
        cmd += ["--allowedTools", tools]
    return cmd


def _agy_model_has_effort(model: str) -> bool:
    """Devuelve True si el nombre del modelo ya incluye sufijo de esfuerzo (-low/-medium/-high/-xhigh)."""
    return bool(re.search(r"-(low|medium|high|xhigh)$", (model or "").strip().lower()))


def build_agy_json_cmd(
    exe: str,
    *,
    prompt_text: str,
    schema: dict[str, Any],
    model: str,
    effort: str,
    timeout_s: int,
    add_dirs: list[Path] | None = None,
) -> list[str]:
    cmd = [
        exe,
        "-p",
        prompt_text,
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema),
        "--model",
        model,
        "--sandbox",
        "--disable-slash-commands",
        "--print-timeout",
        f"{max(30, int(timeout_s))}s",
    ]
    if not _agy_model_has_effort(model):
        cmd += ["--effort", normalize_effort(effort, "agy")]
    for d in add_dirs or []:
        cmd += ["--add-dir", str(d)]
    return cmd


def build_claude_agent_cmd(
    exe: str,
    *,
    prompt: str,
    model: str,
    effort: str,
    tools: str,
    allowed_tools: str,
    add_dirs: list[Path] | None = None,
    output_format: str = "json",
) -> list[str]:
    cmd = [
        exe,
        "-p",
        prompt,
        "--output-format",
        output_format,
        "--model",
        model,
        "--effort",
        normalize_effort(effort, "claude_code"),
        "--tools",
        tools,
        "--allowedTools",
        allowed_tools,
        "--strict-mcp-config",
        "--no-session-persistence",
    ]
    for d in add_dirs or []:
        cmd += ["--add-dir", str(d)]
    return cmd


def build_agy_agent_cmd(
    exe: str,
    *,
    prompt: str,
    model: str,
    effort: str,
    timeout_s: int,
    add_dirs: list[Path] | None = None,
    output_format: str = "json",
) -> list[str]:
    cmd = [
        exe,
        "-p",
        prompt,
        "--output-format",
        output_format,
        "--model",
        model,
        "--mode",
        "accept-edits",
        "--dangerously-skip-permissions",
        "--print-timeout",
        f"{max(60, int(timeout_s))}s",
    ]
    if not _agy_model_has_effort(model):
        cmd += ["--effort", normalize_effort(effort, "agy")]
    for d in add_dirs or []:
        cmd += ["--add-dir", str(d)]
    return cmd


def _run_subprocess_heartbeat(
    cmd: list[str],
    *,
    label: str,
    timeout: int,
    input_text: str | None = None,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    heartbeat_s: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Ejecuta `cmd` emitiendo un heartbeat periódico al log para procesos largos."""
    log.info("▶ %s: ejecutando…", label)
    if getattr(subprocess.run, "__module__", "") != "subprocess":
        kwargs: dict[str, Any] = {"capture_output": True, "text": True, "cwd": cwd, "timeout": timeout}
        if input_text is not None:
            kwargs["input"] = input_text
        if env is not None:
            kwargs["env"] = env
        return subprocess.run(cmd, **kwargs)

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd,
        env=env,
    )
    t0 = time.monotonic()
    first = True
    hb = max(1, int(heartbeat_s))
    while True:
        elapsed = time.monotonic() - t0
        remaining = timeout - elapsed
        if remaining <= 0:
            proc.kill()
            proc.communicate()
            raise subprocess.TimeoutExpired(cmd, timeout)
        step = min(hb, remaining)
        try:
            stdout, stderr = proc.communicate(input=input_text if first else None, timeout=step)
            return subprocess.CompletedProcess(cmd, proc.returncode, stdout=stdout or "", stderr=stderr or "")
        except subprocess.TimeoutExpired:
            first = False
            elapsed_now = int(time.monotonic() - t0)
            if elapsed_now >= timeout:
                proc.kill()
                proc.communicate()
                raise
            log.info("⏳ %s sigue trabajando (%d s)…", label, elapsed_now)


def _run_json_provider(
    provider: str,
    model: str,
    effort: str,
    settings: Settings,
    *,
    system: str,
    prompt: str,
    schema: dict[str, Any],
    max_tokens: int,
    tools: str,
    role: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    if provider == "api":
        from .llm import _ask_api

        return _ask_api(settings, system=system, prompt=prompt, schema=schema, effort=effort, max_tokens=max_tokens), {}

    label = f"{role or 'agente'} ({provider} · {model})"

    if provider == "claude_code":
        exe = find_claude()
        if not exe:
            raise RouterError("No encuentro el comando `claude`. Instala Claude Code o cambia el rol a Antigravity (`agy`).")
        cmd = build_claude_json_cmd(exe, system=system, schema=schema, model=model, effort=effort, tools=tools)
        with tempfile.TemporaryDirectory() as workdir:
            proc = None
            for attempt, limit in enumerate((settings.claude_code_timeout, settings.claude_code_timeout * 2)):
                try:
                    proc = _run_subprocess_heartbeat(cmd, label=label, timeout=limit, input_text=prompt, cwd=workdir)
                    break
                except subprocess.TimeoutExpired as e:
                    if attempt:
                        raise RouterError(f"Claude Code tardó más de {limit} s (dos intentos).") from e
                    log.warning("Claude Code tardó más de %d s; reintento con más tiempo.", limit)
        assert proc is not None
        raw = proc.stdout or proc.stderr or ""
        if not proc.stdout.strip():
            raise RouterError(f"Claude Code sin salida ({proc.returncode}): {raw.strip()[-400:]}")
        try:
            return extract_json_payload(proc.stdout)
        except Exception as e:
            detail = (proc.stderr or proc.stdout).strip()[-500:]
            raise RouterError(f"Claude Code error: {e} | {detail}") from e

    if provider == "agy":
        exe = find_agy()
        if not exe:
            raise RouterError("No encuentro el comando `agy` (Antigravity CLI).")
        combined_prompt = (
            f"<system_instructions>\n{system}\n</system_instructions>\n\n"
            f"{prompt}\n\n"
            "IMPORTANTE: Responde EXCLUSIVAMENTE con JSON válido que cumpla el esquema solicitado."
        )
        if "WebSearch" in tools or "WebFetch" in tools:   # 18 dic 2026: investigador y verificador con Google
            combined_prompt += ("\n\nBÚSQUEDA: usa tu herramienta de búsqueda en Google y abre las páginas antes de "
                                "afirmar un dato (cifras, fechas, estrenos, en qué plataforma se ve en Latinoamérica). "
                                "Prefiere fuentes oficiales y medios conocidos; si no lo confirmas, no lo afirmes.")
        # Si tools incluye Read (p. ej. hojas de contacto en revisión visual), ejecutamos en ROOT para dar contexto seguro
        need_files = any(t.strip() in ("Read", "Glob", "Grep") for t in tools.split(",") if t.strip())
        add_dirs = [ROOT] if need_files else None
        limit = max(120, settings.claude_code_timeout)
        cmd = build_agy_json_cmd(
            exe,
            prompt_text=combined_prompt,
            schema=schema,
            model=model,
            effort=effort,
            timeout_s=limit,
            add_dirs=add_dirs,
        )
        with tempfile.TemporaryDirectory() as workdir:
            cwd = str(ROOT) if need_files else workdir
            try:
                proc = _run_subprocess_heartbeat(cmd, label=label, timeout=limit + 30, cwd=cwd)
            except subprocess.TimeoutExpired as e:
                raise RouterError(f"Antigravity (`agy`) tardó más de {limit} s.") from e
        raw_err = (proc.stderr or "").strip()
        if not (proc.stdout or "").strip():
            raise RouterError(f"Antigravity (`agy`) sin salida ({proc.returncode}): {raw_err[-400:]}")
        try:
            return extract_json_payload(proc.stdout)
        except Exception as e:
            detail = (proc.stderr or proc.stdout).strip()[-500:]
            raise RouterError(f"Antigravity (`agy`) error: {e} | {detail}") from e

    raise RouterError(f"Proveedor desconocido: {provider}")


def ask_json_routed(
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
    """Ejecuta `ask_json` en el proveedor configurado para `role`, con failover automático."""
    route = resolve_route(role, settings, explicit_model=model, explicit_effort=effort)
    t0 = time.monotonic()
    try:
        data, usage = _run_json_provider(
            route.primary_provider,
            route.primary_model,
            route.effort,
            settings,
            system=system,
            prompt=prompt,
            schema=schema,
            max_tokens=max_tokens,
            tools=tools,
            role=route.role,
        )
        record_telemetry(
            role=route.role,
            provider=route.primary_provider,
            model=route.primary_model,
            duration_s=time.monotonic() - t0,
            status="ok",
            kind="json",
            usage=usage,
        )
        return data
    except Exception as primary_err:
        err_txt = str(primary_err)
        dur = time.monotonic() - t0
        record_telemetry(
            role=route.role,
            provider=route.primary_provider,
            model=route.primary_model,
            duration_s=dur,
            status="quota_error" if is_quota_error(err_txt) else "error",
            kind="json",
            error=err_txt,
        )
        can_failover = _debe_cambiar(route, err_txt)
        if not can_failover:
            raise
        log.warning(
            "Failover automático (%s): %s [%s] falló (%s) → cambio a %s [%s]",
            route.role,
            route.primary_provider,
            route.primary_model,
            err_txt[:120],
            route.fallback_provider,
            route.fallback_model,
        )
        t1 = time.monotonic()
        try:
            data, usage = _run_json_provider(
                route.fallback_provider,
                route.fallback_model,
                route.effort,
                settings,
                system=system,
                prompt=prompt,
                schema=schema,
                max_tokens=max_tokens,
                tools=tools,
                role=route.role,
            )
            record_telemetry(
                role=route.role,
                provider=route.fallback_provider,
                model=route.fallback_model,
                duration_s=time.monotonic() - t1,
                status="ok",
                kind="json",
                fallback_from=f"{route.primary_provider}:{route.primary_model}",
                usage=usage,
            )
            return data
        except Exception as fb_err:
            record_telemetry(
                role=route.role,
                provider=route.fallback_provider,
                model=route.fallback_model,
                duration_s=time.monotonic() - t1,
                status="error",
                kind="json",
                fallback_from=f"{route.primary_provider}:{route.primary_model}",
                error=str(fb_err),
            )
            raise


def _run_cli_once(
    provider: str,
    model: str,
    effort: str,
    *,
    prompt: str,
    cwd: Path,
    tools_claude: str,
    allowed_tools_claude: str,
    add_dirs: list[Path] | None,
    timeout: int,
    output_format: str = "json",
) -> tuple[subprocess.CompletedProcess[str], str, dict[str, Any]]:
    if provider == "claude_code":
        exe = find_claude()
        if not exe:
            raise RouterError("No encuentro el comando `claude`.")
        cmd = build_claude_agent_cmd(
            exe,
            prompt=prompt,
            model=model,
            effort=effort,
            tools=tools_claude,
            allowed_tools=allowed_tools_claude,
            add_dirs=add_dirs,
            output_format=output_format,
        )
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    elif provider == "agy":
        exe = find_agy()
        if not exe:
            raise RouterError("No encuentro el comando `agy`.")
        cmd = build_agy_agent_cmd(
            exe,
            prompt=prompt,
            model=model,
            effort=effort,
            timeout_s=timeout,
            add_dirs=add_dirs,
            output_format=output_format,
        )
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout + 30)
    else:
        raise RouterError(f"El modo agente CLI no soporta el proveedor {provider}.")

    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    usage: dict[str, Any] = {}
    terminado_bien = False   # 22 dic 2026: un resultado correcto nunca es "límite" aunque traiga un 429 o "capacity" en el texto
    text_out = (proc.stdout or proc.stderr or "").strip()
    if output_format == "json" and (proc.stdout or "").strip():
        try:
            outer = _parse_json_relaxed(proc.stdout)
            if isinstance(outer, dict):
                usage = outer.get("usage") if isinstance(outer.get("usage"), dict) else {}
                text_out = str(outer.get("result") or outer.get("response") or text_out)
                if outer.get("is_error") or str(outer.get("status", "")).upper() in ("ERROR", "FAILED"):
                    raise RouterError(text_out[:500])
                terminado_bien = proc.returncode == 0 and bool(outer.get("result") or outer.get("response"))
        except RouterError:
            raise
        except Exception:
            pass
    if not terminado_bien and is_quota_error(combined):
        raise RouterError("Límite de uso del modelo alcanzado: " + combined[-300:])
    if proc.returncode != 0 and not text_out:
        raise RouterError(f"{provider} devolvió código {proc.returncode}: {combined[-300:]}")
    return proc, text_out, usage


def run_agent_cli(
    role: str,
    settings: Settings,
    *,
    prompt: str,
    cwd: Path,
    tools_claude: str = "Read,Write,Edit,Glob,Grep,Bash",
    allowed_tools_claude: str = "Read,Write,Edit,Glob,Grep,Bash",
    add_dirs: list[Path] | None = None,
    timeout: int = 1800,
    model_override: str = "",
    output_format: str = "json",
) -> tuple[subprocess.CompletedProcess[str], str, str]:
    """Ejecuta un agente autónomo con archivos/herramientas (Blender, Remotion, Miniaturas) con failover.

    Devuelve `(CompletedProcess, resumen_texto, provider_usado)`.
    """
    route = resolve_route(role, settings, explicit_model=model_override, explicit_effort="high")
    # En agentes autónomos de código/3D, si el backend global pide claude_code/agy, igual respetamos el rol
    if route.primary_provider == "api":
        route.primary_provider = "claude_code" if find_claude() else "agy"
        route.primary_model = _default_model_for(route.primary_provider, settings, model_override)

    t0 = time.monotonic()
    try:
        proc, text_out, usage = _run_cli_once(
            route.primary_provider,
            route.primary_model,
            route.effort,
            prompt=prompt,
            cwd=cwd,
            tools_claude=tools_claude,
            allowed_tools_claude=allowed_tools_claude,
            add_dirs=add_dirs,
            timeout=timeout,
            output_format=output_format,
        )
        record_telemetry(
            role=route.role,
            provider=route.primary_provider,
            model=route.primary_model,
            duration_s=time.monotonic() - t0,
            status="ok",
            kind="agent_cli",
            usage=usage,
        )
        return proc, text_out, route.primary_provider
    except Exception as primary_err:
        err_txt = str(primary_err)
        record_telemetry(
            role=route.role,
            provider=route.primary_provider,
            model=route.primary_model,
            duration_s=time.monotonic() - t0,
            status="quota_error" if is_quota_error(err_txt) else "error",
            kind="agent_cli",
            error=err_txt,
        )
        can_failover = route.fallback_provider in ("claude_code", "agy") and _debe_cambiar(route, err_txt)
        if not can_failover:
            raise
        log.warning(
            "Failover agente CLI (%s): %s [%s] falló (%s) → cambio a %s [%s]",
            route.role,
            route.primary_provider,
            route.primary_model,
            err_txt[:120],
            route.fallback_provider,
            route.fallback_model,
        )
        t1 = time.monotonic()
        try:
            proc, text_out, usage = _run_cli_once(
                route.fallback_provider,
                route.fallback_model,
                route.effort,
                prompt=prompt,
                cwd=cwd,
                tools_claude=tools_claude,
                allowed_tools_claude=allowed_tools_claude,
                add_dirs=add_dirs,
                timeout=timeout,
                output_format=output_format,
            )
            record_telemetry(
                role=route.role,
                provider=route.fallback_provider,
                model=route.fallback_model,
                duration_s=time.monotonic() - t1,
                status="ok",
                kind="agent_cli",
                fallback_from=f"{route.primary_provider}:{route.primary_model}",
                usage=usage,
            )
            return proc, text_out, route.fallback_provider
        except Exception as fb_err:
            record_telemetry(
                role=route.role,
                provider=route.fallback_provider,
                model=route.fallback_model,
                duration_s=time.monotonic() - t1,
                status="error",
                kind="agent_cli",
                fallback_from=f"{route.primary_provider}:{route.primary_model}",
                error=str(fb_err),
            )
            raise
