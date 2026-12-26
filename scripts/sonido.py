"""Diseñador de sonido de Trendverso (local, 0 tokens). Corre en .venv-voz (numpy, scipy, soundfile).

Uso: python sonido.py '{"run_dir": "...", "music": {"energy": "alta", "bpm": 118, "genre": "..."}}'
Lee audio/voz.wav, audio/timing.json y storyboard.json; escribe audio/mix.wav y audio/sound_report.json.
Reglas: la voz manda. La música baja cuando hablas; los efectos van en las pausas (si caen encima de una
palabra se mueven al hueco más cercano o se bajan 10 dB); un corte de música antes de la frase clave.
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, resample_poly, sosfilt

SR = 48000
job = json.loads(sys.argv[1])
RUN = Path(job["run_dir"])
MUSIC = job.get("music") or {}
rng = np.random.default_rng(11)


def t_(d): return np.arange(int(d * SR)) / SR
def lp(x, f): return sosfilt(butter(2, min(f, SR / 2 - 100), "low", fs=SR, output="sos"), x)
def hp(x, f): return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
def noise(d): return rng.standard_normal(int(d * SR))
def hz(m): return 440 * 2 ** ((m - 69) / 12)


def add(buf, x, t, g=1.0, pan=0.0):
    s = int(t * SR)
    if s >= len(buf) or s + len(x) <= 0:
        return
    if s < 0:
        x, s = x[-s:], 0
    e = min(len(buf), s + len(x))
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[s:e, 0] += x[:e - s] * g * l * 1.414
    buf[s:e, 1] += x[:e - s] * g * r * 1.414


# ───────── voz ─────────
voz, sr = sf.read(RUN / "audio" / "voz.wav")
if voz.ndim > 1:
    voz = voz.mean(1)
if sr != SR:
    voz = resample_poly(voz, SR, sr)
voz = voz / (np.abs(voz).max() + 1e-9) * 0.9
board = json.loads((RUN / "storyboard.json").read_text(encoding="utf-8")) if (RUN / "storyboard.json").exists() else {}
timing = json.loads((RUN / "audio" / "timing.json").read_text(encoding="utf-8"))
DUR = max(len(voz) / SR, float(timing.get("duration", 0)))
N = int(DUR * SR)
voz = np.pad(voz, (0, max(0, N - len(voz))))[:N]

# 10 dic 2026 (el autor, GTA «Ronda»): ElevenLabs deja un chasquido/respiro corto (<0,2 s) al final de algunas frases,
# medio segundo antes de la frase siguiente; se oye como un corte. Se silencian los ruidos aislados de menos de 0,2 s
# que tienen al menos 0,3 s de silencio a cada lado (las palabras reales nunca están tan aisladas y cortas).
def _sin_chasquidos(v):
    e = uniform_filter1d(np.abs(v), int(0.01 * SR)) > 0.02
    on = np.flatnonzero(np.diff(np.r_[0, e.astype(np.int8), 0]))
    segs = []
    for a, b in zip(on[::2], on[1::2]):          # une trozos separados por menos de 80 ms
        if segs and a - segs[-1][1] < 0.08 * SR:
            segs[-1] = (segs[-1][0], b)
        else:
            segs.append((a, b))
    n = 0
    for i, (a, b) in enumerate(segs):
        prev_gap = a - (segs[i - 1][1] if i else 0)
        next_gap = (segs[i + 1][0] if i + 1 < len(segs) else len(v)) - b
        if b - a < 0.25 * SR and prev_gap > 0.3 * SR and next_gap > 0.3 * SR:
            v[max(0, a - int(0.01 * SR)):b + int(0.02 * SR)] = 0
            n += 1
    return v, n
voz, _n_chasq = _sin_chasquidos(voz.copy())
print("chasquidos silenciados:", _n_chasq)

# máscara de habla (palabras del oído + envolvente real)
env = uniform_filter1d(maximum_filter1d(np.abs(voz), int(0.05 * SR)), int(0.08 * SR))
speech = env > 0.04
_first_voice = float(np.argmax(speech) / SR) if speech.any() else 0.0
for w in timing.get("words", []):
    speech[int(w["t0"] * SR):int(w["t1"] * SR)] = True


def is_speech(t, half=0.06):
    a, b = max(0, int((t - half) * SR)), min(N, int((t + half) * SR))
    return bool(speech[a:b].any()) if b > a else False


def nearest_gap(t, radius=0.4):
    for d in np.arange(0, radius, 0.02):
        for c in (t - d, t + d):
            if 0 <= c < DUR and not is_speech(c, 0.09):
                return float(c)
    return None


# ───────── música (según la energía que decidió el debate) ─────────
energy = MUSIC.get("energy", "media")
genre = (MUSIC.get("genre") or "").lower()
energy = {"suspense": "suspenso", "inspiradora": "inspirador", "épica": "inspirador", "epica": "inspirador"}.get(energy, energy)
bpm = int(np.clip(MUSIC.get("bpm") or {"alta": 118, "media": 98, "tranquila": 80, "suspenso": 76,
                                        "inspirador": 92}.get(energy, 98), 70, 128))
synthy = any(k in genre for k in ("synth", "retro", "80", "electr"))
BEAT, STEP = 60 / bpm, 60 / bpm / 4
BAR = 4 * BEAT
ROOTS = [45, 41, 48, 43] if energy != "tranquila" else [45, 41, 36, 43]
CHORDS = [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]]
import hashlib, random as _rnd
_seed = int(hashlib.md5(str(job.get("run_dir", "")).encode()).hexdigest()[:8], 16)
RNG = _rnd.Random(_seed)
epic = any(k in genre for k in ("orquest", "orchestr", "cinemat", "épic", "epic", "trailer", "heroic"))
if epic:                      # menor épico: i – VI – III – VII
    ROOTS, CHORDS = [45, 41, 48, 43], [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]]
    ROOTS, CHORDS = [45, 41, 36, 43], [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]
if energy == "suspenso":      # menor oscuro: Am – F – Dm – E
    ROOTS, CHORDS = [45, 41, 38, 40], [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]]
elif energy == "inspirador":  # mayor que crece: C – G – Am – F
    ROOTS, CHORDS = [48, 43, 45, 41], [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
_shift = RNG.choice([-3, -2, 0, 2, 3, 5])
_order = RNG.choice([[0, 1, 2, 3], [0, 2, 1, 3], [0, 3, 1, 2], [0, 1, 3, 2]])
ROOTS = [ROOTS[i] + _shift for i in _order]
CHORDS = [[m + _shift for m in CHORDS[i]] for i in _order]


def kick(soft=1.0):
    tt = t_(0.35)
    f = 46 + 120 * np.exp(-tt * 36)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 8)
    x += 0.3 * lp(noise(0.35), 2500) * np.exp(-tt * 140)
    return np.tanh(1.5 * x) * soft


def snare():
    tt = t_(0.22)
    return bp(noise(0.22), 1200, 7000) * np.exp(-tt * 20) * 0.8 + 0.4 * np.sin(2 * np.pi * 185 * tt) * np.exp(-tt * 30)


def clap():
    tt = t_(0.2)
    env_ = np.exp(-tt * 26)
    for k in (0.0, 0.012, 0.024):
        env_ = env_ + np.where(tt >= k, np.exp(-(tt - k) * 150), 0) * 0.6
    return bp(noise(0.2), 900, 5200) * env_ * 0.5


def hat(open_=False):
    d = 0.2 if open_ else 0.045
    return hp(noise(d), 7500) * np.exp(-t_(d) * (15 if open_ else 95)) * 0.32


def bassnote(f, d):
    tt = t_(d)
    x = np.sin(2 * np.pi * f * tt) + 0.22 * np.sin(2 * np.pi * 2 * f * tt)
    return np.tanh(1.3 * x * np.minimum(1, tt / 0.005) * np.exp(-tt * 3.2))


def pluck(f, d, bright=3200):
    tt = t_(d)
    saw = sum(np.sin(2 * np.pi * f * k * tt) / k for k in range(1, 9))
    return lp(saw * np.minimum(1, tt / 0.003) * np.exp(-tt * 8), bright) * 0.5


def strings(f, d):
    tt = t_(d)
    saw = sum(np.sin(2 * np.pi * f * k * tt + 0.2 * np.sin(2 * np.pi * 5.5 * tt)) / k for k in range(1, 7))
    return lp(saw * np.minimum(1, tt / 0.02) * np.exp(-tt * 2.5), 2600) * 0.35


def brass(freqs, d):
    tt = t_(d)
    x = sum(sum(np.sin(2 * np.pi * f * k * tt) / (k ** 1.2) for k in range(1, 6)) for f in freqs)
    return np.tanh(1.6 * lp(x, 1800) * np.minimum(1, tt / 0.04) * np.exp(-tt * 3)) * 0.35


def tom(f=70):
    tt = t_(0.6)
    ff = f + 60 * np.exp(-tt * 18)
    return np.tanh(2 * np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-tt * 5)) * 0.9 + lp(noise(0.6), 900) * np.exp(-tt * 9) * 0.3


def pad(freqs, d):
    tt = t_(d)
    x = sum(np.sin(2 * np.pi * f * tt + 0.3 * np.sin(2 * np.pi * 0.2 * tt)) +
            0.5 * np.sin(2 * np.pi * f * 1.003 * tt) for f in freqs)
    env_ = np.minimum(1, tt / 0.6) * np.minimum(1, (d - tt) / 0.6)
    return lp(x * env_, 1800) * 0.12


music = np.zeros((N, 2))
K, S, C, H, HO = kick(), snare(), clap(), hat(), hat(True)
for b in range(int(DUR / BAR) + 2):
    t0 = b * BAR
    if t0 >= DUR:
        break
    root, chord = ROOTS[b % 4], CHORDS[b % 4]
    add(music, pad([hz(m) for m in chord], BAR + 0.3), t0, 0.9 if energy in ("tranquila", "suspenso") else 0.55)
    for st in range(16):
        t = t0 + st * STEP
        if t >= DUR:
            break
        if epic:                                   # orquestal épico de tráiler
            if st in (0, 6, 10) or (b % 2 and st in (12, 14)): add(music, tom(62 if st == 0 else 80), t, 0.6, -0.2 if st % 4 else 0.2)
            if st % 2 == 0: add(music, strings(hz(chord[(st // 2) % 3]), STEP * 1.8), t, 0.18, -0.35 + 0.35 * ((st // 2) % 3))
            if st == 0: add(music, bassnote(hz(root - 12), BAR * 0.9), t, 0.45)
            if False and st == 0 and b % 2 == 0: add(music, brass([hz(m) for m in chord], BEAT * 1.5), t, 0.5)
            if False and st == 8 and b % 4 == 3: add(music, brass([hz(m + 12) for m in chord], BEAT), t, 0.35)
        elif energy == "alta":                       # dembow / house latino
            if st in (0, 4, 8, 12): add(music, K, t, 0.95)
            if st in (3, 6, 11, 14): add(music, S, t, 0.5, 0.05)
            if st in (4, 12) and b % 2: add(music, C, t, 0.45)
            add(music, HO if st % 4 == 2 else H, t, 0.45 if st % 4 == 2 else 0.25, 0.3 if st % 2 else -0.25)
            if st in (0, 3, 6, 8, 11, 14): add(music, bassnote(hz(root - 12), STEP * 2.5), t, 0.5)
            if st in (2, 6, 10, 14):
                for k, m in enumerate(chord): add(music, pluck(hz(m), 0.22, 4200 if synthy else 3000), t, 0.2, -0.3 + 0.3 * k)
            if synthy and st % 2 == 1 and b % 2 == 0: add(music, pluck(hz(chord[(st // 2) % 3] + 12), 0.12, 5000), t, 0.1, 0.4)
        elif energy == "media":                    # pop / lo-fi con groove
            if st in (0, 7, 10): add(music, K, t, 0.85)
            if st in (4, 12): add(music, S, t, 0.45)
            if st % 2 == 0: add(music, H, t, 0.22, 0.2)
            if st in (0, 6, 10): add(music, bassnote(hz(root - 12), STEP * 3), t, 0.45)
            if st in (0, 8):
                for k, m in enumerate(chord): add(music, pluck(hz(m), 0.6, 2400), t, 0.18, -0.3 + 0.3 * k)
            if synthy and st % 4 == 2: add(music, pluck(hz(chord[st % 3] + 12), 0.15, 4500), t, 0.08, 0.3)
        elif energy == "suspenso":                 # tic-tac, latido y ostinato menor
            if st in (0, 3): add(music, kick(0.6), t, 0.55 if st == 0 else 0.35)
            if st % 4 == 0: add(music, hp(noise(0.03), 6000) * np.exp(-t_(0.03) * 120) * 0.5, t, 0.35, 0.3 if st % 8 else -0.3)
            if st == 0: add(music, bassnote(hz(root - 24), BAR * 0.95), t, 0.4)
            if st % 2 == 0: add(music, pluck(hz(chord[(st // 2) % 3] + (12 if b % 4 == 3 else 0)), 0.25, 1600), t, 0.12, 0.35 if st % 4 else -0.35)
        elif energy == "inspirador":               # arpegio que crece y pulso suave
            grow = min(1.0, 0.35 + b * 0.08)
            if st in (0, 8): add(music, kick(0.6), t, 0.5 * grow)
            if st in (4, 12) and b >= 4: add(music, clap(), t, 0.25 * grow)
            if st % 2 == 0: add(music, pluck(hz(chord[(st // 2) % 3] + 12), 0.5, 3200), t, 0.15 * grow, -0.3 + 0.2 * (st % 4))
            if st in (0, 8): add(music, bassnote(hz(root - 12), BEAT * 1.8), t, 0.35)
            if b >= 2 and st == 0: add(music, pad([hz(m + 12) for m in chord], BAR), t, 0.35 * grow)
        else:                                      # cinematográfica con pulso
            if st == 0: add(music, kick(0.7), t, 0.7)
            if st in (8,) and b % 2: add(music, kick(0.5), t, 0.5)
            if st % 4 == 0: add(music, bassnote(hz(root - 12), BEAT * 0.9), t, 0.35)
            if st % 2 == 0: add(music, pluck(hz(chord[(st // 2) % 3] + 12), 0.35, 2200), t, 0.1, 0.4 if st % 4 else -0.4)
music /= np.abs(music).max() + 1e-9

# ───────── instrumentos reales: si hay pistas en musica/<estado>/, se usa una (sin repetir las últimas 3) ─────────
import os, shutil, subprocess
_LIB = Path(__file__).resolve().parent.parent / "musica"
_estado = "epica" if epic else energy
_pistas = sorted((_LIB / _estado).glob("*.mp3")) if not os.environ.get("TV_MUSICA_SINTE") else []
track_name = "sintetizada"
if _pistas:
    _rec_f = _LIB / ".recientes.json"
    try: _rec = json.loads(_rec_f.read_text())
    except Exception: _rec = []
    _cands = [x for x in _pistas if x.name not in _rec[-6:]] or _pistas
    _hint = [x for x in _cands if any(w in genre for w in x.stem.split("-") if len(w) > 3)]
    _NUEVAS = {"us-house-bailable", "us-pop-nostalgico-2010s", "us-dance-pop-minimal", "reggaeton-romantico-luminoso", "us-country-pop",
               "us-pop-navidad", "reggaeton-romantico-melancolico", "reggaeton-romantico-nocturno", "rnb-latino-dembow-lento", "reggaeton-despecho-trap"}
    _base = _hint or _cands
    _pool = ([x for x in _base if x.stem in _NUEVAS] or [x for x in _cands if x.stem in _NUEVAS]
             or [x for x in _base if x.stem.startswith("eleven-")] or _base)   # primero las 10 nuevas (dic 2026), luego ElevenLabs
    # 10 dic 2026 (el autor): la música debe encajar con los sonidos nuevos (subida tonal en tono menor + golpes de cine):
    # por defecto se usa una pista cine-* de cualquier carpeta; solo pareja/amor/humor/fiesta usan sus pistas propias.
    if not any(w in genre for w in ("reggaeton", "romant", "dembow", "pareja", "amor", "humor", "meme", "fiesta", "bailable", "house", "navide")):
        # 19 dic 2026 (el autor): las pistas propias cine-gem-* (Flow Music / Lyria) van SIEMPRE primero
        _gem_estado = [x for x in sorted((_LIB / _estado).glob("cine-gem-*.mp3")) if x.name not in _rec[-2:]] or sorted((_LIB / _estado).glob("cine-gem-*.mp3"))
        _gem_all = [x for x in sorted(_LIB.glob("*/cine-gem-*.mp3")) if x.name not in _rec[-2:]] or sorted(_LIB.glob("*/cine-gem-*.mp3"))
        _cine = [x for x in sorted(_LIB.glob("*/cine-*.mp3")) if x.name not in _rec[-2:]] or sorted(_LIB.glob("*/cine-*.mp3"))
        if _gem_estado:
            _pool = _gem_estado
        elif _gem_all:
            _pool = _gem_all
        elif _cine:
            _pref = [x for x in _cine if any(w in genre for w in x.stem.split("-")[1:] if len(w) > 3)]
            _pool = _pref or _cine
    _sel = _pool[RNG.randrange(len(_pool))]
    if os.environ.get("TV_PISTA"):   # remezcla: misma pista que el video original
        _sel = next((x for x in sorted(_LIB.glob("*/*.mp3")) if x.stem == os.environ["TV_PISTA"]), _sel)
    _ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    try:
        _raw = subprocess.run([_ff, "-v", "error", "-i", str(_sel), "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
                              capture_output=True, check=True).stdout
        _x = np.frombuffer(_raw, np.float32).reshape(-1, 2).astype(np.float64)
        _out, _pos, _xf = np.zeros((N, 2)), 0, int(2.0 * SR)
        while _pos < N:                                   # se repite con fundido de 2 s si el video es más largo
            if _pos > 0:
                _pos -= _xf
                _out[_pos:_pos + _xf] *= np.linspace(1, 0, _xf)[:, None]
            _seg = _x[: N - _pos].copy()
            if _pos > 0:
                _seg[:_xf] *= np.linspace(0, 1, min(_xf, len(_seg)))[:, None]
            _out[_pos:_pos + len(_seg)] += _seg
            _pos += len(_seg)
        music = _out / (np.abs(_out).max() + 1e-9)
        track_name = f"{_estado}/{_sel.stem}"
        _rec_f.write_text(json.dumps((_rec + [_sel.name])[-20:]))
        # ── VARIAS PISTAS POR VIDEO (el autor, 10 dic 2026) ──
        # La música cambia de pista en los «drop» del director que vienen después de un «stop» (el silencio de anticipación),
        # así el salto se siente intencional. Máximo 3 pistas, cambios separados al menos 15 s y nunca en los últimos 8 s.
        # TV_PISTAS="pista1,pista2,pista3" fuerza las pistas; TV_UNA_PISTA=1 lo apaga.
        if not os.environ.get("TV_UNA_PISTA"):
            _mm = sorted(board.get("music", []), key=lambda m: float(m["t"]))
            _cambios = []
            for _i, _m in enumerate(_mm):
                if _m.get("type") == "drop" and _i and _mm[_i - 1].get("type") == "stop":
                    _tc = float(_m["t"])
                    if 6 < _tc < DUR - 8 and (not _cambios or _tc - _cambios[-1] >= 15):
                        _cambios.append(_tc)
            _cambios = _cambios[:2]
            _forz = [x for x in os.environ.get("TV_PISTAS", "").split(",") if x]
            _todas = sorted(_LIB.glob("*/*.mp3"))
            _cine_all = [x for x in _todas if x.stem.startswith("cine-") and x.stem != _sel.stem]
            _usadas, _nombres = {_sel.stem}, [_sel.stem]
            for _k, _tc in enumerate(_cambios):
                _p2 = None
                if len(_forz) > _k + 1:
                    _p2 = next((x for x in _todas if x.stem == _forz[_k + 1]), None)
                if _p2 is None:
                    _g2 = [x for x in _cine_all if x.stem.startswith("cine-gem-") and x.stem not in _usadas]
                    _c2 = _g2 or [x for x in _cine_all if x.stem not in _usadas]
                    if not _c2:
                        break
                    _p2 = _c2[RNG.randrange(len(_c2))]
                _usadas.add(_p2.stem); _nombres.append(_p2.stem)
                _r2 = subprocess.run([_ff, "-v", "error", "-ss", "6", "-i", str(_p2), "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
                                     capture_output=True, check=True).stdout   # desde el s. 6: se salta la intro suave
                _y = np.frombuffer(_r2, np.float32).reshape(-1, 2).astype(np.float64)
                _a = int(_tc * SR)
                _need = N - _a
                while len(_y) < _need:
                    _y = np.concatenate([_y, _y])
                _y = _y[:_need] / (np.abs(_y[:_need]).max() + 1e-9)
                # igualar energía con la pista anterior para que no salte el volumen
                _r_prev = np.sqrt(np.mean(np.square(music[max(0, _a - 8 * SR):_a]))) + 1e-9
                _r_new = np.sqrt(np.mean(np.square(_y[:8 * SR]))) + 1e-9
                _y = _y * min(3.0, _r_prev / _r_new)
                _xf2 = int(0.04 * SR)
                _y[:_xf2] *= np.linspace(0, 1, _xf2)[:, None]
                music[_a:] = _y
            if len(_nombres) > 1:
                track_name = track_name + " + " + " + ".join(_nombres[1:])
                print("varias pistas:", _nombres, "cambios en", _cambios)
        # ── INTRO ÉPICA (el autor, 13 dic 2026): la presentación (gancho/título) va con música épica; al terminar la
        # primera frase, corte de 0,35 s y entra la pista del video con un «drop». TV_SIN_INTRO_EPICA=1 lo apaga.
        if not os.environ.get("TV_SIN_INTRO_EPICA"):
            _ep_gem = [x for x in sorted((_LIB / "epica").glob("cine-gem-*.mp3")) if x.stem != _sel.stem and x.stem not in globals().get("_nombres", [])]
            _ep = [x for x in sorted((_LIB / "epica").glob("*.mp3")) if "piano-pop" not in x.stem]
            _ep += [x for x in sorted(_LIB.glob("*/cine-trap-epico-ascenso.mp3"))]
            _ep = _ep_gem or [x for x in _ep if x.stem != _sel.stem and x.stem not in globals().get("_nombres", [])]
            _ws = timing.get("words", [])
            _ti = None
            _swell_at = None
            for _k, _w in enumerate(_ws):
                if float(_w.get("t1", 0)) >= 2.5 and str(_w.get("w", "")).rstrip().endswith((".", "?", "!")):
                    _ti = float(_w["t1"]) + 0.12
                    # 13 dic 2026 (el autor): tras la frase de inicio, un espacio SOLO de música épica (sube) y el cambio
                    # de pista cae justo antes de que vuelva la voz.
                    if _k + 1 < len(_ws):
                        _nx = float(_ws[_k + 1].get("t0", 0))
                        if _nx - float(_w["t1"]) >= 1.0:
                            _swell_at = float(_w["t1"]) + 0.05
                            _ti = _nx - 0.15
                    break
            if _ti is None and timing.get("lines"):
                _ti = float(timing["lines"][0].get("end", 5))
            if _ep and _ti:
                _ti = max(3.0, min(10.0, _ti))
                _pe = _ep[RNG.randrange(len(_ep))]
                _re = subprocess.run([_ff, "-v", "error", "-ss", "3", "-i", str(_pe), "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
                                     capture_output=True, check=True).stdout
                _e = np.frombuffer(_re, np.float32).reshape(-1, 2).astype(np.float64)
                _ai = int(_ti * SR)
                if len(_e) >= _ai > 0:
                    _e = _e[:_ai] / (np.abs(_e[:_ai]).max() + 1e-9)
                    _rm = np.sqrt(np.mean(np.square(music[:min(N, 8 * SR)]))) + 1e-9
                    _rn = np.sqrt(np.mean(np.square(_e))) + 1e-9
                    _e = _e * min(3.5, 1.6 * _rm / _rn)            # más fuerte que la pista del video (énfasis épico, el autor 13 dic)
                    _e[:int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))[:, None]
                    _cut = int(0.35 * SR)                          # silencio de anticipación antes del drop
                    _e[-_cut:] *= np.linspace(1, 0.03, _cut)[:, None]
                    music[:_ai] = _e
                    # la intro épica suena entera: fuera los soft/stop/drop/dip del director dentro de la intro
                    board["music"] = [m for m in board.get("music", []) if not (m.get("type") in ("soft", "stop", "drop", "dip") and float(m["t"]) < _ti - 0.5)]
                    _f2 = int(0.04 * SR)
                    music[_ai:_ai + _f2] *= np.linspace(0, 1, _f2)[:, None]
                    if not any(m.get("type") == "drop" and abs(float(m["t"]) - _ti) < 1.0 for m in board.get("music", [])):
                        board.setdefault("music", []).append({"t": round(_ti, 2), "type": "drop"})
                    if _swell_at is not None and _ti - _swell_at > 0.8:
                        board.setdefault("music", []).append({"t": round(_swell_at, 2), "type": "swell"})
                        # 14 dic 2026 (el autor): INTRO TRÁILER — en el hueco tras el gancho la épica suena ALTA
                        # durante todo el montaje (no solo 3 s)
                        globals()["_TRAILER"] = (_swell_at, _ti)
                    globals()["_INTRO_FIN"] = _ti
                    track_name = f"intro épica {_pe.stem} → " + track_name
                    print("intro épica:", _pe.stem, "hasta", round(_ti, 2), "s")
    except Exception as e:
        print("música real no disponible:", e)

# momentos de música del director: build / stop / drop / soft
mgain = np.ones(N)
fx = np.zeros((N, 2))


def riser(d=1.2):
    tt = t_(d)
    return hp(noise(d), 1200) * (tt / d) ** 2 * 0.35 + np.sin(2 * np.pi * np.cumsum(300 + 900 * (tt / d) ** 2) / SR) * (tt / d) ** 3 * 0.08


def impact():
    tt = t_(0.9)
    k = kick()
    k = np.pad(k, (0, max(0, len(tt) - len(k))))[:len(tt)]
    return np.tanh(2 * k) * 0.6 + lp(noise(0.9), 700) * np.exp(-tt * 6) * 0.5


for m in board.get("music", []):
    t = float(m["t"])
    if not 0 <= t < DUR:
        continue
    if m["type"] == "build":
        add(fx, riser(1.2), max(0, t - 1.2), 0.5)
    elif m["type"] == "stop":
        # 18 dic 2026 (el autor: «silencios tras las transiciones»): el «stop» ya no deja la música en silencio (antes 5 %
        # durante 0,9 s, y con la pausa de voz entre escenas se oía un hueco). Ahora baja a ~35 % (−9 dB) solo 0,5 s.
        a, b = int(max(0, t - 0.2) * SR), int(min(DUR, t + 0.3) * SR)
        mgain[a:b] = np.minimum(mgain[a:b], 0.35)
    elif m["type"] == "drop":
        add(fx, impact(), t, 0.45)
    elif m["type"] == "soft":
        a, b = int(t * SR), int(min(DUR, t + 4) * SR)
        mgain[a:b] = np.minimum(mgain[a:b], 0.5)
    # 13 dic 2026 (el autor): la música sube o baja según el momento, sincronizada con la animación
    elif m["type"] == "swell":      # sube ~4 dB unos 3 s (clímax, montaje, momento firma, pausa sin voz)
        _tr = globals().get("_TRAILER")
        if _tr and abs(t - _tr[0]) < 0.05:          # intro tráiler: toda la ventana, ~+6 dB
            a, b = int(t * SR), int(min(DUR, _tr[1]) * SR)
            # el autor 14 dic: la épica más alta en las transiciones (hasta ~+9 dB) y SUBIENDO poco a poco (crescendo)
            mgain[a:b] = np.maximum(mgain[a:b], np.power(2.8, np.minimum(1.0, np.linspace(0.0, 1.0, max(1, b - a)) / 0.15)))   # sube muy rápido: al máximo en ~0,7 s (el autor 09:01)
        else:
            a, b = int(t * SR), int(min(DUR, t + 3) * SR)
            mgain[a:b] = np.maximum(mgain[a:b], 1.6)
    elif m["type"] == "dip":        # baja ~8 dB unos 2 s (dato clave, tensión, antes de revelar)
        a, b = int(t * SR), int(min(DUR, t + 2) * SR)
        mgain[a:b] = np.minimum(mgain[a:b], 0.4)
mgain = uniform_filter1d(mgain, int(0.06 * SR))

# ───────── efectos ─────────
def whoosh(d=0.35, up=True):
    tt = t_(d)
    sweep = np.linspace(400, 3500, len(tt)) if up else np.linspace(3500, 400, len(tt))
    x = np.zeros(len(tt))
    n = noise(d)
    for k in range(0, len(tt), 2400):
        x[k:k + 2400] = bp(n[k:k + 2400], max(100, sweep[k] * 0.6), min(SR / 2 - 200, sweep[k] * 1.6))
    return x * np.sin(np.pi * tt / d) ** 2 * 0.9


def pop():
    tt = t_(0.12)
    return np.sin(2 * np.pi * np.cumsum(900 - 500 * tt / 0.12) / SR) * np.exp(-tt * 40) * 0.8


def click():
    tt = t_(0.05)
    return (np.sin(2 * np.pi * 2400 * tt) * 0.6 + bp(noise(0.05), 2000, 8000) * 0.4) * np.exp(-tt * 90)


def tick():
    tt = t_(0.04)
    return np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt * 120) * 0.6


def shimmer():
    tt = t_(0.8)
    return sum(np.sin(2 * np.pi * f * tt) for f in (2093, 2637, 3136)) * np.exp(-tt * 4) * 0.12


SFX = {"whoosh": lambda: whoosh(0.35), "swipe": lambda: whoosh(0.22, False), "pop": pop, "click": click,
       "tick": tick, "riser": lambda: riser(0.9), "impact": impact, "shimmer": shimmer}
for _n, _f in {'boom': 'impact', 'boing': 'pop', 'scratch': 'swipe', 'cash': 'shimmer', 'fail': 'impact', 'crickets': 'tick', 'ding': 'shimmer', 'glitch': 'click', 'shutter': 'click', 'slide': 'whoosh', 'buzzer': 'click', 'gasp': 'whoosh', 'heartbeat': 'impact'}.items():
    SFX[_n] = SFX[_f]   # respaldo sintetizado; se reemplaza por el de ElevenLabs si existe
# efectos reales de ElevenLabs (marca/eleven/sfx/<tipo>_N.mp3) si existen; si no, los sintetizados
_SFXDIR = Path(__file__).resolve().parent.parent / "marca" / "eleven" / "sfx"


def _load_mp3(f):
    import shutil as _sh, subprocess as _sp
    ff = _sh.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    raw = _sp.run([ff, "-v", "error", "-i", str(f), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
                  capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


sfx_real = 0
for _k in list(SFX):
    _vs = sorted(_SFXDIR.glob(f"{_k}_*.mp3")) if _SFXDIR.is_dir() else []
    try:
        _arr = [_load_mp3(f) for f in _vs]
        _arr = [a / (np.abs(a).max() + 1e-9) * 0.8 for a in _arr if len(a)]
    except Exception:
        _arr = []
    if _arr:
        SFX[_k] = (lambda arr: (lambda: arr[RNG.randrange(len(arr))]))(_arr)
        sfx_real += 1
GAIN = {"whoosh": 0.297, "swipe": 0.255, "pop": 0.255, "click": 0.255, "tick": 0.212, "riser": 0.34, "impact": 0.425, "shimmer": 0.255,
        "boom": 0.468, "boing": 0.297, "scratch": 0.34, "cash": 0.297, "fail": 0.297, "crickets": 0.255,
        "ding": 0.255, "glitch": 0.255, "shutter": 0.255, "slide": 0.255, "buzzer": 0.255, "gasp": 0.255, "heartbeat": 0.34}
cues = sorted(board.get("sfx", []), key=lambda c: c["t"])
_tonal = None   # riser TONAL (musical, no ruido «corporativo») de ElevenLabs si existe: marca/eleven/sfx/riser_tonal_N.mp3
_tf = sorted(_SFXDIR.glob("riser_tonal_*.mp3")) if _SFXDIR.exists() else []
if _tf:
    _tsel = _tf[int(rng.integers(len(_tf)))]
    _tonal = lambda f=_tsel: _load_mp3(f)
moved, placed, last = 0, 0, -9.0
_eventos = []   # 13 dic 2026: lo que suena y cuándo, para que la animación vaya al mismo cuadro
_golpes = []   # 10 dic 2026 (reel de itsruiz.jr): riser tonal → silencio → golpe
_cnt = {}
# 10 dic 2026 (el autor): biblioteca depurada; los tipos retirados se reasignan
_REMAP = {"slide": "swipe", "shutter": "click", "buzzer": "glitch", "crickets": "tick", "fail": "boom",
          "gasp": "whoosh", "heartbeat": "impact", "riser_tonal": "riser", "boing": "pop"}
for c in cues:
    t, kind = float(c["t"]), _REMAP.get(c["type"], c["type"])
    # pocos efectos (regla del autor, 8 dic 2026): máx. 8 por video, 3 s entre uno y otro, dramáticos 1 en total
    _en_intro = t < globals().get("_INTRO_FIN", -1)
    if kind not in SFX or kind not in GAIN or not 0 <= t < DUR or t - last < (0.5 if _en_intro else 3.0) or (placed >= 8 and not _en_intro):
        continue
    _cnt[kind] = _cnt.get(kind, 0) + 1
    if kind in ("pop", "whoosh", "swipe", "click") and _cnt[kind] > (8 if _en_intro else 3):
        continue
    _drama = ("boom", "heartbeat", "riser", "gasp", "scratch", "crickets", "fail", "buzzer", "impact")
    if kind in _drama and sum(_cnt.get(k, 0) for k in _drama) > 1:
        continue
    g = GAIN[kind]
    _tg = t if not is_speech(t) else nearest_gap(t, 0.8)
    if kind in ("boom", "impact", "scratch", "fail") and _tg is not None:
        t = _tg
        # técnica viral: subida TONAL que lleva al momento, medio segundo de silencio total y el golpe
        rt = _tonal if _tonal is not None else SFX["riser"]
        add(fx, rt(), max(0, t - 2.4), GAIN["riser"] * 0.9)
        # 18 dic 2026 (el autor: «en el segundo 4 hay un corte que provoca un silencio»): el silencio antes del golpe
        # solo en el giro; en la intro tráiler o en los primeros 10 s se oye como un corte de sonido → ahí el golpe va sin hueco.
        if not _en_intro and t >= 10:
            _golpes.append(t)
        add(fx, SFX[kind](), t, g, rng.uniform(-0.3, 0.3))
        _eventos.append({"t": round(max(0, t - 2.4), 2), "tipo": "subida_tonal"})
        _eventos.append({"t": round(t, 2), "tipo": "golpe_" + kind})
        placed, last = placed + 1, t
        continue
    if kind in ("riser",):
        t0 = max(0, t - 0.9)
        add(fx, SFX[kind](), t0, g * (0.5 if is_speech(t0 + 0.45, 0.45) else 1.0))
    else:
        if is_speech(t):
            gap = nearest_gap(t)
            if gap is not None:
                t, moved = gap, moved + 1
            else:
                g *= 0.32  # -10 dB si no hay hueco
        add(fx, SFX[kind](), t, g, rng.uniform(-0.3, 0.3))
    _eventos.append({"t": round(t, 2), "tipo": kind})
    placed, last = placed + 1, t
# apertura: golpe + shimmer bajo el título
add(fx, shimmer(), 0.05, 0.25)
if _first_voice > 1.2:                       # intro: solo un whoosh suave de entrada (sin subida ni golpe dramático)
    add(fx, SFX["whoosh"](), 0.05, 0.3)

# ───────── mezcla ─────────
_tt = np.arange(N) / SR
_first = float(np.argmax(speech) / SR) if speech.any() else 0.0     # primera palabra (después de la intro)
intro = np.clip((_first - 0.1 - _tt) / 0.6, 0, 1)   # la música suena fuerte en la intro y ya está abajo cuando entra la voz (antes tapaba los primeros segundos)
# La música NUNCA opaca la narración (regla del autor, 8 dic 2026): se nivela por energía (RMS), no por pico,
# porque las pistas nuevas (reggaeton, pop) vienen muy comprimidas. Con voz: 23 dB por debajo de la voz; en pausas: 12 dB.
_rms = lambda x: float(np.sqrt(np.mean(np.square(x)))) + 1e-9
_v_rms = _rms(voz[speech]) if speech.any() else _rms(voz)
_m = music.mean(1) if music.ndim == 2 else music
_m_rms = _rms(_m[_m != 0]) if np.any(_m != 0) else 1.0
music = music * (_v_rms / _m_rms)
# 10 dic 2026 (el autor, GTA «Ronda»): en pausas cortas la música subía 11 dB y volvía a bajar de golpe con la primera palabra
# (bombeo que suena a «corte»). Ahora las pausas de menos de 0,9 s cuentan como habla y la subida/bajada dura 0,5 s.
_cerrado = maximum_filter1d(speech.astype(np.uint8), int(0.9 * SR)).astype(float)
_hablando = uniform_filter1d(_cerrado, int(0.5 * SR))
# 10 dic 2026 (el autor, GTA «no tiene ni música»): las pistas cine-* son suaves (pads, piano) y a -23 dB no se oían.
# Con ellas: -17 dB bajo la voz al hablar y -9 dB en pausas; el resto de pistas sigue en -23 / -12.
_cine = "cine-" in track_name
_hi, _lo = (-9, -17) if _cine else (-12, -23)
duck = 10 ** (_hi / 20) - (10 ** (_hi / 20) - 10 ** (_lo / 20)) * np.clip(_hablando * 1.6, 0, 1)
fx_duck = 1 - 0.4 * uniform_filter1d(speech.astype(float), int(0.05 * SR))
base = 1.0
fade = np.minimum(1, np.arange(N) / (0.4 * SR)) * np.minimum(1, (N - np.arange(N)) / (1.2 * SR))
# Silencio antes del golpe (10 dic 2026): la música y los efectos se cortan ~0,45 s antes de cada golpe dramático
# (después de la subida tonal) y vuelven de golpe con el impacto. La voz nunca se toca.
hueco = np.ones(N)
for _t in _golpes:
    a, b = int(max(0, _t - 0.45) * SR), int(_t * SR)
    if b > a:
        env = np.full(b - a, 0.03)
        k = min(int(0.04 * SR), (b - a) // 2)
        env[:k] = np.linspace(1, 0.03, k)
        hueco[a:b] = np.minimum(hueco[a:b], env)
fx_hueco = hueco.copy()
for _t in _golpes:   # el golpe sí suena
    a = int(_t * SR); fx_hueco[a:a + int(1.5 * SR)] = 1
mix = np.stack([voz, voz], 1) + music * (base * (1 + 0.6 * intro) * mgain * duck * fade * hueco)[:, None] + fx * (fx_duck * fx_hueco)[:, None]
mix = np.tanh(mix * 1.05) * 0.95
sf.write(RUN / "audio" / "mix.wav", mix.astype(np.float32), SR)
# 13 dic 2026: créditos de la música real (Openverse, CC BY) para la descripción
try:
    _cr = json.loads((_LIB / "openverse" / "creditos.json").read_text(encoding="utf-8"))
    _usadas_ov = [n for n in _cr if n.rsplit(".", 1)[0] in track_name]
    if _usadas_ov:
        (RUN / "creditos_musica.txt").write_text("Música: " + "; ".join(
            f"«{_cr[n]['titulo']}» de {_cr[n]['autor']} ({_cr[n]['licencia']}, vía Openverse)" for n in _usadas_ov) + "\n", encoding="utf-8")
except Exception:
    pass
(RUN / "audio" / "sound_report.json").write_text(json.dumps({
    "genre": MUSIC.get("genre", ""), "track": track_name, "energy": energy, "bpm": bpm, "duration": round(DUR, 2),
    "eventos": sorted(_eventos + [{"t": round(float(m["t"]), 2), "tipo": "musica_" + m["type"]} for m in board.get("music", [])
                              if 0 <= float(m["t"]) < DUR] + [{"t": round(x, 2), "tipo": "cambio_de_pista"} for x in globals().get("_cambios", [])],
                     key=lambda e: e["t"]),
    "sfx": placed, "sfx_reales": sfx_real, "golpes_con_silencio": len(_golpes), "riser_tonal": _tonal is not None, "moved": moved, "music_moments": len(board.get("music", []))}, ensure_ascii=False))
print("ok", DUR)
