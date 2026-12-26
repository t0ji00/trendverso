from unittest.mock import patch

import pytest

from trendverso.agents.visual_creator import VideoEditor
from trendverso.config import Settings
from trendverso.models import DialogueLine, RunContext, Scene, Story


def _make_ctx(tmp_path):
    story = Story(
        title="Prueba",
        hook="Gancho",
        synopsis="Resumen",
        art_style="editorial",
        characters=[],
        scenes=[Scene(index=0, visual_prompt="escena", lines=[DialogueLine(speaker="Narrador", text="Hola", say="Hola")])],
        caption="Caption",
        hashtags=["#finanzas"],
    )
    ctx = RunContext(run_dir=tmp_path, story=story)
    return ctx


def test_video_editor_stops_instead_of_kit_fallback(tmp_path):
    ctx = _make_ctx(tmp_path)
    settings = Settings(mode="live", animator="kit")
    editor = VideoEditor(settings)

    with (
        patch("trendverso.libre.render", side_effect=RuntimeError("fallo de prueba")),
        patch("trendverso.libre.animacion_elegida", return_value="hf:motion"),
        patch("trendverso.kit.render") as mock_kit,
        patch("trendverso.lemo.render") as mock_lemo,
    ):
        with pytest.raises(RuntimeError, match="sin respaldo kit/lemo"):
            editor._run(ctx)

    mock_kit.assert_not_called()
    mock_lemo.assert_not_called()
    assert (tmp_path / "retener.txt").exists()


def test_video_editor_detects_individual_quota_reached(tmp_path):
    ctx = _make_ctx(tmp_path)
    settings = Settings(mode="live", animator="kit")
    editor = VideoEditor(settings)

    with (
        patch("trendverso.libre.render", side_effect=RuntimeError("Individual quota reached. Resets in 2h")),
        patch("trendverso.kit.render") as mock_kit,
    ):
        with pytest.raises(RuntimeError, match="hit your limit"):
            editor._run(ctx)

    mock_kit.assert_not_called()


def test_only_hyperframes_animations_allowed(tmp_path, monkeypatch):
    import json
    from trendverso import libre
    from trendverso.agents import equipo

    monkeypatch.delenv("ANIMACION", raising=False)
    monkeypatch.delenv("TEMA_FIJO", raising=False)

    assert libre.normalizar_animacion("hf:motion+3d") == "hf:motion+3d"
    assert libre.normalizar_animacion("kit") == "hf:film"
    assert libre.normalizar_animacion("lemo:comic-history") == "hf:film"
    assert libre.normalizar_animacion("mg:isometric+3d") == "hf:film+3d"
    assert libre.normalizar_animacion("hf:invalido") == "hf:film"

    ctx = _make_ctx(tmp_path)
    (tmp_path / "plan.json").write_text(json.dumps({"animacion": "hf:look+3d"}), encoding="utf-8")
    assert libre.animacion_elegida(ctx) == "hf:look+3d"

    cat = equipo._catalogo_anim()
    for valid in libre.HF_VALIDOS:
        assert valid in cat
    for forbidden in ("lemo:", "mg:", "cas:", "como_funciona"):
        assert forbidden not in cat

    with pytest.raises(ValueError, match="solo HyperFrames"):
        libre._guia("lemo:comic-history", tmp_path / "ref")
