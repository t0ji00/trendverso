"""Convierte una canción (de Flow Music u otra) en partitura: tempo, notas y partes, para que cada rebote caiga en una nota.
Solo usa numpy y ffmpeg. Uso: python -m trendverso.satisfactorio.escuchar cancion.wav [bpm]"""
from __future__ import annotations

import subprocess
import sys

import numpy as np

SR, HOP = 22050, 256


def leer(archivo, sr: int = SR, canales: int = 1) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(archivo), "-ac", str(canales), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32)
    return x if canales == 1 else x.reshape(-1, canales)


def _stft(y: np.ndarray, n: int, zp: int = 1) -> np.ndarray:
    y = np.pad(y, n // 2); w = np.hanning(n); k = 1 + (len(y) - n) // HOP; out = []
    for a in range(0, k, 2000):   # por tandas, para no llenar la memoria
        idx = np.arange(n)[None, :] + HOP * np.arange(a, min(k, a + 2000))[:, None]
        out.append(np.abs(np.fft.rfft(y[idx] * w, n * zp, axis=1)).astype(np.float32))
    return np.concatenate(out).T


def escuchar(archivo, bpm: float = 0) -> dict:
    y = leer(archivo)
    S = _stft(y, 1024); fr = np.fft.rfftfreq(1024, 1 / SR)
    bordes = np.geomspace(300, 6000, 41)
    bandas = np.array([S[(fr >= a) & (fr < b)].sum(0) if ((fr >= a) & (fr < b)).any() else S[np.argmin(abs(fr - a))] for a, b in zip(bordes[:-1], bordes[1:])])
    db = 20 * np.log10(np.maximum(bandas, 1e-3 * bandas.max()))
    on = np.concatenate([[0, 0], np.maximum(db[:, 2:] - db[:, :-2], 0).mean(0)])
    ft = np.arange(len(on)) * HOP / SR
    pre = np.maximum(on - np.convolve(on, np.ones(41) / 41, "same"), 0)
    dur = len(y) / SR
    # tempo y arranque de la cuadrícula
    mejor = (-1.0, 100.0, 0.0)
    for b in (np.arange(bpm - .6, bpm + .61, .02) if bpm else np.arange(72, 144, .05)):
        p = 60 / b / 2
        for f in np.arange(0, p, .012):
            v = float(np.interp(np.arange(f, dur, p), ft, pre).mean())
            if v > mejor[0]: mejor = (v, float(b), float(f))
    _, b, f0 = mejor; paso = 60 / b / 4
    # notas: ataques sobre la rejilla de semicorcheas
    Z = _stft(y, 4096, 2); ff = np.fft.rfftfreq(8192, 1 / SR); mids = np.arange(48, 101)
    hz = 440 * 2.0 ** ((mids - 69) / 12)
    def pico(h):
        i = np.round(hz * h / (SR / 8192)).astype(int); i = np.clip(i, 2, len(ff) - 3)
        return np.max([Z[i + d] for d in (-2, -1, 0, 1, 2)], axis=0)
    A1, A2, A3, Am = pico(1), pico(2), pico(3), pico(.5)
    sal = np.sqrt(A1) + .35 * np.sqrt(A2) + .15 * np.sqrt(A3) - .45 * np.sqrt(Am)
    sal *= np.linspace(.85, 1.12, len(mids))[:, None]
    umbral = np.percentile(on, 72); notas = []
    for k in range(int((dur - f0) / paso)):
        t = f0 + k * paso; i = int(round(t * SR / HOP)); v = on[max(0, i - 3):i + 5]
        if not len(v) or v.max() < umbral: continue
        s1, s0 = sal[:, i + 6:i + 12], sal[:, max(0, i - 12):max(1, i - 6)]
        if not s1.size: continue
        g = s1.mean(1) - .55 * s0.mean(1)
        notas.append([t, int(mids[int(g.argmax())]), float(v.max()), k])
    m = np.median([n[2] for n in notas])
    notas = [n for n in notas if n[2] > (.5 if n[3] % 2 == 0 else .8) * m]
    # primera nota fuerte = primer tiempo del compás
    k0 = next(n[3] for n in notas if n[2] > .8 * m)
    notas = [[round(n[0], 4), n[1], round(n[2] / m, 3), n[3] - k0] for n in notas if n[3] >= k0]
    t0 = f0 + k0 * paso; compas = 16 * paso
    fuerza = np.sqrt((S ** 2).sum(0)); rms = np.convolve(fuerza, np.ones(9) / 9, "same")
    ult = notas[-1]
    # acorde final: el último ataque fuerte; lo que sigue es la cola
    finales = [n for n in notas if n[2] > .6]; ult = finales[-1] if finales else ult
    # partes: cambios de timbre y energía en los compases
    nb = max(1, int(np.ceil((ult[0] - t0 - 1e-3) / compas)))
    G = np.array([S[(fr >= a) & (fr < z)].sum(0) for a, z in zip(np.geomspace(40, 8000, 25)[:-1], np.geomspace(40, 8000, 25)[1:])])
    feats = []
    for c in range(nb):
        i, j = int((t0 + c * compas) * SR / HOP), int((t0 + (c + 1) * compas) * SR / HOP)
        x = np.log1p(G[:, i:max(i + 1, j)].mean(1)); feats.append(x)
    F = np.array(feats); nov = np.zeros(nb + 1)
    for c in range(1, nb):
        a, z = F[max(0, c - 3):c].mean(0), F[c:c + 3].mean(0); nov[c] = np.linalg.norm(a - z)
    return {"bpm": round(b, 3), "t0": round(t0, 4), "compas": round(compas, 5), "compases": nb, "novedad": [round(float(x), 3) for x in nov], "final": round(ult[0], 4),
            "dur": round(dur, 3), "notas": notas}


def partes(r: dict, n: int = 7) -> list[int]:
    """Compases donde empieza cada una de las n partes: donde más cambia la música, sin partes muy cortas ni muy largas."""
    nb, nov = r["compases"], r["novedad"]
    lo, hi = max(1, round(nb / n * .72)), int(np.ceil(nb / n * 1.4))
    mejor: dict[tuple[int, int], tuple[float, list[int]]] = {(0, 0): (0.0, [0])}
    for q in range(1, n + 1):
        for fin in range(1, nb + 1):
            op = [(mejor[(q - 1, a)][0] + (nov[fin] if fin < nb else 0) - .02 * abs(fin - a - nb / n), mejor[(q - 1, a)][1] + [fin])
                  for a in range(max(0, fin - hi), fin - lo + 1) if (q - 1, a) in mejor]
            if op: mejor[(q, fin)] = max(op)
    return mejor[(n, nb)][1]


if __name__ == "__main__":
    r = escuchar(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0)
    print({k: v for k, v in r.items() if k not in ("notas", "novedad")}, "notas:", len(r["notas"]), "partes:", partes(r))
