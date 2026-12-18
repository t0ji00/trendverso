"""Agente 4: genera las voces del narrador y de cada personaje."""

from __future__ import annotations

import os
from pathlib import Path

from ..media import concat_audio, duration, run_ffmpeg
from ..models import RunContext
from ..providers.voices import ChatterboxVoices, EdgeVoices, ElevenLabsVoices, make_voice_provider
from .base import Agent


def _sin_colas(p: Path) -> Path:
    """Quita el silencio real al inicio y al final de cada frase (deja 0,1 s) para que entre frases no
    queden huecos de más de 1 s (el revisor los marca como «voz cortada»). No toca la voz."""
    import subprocess
    out = p.with_name(p.stem + "_rec.wav")
    if out.exists() and out.stat().st_mtime >= p.stat().st_mtime:
        return out
    # 17 dic 2026 (Freddy: «cada vez que dice sí, se corta la palabra»): umbral -42 dB → -58 dB. La «s» de «sí/si» empieza muy suave
    # (-56 a -48 dBFS) y con -42 dB contaba como silencio y se recortaba. El fondo de ElevenLabs está en ~-80 dB.
    # pausas internas largas (ElevenLabs deja ~1 s en cada punto): cualquier silencio > 0,35 s queda en 0,3 s (Freddy, 8 dic 2026)
    af = ("silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-58dB:stop_silence=0.3,"
          "silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.08,areverse,"
          "silenceremove=start_periods=1:start_threshold=-58dB:start_silence=0.12,areverse")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-af", af, str(out)], capture_output=True)
    if r.returncode == 0 and out.exists():
        _sin_golpe_final(out)
    return out if r.returncode == 0 and out.exists() else p


def _sin_golpe_final(p: Path) -> None:
    """ElevenLabs a veces deja al final de la frase un golpe corto (< 0,25 s) después de un silencio: se oye
    como un corte de sonido (Galactus, seg. 43, 9 dic 2026). Si lo hay, lo quita y deja 0,12 s de cola con fundido."""
    try:
        import numpy as np, soundfile as sf
        x, sr = sf.read(str(p), always_2d=True)
        m = np.abs(x).max(axis=1); w = int(sr * 0.02)
        if len(m) < w * 20:
            return
        env = np.array([m[i:i + w].max() for i in range(0, len(m) - w, w)])
        voz = env > 10 ** (-40 / 20)
        i = len(voz) - 1
        while i > 0 and not voz[i]:
            i -= 1
        j = i
        while j > 0 and voz[j]:
            j -= 1                       # j = último cuadro en silencio antes del golpe
        k = j
        while k > 0 and not voz[k]:
            k -= 1                       # k = fin de la voz de verdad
        golpe, hueco = (i - j) * 0.02, (j - k) * 0.02
        if 0 < golpe <= 0.12 and hueco >= 0.25 and k > 0:
            fin = min(len(x), (k + 1) * w + int(sr * 0.12))
            y = x[:fin].copy(); n = int(sr * 0.08)
            y[-n:] *= np.linspace(1, 0, n)[:, None]
            sf.write(str(p), y, sr)
    except Exception:
        pass


def _rom(t: str) -> str:
    """Red de seguridad: números romanos en palabras aunque la pronunciación haya fallado."""
    try:
        from .crew import romanos_en_palabras
        return romanos_en_palabras(t)
    except Exception:
        return t


class VoiceGenerator(Agent):
    name = "voice_generator"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        provider = make_voice_provider(self.settings)
        self._run_dir = ctx.run_dir
        audio_dir = ctx.run_dir / "audio"
        audio_dir.mkdir(exist_ok=True)

        # Una voz distinta por personaje; el narrador tiene la suya fija.
        voices = {"Narrador": self._narrator_voice(provider)}
        taken = set(voices.values())
        for character in story.characters:
            if character.name.strip().lower() == "narrador" or self.settings.single_voice:
                # A veces el guionista lista al narrador como personaje: conserva su voz fija.
                character.voice_id = voices["Narrador"]
                continue
            character.voice_id = provider.voice_for(character.voice_style, taken)
            voices[character.name] = character.voice_id
            taken.add(character.voice_id)
        if self.settings.single_voice:   # cualquier personaje que aparezca en las líneas habla con tu voz
            for scene in story.scenes:
                for line in scene.lines:
                    voices[line.speaker] = voices["Narrador"]
        self.log.info("Voces: %s", voices)

        # Tu voz clonada: todas las frases en un lote; el oído verifica cada toma y regraba las que fallen.
        # Grabación real de Freddy: si en <run>/grabacion/ hay sceneXX_lineYY.wav, se usan tal cual (sin clonar).
        import shutil
        grab = ctx.run_dir / "grabacion"
        grabadas = set()
        if grab.is_dir():
            audio_dir.mkdir(parents=True, exist_ok=True)
            for f in sorted(grab.glob("scene*_line*.wav")):
                shutil.copy(f, audio_dir / f.name)
                grabadas.add(str((audio_dir / f.name).resolve()))
            self.log.info("Voz grabada por ti: %d frases (el resto, si falta, con tu voz clonada).", len(grabadas))
            provider._done = set(grabadas)
        if isinstance(provider, ChatterboxVoices):
            provider.ear_model, provider.min_score = self.settings.whisper_model, self.settings.ear_min_score
            jobs = [(_rom(line.say or line.text), audio_dir / f"scene{scene.index:02}_line{n:02}.wav", line.text)
                    for scene in story.scenes for n, line in enumerate(scene.lines)
                    if voices.get(line.speaker, "").startswith("clone:")
                    and str((audio_dir / f"scene{scene.index:02}_line{n:02}.wav").resolve()) not in grabadas]
            self.log.info("Grabando %d frases con tu voz (2 tomas cada una, verificadas por el oído)…", len(jobs))
            if jobs:
                provider.speak_batch(jobs, log=self.log)
                provider._done |= grabadas
            ctx.save("audio/ear.json", getattr(provider, "ear_report", {}))
            bad = [v for v in getattr(provider, "ear_report", {}).values() if 0 <= v["parecido"] < self.settings.ear_min_score]
            if bad:
                self.log.warning("%d frase(s) siguen sin coincidir del todo con el guion (ver audio/ear.json).", len(bad))

        if isinstance(provider, ElevenLabsVoices) and not self.settings.is_mock:
            _eleven_con_oido(self, provider, story, voices, audio_dir)

        scene_parts = []
        for scene in story.scenes:
            parts: list[Path] = []
            for n, line in enumerate(scene.lines):
                out = audio_dir / f"scene{scene.index:02}_line{n:02}{provider.extension}"
                parts.append(provider.speak(_rom(line.say or line.text), voices[line.speaker], out))
            if not parts:
                continue
            scene_audio = concat_audio([_sin_colas(p) for p in parts], audio_dir / f"scene{scene.index:02}", gap=self.settings.line_pause)
            scene.audio_path = str(scene_audio)
            scene_parts.append((scene, scene_audio))

        # Pista única de voz con un respiro entre escenas; de ahí salen los tiempos de cada escena.
        pause, t, segs = self.settings.scene_pause, 0.0, []
        t, segs = _intro(audio_dir)              # intro con música y efectos antes de la primera palabra
        for k, (scene, path) in enumerate(scene_parts):
            d = duration(path)
            gap = pause if k < len(scene_parts) - 1 else 1.2  # cola final para el cierre
            if k == 0 and len(scene_parts) > 1 and os.environ.get("TV_PAUSA_GANCHO"):   # 14 dic 2026: intro tráiler tras el gancho
                gap = float(os.environ["TV_PAUSA_GANCHO"])
            scene.start, scene.duration = round(t, 3), round(d + gap, 3)
            segs.append((path, d + gap))
            t += d + gap
        assemble(segs, audio_dir / "voz.wav")
        ctx.save("story.json", story)
        self.log.info("Audio listo: %.1f s en total (pausa de %.1f s entre escenas)", t, pause)

    def rerecord(self, ctx, scenes: set[int]) -> None:
        """Vuelve a grabar solo las escenas indicadas (misma voz), sin tocar el resto ni el video."""
        story = ctx.story
        provider = make_voice_provider(self.settings)
        voice = self._narrator_voice(provider)
        audio_dir = ctx.run_dir / "audio"
        targets = [s for s in story.scenes if s.index in scenes]
        if isinstance(provider, ChatterboxVoices):
            provider.ear_model, provider.min_score = self.settings.whisper_model, self.settings.ear_min_score
            provider.speak_batch([(_rom(line.say or line.text), audio_dir / f"scene{s.index:02}_line{n:02}.wav", line.text)
                                  for s in targets for n, line in enumerate(s.lines)], log=self.log)
        for s in targets:
            parts = [provider.speak(_rom(line.say or line.text), voice, audio_dir / f"scene{s.index:02}_line{n:02}{provider.extension}")
                     for n, line in enumerate(s.lines)]
            concat_audio(parts, audio_dir / f"scene{s.index:02}")
            self.log.info("Escena %d grabada de nuevo.", s.index)

    def _eleven_narrador(self) -> str | None:
        """Narrador distinto según el estilo del video (look del arte + energía de la música), sin repetir
        las voces de los últimos 3 videos. Tabla en marca/eleven/voces.json."""
        import json as _j
        import random as _r
        from ..config import ROOT
        f = ROOT / "marca" / "eleven" / "voces.json"
        if not f.exists():
            return None
        cfg = _j.loads(f.read_text(encoding="utf-8"))
        rd = getattr(self, "_run_dir", None)
        art, energy = {}, ""
        try:
            art = _j.loads((rd / "art.json").read_text(encoding="utf-8")) if rd else {}
        except Exception:
            pass
        try:
            energy = (_j.loads((rd / "debate.json").read_text(encoding="utf-8")).get("music") or {}).get("energy", "") if rd else ""
        except Exception:
            pass
        opciones = list(cfg["por_look"].get(art.get("look", ""), [])) + list(cfg["por_energia"].get(energy, []))
        opciones = list(dict.fromkeys(opciones)) or list(cfg["narradores"])
        import os as _os
        if "brian" in cfg["narradores"]:
            opciones = ["brian"]                  # regla del canal (3 dic 2026): UNA sola voz para todos los videos: Brian
        elif cfg.get("personaje_freddy"):          # el narrador es el personaje de Freddy: solo voces que le quedan
            pf = cfg["personaje_freddy"]
            opciones = [o for o in opciones if o in pf] + [o for o in pf if o not in opciones]
        rec_f = ROOT / "marca" / "eleven" / "recientes.json"
        try:
            rec = _j.loads(rec_f.read_text())
        except Exception:
            rec = []
        libres = opciones if opciones == ["brian"] else ([o for o in opciones if o not in rec[-3:]] or opciones)
        tipo = libres[0] if libres else _r.choice(list(cfg["narradores"]))
        v = cfg["narradores"][tipo]
        rec_f.write_text(_j.dumps((rec + [tipo])[-10:]))
        if rd:
            (rd / "voz_narrador.json").write_text(_j.dumps({"tipo": tipo, **v}, ensure_ascii=False))
        self.log.info("Narrador de ElevenLabs: %s (%s) — look %s, energía %s.", v["nombre"], tipo, art.get("look", "?"), energy or "?")
        return v["id"]

    def _narrator_voice(self, provider) -> str:
        if isinstance(provider, ChatterboxVoices):
            return provider.narrator()
        if isinstance(provider, EdgeVoices):
            return self.settings.narrator_voice
        if isinstance(provider, ElevenLabsVoices):
            if self.settings.elevenlabs_narrator_voice_id:   # voz fija elegida por Freddy (7 dic 2026: Edwin Galván)
                rd = getattr(self, "_run_dir", None)
                if rd:
                    import json as _j
                    (rd / "voz_narrador.json").write_text(_j.dumps({"tipo": "fija", "id": self.settings.elevenlabs_narrator_voice_id, "nombre": "Edwin Galván"}, ensure_ascii=False))
                self.log.info("Narrador de ElevenLabs: voz fija %s.", self.settings.elevenlabs_narrator_voice_id)
                return self.settings.elevenlabs_narrator_voice_id
            elegida = self._eleven_narrador()
            if elegida:
                return elegida
            if self.settings.elevenlabs_narrator_voice_id:
                return self.settings.elevenlabs_narrator_voice_id
        return provider.voice_for("narrador hombre", set())


class Timing(Agent):
    """Tiempo exacto de cada palabra en la pista final: el oído escucha cada frase por separado
    (clips cortos = tiempos fiables) y se desplaza a su lugar en la pista."""

    name = "tiempos"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        audio_dir = ctx.run_dir / "audio"
        gap = self.settings.line_pause
        lines = []  # (escena, nº, archivo, inicio absoluto, duración, texto)
        for s in story.scenes:
            t = s.start
            for n, l in enumerate(s.lines):
                f = next((p for p in (audio_dir / f"scene{s.index:02}_line{n:02}.wav",
                                      audio_dir / f"scene{s.index:02}_line{n:02}.mp3") if p.exists()), None)
                if f is None:
                    continue
                d = duration(f)
                lines.append((s.index, n, f, t, d, l.text))
                t += d + gap
        heard = {}
        if not self.settings.is_mock:
            try:
                from ..providers.voices import ear_multi
                heard = ear_multi([x[2] for x in lines], self.settings.whisper_model)
            except Exception as e:
                self.log.warning("Sin tiempos del oído (%s); reparto por longitud.", str(e)[:150])
        if heard:
            lines, heard = self._tighten(ctx, lines, heard)
        words, from_ear = [], 0
        for sc, n, f, t0, d, text in lines:
            ws = _ortografia(heard.get(str(f)) or [], text)
            if ws:
                from_ear += 1
                words += [{"w": w["w"], "t0": round(t0 + w["t0"], 3), "t1": round(t0 + w["t1"], 3),
                           "scene": sc, "line": n} for w in ws]
            else:
                toks = text.split() or ["…"]
                words += [{"w": w, "t0": round(t0 + d * i / len(toks), 3), "t1": round(t0 + d * (i + 1) / len(toks), 3),
                           "scene": sc, "line": n} for i, w in enumerate(toks)]
        total = round(sum(s.duration for s in story.scenes), 3)
        gaps = [(b["t0"] - a["t1"]) for a, b in zip(words, words[1:]) if a.get("scene") == b.get("scene")]
        if gaps:
            self.log.info("Pausa más larga dentro de una escena: %.2f s", max(gaps))
        ctx.save("audio/timing.json", {
            "duration": total,
            "scenes": [{"index": s.index, "start": s.start, "end": round(s.start + s.duration, 3)} for s in story.scenes],
            "lines": [{"scene": sc, "line": n, "start": round(t0, 3), "end": round(t0 + d, 3), "text": text}
                      for sc, n, f, t0, d, text in lines],
            "words": words})
        self.log.info("Tiempos: %d palabras (%d/%d frases medidas por el oído).", len(words), from_ear, len(lines))


def _tighten_impl(self, ctx, lines, heard):
    """Quita el silencio o murmullo al inicio y al final de cada frase (según el oído) y rearma la pista."""
    story = ctx.story
    audio_dir = ctx.run_dir / "audio"
    changed = 0
    for sc, n, f, t0, d, text in lines:
        ws = heard.get(str(f)) or []
        if not ws:
            continue
        first, last = min(w["t0"] for w in ws), max(w["t1"] for w in ws)
        # Nunca cortar voz: el corte se decide por lo que SUENA (ffmpeg), no solo por Whisper, que marca
        # el final de la última palabra antes de que termine de sonar. Margen extra a cada lado.
        a, b = max(0.0, first - 0.12), min(d, last + 0.45)
        son = _sonido(f)
        if son:
            a = min(a, max(0.0, son[0] - 0.08))
            b = max(b, min(d, son[1] + 0.25))
        if a > 0.2 or d - b > 0.3:
            _cut(f, a, b)
            heard[str(f)] = [{**w, "t0": round(w["t0"] - a, 3), "t1": round(w["t1"] - a, 3)} for w in ws]
            changed += 1
    if not changed:
        return lines, heard
    # rearmar escenas y pista con los mismos respiros
    pause, t, segs, out = self.settings.scene_pause, 0.0, [], []
    t, segs = _intro(audio_dir)
    by_scene = {}
    for x in lines:
        by_scene.setdefault(x[0], []).append(x)
    scenes = [s for s in story.scenes if s.index in by_scene]
    for k, s in enumerate(scenes):
        parts = [x[2] for x in by_scene[s.index]]
        scene_audio = concat_audio(parts, audio_dir / f"scene{s.index:02}", gap=self.settings.line_pause)
        d_scene = duration(scene_audio)
        gap = pause if k < len(scenes) - 1 else 1.2
        if k == 0 and len(scenes) > 1 and os.environ.get("TV_PAUSA_GANCHO"):
            gap = float(os.environ["TV_PAUSA_GANCHO"])
        s.audio_path, s.start, s.duration = str(scene_audio), round(t, 3), round(d_scene + gap, 3)
        lt = t
        for sc, n, f, _, _, text in by_scene[s.index]:
            dl = duration(f)
            out.append((sc, n, f, lt, dl, text))
            lt += dl + self.settings.line_pause
        segs.append((scene_audio, d_scene + gap))
        t += d_scene + gap
    assemble(segs, audio_dir / "voz.wav")
    ctx.save("story.json", story)
    self.log.info("Recorté silencios en %d frases; la pista queda en %.1f s.", changed, t)
    return out, heard


def _cut(src: Path, start: float, end: float) -> None:
    """Recorta un audio al tramo [start, end] (con fundido corto) y lo reemplaza."""
    import os
    tmp = src.with_name(src.stem + "_cut" + src.suffix)
    run_ffmpeg(["-i", str(src), "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
                "-af", "afade=t=in:d=0.02,areverse,afade=t=in:d=0.12,areverse", str(tmp)])
    os.replace(tmp, src)


def _intro(audio_dir: Path) -> tuple[float, list]:
    """Silencio inicial (INTRO_SECONDS, 2.5 por defecto) para la intro de música + efectos; 0 la desactiva."""
    import os
    secs = float(os.environ.get("INTRO_SECONDS", "0.4") or 0)   # 10 dic 2026 (Freddy): 0,4 s de aire antes de la primera palabra (arrancar en el cuadro 0 sonaba raro)
    if secs <= 0:
        return 0.0, []
    f = audio_dir / "intro_silencio.wav"
    if not f.exists():
        run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{secs:.2f}", "-c:a", "pcm_s16le", str(f)])
    return secs, [(f, secs)]


def assemble(segs: list[tuple[Path, float]], out: Path) -> Path:
    """Une las escenas en una sola pista mono 48 kHz, cada una ocupando exactamente su duración."""
    inputs, filters = [], []
    for i, (p, d) in enumerate(segs):
        inputs += ["-i", str(p)]
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad,atrim=0:{d:.3f}[a{i}]")
    chain = "".join(f"[a{i}]" for i in range(len(segs)))
    filters.append(f"{chain}concat=n={len(segs)}:v=0:a=1[out]")
    run_ffmpeg([*inputs, "-filter_complex", ";".join(filters), "-map", "[out]", "-c:a", "pcm_s16le", str(out)])
    return out


Timing._tighten = _tighten_impl


def _ortografia(ws: list, text: str) -> list:
    """Los subtítulos usan los tiempos del oído (Whisper) pero la ORTOGRAFÍA del guion: el oído escribe lo que
    suena («Doms», «Colp», «UBCM») y eso no debe salir en pantalla. Alinea palabra a palabra con el texto."""
    import difflib
    import re
    toks = text.split()
    if not ws or not toks:
        return ws
    norm = lambda x: re.sub(r"[^0-9a-záéíóúñü]", "", x.lower())
    oido, guion = [norm(w["w"]) for w in ws], [norm(t) for t in toks]
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, oido, guion, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            out += [{**ws[i], "w": toks[j]} for i, j in zip(range(i1, i2), range(j1, j2))]
        elif op == "replace" or op == "insert":
            # reparte las palabras del guion en el tramo que ocupó lo oído (o junto a la palabra anterior)
            a = ws[i1]["t0"] if i1 < len(ws) else ws[-1]["t1"]
            b = ws[i2 - 1]["t1"] if i2 > i1 else (ws[i1]["t0"] if i1 < len(ws) else a + 0.3)
            if b <= a:
                b = a + 0.12 * (j2 - j1)
            n = j2 - j1
            out += [{"w": toks[j1 + k], "t0": round(a + (b - a) * k / n, 3), "t1": round(a + (b - a) * (k + 1) / n, 3)} for k in range(n)]
        # "delete": el oído oyó algo que no está en el guion (muletilla, ruido) → no sale en subtítulos
    out.sort(key=lambda w: w["t0"])
    return out


def _norm(t: str) -> list[str]:
    import re, unicodedata
    from ..pronounce import number_words
    t = re.sub(r"\[\[en:(.*?)\]\]", r"\1", t)
    t = re.sub(r"\d+", lambda m: " " + number_words(int(m.group())) + " ", t)
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-zñ]+", t)


MAX_REGRABAR = int(__import__("os").getenv("MAX_REGRABAR", "3"))   # tope de frases regrabadas por video (ahorra créditos); 0 = nunca regrabar


def _parecido(guion: str, oido: str) -> float:
    """Parecido entre lo que debía decir y lo que se oyó. Tolerante: compara letras (no palabras enteras), y los nombres
    en inglés ([[en:...]]) no cuentan, porque Whisper los escribe a su manera aunque la voz los diga bien."""
    import difflib, re
    sin_en = re.sub(r"\[\[en:.*?\]\]", " ", guion)
    a, b = " ".join(_norm(sin_en)), " ".join(_norm(oido))
    if not a:
        return 1.0
    # lo que se oyó puede traer también los nombres en inglés: se compara contra la mejor coincidencia
    m = difflib.SequenceMatcher(None, a, b)
    return round(sum(x.size for x in m.get_matching_blocks()) / max(1, len(a)), 3)


def _eleven_con_oido(self, provider, story, voices, audio_dir: Path) -> None:
    """ElevenLabs: cada frase se genera con el contexto de la anterior y la siguiente (mejor pronunciación
    y entonación continua); el oído (Whisper) compara lo que dice con el guion y regraba UNA vez las que fallen."""
    import difflib, json
    from ..providers.voices import ear_multi
    todas = [(scene, n, line) for scene in story.scenes for n, line in enumerate(scene.lines)]
    hablado = [(_rom(line.say or line.text)) for _, _, line in todas]
    archivos = []
    for i, (scene, n, line) in enumerate(todas):
        out = audio_dir / f"scene{scene.index:02}_line{n:02}{provider.extension}"
        provider.contexto = (" ".join(hablado[max(0, i - 2):i]), " ".join(hablado[i + 1:i + 3]))
        archivos.append(provider.speak(hablado[i], voices[line.speaker], out))
    provider.contexto = ("", "")
    try:
        oido = ear_multi(archivos, self.settings.whisper_model)
    except Exception as e:
        self.log.warning("Sin oído para revisar la voz (%s).", str(e)[:120])
        return
    informe, regrabadas = {}, 0
    for i, f in enumerate(archivos):
        oyo = " ".join(w["w"] for w in (oido.get(str(f)) or []))
        sc = _parecido(hablado[i], oyo)
        informe[f.name] = {"guion": hablado[i], "oido": oyo, "parecido": round(sc, 3)}
        if sc >= 0.85 or len(_norm(hablado[i])) <= 3:
            continue
        if regrabadas >= MAX_REGRABAR:
            self.log.warning("Límite de regrabaciones alcanzado; «%s» queda para revisar.", hablado[i][:50])
            continue
        regrabadas += 1
        self.log.info("La voz no dijo bien «%s» (%.0f%%): la regrabo más estable.", hablado[i][:60], sc * 100)
        viejo = f.with_name(f.stem + "_toma1" + f.suffix)
        f.replace(viejo)
        provider.contexto = (" ".join(hablado[max(0, i - 2):i]), " ".join(hablado[i + 1:i + 3]))
        provider.estable = True
        try:
            provider.speak(hablado[i], voices[todas[i][2].speaker], f)
            oyo2 = " ".join(w["w"] for w in (ear_multi([f], self.settings.whisper_model).get(str(f)) or []))
            sc2 = _parecido(hablado[i], oyo2)
            if sc2 < sc:
                f.unlink(); viejo.replace(f)
            informe[f.name].update({"oido_toma2": oyo2, "parecido_toma2": round(sc2, 3)})
        except Exception as e:
            self.log.warning("No pude regrabar: %s", str(e)[:120])
            if not f.exists():
                viejo.replace(f)
        finally:
            provider.estable, provider.contexto = False, ("", "")
    (audio_dir / "ear.json").write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    malas = [k for k, v in informe.items() if max(v["parecido"], v.get("parecido_toma2", 0)) < 0.85]
    self.log.info("Oído de la voz: %d/%d frases bien%s.", len(informe) - len(malas), len(informe),
                  f" (revisar: {', '.join(malas)})" if malas else "")


def _sonido(f: Path) -> tuple[float, float] | None:
    """Primer y último instante con sonido (voz o respiración) según ffmpeg silencedetect (-45 dB)."""
    import re, subprocess
    try:
        err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-af", "silencedetect=noise=-45dB:d=0.15",
                              "-f", "null", "-"], capture_output=True, text=True, timeout=60).stderr
    except Exception:
        return None
    d = duration(f)
    ini = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    fin = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    start = fin[0] if ini and ini[0] <= 0.02 and fin else 0.0          # silencio al principio → la voz empieza al terminar
    end = d
    if ini and (len(ini) > len(fin) or (fin and fin[-1] >= d - 0.05 and ini[-1] > start)):
        end = ini[-1]                                                   # silencio que llega hasta el final del archivo
    return (start, end) if end > start else None
