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


def test_random_topic_and_pipeline_start(tmp_path, monkeypatch):
    local_out = tmp_path / "output"
    archive_out = tmp_path / "legacy_output"
    logs_dir = tmp_path / "logs"
    plantillas = tmp_path / "marca" / "plantillas_temas"
    for d in (local_out, archive_out, logs_dir / "temas", plantillas):
        d.mkdir(parents=True, exist_ok=True)
    (plantillas / "3-facebook.txt").write_text("[FACEBOOK] FINANZAS PROFESIONALES\n", encoding="utf-8")

    cfg_file = tmp_path / "agents_config.json"
    cfg_file.write_text(json.dumps({"legacy_output_dir": str(archive_out), "roles": {}}), encoding="utf-8")

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOCAL_OUT", local_out)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "TEMAS_DIR", logs_dir / "temas")
    monkeypatch.setattr(server, "PIDS_FILE", logs_dir / "studio_pids.json")
    import trendverso.providers_router as pr
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_file)

    client = TestClient(server.app)

    from studio.random_topics import TOPIC_BANK
    fb_styles = {item.get("style") for item in TOPIC_BANK["facebook"]}
    assert fb_styles == {"cifra", "riesgo"}

    for plat in ("facebook", "youtube", "instagram", "tiktok"):
        r = client.get(f"/api/topics/random?platform={plat}")
        assert r.status_code == 200
        data = r.json()
        assert data["ok"] is True
        assert data["platform"] == plat
        assert data["title"]
        if plat == "facebook":
            assert data["style"] in ("cifra", "riesgo")
            assert "Finanzas ·" in data["niche"]

    first = client.get("/api/topics/random?platform=facebook").json()["title"]
    second = client.get("/api/topics/random", params={"platform": "facebook", "exclude": first}).json()["title"]
    assert second != first

    captured = {}

    class DummyProc:
        pid = 99999

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs.get("env", {})
        return DummyProc()

    monkeypatch.setattr(server.subprocess, "Popen", fake_popen)

    start_res = client.post(
        "/api/pipeline/start",
        json={"mode": "mock", "platform": "facebook", "until": "evaluador", "random_topic": True},
    )
    assert start_res.status_code == 200
    body = start_res.json()
    assert body["ok"] is True
    assert body["topic"]["title"]
    assert captured["env"]["TV_PLATAFORMA"] == "facebook"
    nicho_file = Path(captured["env"]["TV_NICHO_FILE"])
    assert nicho_file.exists()
    content = nicho_file.read_text(encoding="utf-8")
    assert "[FACEBOOK] TEMA FIJO:" in content
    assert "FINANZAS PROFESIONALES" in content


def test_latest_log_filter_and_queue_start_guards(tmp_path, monkeypatch):
    logs_dir = tmp_path / "logs"
    temas_dir = logs_dir / "temas"
    rehacer_dir = logs_dir / "rehacer"
    rerender_dir = logs_dir / "rerender"
    for d in (logs_dir, temas_dir, rehacer_dir, rerender_dir):
        d.mkdir(parents=True, exist_ok=True)

    corto_log = logs_dir / "corto-2026-12-18-132303.log"
    corto_log.write_text("13:23:03 trendverso Inicio real\n", encoding="utf-8")
    queue_log = logs_dir / "studio-queue-2026-12-18-132416.log"
    queue_log.write_text("Cola en pausa (logs/PAUSA).\n", encoding="utf-8")
    (logs_dir / "studio.log").write_text("Uvicorn running\n", encoding="utf-8")

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "TEMAS_DIR", temas_dir)
    monkeypatch.setattr(server, "REHACER_DIR", rehacer_dir)
    monkeypatch.setattr(server, "RERENDER_DIR", rerender_dir)
    monkeypatch.setattr(server, "PAUSA_FILE", logs_dir / "PAUSA")
    monkeypatch.setattr(server, "PIDS_FILE", logs_dir / "studio_pids.json")

    assert server._latest_log().name == "corto-2026-12-18-132303.log"

    client = TestClient(server.app)

    # Cola vacía -> HTTP 400
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [])
    empty_res = client.post("/api/pipeline/start", json={"mode": "queue"})
    assert empty_res.status_code == 400

    # Si hay PAUSA y ya hay un proceso corriendo -> quita PAUSA y reporta already_running
    (logs_dir / "PAUSA").write_text("pausa\n", encoding="utf-8")
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [{"pid": 47763, "ppid": 1, "cmd": "python -m trendverso", "meta": {}}])
    running_res = client.post("/api/pipeline/start", json={"mode": "queue"})
    assert running_res.status_code == 200
    body = running_res.json()
    assert body["already_running"] is True
    assert body["unpaused"] is True
    assert body["pid"] == 47763
    assert not (logs_dir / "PAUSA").exists()


def test_compute_status_partial_progress_and_topic_from_proc(tmp_path, monkeypatch):
    logs_dir = tmp_path / "logs"
    nichos_dir = logs_dir / "nichos"
    local_out = tmp_path / "output" / "20261218-133232-live"
    for d in (logs_dir, nichos_dir, local_out):
        d.mkdir(parents=True, exist_ok=True)
    (local_out / "plataforma.txt").write_text("facebook", encoding="utf-8")

    nicho_file = nichos_dir / "001-fb-test.txt"
    nicho_file.write_text("[FACEBOOK] TEMA FIJO: Cobertura cambiaria y activos dolarizados.\n", encoding="utf-8")

    corto_log = logs_dir / "corto-2026-12-18-133232.log"
    corto_log.write_text(
        "13:32:32 trendverso Modo live → /tmp/output/20261218-133232-live\n"
        "13:32:44 trendverso.investigador Investigador: buscando nicho viral…\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "LOCAL_OUT", tmp_path / "output")
    monkeypatch.setattr(server, "TEMAS_DIR", logs_dir / "temas")
    monkeypatch.setattr(server, "REHACER_DIR", logs_dir / "rehacer")
    monkeypatch.setattr(server, "RERENDER_DIR", logs_dir / "rerender")
    monkeypatch.setattr(server, "PAUSA_FILE", logs_dir / "PAUSA")
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [
        {"pid": 55555, "ppid": 1, "cmd": f"bash -c env TV_PLATAFORMA=facebook TV_NICHO_FILE=logs/nichos/001-fb-test.txt", "meta": {}}
    ])
    monkeypatch.setattr(server, "_active_worker", lambda procs: {"name": "agy", "model": "gemini-4-carbon-medium", "pid": 55556, "cpu": 1.5, "elapsed": "02:10"})

    st = server._compute_status()
    assert st["running"] is True
    assert st["progress_pct"] >= 1
    assert st["info"]["title"] == "Cobertura cambiaria y activos dolarizados"
    assert st["active_worker"]["name"] == "agy"


def test_redo_full_run_local_and_archive(tmp_path, monkeypatch):
    local_out = tmp_path / "output"
    archive_out = tmp_path / "legacy_output"
    logs_dir = tmp_path / "logs"
    temas_dir = logs_dir / "temas"
    for d in (local_out, archive_out, temas_dir):
        d.mkdir(parents=True, exist_ok=True)

    run_local = local_out / "20261218-test-local"
    run_local.mkdir()
    (run_local / "story.json").write_text(json.dumps({"title": "Video Local", "hook": "Gancho local"}), encoding="utf-8")
    (run_local / "plataforma.txt").write_text("facebook\n", encoding="utf-8")

    run_arch = archive_out / "20261210-test-archive"
    run_arch.mkdir()
    (run_arch / "story.json").write_text(json.dumps({"title": "Video Archivo"}), encoding="utf-8")

    cfg_file = tmp_path / "agents_config.json"
    cfg_file.write_text(json.dumps({"legacy_output_dir": str(archive_out), "roles": {}}), encoding="utf-8")

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOCAL_OUT", local_out)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "TEMAS_DIR", temas_dir)
    monkeypatch.setattr(server, "PAUSA_FILE", logs_dir / "PAUSA")
    monkeypatch.setattr(server, "PIDS_FILE", logs_dir / "studio_pids.json")
    import trendverso.providers_router as pr
    monkeypatch.setattr(pr, "CONFIG_PATH", cfg_file)

    client = TestClient(server.app)

    # Busy -> encola al inicio sin arrancar otro proceso
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [{"pid": 12345}])
    r_busy = client.post("/api/runs/local/20261218-test-local/redo-full", json={"start_now": True})
    assert r_busy.status_code == 200
    d_busy = r_busy.json()
    assert d_busy["started"] is False
    txt = (temas_dir / d_busy["topic_file"]).read_text(encoding="utf-8")
    assert "[FACEBOOK] TEMA FIJO: Video Local." in txt
    assert "REHACER COMPLETO DESDE CERO" in txt

    # Libre -> arranca script de cola
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [])

    class DummyProc:
        pid = 77777

    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **kw: DummyProc())
    r_start = client.post("/api/runs/local/20261218-test-local/redo-full", json={"start_now": True})
    assert r_start.status_code == 200
    assert r_start.json()["started"] is True
    assert r_start.json()["pid"] == 77777

    # Archive -> solo lectura, crea tema local sin tocar archive_out
    before_files = sorted(p.name for p in run_arch.iterdir())
    r_arch = client.post("/api/runs/archive/20261210-test-archive/redo-full", json={"start_now": False})
    assert r_arch.status_code == 200
    assert r_arch.json()["started"] is False
    assert sorted(p.name for p in run_arch.iterdir()) == before_files


def test_resumed_step_detection_and_overdue_alert(tmp_path, monkeypatch):
    from datetime import datetime, timedelta

    logs_dir = tmp_path / "logs"
    local_out = tmp_path / "output" / "20261218-test-resume"
    for d in (logs_dir, local_out):
        d.mkdir(parents=True, exist_ok=True)
    (local_out / "plataforma.txt").write_text("facebook", encoding="utf-8")

    old_ts = datetime.now() - timedelta(minutes=80)
    log_file = logs_dir / f"corto-{old_ts:%Y-%m-%d-%H%M%S}.log"
    log_file.write_text(
        f"{old_ts:%H:%M:%S} root Hay un video pendiente (20261218-test-resume): lo termino desde 'video' antes de empezar uno nuevo.\n"
        f"{old_ts:%H:%M:%S} trendverso.editor Editor → VoiceGenerator\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOGS", logs_dir)
    monkeypatch.setattr(server, "LOCAL_OUT", tmp_path / "output")
    monkeypatch.setattr(server, "TEMAS_DIR", logs_dir / "temas")
    monkeypatch.setattr(server, "REHACER_DIR", logs_dir / "rehacer")
    monkeypatch.setattr(server, "RERENDER_DIR", logs_dir / "rerender")
    monkeypatch.setattr(server, "PAUSA_FILE", logs_dir / "PAUSA")
    monkeypatch.setattr(server, "_trendverso_processes", lambda: [{"pid": 999, "ppid": 1, "cmd": "python -m trendverso", "meta": {}}])
    monkeypatch.setattr(server, "_active_worker", lambda procs: None)

    st = server._compute_status()
    steps_by_key = {s["key"]: s for s in st["steps"]}
    assert steps_by_key["investigador"]["state"] == "listo"
    assert steps_by_key["productor"]["state"] == "listo"
    assert steps_by_key["guionista"]["state"] == "listo"
    assert steps_by_key["revisor_guion"]["state"] == "listo"
    assert st["current"] == "editor"
    assert steps_by_key["editor"]["overdue"] is True
    assert steps_by_key["editor"]["overtime_s"] > 0
    assert st["overdue_step"] is not None
    assert st["overdue_step"]["key"] == "editor"
    assert any("más tiempo" in r["txt"] or "lleva" in r["txt"] for r in st["recs"])


def test_parte_dos_no_espera_al_investigador():
    from studio.server import _sin_investigador
    e = lambda *q: [{"who": "trendverso." + w, "msg": ""} for w in q]
    assert _sin_investigador(e("productor", "router", "story_writer"))
    assert not _sin_investigador(e("investigador", "router", "productor"))
    assert not _sin_investigador(e("investigador")) and not _sin_investigador([])
