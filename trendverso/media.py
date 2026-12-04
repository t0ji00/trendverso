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


CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "chromium", "chromium-browser",
]


def find_chrome() -> str | None:
    for candidate in CHROME_PATHS:
        path = candidate if Path(candidate).exists() else shutil.which(candidate)
        if path:
            return str(path)
    return None


def render_svg(svg: Path, out: Path, width: int, height: int) -> Path:
    """Convierte un SVG a PNG con Chrome sin interfaz (no hace falta instalar nada más)."""
    import tempfile

    chrome = find_chrome()
    if not chrome:
        raise RuntimeError("Para convertir SVG a PNG hace falta Google Chrome o Chromium.")
    page = svg.with_suffix(".html")
    page.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;padding:0;"
        f"background:#07031A}}svg{{display:block;width:{width}px;height:{height}px}}</style></head>"
        f"<body>{svg.read_text(encoding='utf-8')}</body></html>", encoding="utf-8")
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={profile}", "--force-device-scale-factor=1",
                        f"--window-size={width},{height}", f"--screenshot={out}", page.as_uri()],
                       capture_output=True, timeout=120)
    page.unlink(missing_ok=True)
    if not out.exists():
        raise RuntimeError(f"Chrome no pudo convertir {svg.name} a PNG.")
    return out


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


def normalize_loudness(path: Path, target: float = -14.0) -> Path:
    """Deja el audio del video en `target` LUFS (estándar de redes), en dos pasadas. El video no se recodifica."""
    import json as _json
    first = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                            f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True)
    txt = first.stderr[first.stderr.rfind("{"):first.stderr.rfind("}") + 1]
    m = _json.loads(txt)
    af = (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    tmp = path.with_name(path.stem + "_norm" + path.suffix)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(path), "-c:v", "copy",
                    "-af", af, "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
                   check=True)
    tmp.replace(path)
    return path
