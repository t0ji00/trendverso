"""Subida automática a Instagram: rescate de ProcessingFailedError, reintentos e historia posterior al reel."""
import json
from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from studio import social_scheduler as ss

MALO = RuntimeError('Meta subida rechazada: {"type":"ProcessingFailedError"}')


@pytest.mark.parametrize("subidas,estados,esperado", [
    ([{}], ["FINISHED"], "c1"),
    ([MALO], ["FINISHED"], "c1"),
    ([MALO, {}], ["IN_PROGRESS", "FINISHED"], "c1"),
    ([MALO, MALO, {}], ["IN_PROGRESS", "ERROR", "FINISHED"], "c2"),
    ([MALO] * 6, ["ERROR"] * 6, None),
])
def test_rescate(tmp_path, subidas, estados, esperado):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    n = iter(range(1, 9))
    with patch.object(ss, "_meta_post", side_effect=lambda *a, **k: {"id": f"c{next(n)}"}), \
         patch.object(ss, "_meta_upload_binary", side_effect=subidas), \
         patch.object(ss, "_ig_estado", side_effect=estados), \
         patch.object(ss, "_copia_ligera", side_effect=lambda a, b, c=1080: b.write_bytes(b"y")):
        if esperado:
            assert ss._ig_subir("ig", "t", {}, v) == esperado
        else:
            with pytest.raises(RuntimeError):
                ss._ig_subir("ig", "t", {}, v)


def _cola(tmp_path, monkeypatch):
    monkeypatch.setattr(ss, "JOBS_FILE", tmp_path / "jobs.json")
    monkeypatch.setattr(ss, "CALENDAR_FILE", tmp_path / "cal.json")
    monkeypatch.setattr(ss, "PUBLISHED_FILE", tmp_path / "pub.json")
    monkeypatch.setattr(ss, "load_scheduler_config", lambda: {"auto_scheduler_enabled": True})
    hora = (datetime.now(ss.RD_TZ) - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M")
    ss.JOBS_FILE.write_text(json.dumps([{
        "id": "j1", "platform": "instagram", "status": "scheduled_local", "scheduled_at": hora, "dry_run": False,
        "source": "local", "run_name": "r", "video_path": "x", "attempts": 0,
    }]))


def test_publica_una_vez_y_luego_historia(tmp_path, monkeypatch):
    _cola(tmp_path, monkeypatch)
    ok = {"status": "published", "remote_id": "1", "remote_url": "u", "detail": "reel"}
    with patch.object(ss, "_run_publisher", return_value=ok) as pub, \
         patch.object(ss, "publish_instagram_story", side_effect=RuntimeError("x")) as his:
        assert ss.process_due_jobs()[0]["status"] == "published"
        assert ss.process_due_jobs() == []
    assert pub.call_count == 1 and his.call_count == 1


def test_reintenta_hasta_tres(tmp_path, monkeypatch):
    _cola(tmp_path, monkeypatch)
    with patch.object(ss, "_run_publisher", side_effect=RuntimeError("x")) as pub:
        for _ in range(5):
            ss.process_due_jobs()
    assert pub.call_count == 3 and ss.load_jobs()[0]["status"] == "failed"



def _manana(tmp_path, monkeypatch, minutos=120):
    v = tmp_path / "v.mp4"
    v.write_bytes(b"x")
    for n, f in (("JOBS_FILE", "jobs.json"), ("CALENDAR_FILE", "cal.json"), ("PUBLISHED_FILE", "pub.json")):
        monkeypatch.setattr(ss, n, tmp_path / f)
    monkeypatch.setattr(ss, "LOGS", tmp_path)
    monkeypatch.setattr(ss, "_meta_creds_job", lambda j, e: ("pag", "t", "ig"))
    hora = (datetime.now(ss.RD_TZ) + timedelta(minutes=minutos)).strftime("%Y-%m-%dT%H:%M")
    ss.JOBS_FILE.write_text(json.dumps([{"id": "j1", "platform": "instagram", "status": "scheduled_local", "scheduled_at": hora,
                                         "dry_run": False, "source": "local", "run_name": "r", "video_path": str(v), "caption": "hola", "attempts": 0}]))


def test_prepara_por_adelantado_y_a_su_hora_solo_publica(tmp_path, monkeypatch):
    _manana(tmp_path, monkeypatch)
    with patch.object(ss, "_meta_post", return_value={"id": "c1"}) as post, patch.object(ss, "_meta_upload_binary", side_effect=MALO) as sube, \
         patch.object(ss, "_meta_get", return_value={"status_code": "FINISHED"}):
        assert ss.preparar_instagram() == "subido j1"
        assert ss.preparar_instagram() == "al día" and ss._ig_preparados()["j1"]["estado"] == "procesando"
        p = ss._ig_preparados()["j1"]
        ss._guardar_preparado("j1", {**p, "revisado": 0})
        ss.preparar_instagram()
        assert ss._ig_preparados()["j1"]["estado"] == "listo" and sube.call_count == 1
        assert not any("media_publish" in str(c) for c in post.call_args_list)
    job = ss.load_jobs()[0]
    with patch.object(ss, "_ig_estado", return_value="FINISHED"), patch.object(ss, "_ig_subir") as subir, \
         patch.object(ss, "_meta_post", return_value={"id": "m1"}) as post, patch.object(ss, "_meta_get", return_value={"permalink": "u"}):
        assert ss.publish_instagram_reel(job)["status"] == "published"
        assert post.call_args.kwargs["creation_id"] == "c1" and not subir.called
        assert ss._ig_listo({**job, "caption": "otro"}, "ig", "t") is None


def test_preparar_reenvia_y_baja_de_version(tmp_path, monkeypatch):
    _manana(tmp_path, monkeypatch)
    anchos = []
    with patch.object(ss, "_meta_post", return_value={"id": "c1"}), patch.object(ss, "_meta_upload_binary", side_effect=MALO) as sube, \
         patch.object(ss, "_copia_ligera", side_effect=lambda a, b, c=1080: (anchos.append(c), b.write_bytes(b"y"), b)[2]), \
         patch.object(ss, "_meta_get", return_value={"status_code": "IN_PROGRESS"}):
        hechos = []
        for _ in range(22):
            hechos.append(ss.preparar_instagram().split()[0])
            ss._guardar_preparado("j1", {**ss._ig_preparados()["j1"], "revisado": 0})
    # 3 versiones (original, 720, 720), cada una con 6 envíos del mismo archivo; después se rinde.
    assert hechos[:7] == ["subido"] + ["reenviado"] * 5 + ["subido"] and hechos[-1] == "al"
    assert anchos == [720] and sube.call_count == 18   # la copia ligera se hace una vez y se reutiliza
    ss._guardar_preparado("j1", None)
    with patch.object(ss, "_meta_post", side_effect=RuntimeError("Meta HTTP 403: (#4) Application request limit reached")):
        assert "pausa" in ss.preparar_instagram() and "pausa" in ss.preparar_instagram()


def test_no_prepara_lo_lejano_ni_lo_inmediato(tmp_path, monkeypatch):
    for m in (5, 60 * 20):
        _manana(tmp_path, monkeypatch, m)
        assert ss.preparar_instagram() == "al día"
