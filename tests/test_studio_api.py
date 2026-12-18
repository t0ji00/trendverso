import json
from pathlib import Path

from fastapi.testclient import TestClient

from studio import server


def test_studio_api_endpoints(tmp_path, monkeypatch):
    local_out = tmp_path / "output"
    archive_out = tmp_path / "legacy_output"
    logs_dir = tmp_path / "logs"
    temas_dir = logs_dir / "temas"
    rehacer_dir = logs_dir / "rehacer"
    rerender_dir = logs_dir / "rerender"
    marca_dir = tmp_path / "marca"
    for d in (local_out, archive_out, temas_dir, rehacer_dir, rerender_dir, marca_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Crear run local y run archivo
    run_local = local_out / "20261218-test-local"
    run_local.mkdir()
    (run_local / "story.json").write_text(json.dumps({
        "title": "Video Local",
        "scenes": [{"index": 0, "lines": [{"text": "Hola", "say": "Hola"}]}],
    }), encoding="utf-8")

    run_arch = archive_out / "20261210-test-archive"
    run_arch.mkdir()
    (run_arch / "story.json").write_text(json.dumps({"title": "Video Archivo", "scenes": []}), encoding="utf-8")

    brand_pipeline = marca_dir / "pipeline.md"
    brand_pipeline.write_text("# Reglas iniciales\n", encoding="utf-8")

    cfg_file = tmp_path / "agents_config.json"
    cfg_file.write_text(json.dumps({
        "auto_failover": True,
        "legacy_output_dir": str(archive_out),
        "roles": {
            "guionista": {"label": "Guionista", "team": "3", "provider": "claude_code", "model": "sonnet", "effort": "medium", "fallback_provider": "agy", "fallback_model": "gemini-4-neon-high", "description": "x"}
        },
    }), encoding="utf-8")

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOCAL_OUT", local_out)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "TEMAS_DIR", temas_dir)
    monkeypatch.setattr(server, "REHACER_DIR", rehacer_dir)
    monkeypatch.setattr(server, "RERENDER_DIR", rerender_dir)
    monkeypatch.setattr(server, "PAUSA_FILE", logs_dir / "PAUSA")
    monkeypatch.setattr(server, "PIDS_FILE", logs_dir / "studio_pids.json")
    monkeypatch.setattr(server, "CALENDAR_FILE", logs_dir / "calendario.json")
    monkeypatch.setattr(server, "BRAND_FILES", {"pipeline": {"path": brand_pipeline, "label": "Pipeline", "desc": "d"}})

    import trendverso.providers_router as pr
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_file)

    client = TestClient(server.app)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/status").status_code == 200

    # Queue CRUD
    q = client.post("/api/queue/topics", json={"platform": "facebook", "title": "Finanzas 1", "prompt": "demo", "animation": "hf:film", "cierre": "", "voice_mode": "default"})
    assert q.status_code == 200
    fname = q.json()["name"]
    assert len(client.get("/api/queue").json()["temas"]) == 1
    assert client.delete(f"/api/queue/topics/{fname}").status_code == 200
    assert len(client.get("/api/queue").json()["temas"]) == 0

    # Pause toggle
    assert client.post("/api/pipeline/pause", json={"paused": True}).json()["paused"] is True
    assert client.post("/api/pipeline/pause", json={"paused": False}).json()["paused"] is False

    # Agents get/put
    ag = client.get("/api/agents")
    assert ag.status_code == 200
    cfg = ag.json()["config"]
    cfg["roles"]["guionista"]["provider"] = "agy"
    assert client.put("/api/agents", json=cfg).status_code == 200
    assert client.get("/api/agents").json()["config"]["roles"]["guionista"]["provider"] == "agy"

    # Runs & archive read-only protection
    runs = client.get("/api/runs?source=all").json()["items"]
    assert {r["source"] for r in runs} == {"local", "archive"}
    # Attempt to patch archive run -> 404 (not in local)
    bad_patch = client.post("/api/runs/20261210-test-archive/patch-line", json={"scene_index": 0, "line_index": 0, "text": "x", "say": "x", "action": "save_only"})
    assert bad_patch.status_code == 404

    ok_patch = client.post("/api/runs/20261218-test-local/patch-line", json={"scene_index": 0, "line_index": 0, "text": "Nuevo", "say": "Nuevo", "action": "save_only"})
    assert ok_patch.status_code == 200
    assert ok_patch.json()["story"]["scenes"][0]["lines"][0]["text"] == "Nuevo"

    # Calendar
    assert client.post("/api/calendar/item", json={"title": "Test", "platform": "youtube", "date": "2026-12-19", "time": "08:00"}).status_code == 200
    assert len(client.get("/api/calendar").json()["items"]) == 1
    assert client.delete("/api/calendar/item/0").status_code == 200

    # Brand files
    assert client.get("/api/brand/files").status_code == 200
    assert client.put("/api/brand/file/pipeline", json={"content": "# Actualizado\n"}).status_code == 200
    assert brand_pipeline.with_suffix(".md.bak").exists()
