# Formato 3 (física): dos pelotas dentro de un aro giratorio con una salida. Cada rebote toca la
# siguiente nota de "Para Elisa" (Beethoven, dominio público). Gana la primera que se escapa.
import json, subprocess, sys, numpy as np, soundfile as sf
P = "/home/claude/kitcheck/public/f3/"; SR = 44100; FPS = 30
C = np.array([540.0, 860.0]); R = 400.0; HUECO = np.radians(34); GIRO = 0.85; G = 1500.0
MEL = [76, 75, 76, 75, 76, 71, 74, 72, 69, 60, 64, 69, 71, 64, 68, 71, 72, 64, 76, 75, 76, 75, 76, 71, 74, 72, 69, 60, 64, 69, 71, 64, 72, 71, 69]

def simular(seed, tmax=40.0):
    rng = np.random.default_rng(seed)
    pos = np.array([[440.0, 760.0], [640.0, 760.0]]); vel = np.array([[rng.uniform(-500, -200), rng.uniform(-300, 0)], [rng.uniform(200, 500), rng.uniform(-300, 0)]])
    rad = np.array([34.0, 34.0]); fuera = [None, None]; frames = []; golpes = []; dt = 1 / 480
    for paso in range(int(tmax / dt)):
        t = paso * dt
        for i in range(2):
            vel[i, 1] += G * dt; pos[i] += vel[i] * dt
            if fuera[i] is not None: continue
            d = pos[i] - C; r = np.hypot(*d)
            if r + rad[i] >= R:
                ang = (np.arctan2(d[1], d[0]) - GIRO * t) % (2 * np.pi)
                en_hueco = ang < HUECO or ang > 2 * np.pi - 0.0  # hueco entre 0 y HUECO (en el marco del aro)
                if en_hueco:
                    if r > R + rad[i]: fuera[i] = t
                    continue
                n = d / r; vn = vel[i] @ n
                if vn > 0:
                    vel[i] -= 2 * vn * n; vel[i] *= 1.012; rad[i] = min(70, rad[i] + 0.9)
                    golpes.append((t, i, pos[i] + n * rad[i]))
                pos[i] = C + n * (R - rad[i])
        # choque entre pelotas
        if fuera[0] is None and fuera[1] is None:
            d = pos[1] - pos[0]; r = np.hypot(*d)
            if r < rad[0] + rad[1] and r > 0:
                n = d / r; rv = (vel[1] - vel[0]) @ n
                if rv < 0: vel[0] += rv * n; vel[1] -= rv * n; golpes.append((t, 2, pos[0] + n * rad[0]))
                sep = (rad[0] + rad[1] - r) / 2; pos[0] -= n * sep; pos[1] += n * sep
        if paso % (480 // FPS) == 0:
            frames.append([round(float(v), 1) for v in (*pos[0], rad[0], *pos[1], rad[1])] + [round(float(GIRO * t), 4)])
        if any(f is not None for f in fuera) and t > min(f for f in fuera if f is not None) + 4.5: break
    return fuera, frames, golpes

INICIO = 1.2  # las pelotas arrancan después del gancho
mejor = None
for seed in range(400):
    fuera, frames, golpes = simular(seed)
    if fuera[1] is not None and (fuera[0] is None or fuera[0] > fuera[1] + 2) and 15 <= fuera[1] <= 21:
        mejor = (seed, fuera, frames, golpes); break
seed, fuera, frames, golpes = mejor
gana = fuera[1]
print("semilla", seed, "Vale sale en", round(gana, 2), "golpes", len(golpes))
# congelar a Freddy en su sitio no hace falta: la simulación sigue hasta que termina el plan
DUR = INICIO + gana + 4.2
frames = [frames[0]] * int(INICIO * FPS) + frames
frames = frames[:int(DUR * FPS) + 2]

def leer(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()
N = int(DUR * SR) + SR; mix = np.zeros(N)
def nota(m, dur=0.9):
    f = 440 * 2 ** ((m - 69) / 12); t = np.arange(int(dur * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * h * t) for h, a in ((1, 1), (2, 0.35), (3, 0.12), (4, 0.06)))
    return x * np.exp(-t * 4.2) * np.minimum(1, t / 0.004)
k = 0; notas = []
for t, i, p in golpes:
    tt = INICIO + t
    if tt > DUR - 3.5 or (fuera[0] is not None and i == 0 and t > fuera[0]): continue
    if t > gana: break
    x = nota(MEL[k % len(MEL)]); s = int(tt * SR); j = min(N, s + len(x)); mix[s:j] += x[:j - s] * 0.22; notas.append({"t": round(tt, 3), "i": int(i), "x": round(float(p[0]), 1), "y": round(float(p[1]), 1)}); k += 1
v1 = leer(P + "01.wav"); v2 = leer(P + "02.wav")
mix[int(0.3 * SR):int(0.3 * SR) + len(v1)] += v1 / np.abs(v1).max() * 0.8
fx = "/home/claude/kitcheck/public/fx/"
def pon(f, t0, g):
    x = leer(fx + f) if not isinstance(f, np.ndarray) else f; s = int(t0 * SR); j = min(N, s + len(x)); mix[s:j] += x[:j - s] * g
pon("impact_2.mp3", INICIO + gana, 0.7); pon("shimmer_1.mp3", INICIO + gana + 0.1, 0.6)
pon(v2 / np.abs(v2).max(), INICIO + gana + 0.7, 0.85)
mix = np.tanh(mix * 1.1) * 0.9
sf.write(P + "mezcla.wav", np.stack([mix, mix], 1).astype(np.float32), SR)
json.dump({"duracion": round(DUR, 2), "audio": "f3/mezcla.wav", "inicio": INICIO, "gana": round(INICIO + gana, 3), "ganador": "vale",
           "centro": C.tolist(), "radio": R, "hueco": HUECO, "frames": frames, "notas": notas,
           "voz1": [0.3, round(0.3 + len(v1) / SR, 2)], "voz2": [round(INICIO + gana + 0.7, 2), round(INICIO + gana + 0.7 + len(v2) / SR, 2)]},
          open(P + "plan.json", "w"))
print("duración", round(DUR, 2))
