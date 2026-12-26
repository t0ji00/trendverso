import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from trendverso.config import Settings
from trendverso import providers_router as pr


def test_build_claude_and_agy_commands():
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    cc = pr.build_claude_json_cmd("/usr/bin/claude", system="sys", schema=schema, model="opus", effort="high", tools="WebSearch")
    assert "/usr/bin/claude" in cc
    assert "--json-schema" in cc
    assert "--system-prompt" in cc
    assert "--allowedTools" in cc

    ac = pr.build_agy_json_cmd(
        "/Users/test/.local/bin/agy",
        prompt_text="hola",
        schema=schema,
        model="gemini-4-neon-high",
        effort="xhigh",
        timeout_s=120,
    )
    assert ac[0] == "/Users/test/.local/bin/agy"
    assert "--output-format" in ac and "json" in ac
    assert "--json-schema" in ac
    assert "--model" in ac and "gemini-4-neon-high" in ac
    assert "--effort" not in ac
    assert "--sandbox" in ac
    assert "--dangerously-skip-permissions" not in ac

    ac_no_suffix = pr.build_agy_json_cmd(
        "/Users/test/.local/bin/agy",
        prompt_text="hola",
        schema=schema,
        model="gemini-4-neon",
        effort="xhigh",
        timeout_s=120,
    )
    assert "--effort" in ac_no_suffix and "xhigh" in ac_no_suffix


def test_extract_json_payload_variants():
    # Direct structured_output from agy
    out, usage = pr.extract_json_payload(json.dumps({
        "status": "SUCCESS",
        "structured_output": {"ok": True, "n": 3},
        "usage": {"total_tokens": 120},
    }))
    assert out == {"ok": True, "n": 3}
    assert usage["total_tokens"] == 120

    # Fenced JSON in result string
    out2, _ = pr.extract_json_payload(json.dumps({
        "result": "```json\n{\"hello\": \"world\"}\n```",
    }))
    assert out2 == {"hello": "world"}

    # Repeated JSON objects in response string
    out3, _ = pr.extract_json_payload(json.dumps({
        "status": "SUCCESS",
        "response": "{\"a\":1}{\"a\":1}\n",
    }))
    assert out3 == {"a": 1}


def test_quota_detection():
    assert pr.is_quota_error("You've hit your limit · resets 2:30am")
    assert pr.is_quota_error("HTTP 429 RESOURCE_EXHAUSTED")
    assert pr.is_quota_error("Individual quota reached. Please upgrade your subscription to increase your limits.")
    assert not pr.is_quota_error("SyntaxError on line 4")


def test_failover_claude_to_agy_and_telemetry(tmp_path, monkeypatch):
    cfg_path = tmp_path / "agents_config.json"
    tel_path = tmp_path / "telemetry.jsonl"
    cfg_path.write_text(json.dumps({
        "auto_failover": True,
        "default_primary": "claude_code",
        "default_fallback": "agy",
        "roles": {
            "guionista": {
                "provider": "claude_code",
                "model": "sonnet",
                "effort": "medium",
                "fallback_provider": "agy",
                "fallback_model": "gemini-4-neon-high",
            }
        },
    }), encoding="utf-8")
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_path)
    monkeypatch.setattr(pr, "TELEMETRY_PATH", tel_path)
    monkeypatch.setattr(pr, "find_claude", lambda: "/usr/bin/claude")
    monkeypatch.setattr(pr, "find_agy", lambda: "/usr/bin/agy")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd[0])
        if "claude" in cmd[0]:
            return subprocess.CompletedProcess(
                cmd, 1,
                stdout=json.dumps({"is_error": True, "result": "You've hit your limit · resets 4pm"}),
                stderr="",
            )
        return subprocess.CompletedProcess(
            cmd, 0,
            stdout=json.dumps({"status": "SUCCESS", "structured_output": {"title": "OK"}, "usage": {"total_tokens": 50}}),
            stderr="",
        )

    settings = Settings(mode="live", llm_backend="auto")
    with patch("subprocess.run", side_effect=fake_run):
        res = pr.ask_json_routed(
            settings,
            system="sys",
            prompt="haz un guion",
            schema={"type": "object"},
            role="guionista",
        )
    assert res == {"title": "OK"}
    assert len(calls) == 2
    assert "claude" in calls[0] and "agy" in calls[1]
    lines = [json.loads(x) for x in tel_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    assert lines[0]["status"] == "quota_error"
    assert lines[1]["status"] == "ok"
    assert lines[1]["fallback_from"] == "claude_code:sonnet"


def test_failover_agy_to_claude_for_agent_cli(tmp_path, monkeypatch):
    cfg_path = tmp_path / "agents_config.json"
    tel_path = tmp_path / "telemetry.jsonl"
    cfg_path.write_text(json.dumps({
        "auto_failover": True,
        "roles": {
            "animador": {
                "provider": "agy",
                "model": "gemini-4-neon-xhigh",
                "effort": "high",
                "fallback_provider": "claude_code",
                "fallback_model": "opus",
            }
        },
    }), encoding="utf-8")
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_path)
    monkeypatch.setattr(pr, "TELEMETRY_PATH", tel_path)
    monkeypatch.setattr(pr, "find_claude", lambda: "/usr/bin/claude")
    monkeypatch.setattr(pr, "find_agy", lambda: "/usr/bin/agy")

    def fake_run(cmd, **kwargs):
        if "agy" in cmd[0]:
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="429 rate limit exceeded")
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"result": "Animación lista"}), stderr="")

    settings = Settings(mode="live", llm_backend="auto")
    with patch("subprocess.run", side_effect=fake_run):
        _, txt, used = pr.run_agent_cli("animador", settings, prompt="anima", cwd=tmp_path)
    assert used == "claude_code"
    assert "Animación lista" in txt


def test_run_subprocess_heartbeat_emits_log_and_returns_output(caplog):
    import sys

    caplog.set_level("INFO", logger="trendverso.router")
    cmd = [sys.executable, "-c", "import time, sys; time.sleep(0.25); sys.stdout.write('hecho')"]
    res = pr._run_subprocess_heartbeat(cmd, label="test-agent (agy)", timeout=5, heartbeat_s=0.1)
    assert res.returncode == 0
    assert res.stdout == "hecho"
    assert "▶ test-agent (agy): ejecutando" in caplog.text


def test_respaldo_mismo_proveedor_otro_modelo(tmp_path, monkeypatch):
    """22 dic 2026: si Sonnet 5.6 no está disponible, el mismo Claude sigue con el modelo de respaldo."""
    cfg_path = tmp_path / "agents_config.json"
    cfg_path.write_text(json.dumps({"auto_failover": True, "roles": {"guionista": {
        "provider": "claude_code", "model": "claude-sonnet-5-6", "effort": "medium",
        "fallback_provider": "claude_code", "fallback_model": "sonnet"}, "verificador": {
        "provider": "claude_code", "model": "haiku", "fallback_provider": "claude_code", "fallback_model": "haiku"}}}),
        encoding="utf-8")
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_path)
    monkeypatch.setattr(pr, "TELEMETRY_PATH", tmp_path / "t.jsonl")
    monkeypatch.setattr(pr, "find_claude", lambda: "/usr/bin/claude")
    usados = []

    def fake_run(cmd, **kwargs):
        m = cmd[cmd.index("--model") + 1]
        usados.append(m)
        if m == "claude-sonnet-5-6":
            return subprocess.CompletedProcess(cmd, 1, stdout=json.dumps(
                {"is_error": True, "result": "There's an issue with the selected model (claude-sonnet-5-6)."}), stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"result": "listo"}), stderr="")

    settings = Settings(mode="live", llm_backend="auto")
    with patch("subprocess.run", side_effect=fake_run):
        _, txt, usado = pr.run_agent_cli("guionista", settings, prompt="x", cwd=tmp_path)
    assert usados == ["claude-sonnet-5-6", "sonnet"] and usado == "claude_code" and "listo" in txt
    assert pr.resolve_route("verificador", settings).fallback_provider == ""
    assert not pr.is_model_error("SyntaxError on line 4")


def test_resultado_correcto_no_es_limite(tmp_path, monkeypatch):
    """22 dic 2026: un trabajo terminado con un «429» suelto en sus datos se marcaba como límite y el video volvía a la cola."""
    cfg_path = tmp_path / "agents_config.json"
    cfg_path.write_text(json.dumps({"roles": {"animador": {"provider": "claude_code", "model": "opus",
                        "fallback_provider": "claude_code", "fallback_model": "opus"}}}), encoding="utf-8")
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_path)
    monkeypatch.setattr(pr, "TELEMETRY_PATH", tmp_path / "t.jsonl")
    monkeypatch.setattr(pr, "find_claude", lambda: "/usr/bin/claude")
    bien = json.dumps({"is_error": False, "result": "Listo, cuadro 429 y capacity revisados", "duration_ms": 429})
    malo = json.dumps({"is_error": True, "result": "You've hit your 5-hour limit · resets 3pm"})
    settings = Settings(mode="live", llm_backend="auto")
    with patch("subprocess.run", return_value=subprocess.CompletedProcess(["claude"], 0, stdout=bien, stderr="")):
        assert "Listo" in pr.run_agent_cli("animador", settings, prompt="x", cwd=tmp_path)[1]
    with patch("subprocess.run", return_value=subprocess.CompletedProcess(["claude"], 1, stdout=malo, stderr="")):
        try:
            pr.run_agent_cli("animador", settings, prompt="x", cwd=tmp_path)
            assert False, "debía fallar"
        except pr.RouterError as e:
            assert pr.is_quota_error(str(e))
