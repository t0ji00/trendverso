import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from studio import server, social_scheduler as ss


def _setup_env(tmp_path, monkeypatch):
    logs = tmp_path / "logs"
    creds = tmp_path / "credentials"
    out = tmp_path / "output"
    for d in (logs, creds, out):
        d.mkdir(parents=True, exist_ok=True)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "META_PAGE_ID=12345\nMETA_PAGE_ACCESS_TOKEN=fake_page_tok\nINSTAGRAM_USER_ID=67890\n",
        encoding="utf-8",
    )
    (creds / "youtube_client_secret.json").write_text('{"installed":{"client_id":"x"}}', encoding="utf-8")
    (creds / "youtube_token_live.json").write_text('{"token":"abc","refresh_token":"def","scopes":["https://www.googleapis.com/auth/youtube.upload"]}', encoding="utf-8")

    monkeypatch.setattr(ss, "ROOT", tmp_path)
    monkeypatch.setattr(ss, "LOGS", logs)
    monkeypatch.setattr(ss, "CONFIG_FILE", logs / "scheduler_config.json")
    monkeypatch.setattr(ss, "JOBS_FILE", logs / "schedule_jobs.json")
    monkeypatch.setattr(ss, "PUBLISHED_FILE", logs / "publicados.json")
    monkeypatch.setattr(ss, "CALENDAR_FILE", logs / "calendario.json")
    # estos videos inventados no tienen marca; la regla «cada video solo en su marca» se prueba en test_cuentas.py
    monkeypatch.setattr(ss, "red_permitida", lambda run, red: True)
    monkeypatch.setattr(ss.cuentas, "conectada", lambda *a, **k: True)
    return out


def test_next_slot_and_metadata_extraction(tmp_path, monkeypatch):
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-100000-finanzas"
    (run / "miniaturas").mkdir(parents=True)
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "miniaturas" / "miniatura_youtube.png").write_bytes(b"png")
    (run / "post_meme.jpg").write_bytes(b"jpg")
    (run / "story.json").write_text(json.dumps({"title": "Finanzas claras", "hashtags": ["finanzas", "ahorro"]}), encoding="utf-8")
    (run / "descripciones.json").write_text(json.dumps({
        "youtube_titulo": "Finanzas claras #Shorts",
        "youtube_descripcion": "Aprende a ahorrar.",
        "facebook": "Video de finanzas",
        "facebook_post": "Yo cuando cobro el 15",
        "instagram": "Reel de finanzas",
    }), encoding="utf-8")

    with patch.object(ss, "_probe_duration", return_value=62.5):
        meta_yt = ss.extract_run_metadata(run, "youtube")
        meta_meme = ss.extract_run_metadata(run, "facebook_meme")
    assert meta_yt["title"] == "Finanzas claras #Shorts"
    assert "Aprende a ahorrar." in meta_yt["caption"]
    assert meta_yt["thumb_path"].endswith("miniatura_youtube.png")
    assert meta_meme["caption"] == "Yo cuando cobro el 15"
    assert meta_meme["meme_path"].endswith("post_meme.jpg")

    s1 = ss.next_available_slot("youtube")
    ss.save_jobs([{"id": "j1", "platform": "youtube", "scheduled_at": s1["scheduled_at"], "status": "scheduled_native"}])
    s2 = ss.next_available_slot("youtube")
    assert s2["scheduled_at"] != s1["scheduled_at"]


def test_youtube_and_meta_native_scheduling_mocked(tmp_path, monkeypatch):
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-100000-demo"
    run.mkdir()
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "miniatura.png").write_bytes(b"png")
    (run / "post_meme.jpg").write_bytes(b"jpg")
    (run / "story.json").write_text(json.dumps({"title": "Demo Video", "hashtags": ["demo"]}), encoding="utf-8")

    future = (datetime.now().astimezone() + timedelta(days=2)).strftime("%Y-%m-%dT08:00")

    # Mock YouTube service
    fake_yt = MagicMock()
    fake_yt.videos.return_value.insert.return_value.execute.return_value = {"id": "yt123"}
    fake_creds = MagicMock(expired=False, valid=True)

    with patch("google.oauth2.credentials.Credentials.from_authorized_user_file", return_value=fake_creds), \
         patch("googleapiclient.discovery.build", return_value=fake_yt), \
         patch("googleapiclient.http.MediaFileUpload", return_value="media_obj"), \
         patch.object(ss, "_probe_duration", return_value=55.0):
        yt_job = ss.schedule_job(
            run_dir=run, run_name=run.name, source="local", platform="youtube",
            scheduled_at=future, dry_run=False,
        )
    assert yt_job["status"] == "scheduled_native"
    assert yt_job["remote_id"] == "yt123"
    insert_kwargs = fake_yt.videos.return_value.insert.call_args.kwargs
    assert insert_kwargs["body"]["status"]["privacyStatus"] == "private"
    assert insert_kwargs["body"]["status"]["publishAt"].endswith("Z")
    assert insert_kwargs["body"]["status"]["containsSyntheticMedia"] is True

    # Mock Facebook Reel native scheduling
    meta_calls = []

    def fake_meta_post(path, tok, **params):
        meta_calls.append(("post", path, params))
        if params.get("upload_phase") == "start":
            return {"video_id": "fbvid1", "upload_url": "https://upload.test/fbvid1"}
        if path.endswith("/media"):
            return {"id": "ig_cont_1", "uri": "https://upload.test/ig_cont_1"}
        if path.endswith("/media_publish"):
            return {"id": "ig_pub_1"}
        return {"success": True}

    with patch.object(ss, "_probe_duration", return_value=60.0), \
         patch.object(ss, "_meta_post", side_effect=fake_meta_post), \
         patch.object(ss, "_meta_upload_binary", return_value={"success": True}), \
         patch.object(ss, "_meta_post_multipart", return_value={"id": "fbpost1"}):
        fb_job = ss.schedule_job(
            run_dir=run, run_name=run.name, source="local", platform="facebook",
            scheduled_at=future, dry_run=False,
        )
    assert fb_job["status"] == "scheduled_native"
    finish = [c for c in meta_calls if c[2].get("upload_phase") == "finish"][0]
    assert finish[2]["video_state"] == "SCHEDULED"
    assert "scheduled_publish_time" in finish[2]

    # Idempotency check: running fb_job again skips API call
    again = ss.execute_job(fb_job["id"], dry_run_override=False)
    assert again["status"] == "published"
    assert "idempotencia" in again["detail"].lower()


def test_los_memes_de_facebook_ya_no_se_programan(tmp_path, monkeypatch):
    import pytest
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261223-100000-sin-meme"
    run.mkdir()
    with pytest.raises(ValueError):
        ss.schedule_job(run_dir=run, run_name=run.name, source="local", platform="facebook_meme", dry_run=True)
    assert "facebook_meme" not in ss.load_scheduler_config()["slots"]


def test_instagram_local_scheduler_process_due_jobs(tmp_path, monkeypatch):
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-100000-ig"
    run.mkdir()
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "story.json").write_text(json.dumps({"title": "IG Test"}), encoding="utf-8")

    past = (datetime.now().astimezone() - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M")
    job = ss.schedule_job(
        run_dir=run, run_name=run.name, source="local", platform="instagram",
        scheduled_at=past, dry_run=False,
    )
    assert job["status"] == "scheduled_local"

    with patch.object(ss, "_meta_post", side_effect=[
        {"id": "ig_c1", "uri": "https://upload.test/ig_c1"},
        {"id": "ig_p1"},
    ]), \
         patch.object(ss, "_meta_upload_binary", return_value={"success": True}), \
         patch.object(ss, "_meta_get", side_effect=[
             {"status_code": "FINISHED"},
             {"permalink": "https://instagram.com/reel/abc"},
         ]):
        ran = ss.process_due_jobs()

    assert len(ran) == 1
    assert ran[0]["status"] == "published"
    assert ran[0]["remote_url"] == "https://instagram.com/reel/abc"


def test_social_fastapi_endpoints(tmp_path, monkeypatch):
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-100000-api"
    run.mkdir()
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "story.json").write_text(json.dumps({"title": "API Video"}), encoding="utf-8")

    monkeypatch.setattr(server, "ROOT", tmp_path)
    monkeypatch.setattr(server, "LOCAL_OUT", out)
    monkeypatch.setattr(server, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(server, "CALENDAR_FILE", tmp_path / "logs" / "calendario.json")

    client = TestClient(server.app)
    assert client.get("/api/social/status").status_code == 200
    assert client.get("/api/social/next-slot?platform=youtube").status_code == 200
    prev = client.get(f"/api/social/preview/local/{run.name}?platform=youtube")
    assert prev.status_code == 200
    assert prev.json()["title"].startswith("API Video")

    # Schedule dry-run
    resp = client.post("/api/social/schedule", json={
        "source": "local",
        "run": run.name,
        "dry_run": True,
        "items": [{"platform": "youtube"}, {"platform": "instagram"}],
    })
    assert resp.status_code == 200
    jobs = resp.json()["jobs"]
    assert len(jobs) == 2
    assert client.delete(f"/api/social/jobs/{jobs[0]['id']}").status_code == 200


def test_meta_insights_recommendations_shorten_and_thumb_compression(tmp_path, monkeypatch):
    import pytest
    from PIL import Image

    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-110000-insights"
    (run / "miniaturas").mkdir(parents=True)
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "post_facebook.jpg").write_bytes(b"jpg")
    (run / "subtitles.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nHola\n", encoding="utf-8")

    # Create noisy >2MB RGBA PNG thumbnail to test Pillow compression
    big_png = run / "miniaturas" / "miniatura_youtube.png"
    import os as _os
    img = Image.frombytes("RGBA", (1280, 720), _os.urandom(1280 * 720 * 4))
    img.save(big_png, format="PNG")
    assert big_png.stat().st_size > 1_900_000

    prep_path, prep_mime = ss._prepare_thumbnail_for_upload(big_png, max_bytes=1_900_000)
    assert prep_mime == "image/jpeg"
    assert prep_path.stat().st_size <= 1_900_000
    if prep_path != big_png:
        prep_path.unlink(missing_ok=True)

    # _best_meme finds post_facebook.jpg
    assert ss._best_meme(run).name == "post_facebook.jpg"

    # auto_shorten_caption stays <= 390 chars and keeps trailing question/tag
    long_cap = ("Esta es una frase bastante larga sobre finanzas personales que explica detalles clave. " * 8) + "\n\n¿Tú qué opinas? #Trendverso"
    short = ss.auto_shorten_caption(long_cap, max_chars=390)
    assert len(short) <= 390
    assert "#Trendverso" in short

    # evaluate_recommendations checks
    recs_bad = ss.evaluate_recommendations("facebook", "Texto sin pregunta " * 30, 48.0, None, None, None)
    by_id_bad = {r["id"]: r for r in recs_bad}
    assert by_id_bad["duration_sweet_spot"]["status"] == "warn"
    assert by_id_bad["caption_length"]["status"] == "warn"
    assert by_id_bad["engagement_cta"]["status"] == "warn"
    assert by_id_bad["closed_captions"]["status"] == "warn"
    assert by_id_bad["thumbnail"]["status"] == "fail"

    recs_good = ss.evaluate_recommendations(
        "facebook", "Gancho corto. ¿A ti también te pasa? #Trendverso", 75.0,
        big_png, run / "subtitles.srt", run / "post_facebook.jpg",
    )
    assert all(r["status"] == "ok" for r in recs_good)

    # Empty caption is rejected when scheduling
    with pytest.raises(ValueError, match="descripción"):
        ss.schedule_job(
            run_dir=run, run_name=run.name, source="local", platform="facebook",
            caption="   ", dry_run=True,
        )


def test_facebook_reel_attaches_srt_captions_and_thumbnail(tmp_path, monkeypatch):
    out = _setup_env(tmp_path, monkeypatch)
    run = out / "20261218-120000-fb-srt"
    (run / "miniaturas").mkdir(parents=True)
    (run / "video.mp4").write_bytes(b"mp4bytes")
    (run / "miniaturas" / "miniatura_facebook.png").write_bytes(b"png")
    (run / "subtitles.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nHola\n", encoding="utf-8")
    (run / "story.json").write_text(json.dumps({"title": "FB SRT"}), encoding="utf-8")

    multipart_urls = []

    def fake_mp(url, tok, files, **params):
        multipart_urls.append((url, list(files.keys()), params))
        return {"id": "ok1"}

    def fake_post(path, tok, **params):
        if params.get("upload_phase") == "start":
            return {"video_id": "fbvid99", "upload_url": "https://upload.test/fbvid99"}
        return {"success": True}

    future = (datetime.now().astimezone() + timedelta(days=1)).strftime("%Y-%m-%dT09:00")
    with patch.object(ss, "_probe_duration", return_value=72.0), \
         patch.object(ss, "_meta_post", side_effect=fake_post), \
         patch.object(ss, "_meta_upload_binary", return_value={"success": True}), \
         patch.object(ss, "_meta_post_multipart", side_effect=fake_mp):
        job = ss.schedule_job(
            run_dir=run, run_name=run.name, source="local", platform="facebook",
            scheduled_at=future, caption="Texto corto ¿qué opinas? #Trendverso", dry_run=False,
        )
    assert job["thumb_applied"] is True
    assert job["captions_applied"] is True
    assert any(u.endswith("/fbvid99/thumbnails") for u, _, _ in multipart_urls)
    assert any(u.endswith("/fbvid99/captions") and "captions_file" in keys for u, keys, _ in multipart_urls)
