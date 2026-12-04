"""El "oído" de Trendverso: transcribe audios con Whisper (faster-whisper) en .venv-voz.
Uso: python voz_oido.py trabajo.json  →  imprime JSON
trabajo = {"model": "small", "mode": "texts", "files": [...]}          → {"file": "texto", ...}
trabajo = {"model": "small", "mode": "words", "file": "voz.wav"}       → {"words": [{"w","t0","t1"}], "text"}
"""
import json, sys
from faster_whisper import WhisperModel

job = json.load(open(sys.argv[1], encoding="utf-8"))
model = WhisperModel(job.get("model", "small"), device="cpu", compute_type="int8")
if job["mode"] == "texts":
    out = {}
    for f in job["files"]:
        segs, _ = model.transcribe(f, language="es", beam_size=3, vad_filter=False)
        out[f] = " ".join(s.text.strip() for s in segs)
elif job["mode"] == "words_multi":
    out = {}
    for f in job["files"]:
        segs, _ = model.transcribe(f, language="es", beam_size=5, word_timestamps=True, vad_filter=False,
                                   condition_on_previous_text=False)
        out[f] = [{"w": w.word.strip(), "t0": round(w.start, 3), "t1": round(w.end, 3)}
                  for s in segs for w in (s.words or [])]
else:
    segs, _ = model.transcribe(job["file"], language="es", beam_size=5, word_timestamps=True,
                               initial_prompt=job.get("prompt", ""))
    words, text = [], []
    for s in segs:
        text.append(s.text.strip())
        for w in (s.words or []):
            words.append({"w": w.word.strip(), "t0": round(w.start, 3), "t1": round(w.end, 3)})
    out = {"words": words, "text": " ".join(text)}
print(json.dumps(out, ensure_ascii=False))
