import subprocess
from pathlib import Path
from unittest.mock import patch

from trendverso import viral_ref


def test_analizar_skips_when_disabled(tmp_path, monkeypatch):
    monkeypatch.setenv("TV_DESCARGAR_VIRAL", "0")
    with patch("trendverso.viral_ref._descargar") as mock_dl:
        res = viral_ref.analizar(tmp_path, ["https://www.youtube.com/watch?v=w_aOERmUWdA"])
    assert res == ""
    mock_dl.assert_not_called()


def test_descargar_uses_download_sections_without_duration_filter(tmp_path, monkeypatch):
    monkeypatch.setattr(viral_ref, "ROOT", tmp_path)
    dest = tmp_path / "viral_ref"
    dest.mkdir(parents=True, exist_ok=True)
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        (dest / "ref.mp4").write_bytes(b"mp4")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    with patch("trendverso.agents.crew._ensure"), patch("subprocess.run", side_effect=fake_run):
        out = viral_ref._descargar("https://www.youtube.com/watch?v=w_aOERmUWdA", dest)

    assert out == dest / "ref.mp4"
    cmd = captured["cmd"]
    assert "--download-sections" in cmd
    assert "*0:00-01:30" in cmd
    assert "--match-filter" not in cmd
    assert "-q" not in cmd


def test_avisar_logs_without_osascript_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr(viral_ref, "ROOT", tmp_path)
    monkeypatch.delenv("TV_AVISAR_YTDLP", raising=False)
    viral_ref._FALLOS[:] = ["https://www.youtube.com/watch?v=abc: ERROR test"]

    with patch("subprocess.run") as mock_run:
        viral_ref._avisar(tmp_path / "run-demo")

    mock_run.assert_not_called()
    avisos = (tmp_path / "logs" / "avisos_ytdlp.md").read_text(encoding="utf-8")
    assert "run-demo" in avisos
    assert "ERROR test" in avisos
