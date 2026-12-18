"""Servidor MCP local (stdio JSON-RPC 2.0) para controlar Trendverso Studio desde Antigravity o Claude Code."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.server import (  # noqa: E402
    PauseReq,
    TopicCreateReq,
    _compute_status,
    _list_queue,
    _resolve_run_dir,
    api_agents_get,
    api_agents_put,
    api_pipeline_pause,
    api_queue_add,
    api_runs,
)
from studio.social_scheduler import check_connections, schedule_job  # noqa: E402
from trendverso.providers_router import load_agents_config, save_agents_config  # noqa: E402

TOOLS = [
    {
        "name": "trendverso_status",
        "description": "Devuelve el estado en vivo de Trendverso Studio: agente actual, pasos completados, cola y telemetría.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "trendverso_list_queue",
        "description": "Lista los temas pendientes en cola, videos por rehacer, re-renders y si la cola está en pausa.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "trendverso_add_topic",
        "description": "Encola un nuevo tema en Trendverso Studio para YouTube, Facebook, Instagram o TikTok.",
        "inputSchema": {
            "type": "object",
            "required": ["platform", "title"],
            "properties": {
                "platform": {"type": "string", "enum": ["youtube", "facebook", "instagram", "tiktok"]},
                "title": {"type": "string"},
                "prompt": {"type": "string"},
                "animation": {"type": "string"},
                "cierre": {"type": "string"},
            },
        },
    },
    {
        "name": "trendverso_toggle_pause",
        "description": "Activa o desactiva la pausa de la cola (logs/PAUSA).",
        "inputSchema": {
            "type": "object",
            "required": ["paused"],
            "properties": {"paused": {"type": "boolean"}},
        },
    },
    {
        "name": "trendverso_set_agent_provider",
        "description": "Cambia el proveedor (claude_code | agy) y modelo de uno de los 14 agentes de Trendverso.",
        "inputSchema": {
            "type": "object",
            "required": ["role", "provider"],
            "properties": {
                "role": {"type": "string"},
                "provider": {"type": "string", "enum": ["claude_code", "agy", "auto"]},
                "model": {"type": "string"},
            },
        },
    },
    {
        "name": "trendverso_list_runs",
        "description": "Lista los videos generados en trendverso/output y el archivo de solo lectura de Redes Sociales.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "enum": ["all", "local", "archive"]},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "trendverso_social_status",
        "description": "Consulta el estado de conexión de YouTube, Facebook e Instagram y la configuración del programador.",
        "inputSchema": {
            "type": "object",
            "properties": {"verify": {"type": "boolean"}},
        },
    },
    {
        "name": "trendverso_schedule_video",
        "description": "Programa un video en YouTube, Facebook Reel, Meme Facebook o Instagram (por defecto en dry_run=true por seguridad).",
        "inputSchema": {
            "type": "object",
            "required": ["run", "platforms"],
            "properties": {
                "run": {"type": "string"},
                "source": {"type": "string", "enum": ["local", "archive"]},
                "platforms": {"type": "array", "items": {"type": "string", "enum": ["youtube", "facebook", "facebook_meme", "instagram"]}},
                "scheduled_at": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "trendverso_status":
        return _compute_status()
    if name == "trendverso_list_queue":
        return _list_queue()
    if name == "trendverso_add_topic":
        return api_queue_add(
            TopicCreateReq(
                platform=args.get("platform", "facebook"),
                title=args["title"],
                prompt=args.get("prompt", ""),
                animation=args.get("animation", ""),
                cierre=args.get("cierre", ""),
            )
        )
    if name == "trendverso_toggle_pause":
        return api_pipeline_pause(PauseReq(paused=bool(args["paused"])))
    if name == "trendverso_set_agent_provider":
        cfg = load_agents_config()
        role = args["role"]
        if role not in (cfg.get("roles") or {}):
            raise ValueError(f"Rol desconocido: {role}. Disponibles: {', '.join(cfg.get('roles', {}))}")
        cfg["roles"][role]["provider"] = args["provider"]
        if args.get("model"):
            cfg["roles"][role]["model"] = args["model"]
        save_agents_config(cfg)
        return {"ok": True, "role": role, "config": cfg["roles"][role]}
    if name == "trendverso_list_runs":
        return api_runs(source=args.get("source", "all"), limit=int(args.get("limit", 25)))
    if name == "trendverso_social_status":
        return check_connections(verify_live=bool(args.get("verify", False)))
    if name == "trendverso_schedule_video":
        src = args.get("source", "local")
        run_dir = _resolve_run_dir(src, args["run"])
        dry = bool(args.get("dry_run", True))
        jobs = [
            schedule_job(
                run_dir=run_dir,
                run_name=run_dir.name,
                source=src,
                platform=p,
                scheduled_at=args.get("scheduled_at") or None,
                dry_run=dry,
            )
            for p in (args.get("platforms") or [])
        ]
        return {"ok": True, "jobs": jobs}
    raise ValueError(f"Herramienta desconocida: {name}")


def _reply(msg_id: Any, result: Any = None, error: dict[str, Any] | None = None) -> None:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}

        if method == "initialize":
            _reply(
                msg_id,
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "trendverso-studio", "version": "1.0.0"},
                },
            )
        elif method == "notifications/initialized":
            continue
        elif method == "ping":
            _reply(msg_id, {})
        elif method == "tools/list":
            _reply(msg_id, {"tools": TOOLS})
        elif method == "tools/call":
            tool_name = params.get("name", "")
            tool_args = params.get("arguments") or {}
            try:
                res = _call_tool(tool_name, tool_args)
                _reply(
                    msg_id,
                    {
                        "content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, default=str, indent=2)}],
                        "isError": False,
                    },
                )
            except Exception as e:
                _reply(
                    msg_id,
                    {
                        "content": [{"type": "text", "text": f"Error: {e}"}],
                        "isError": True,
                    },
                )
        elif msg_id is not None:
            _reply(msg_id, error={"code": -32601, "message": f"Method not found: {method}"})


if __name__ == "__main__":
    main()
