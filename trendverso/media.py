"""Utilidades de audio/video sobre ffmpeg (y `wave` para el modo mock)."""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def has_filter(name: str) -> bool:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return any(line.split()[1:2] == [name] for line in out.stdout.splitlines())


def run_ffmpeg(args: list[str], cwd: Path | None = None) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg falló: {result.stderr.strip()[-800:]}")


def duration(path: Path) -> float:
    if path.suffix == ".wav":
        with wave.open(str(path)) as w:
            return w.getnframes() / w.getframerate()
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def concat_audio(parts: list[Path], out: Path, gap: float = 0.25) -> Path:
    """Une varias pistas con una pausa corta entre ellas."""
    if all(p.suffix == ".wav" for p in parts) and not has_ffmpeg():
        out = out.with_suffix(".wav")
        with wave.open(str(parts[0])) as first:
            params = first.getparams()
        silence = b"\x00" * int(params.framerate * gap) * params.sampwidth * params.nchannels
        with wave.open(str(out), "wb") as dst:
            dst.setparams(params)
            for i, p in enumerate(parts):
                with wave.open(str(p)) as src:
                    dst.writeframes(src.readframes(src.getnframes()))
                if i < len(parts) - 1:
                    dst.writeframes(silence)
        return out

    out = out.with_suffix(".m4a")
    inputs, filters = [], []
    for i, p in enumerate(parts):
        inputs += ["-i", str(p)]
        filters.append(f"[{i}:a]aresample=44100,apad=pad_dur={gap}[a{i}]")
    chain = "".join(f"[a{i}]" for i in range(len(parts)))
    filters.append(f"{chain}concat=n={len(parts)}:v=0:a=1[out]")
    run_ffmpeg([*inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "aac", str(out)])
    return out


def srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"
