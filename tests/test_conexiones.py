"""Página «Conexiones»: nunca muestra claves, prueba antes de guardar y no pisa otras marcas."""
import json

import pytest

from studio import conexiones as X
from studio import cuentas as C
from studio import social_scheduler as S
from studio import tiktok_buffer as T


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(S, "ROOT", tmp_path)
    for n, f in (("JOBS_FILE", "j.json"), ("CALENDAR_FILE", "c.json"), ("PUBLISHED_FILE", "p.json"), ("CONFIG_FILE", "cfg.json")):
        monkeypatch.setattr(S, n, tmp_path / f)
    monkeypatch.setattr(X, "revisar_todas", lambda *a, **k: True)
    for k in ("META_USER_TOKEN", "BUFFER_API_KEY", "META_PAGE_ID", "META_PAGE_ACCESS_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    (tmp_path / "studio").mkdir(); (tmp_path / "logs").mkdir()
    (tmp_path / ".env").write_text("OTRA=1\nBUFFER_API_KEY=vieja\n")
    (tmp_path / "studio" / "cuentas.json").write_text(json.dumps({
        "cine": {"nombre": "Cine", "facebook": "cinefb", "instagram": "cineig", "youtube": "", "youtube_usuario": "cineyt", "origen": "youtube"},
        "tiny": {"nombre": "Tiny", "facebook": "Tiny", "tiktok": "tinytk", "origen": "tiny"}}))
    return tmp_path


def test_estado_sin_claves(base):
    C.guardar_privado(base / "credentials" / "meta_cuentas.json", {"facebook": {"cine": {"page_id": "7", "token": "SECRETO"}}})
    S.save_jobs([{"id": "1", "platform": "facebook", "marca": "cine", "scheduled_at": "2020-01-01T08:00", "status": "scheduled_native", "title": "viejo"},
                 {"id": "2", "platform": "facebook", "marca": "cine", "scheduled_at": "2099-01-01T08:00", "status": "scheduled_native", "title": "nuevo"},
                 {"id": "3", "platform": "facebook", "marca": "cine", "scheduled_at": "2099-01-02T08:00", "status": "failed", "title": "x", "error": "uploadLimitExceeded"}])
    e = X.estado()
    assert "SECRETO" not in json.dumps(e) and "vieja" not in json.dumps(e)
    fb = next(c for c in e["marcas"][0]["cuentas"] if c["red"] == "facebook")
    assert (fb["estado"], fb["ultimo"]["titulo"], fb["proximo"]["titulo"], fb["fallidos"]) == ("sin_revisar", "viejo", "nuevo", 1)
    assert "límite diario" in fb["error"]
    assert [c["red"] for c in e["marcas"][1]["cuentas"]] == ["facebook", "tiktok"]


def test_buffer_se_prueba_antes_de_guardar(base, monkeypatch):
    def mala(*a):
        raise RuntimeError("Buffer respondió 401")
    monkeypatch.setattr(T, "canal", mala)
    with pytest.raises(RuntimeError):
        X.conectar_tiktok("mala")
    assert "BUFFER_API_KEY=vieja" in (base / ".env").read_text()
    monkeypatch.setattr(T, "canal", lambda *a: ("o", "c", "tinytk"))
    X.conectar_tiktok(" nue va \n")
    t = (base / ".env").read_text()
    assert "BUFFER_API_KEY=nueva\n" in t and "OTRA=1" in t and "vieja" not in t


def test_meta_no_borra_las_paginas_que_la_clave_nueva_no_ve(base, monkeypatch):
    C.guardar_privado(base / "credentials" / "meta_cuentas.json", {"facebook": {"tiny": {"page_id": "9", "token": "t9"}}, "instagram": {}})
    monkeypatch.setattr(S, "_meta_get", lambda *a, **k: {"data": [{"id": "7", "name": "x", "username": "cinefb", "access_token": "t7"}]})
    X.conectar_meta("clave")
    fb = json.loads((base / "credentials" / "meta_cuentas.json").read_text())["facebook"]
    assert fb["tiny"]["token"] == "t9" and fb["cine"]["token"] == "t7"
    monkeypatch.setattr(S, "_meta_get", lambda *a, **k: {"data": []})
    with pytest.raises(ValueError):
        X.conectar_meta("ciega")
    assert "META_USER_TOKEN=clave" in (base / ".env").read_text()

    import time
    for info, dice in (({"expires_at": time.time() + 5000, "scopes": list(X.PERMISOS_META)}, "vence"), ({"expires_at": 0, "scopes": ["pages_manage_posts"]}, "instagram_content_publish")):
        monkeypatch.setattr(S, "_meta_get", lambda *a, info=info, **k: {"data": info})
        with pytest.raises(ValueError, match=dice):
            X.conectar_meta("mala")
    assert "META_USER_TOKEN=clave" in (base / ".env").read_text()


def test_marcas(base):
    m = X.guardar_marca({"nombre": "Canción Ñu", "instagram": "@nuevo"})
    assert m == "cancionnu" and C.cuentas()[m]["instagram"] == "nuevo"
    X.guardar_marca({"nombre": "Tiny", "facebook": "Tiny", "tiktok": "tinyaiwinstv"}, "tiny")
    assert C.cuentas()["tiny"]["tiktok"] == "tinyaiwinstv" and C.cuentas()["tiny"]["origen"] == "tiny"
    for malo in ({"nombre": "Cine", "instagram": "z"}, {"nombre": "Z", "instagram": "cineig"}, {"nombre": "Z", "tiktok": "https://x"}, {"nombre": "Z"}):
        with pytest.raises(ValueError):
            X.guardar_marca(malo)
    d = base / "run"; d.mkdir(); (d / "plataforma.txt").write_text(m)
    assert C.marca_de_run(d) == m and S.red_permitida(d, "instagram") and not S.red_permitida(d, "youtube")


def test_api_rechaza_otras_paginas_web(base):
    from fastapi.testclient import TestClient
    from studio.server import app
    cli = TestClient(app, base_url="http://127.0.0.1:8766")
    assert cli.post("/api/conexiones/tiktok", json={"clave": "x"}, headers={"Origin": "https://mala.com"}).status_code == 403
    assert cli.get("/api/conexiones", headers={"Origin": "http://localhost:8766"}).status_code == 200
    assert TestClient(app, base_url="http://mala.com").get("/api/conexiones").status_code == 403
