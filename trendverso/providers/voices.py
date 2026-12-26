"""Síntesis de voz. Cada personaje recibe su propia voz."""

from __future__ import annotations

import asyncio
import json

from ..pronounce import spoken
import urllib.request
import urllib.error
import wave
from pathlib import Path

from ..config import Settings

# Voces neuronales gratuitas de Microsoft Edge (edge-tts). Se reparten entre personajes.
EDGE_VOICES = {
    "male": ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-CO-GonzaloNeural"],
    "female": ["es-DO-RamonaNeural", "es-MX-DaliaNeural", "es-ES-ElviraNeural"],
}
FEMALE_HINTS = ("mujer", "niña", "chica", "señora", "femen", "woman", "girl", "female")


def guess_gender(voice_style: str) -> str:
    style = voice_style.lower()
    return "female" if any(h in style for h in FEMALE_HINTS) else "male"


class VoiceProvider:
    extension = ".mp3"

    def voice_for(self, voice_style: str, taken: set[str]) -> str:  # pragma: no cover
        raise NotImplementedError

    def speak(self, text: str, voice: str, out: Path) -> Path:  # pragma: no cover
        raise NotImplementedError


class MockVoices(VoiceProvider):
    """Escribe silencio con la duración aproximada de la frase (≈2.6 palabras/s)."""

    extension = ".wav"

    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        return f"mock-{guess_gender(voice_style)}-{len(taken)}"

    def speak(self, text: str, voice: str, out: Path) -> Path:
        seconds = max(1.0, len(text.split()) / 2.6)
        rate = 16000
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(b"\x00\x00" * int(rate * seconds))
        return out


class EdgeVoices(VoiceProvider):
    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        pool = EDGE_VOICES[guess_gender(voice_style)]
        free = [v for v in pool if v not in taken]
        return (free or pool)[0]

    def speak(self, text: str, voice: str, out: Path) -> Path:
        import edge_tts

        asyncio.run(edge_tts.Communicate(text, voice).save(str(out)))
        return out


class ElevenLabsVoices(VoiceProvider):
    """Voces de ElevenLabs. Define en ELEVENLABS_VOICES un JSON {"male": [...], "female": [...]}
    con IDs de voces de tu biblioteca."""

    def __init__(self, api_key: str, model: str, pools: dict[str, list[str]]):
        self.api_key, self.model, self.pools = api_key, model, pools

    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        pool = self.pools.get(guess_gender(voice_style)) or sum(self.pools.values(), [])
        free = [v for v in pool if v not in taken]
        return (free or pool)[0]

    extension = ".mp3"
    # más estable = menos errores de pronunciación; «style» alto hace que invente acentos
    settings = {"stability": 0.55, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True, "speed": 1.0}
    contexto = ("", "")   # (texto anterior, texto siguiente) para que la frase suene continua y bien pronunciada
    estable = False       # regrabación: más estabilidad, sin estilo

    def speak(self, text: str, voice: str, out: Path) -> Path:
        import re as _re
        import time as _t
        text = spoken(text)   # 9 dic 2026: aplica marca/pronunciacion.txt también a ElevenLabs (IA → inteligencia artificial, PC → computadora, VRAM → vi ram…)
        text = _re.sub(r"\[\[en:(.*?)\]\]", r"\1", text)          # multilingual v2 dice bien los nombres en inglés
        text = text.strip()
        if text and text[-1] not in ".!?…":
            text += "."          # sin punto final, ElevenLabs a veces corta la última sílaba
        out = out.with_suffix(".mp3")
        # La caché va por TEXTO, no solo por número de escena (9 dic 2026): si el guion cambió después de grabar,
        # se vuelve a grabar esa frase; antes se reutilizaba la vieja y la voz no cuadraba con el guion.
        lado = out.with_suffix(".texto")
        if out.exists() and out.stat().st_size > 2000:
            if not lado.exists() or lado.read_text(encoding="utf-8") == text:
                if not lado.exists():
                    lado.write_text(text, encoding="utf-8")
                return out
            for viejo in (out, out.with_name(out.stem + "_rec.wav")):
                if viejo.exists():
                    viejo.rename(viejo.with_name(viejo.stem + ".viejo" + viejo.suffix))
        vs = dict(self.settings, stability=0.75, style=0.0) if self.estable else self.settings
        body = {"text": text, "model_id": self.model, "voice_settings": vs, "language_code": "es"}
        prev, nxt = [_re.sub(r"\[\[en:(.*?)\]\]", r"\1", x) for x in self.contexto]
        if prev:
            body["previous_text"] = prev
        if nxt:
            body["next_text"] = nxt
        for intento in range(3):
            req = urllib.request.Request(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_192",
                data=json.dumps(body).encode(),
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    out.write_bytes(resp.read())
                lado.write_text(text, encoding="utf-8")
                return out
            except urllib.error.HTTPError as e:
                msg = e.read()[:300]
                if e.code == 400 and b"language_code" in msg and "language_code" in body:
                    body.pop("language_code")
                    continue
                if intento == 2 or e.code in (401, 402):
                    raise RuntimeError(f"ElevenLabs {e.code}: {msg!r}")
            _t.sleep(3 * (intento + 1))
        return out


class ChatterboxVoices(VoiceProvider):
    """Narrador con TU voz (clonada con Chatterbox Multilingual a partir de una grabación)
    y personajes con voces de Edge, para que cada uno suene distinto.

    La voz clonada se identifica como "clone:<ruta de la grabación>"."""

    extension = ".wav"

    def __init__(self, sample: str, language: str, exaggeration: float, cfg_weight: float):
        if not Path(sample).exists():
            raise FileNotFoundError(f"No encuentro la grabación de tu voz: {sample}")
        self.sample, self.language = sample, language
        self.exaggeration, self.cfg_weight = exaggeration, cfg_weight
        self.edge = EdgeVoices()
        self._model = None

    def narrator(self) -> str:
        return f"clone:{self.sample}"

    def voice_for(self, voice_style: str, taken: set[str]) -> str:
        return self.edge.voice_for(voice_style, taken)

    TAKES = [(0.7, 0.4), (0.8, 0.35)]   # (expresividad, ritmo) para la muestra animada
    RETRY = [(0.55, 0.5), (0.6, 0.45)]   # más estable para las frases que el oído rechazó
    ear_model = "small"
    min_score = 0.8

    def _chatterbox(self, items: list[dict]) -> None:
        import subprocess
        import tempfile
        from ..config import ROOT
        py = ROOT / ".venv-voz" / "bin" / "python"
        if not py.exists():
            raise RuntimeError("Falta el entorno de voz: corre scripts/instalar_mac.sh")
        job = {"sample": str(Path(self.sample).resolve()), "language": self.language,
               "exaggeration": self.exaggeration, "cfg": self.cfg_weight, "items": items}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False)
        proc = subprocess.run([str(py), str(ROOT / "scripts" / "voz_chatterbox.py"), f.name],
                              capture_output=True, text=True, timeout=6 * 3600)
        if proc.returncode != 0:
            raise RuntimeError(f"Chatterbox falló: {proc.stderr[-400:]}")

    def speak_batch(self, jobs: list[tuple], log=None) -> None:
        """Graba todas las frases (2 tomas), el oído transcribe cada toma y se queda con la que dice el guion.
        Las frases mal pronunciadas se regraban (hasta 2 rondas más). jobs = [(texto_a_leer, salida, texto_original)]."""
        from ..media import duration
        if not jobs:
            return
        jobs = [(j[0], j[1], j[2] if len(j) > 2 else j[0]) for j in jobs]
        takes = {out: [] for _, out, _ in jobs}
        score: dict[Path, float] = {}
        heard: dict[Path, str] = {}
        pending, k0, ear_ok = list(jobs), 0, True
        for rnd, cfgs in enumerate([self.TAKES, self.RETRY, self.RETRY]):
            if not pending:
                break
            items = []
            for say, out, _ in pending:
                for k, (ex, cfg) in enumerate(cfgs, k0 + 1):
                    f = out.with_name(f"{out.stem}_t{k}.wav").resolve()
                    takes[out].append(f)
                    items.append({"text": spoken(say), "out": str(f), "ex": ex, "cfg": cfg})
            if log:
                log.info("Ronda %d: grabando %d tomas…", rnd + 1, len(items))
            self._chatterbox(items)
            k0 += len(cfgs)
            new = [Path(it["out"]) for it in items if Path(it["out"]).exists()]
            texts = ear_texts(new, self.ear_model) if ear_ok else {}
            if not texts:
                ear_ok = False
                break
            still = []
            for say, out, orig in pending:
                for t in takes[out]:
                    if t not in score and t.exists():
                        heard[t] = texts.get(str(t), "")
                        score[t] = similarity(heard[t], [say, orig])
                best = max((t for t in takes[out] if t in score), key=lambda t: score[t], default=None)
                if best is None or score[best] < self.min_score:
                    still.append((say, out, orig))
            if log and still:
                log.info("El oído pidió repetir %d frase(s).", len(still))
            pending = still
        self.ear_report = {}
        for say, out, orig in jobs:
            cands = [t for t in takes[out] if t.exists()]
            if not cands:
                raise RuntimeError(f"No se generó audio para: {say[:40]}")
            expected = max(1.0, len(spoken(say).split()) / 2.4)
            if any(t in score for t in cands):
                best = max(cands, key=lambda t: (round(score.get(t, 0), 2), -abs(_speech_seconds(t) - expected)))
            else:  # sin oído: control por duración
                speech = {t: _speech_seconds(t) for t in cands}
                ok = [t for t in cands if 0.6 * expected < speech[t] < 1.8 * expected and _longest_gap(t) < 0.9]
                best = min(ok or cands, key=lambda t: abs(speech[t] - expected))
            _trim_silence(best, out)
            self.ear_report[str(out)] = {"texto": orig, "dicho": heard.get(best, ""), "parecido": round(score.get(best, -1), 2),
                                         "toma": best.name}
        self._done = {str(o.resolve()) for _, o, _ in jobs}

    def speak(self, text: str, voice: str, out: Path) -> Path:
        if not voice.startswith("clone:"):
            return self.edge.speak(text, voice, out.with_suffix(".mp3"))
        if str(out.with_suffix(".wav").resolve()) in getattr(self, "_done", set()):
            return out.with_suffix(".wav")
        import subprocess
        import tempfile
        from ..config import ROOT

        py = ROOT / ".venv-voz" / "bin" / "python"
        if not py.exists():
            raise RuntimeError("Falta el entorno de voz: corre scripts/instalar_mac.sh")
        out = out.with_suffix(".wav")
        job = {"sample": str(Path(voice[6:]).resolve()), "language": self.language,
               "exaggeration": self.exaggeration, "cfg": self.cfg_weight,
               "items": [{"text": spoken(text), "out": str(out.resolve())}]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False)
        proc = subprocess.run([str(py), str(ROOT / "scripts" / "voz_chatterbox.py"), f.name],
                              capture_output=True, text=True, timeout=900)
        if proc.returncode != 0 or not out.exists():
            raise RuntimeError(f"Chatterbox falló: {proc.stderr[-400:]}")
        return out


def _silences(path: Path) -> list[float]:
    import re
    import subprocess
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-af", "silencedetect=n=-35dB:d=0.25",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    return [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", err)]


def _speech_seconds(path: Path) -> float:
    from ..media import duration
    return max(0.0, duration(path) - sum(_silences(path)))


def _longest_gap(path: Path) -> float:
    """Pausa más larga DENTRO de la frase (ignora silencio al inicio/final)."""
    s = _silences(path)
    return max(s[1:-1], default=0.0) if len(s) > 2 else 0.0


VOICE_SPEED = 1.1   # un poco más rápido que lo que sale de Chatterbox (se sobreescribe con VOICE_SPEED en .env)


def _trim_silence(src: Path, dst: Path) -> None:
    """Quita silencios al inicio y final, acorta pausas internas largas (>0,3 s → 0,2 s) y acelera un poco."""
    import subprocess
    af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
          "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,"
          "silenceremove=stop_periods=-1:stop_duration=0.3:stop_threshold=-45dB:stop_silence=0.2")
    if abs(VOICE_SPEED - 1) > 0.01:
        af += f",atempo={VOICE_SPEED:.3f}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", af, str(dst)], check=True)


def make_voice_provider(settings: Settings) -> VoiceProvider:
    import os

    if settings.is_mock or settings.voice_provider == "mock":
        return MockVoices()
    if settings.voice_provider == "edge":
        return EdgeVoices()
    if settings.voice_provider == "chatterbox":
        global VOICE_SPEED
        VOICE_SPEED = float(os.environ.get("VOICE_SPEED", VOICE_SPEED))
        return ChatterboxVoices(settings.voice_sample, settings.language[:2],
                                settings.chatterbox_exaggeration, settings.chatterbox_cfg)
    if settings.voice_provider == "elevenlabs":
        pools = json.loads(os.environ.get("ELEVENLABS_VOICES", "{}"))
        if not pools:
            raise ValueError("Define ELEVENLABS_VOICES con los IDs de voces.")
        return ElevenLabsVoices(os.environ["ELEVENLABS_API_KEY"], settings.elevenlabs_model, pools)
    raise ValueError(f"VOICE_PROVIDER desconocido: {settings.voice_provider}")


def _norm(t: str) -> list[str]:
    import re
    import unicodedata
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ ]+", " ", t).split()


def similarity(heard_text: str, refs: list[str]) -> float:
    """Parecido (0-1) entre lo que se oyó y el guion, tolerando números en cifras o en palabras."""
    from difflib import SequenceMatcher
    if not heard_text.strip():
        return 0.0
    import re as _re
    hs = [_norm(heard_text), _norm(_re.sub(r"\[\[en:(.*?)\]\]", r"\1", spoken(heard_text)))]
    untag = lambda t: _re.sub(r"\[\[en:(.*?)\]\]", r"\1", t)        # nombres en inglés sin etiqueta
    refs = [untag(r) for r in refs]
    rs = [_norm(r) for r in refs] + [_norm(untag(spoken(r))) for r in refs]
    return max(SequenceMatcher(None, h, r).ratio() for h in hs for r in rs if h and r)


def _ear_run(job: dict, timeout: int = 1800) -> dict:
    import subprocess
    import tempfile
    from ..config import ROOT
    py = ROOT / ".venv-voz" / "bin" / "python"
    from ..agents.crew import _ensure
    _ensure(py, ["faster-whisper"])
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)
    proc = subprocess.run([str(py), str(ROOT / "scripts" / "voz_oido.py"), f.name],
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-400:])
    return json.loads(proc.stdout.strip().splitlines()[-1])


def ear_texts(files: list[Path], model: str = "small") -> dict:
    """Transcribe tomas con el oído; {} si no está disponible (se usa el control por duración)."""
    import logging
    try:
        return _ear_run({"model": model, "mode": "texts", "files": [str(f) for f in files]})
    except Exception as e:
        logging.getLogger("trendverso.oido").warning("El oído no está disponible (%s); uso control por duración.",
                                                     str(e)[:200])
        return {}


def ear_words(path: Path, model: str = "small", prompt: str = "") -> dict:
    return _ear_run({"model": model, "mode": "words", "file": str(path), "prompt": prompt[:800]})


def ear_multi(files: list[Path], model: str = "small") -> dict:
    """Palabras con tiempos de cada archivo (frases cortas, tiempos fiables)."""
    return _ear_run({"model": model, "mode": "words_multi", "files": [str(f) for f in files]})
