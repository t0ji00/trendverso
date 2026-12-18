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
