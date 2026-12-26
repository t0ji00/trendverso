"""Tres marcas: cada video va solo a las cuentas de su marca y nunca cae en el canal de otra."""
import json

import pytest

from studio import cuentas as C
from studio import social_scheduler as ss


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path)
    for n, f in (("JOBS_FILE", "j.json"), ("CALENDAR_FILE", "c.json"), ("PUBLISHED_FILE", "p.json"), ("CONFIG_FILE", "cfg.json")):
        monkeypatch.setattr(ss, n, tmp_path / f)
    monkeypatch.setattr(ss, "_read_env_dict", lambda: {"META_PAGE_ID": "FIN", "META_PAGE_ACCESS_TOKEN": "t", "INSTAGRAM_USER_ID": "IGM"})
    return tmp_path


def _run(base, origen):
    d = base / f"20261222-{origen}"
    d.mkdir()
    (d / "plataforma.txt").write_text(origen)
    (d / "video.mp4").write_bytes(b"x")
    (d / "story.json").write_text(json.dumps({"title": origen, "caption": "hola"}))
    return d


def test_marca_por_origen(base):
    assert {o: C.marca_de_run(_run(base, o)) for o in ("facebook", "youtube", "instagram")} == {
        "facebook": "finanzas", "youtube": "cine", "instagram": "marvel"}


def test_sin_conectar_no_cae_en_otra_cuenta(base):
    env = ss._read_env_dict()
    assert C.creds_meta("finanzas", "facebook", env)[0] == "FIN"
    assert C.creds_meta("marvel", "instagram", env)[2] == "IGM"
    for marca, red in (("cine", "facebook"), ("marvel", "facebook"), ("cine", "instagram"), ("finanzas", "instagram"), ("cine", "youtube"), ("finanzas", "youtube")):
        assert not C.conectada(marca, red, env)
    with pytest.raises(RuntimeError):
        ss._youtube_token_job({"platform": "youtube", "marca": "cine"}, env)
    ss.save_scheduler_config({"global_dry_run": False})
    with pytest.raises(ValueError):
        ss.schedule_job(run_dir=_run(base, "youtube"), run_name="r", source="local", platform="youtube", dry_run=False)


def test_huecos_independientes_por_marca(base):
    a = ss.next_available_slot("youtube", marca="marvel")["scheduled_at"]
    ss.save_jobs([{"id": "1", "platform": "youtube", "marca": "marvel", "scheduled_at": a, "status": "scheduled_native"}])
    assert ss.next_available_slot("youtube", marca="marvel")["scheduled_at"] != a
    assert ss.next_available_slot("youtube", marca="cine")["scheduled_at"] == a


def test_conectar_meta_usa_la_pagina_vinculada(base):
    (base / "studio").mkdir()
    (base / "studio" / "cuentas.json").write_text(json.dumps({
        "finanzas": {"facebook": "fin", "instagram": "igfin"}, "marvel": {"facebook": "mar", "instagram": "igmar"}}))
    paginas = {"data": [{"id": "1", "name": "F", "username": "Fin", "access_token": "tf", "instagram_business_account": {"id": "9", "username": "igmar"}}]}
    lineas = C.conectar_meta_cuentas({}, lambda *a, **k: paginas)
    assert not any("tf" in l for l in lineas)
    assert C.creds_meta("marvel", "instagram", {}) == ("1", "tf", "9")
    assert not C.conectada("marvel", "facebook", {})
    assert (base / "credentials" / "meta_cuentas.json").stat().st_mode & 0o077 == 0
