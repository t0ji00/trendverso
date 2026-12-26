"""Sonido del video 3D: voz + música que se frena en la pausa + efectos colgados del movimiento (eventos.json)."""
import json, os, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfilt
AQ = os.path.dirname(os.path.abspath(__file__)); RA = os.path.abspath(AQ + "/../../.."); SR = 48000
T = json.load(open(AQ + "/tiempos.json")); DUR = 88.6; N = int(DUR * SR); rng = np.random.default_rng(7)
def lee(p, ch=2):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
    return np.frombuffer(r, "<f4").reshape(-1, ch).copy()
def fil(x, a=None, b=None, o=2):
    if a and b: s = butter(o, [a, b], "band", fs=SR, output="sos")
    elif a: s = butter(o, a, "high", fs=SR, output="sos")
    else: s = butter(o, b, "low", fs=SR, output="sos")
    return sosfilt(s, x, axis=0)
fx = np.zeros((N, 2), "f4"); amb = np.zeros((N, 2), "f4")
def pon(t, s, g=1., pan=0., bus=None):
    bus = fx if bus is None else bus; i = int(t * SR)
    if s.ndim == 1: s = np.stack([s * min(1, 1 - pan), s * min(1, 1 + pan)], 1)
    if i < 0: s = s[-i:]; i = 0
    n = min(len(s), N - i)
    if n > 0: bus[i:i + n] += (s[:n] * g).astype("f4")
ru = lambda d: rng.standard_normal(int(d * SR)); tt = lambda d: np.arange(int(d * SR)) / SR
def norma(s): return s / (np.abs(s).max() + 1e-9)
SF = {}
def sfx(n, t, g, pan=0):
    if n not in SF:
        x = lee(f"{RA}/marca/eleven/sfx/{n}.mp3"); m = np.abs(x).max(1); x = x[np.argmax(m > .03 * m.max()):]; SF[n] = norma(x)
    x = SF[n]; pon(t, x * np.array([min(1, 1 - pan), min(1, 1 + pan)]), g)
def paso(f, sup):
    d = .16; t = tt(d); low = np.sin(2 * np.pi * (70 + 60 * np.exp(-t * 60)) * t) * np.exp(-t * 38)
    b = dict(pasto=(900, 5200, 24, .5), cemento=(350, 2600, 60, .4), madera=(180, 1400, 45, .5))[sup]; r = fil(ru(d), b[0], b[1]) * np.exp(-t * b[2])
    return norma(low * .8 + r * b[3]) * (.35 + .65 * f)
def golpe(d=.7, f0=48):
    t = tt(d); return norma(np.sin(2 * np.pi * (f0 * t + 5 * (1 - np.exp(-t * 26)) )) * np.exp(-t * 9) + .5 * fil(ru(d), None, 500) * np.exp(-t * 16))
def disparo():
    s = np.zeros(int(.3 * SR)); 
    for a, g in ((0, 1), (.012, .5), (.085, .8), (.1, .35)):
        n = int(.03 * SR); i = int(a * SR); s[i:i + n] += fil(ru(.03), 1800, 9000) * np.exp(-tt(.03) * 190) * g
    t = tt(.3); s += .10 * np.sin(2 * np.pi * (5200 + 1800 * t) * t) * np.exp(-t * 9) * (t > .1); return norma(s)
def crujido(d, dens):
    s = np.zeros(int(d * SR)); t = 0
    while t < d - .04:
        n = int(.03 * SR); i = int(t * SR); f = rng.uniform(900, 2800); s[i:i + n] += fil(ru(.03), f, f * 2.2) * np.exp(-tt(.03) * rng.uniform(120, 260)) * rng.uniform(.3, 1); t += rng.exponential(dens)
    return norma(s)
def rompe():
    s = np.concatenate([crujido(.45, .012), np.zeros(int(.1 * SR))]); t = tt(.55)[:len(s)]; s = s[:len(t)] * np.exp(-t * 6); k = fil(ru(.09), 400, 6000) * np.exp(-tt(.09) * 45); s[:len(k)] += norma(k) * 1.6; return norma(s)
def aire(d, a=300, b=1800):
    t = tt(d) / d; return norma(fil(ru(d), a, b) * np.sin(np.pi * t ** .8) ** 2)
def motor(d, f, ent=.25, sal=.35, vib=.02):
    t = tt(d); fase = 2 * np.pi * np.cumsum(f * (1 + vib * np.sin(2 * np.pi * 1.7 * t))) / SR if np.ndim(f) == 0 else 2 * np.pi * np.cumsum(f[:len(t)]) / SR
    s = sum(np.sin(fase * k + k) / k ** .9 for k in (1, 2, 3, 4, 6, 8)); s = np.tanh(s * .8) + .35 * fil(ru(d), 80, 700) * (1 + .5 * np.sin(fase / 2)); s = fil(s, 45, 900)
    return norma(s * np.clip(t / ent, 0, 1) * np.clip((d - t) / sal, 0, 1))
def bocina(d=.2, a=415, b=520):
    t = tt(d); return norma(fil(np.sign(np.sin(2 * np.pi * a * t)) + np.sign(np.sin(2 * np.pi * b * t)), 300, 2600) * np.clip(t / .01, 0, 1) * np.clip((d - t) / .04, 0, 1))
def lapiz(d):
    t = tt(d); e = np.clip(np.sin(2 * np.pi * 4.3 * t + 1.3 * np.sin(2 * np.pi * .9 * t)), 0, 1) ** .6; return norma(fil(ru(d), 2200, 7000) * e)
def aves(d):
    s = np.zeros(int(d * SR)); t = .3
    while t < d - .5:
        f = rng.uniform(2600, 4300)
        for k in range(rng.integers(2, 5)):
            x = tt(.07); n = np.sin(2 * np.pi * (f * x + rng.uniform(-6000, 6000) * x * x)) * np.sin(np.pi * x / .07) ** 2; i = int((t + k * .11) * SR); s[i:i + len(n)] += n[:max(0, len(s) - i)] * rng.uniform(.4, 1)
        t += rng.uniform(1.1, 2.6)
    return s * .5
# ── ambiente por lugar ──
def ambiente(a, b, tipo):
    d = b - a; t = tt(d); env = np.clip(t / .12, 0, 1) * np.clip((d - t) / .12, 0, 1)
    if tipo == "calle": s = norma(fil(ru(d), 200, 1100)) * .035 + aves(d) * .045
    elif tipo == "cuarto": s = norma(fil(ru(d), 90, 420)) * .02
    else: return
    pon(a, s * env, 1, 0, amb)
for a, b, k in ((0, 4.22, "calle"), (4.22, 16.42, "cuarto"), (16.42, 36.93, "calle"), (51.75, 63.25, "calle"), (63.25, 71.45, "cuarto"), (71.45, 78.45, "calle"), (78.45, 83.2, "cuarto"), (83.2, 88.6, "calle")): ambiente(a, b, k)
# ── pasos medidos en el movimiento ──
SUP = dict(T01="pasto", T07="pasto", T09="pasto", T11="cemento", T13="cemento", T18="cemento", T19="cemento", T20="madera", T22="cemento", T24="madera")
EV = json.load(open(AQ + "/eventos.json"))
for n, L in EV.items():
    ya = []
    for t, _, f, x in sorted(L):
        if n == "T01" or any(abs(t - u) < .05 for u in ya): continue
        ya.append(t); pon(t, paso(f, SUP.get(n, "cemento")), .16 + .16 * f, x * .5)
# ── acciones ──
for t in (.62, 22.62, 31.72, 55.62, 77.95): pon(t - .01, disparo(), .34)
pon(1.15, aire(1.5, 250, 1500), .13)                                   # la cámara se aleja
pon(1.6, crujido(1.9, .16), .10)                                       # el buzón cede
pon(4.22, aire(.35, 500, 3000), .09); pon(4.4, motor(4.0, 62, .4, .5), .035)
for k in range(12): pon(4.6 + k * .30, paso(.2, "madera"), .035, -.3 + k * .05)   # trencito
pon(8.66, aire(.7, 1200, 5200), .10); pon(11.42, aire(.3, 900, 4000), .10)
for t in (14.10, 15.28): pon(t - .16, aire(.18, 1500, 6000), .12); pon(t, paso(.4, "madera"), .16)
pon(16.42, aire(.4, 300, 1600), .08); pon(24.92, aire(.3, 400, 2000), .08)
pon(27.0, aire(.6, 300, 1500), .10); pon(27.9, crujido(1.3, .11), .13)
pon(29.17, rompe(), .38); pon(29.43, rompe(), .55); pon(29.46, aire(.5, 500, 2400), .18); pon(29.96, golpe(), .62); pon(29.97, fil(ru(.5), 900, 4500) * np.exp(-tt(.5) * 9) * .3, .28)
pon(30.35, crujido(.5, .09), .08)
d = 35.06 - 32.95; r = fil(ru(d), 35, 170) * np.linspace(.5, 1, int(d * SR)); pon(32.95, norma(r), .20); pon(35.06, golpe(.9, 40), .55); pon(35.08, crujido(.5, .03), .10)
pon(36.32, aire(.6, 350, 2200), .22)
sfx("click_1", 36.93, .30); sfx("pop_es1", 40.34, .32); sfx("ding_es2", 40.42, .10); sfx("pop_es3", 41.04, .30); sfx("click_es1", 41.46, .28)
pon(41.62, aire(.4, 400, 2400), .20); pon(41.9, golpe(.4, 62), .34)
pon(41.70, motor(9.95, 54, .25, .4), .06); pon(43.0, fil(ru(.5), 2500, 7000) * np.exp(-tt(.5) * 6) * .3, .10)   # autobús y puerta
sfx("click_es2", 44.05, .16); sfx("ding_es1", 44.45, .12); sfx("scratch_1", 46.72, .10)
pon(51.75, motor(2.1, 41, .1, .3, .05), .11); pon(53.72, motor(1.4, 78, .08, .3), .06); pon(53.92, bocina(.14), .055, .2); pon(54.12, bocina(.2), .055, .2)
pon(54.98, aire(.45, 500, 2600), .14); pon(57.0, motor(2.2, 41, .3, 1.2, .05), .045)
pon(62.02, norma(fil(ru(.16), 250, 1800) * np.exp(-tt(.16) * 34)), .26); sfx("pop_es2", 62.02, .10)
pon(68.35, lapiz(3.0), .055)
f = np.linspace(66, 38, int(2.6 * SR)); pon(71.45, motor(2.6, f, .15, .8), .10); pon(73.6, fil(ru(.6), 2000, 7000) * np.exp(-tt(.6) * 7) * .3, .11); pon(73.78, golpe(.5, 55), .40)
pon(75.62, aire(.35, 400, 2200), .10)
for k in range(5): pon(78.62 + k * .13, paso(.2, "madera"), .06, -.4 + k * .2)
sfx("pop_es4", 81.55, .16); sfx("pop_es1", 84.70, .26); sfx("whoosh_es4", 85.30, .10); sfx("click_es3", 86.15, .28); sfx("ding_es3", 86.22, .10)
# ── música: se frena como un disco en la pausa y vuelve ──
MUS = sys.argv[1] if len(sys.argv) > 1 else RA + "/musica/media/eleven-media-funk.mp3"; m = lee(MUS); P0, P1 = 36.93, 41.62; q = np.zeros((N, 2), "f4")
a = int(P0 * SR); q[:a] = m[:a]; fr = .55; t = tt(fr); pos = P0 + t - t * t / (2 * fr); i = (pos * SR).astype(int); q[a:a + len(t)] = m[i] * (1 - t / fr)[:, None] ** .5
p1 = P0 + fr / 2; t = tt(.35); vel = t / .35; pos = p1 + np.cumsum(vel) / SR; b = int((P1 - .1) * SR); q[b:b + len(t)] = m[(pos * SR).astype(int)] * vel[:, None]; b += len(t); r = m[int(pos[-1] * SR):]; n = min(len(r), N - b); q[b:b + n] = r[:n]
fin = int(1.6 * SR); q[-fin:] *= np.linspace(1, 0, fin)[:, None] ** 1.3
v = lee(AQ + "/voz.wav", 1)[:, 0]; v = np.pad(v, (0, max(0, N - len(v))))[:N]
h = int(.02 * SR); e = np.sqrt(np.maximum(np.convolve(v ** 2, np.ones(h) / h, "same"), 0)); act = (e > .02).astype(float); w = int(.22 * SR); act = np.convolve(act, np.ones(w) / w, "same"); act = np.clip(act * 1.6, 0, 1)
q *= (10 ** ((-19.5 - 5.5 * act) / 20) / (np.sqrt((m ** 2).mean()) * 10 ** (12 / 20) + 1e-9) * 1.0)[:, None] * 1.25
fx *= (1 - .22 * act)[:, None]; vv = norma(v) * .80
mez = np.stack([vv, vv], 1) + q + fx * .9 + amb
for n_, x in (("voz", vv), ("musica", q), ("efectos", fx), ("ambiente", amb)): print(n_, "rms %.1f dB  max %.2f" % (20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9), np.abs(x).max()))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "loudnorm=I=-14.5:TP=-1.2:LRA=9", "-ar", str(SR), AQ + "/mezcla.wav"], input=mez.astype("<f4").tobytes(), check=True)
print("SONIDO LISTO")
