import json
from pathlib import Path
from unittest.mock import patch

import pytest

from trendverso import google_media as gm


def test_google_media_manual_without_key_and_failed_calls_cost_zero(tmp_path, monkeypatch):
    gasto_file = tmp_path / "gasto_google.json"
    monkeypatch.setattr(gm, "GASTO", gasto_file)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_IMAGENES", "auto")

    # Without GEMINI_API_KEY, auto drops back to manual
    assert gm.modo("imagen") == "manual"
    assert gm.resumen_gasto()["has_api_key"] is False

    # With API key, failed HTTP call increments n/fallos but adds $0.00 USD
    monkeypatch.setenv("GEMINI_API_KEY", "fake_key_never_logged")
    monkeypatch.setenv("GOOGLE_IMAGENES", "auto")
    monkeypatch.setenv("GOOGLE_MAX_USD_DIA", "3.0")
    assert gm.modo("imagen") == "auto"

    with patch.object(gm, "_post", side_effect=gm.GoogleMediaError("HTTP 404: model not found")):
        with pytest.raises(gm.GoogleMediaError):
            gm.generar_imagen("test", tmp_path / "img.png")

    assert gm.gasto_hoy_usd() == 0.0
    data = json.loads(gasto_file.read_text(encoding="utf-8"))
    today_entry = next(iter(data.values()))["imagen"]
    assert today_entry["n"] == 1
    assert today_entry["fallos"] == 1
    assert today_entry["usd"] == 0.0

    # Resumen never leaks key value
    summary_str = json.dumps(gm.resumen_gasto())
    assert "fake_key_never_logged" not in summary_str


def test_google_media_success_cost_and_global_usd_cap(tmp_path, monkeypatch):
    gasto_file = tmp_path / "gasto_google.json"
    monkeypatch.setattr(gm, "GASTO", gasto_file)
    monkeypatch.setenv("GEMINI_API_KEY", "fake_key_for_cap")
    monkeypatch.setenv("GOOGLE_IMAGENES", "auto")
    monkeypatch.setenv("IMAGEN_COSTO", "0.05")
    monkeypatch.setenv("GOOGLE_MAX_USD_DIA", "0.08")

    fake_resp = {"inlineData": {"mimeType": "image/png", "data": "iVBORw0KGgo="}}
    with patch.object(gm, "_post", return_value=fake_resp):
        out = gm.generar_imagen("test ok", tmp_path / "ok.png")
    assert out.exists()
    assert gm.gasto_hoy_usd() == 0.05

    # Second call ($0.05 + $0.05 = $0.10 > $0.08 cap) is blocked BEFORE _post
    with patch.object(gm, "_post") as mock_post:
        with pytest.raises(gm.GoogleMediaError, match="tope diario de gasto"):
            gm.generar_imagen("should block", tmp_path / "blocked.png")
        mock_post.assert_not_called()
