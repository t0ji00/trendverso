"""Transcribe con whisper (el «oído») el audio final de un video y marca palabras dudosas.
Uso: .venv-voz/bin/python scripts/_oido_video.py output/<carpeta> [archivo1 archivo2 ...]"""
import sys, subprocess, tempfile, os
from pathlib import Path
from faster_whisper import WhisperModel
D = Path(sys.argv[1]); files = sys.argv[2:] or ["video.mp4", "video_antes_parche.mp4", "audio/voz.wav"]
m = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
out = []
for f in files:
    p = D / f
    if not p.exists(): continue
    w = tempfile.mktemp(suffix=".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-vn", "-ac", "1", "-ar", "16000", w], check=True)
    segs, _ = m.transcribe(w, language="es", word_timestamps=True, vad_filter=False)
    out.append(f"== {f}")
    for s in segs:
        out.append(f"{s.start:6.2f}-{s.end:6.2f} {s.text.strip()}")
        for x in s.words or []:
            if x.probability < 0.6: out.append(f"      dudosa {x.word.strip()!r} {x.start:.2f}-{x.end:.2f} p={x.probability:.2f}")
txt = "\n".join(out); print(txt)
(Path("logs") / "oido_ultimo.txt").write_text(txt, encoding="utf-8")
