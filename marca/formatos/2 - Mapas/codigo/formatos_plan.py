# Arma plan.json + mezcla.wav para las pruebas de formatos (f1 explicador, f2 mapas, f4 chat).
import json, re, subprocess, sys, numpy as np, soundfile as sf
from scipy.ndimage import uniform_filter1d
P = "/home/claude/kitcheck/public/"; SR = 44100

def leer(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()

GUIONES = {
 "f1": {"gap": 0.22, "musica": 0.13, "num": [], "lineas": [
   "Tus audífonos te mienten. Para quitarte el ruido... le suman más ruido.",
   "Afuera tienen un micrófono escuchando todo: el motor del avión, la guagua, tu vecino.",
   "Un chip analiza ese sonido miles de veces por segundo.",
   "Y crea la onda contraria: donde el ruido sube, ella baja.",
   "Cuando las dos se juntan... se cancelan. Silencio.",
   "Por eso funcionan mejor con ruidos constantes, como un motor, que con una voz.",
   "Lástima que no cancelan a la suegra.",
   "Así que ya sabes: tu silencio es puro ruido al revés."]},
 "f2": {"gap": 0.22, "musica": 0.13, "num": [("setenta y seis mil kilómetros cuadrados.", "76.000 km²"), ("ochenta kilómetros.", "80 km")], "lineas": [
   "En el Caribe hay una isla donde caben dos países. Y uno es el mío.",
   "Es La Española: la segunda isla más grande del Caribe, solo detrás de Cuba.",
   "Mide unos setenta y seis mil kilómetros cuadrados.",
   "República Dominicana ocupa casi dos tercios. Haití, el otro tercio.",
   "Aquí está el punto más alto de todo el Caribe: el Pico Duarte.",
   "Y es la isla más poblada de todas las Antillas.",
   "¿Cuba? A unos ochenta kilómetros. Vecinos de verdad, de los que te piden azúcar.",
   "Comenta de dónde eres, y te pongo en el mapa."]},
 "f4": {"gap": 0.95, "musica": 0.08, "num": [], "lineas": [  # gap grande: deja ver "escribiendo…"
   ("turbo", "MANINES 🚨 Doomsday sale el 18 de diciembre"),
   ("vale", "Turbo eso se sabe desde hace más de un año 💀"),
   ("turbo", "pues yo me enteré hoy"),
   ("profe", "Dato: iba a estrenar el 1 de mayo. La movieron 7 meses."),
   ("freddy", "Profe usted siempre con los datos 😂"),
   ("freddy", "¿Y quién compra las taquillas?"),
   ("turbo", "yo pongo las palomitas 🍿"),
   ("vale", "tú siempre pones las palomitas… y te las comes antes de que empiece"),
   ("profe", "Yo voy. Pero me siento lejos de Turbo. La última vez gritó en el cine."),
   ("turbo", "ERA UN CAMEO PROFE 😭"),
   ("freddy", "18 de diciembre. Nadie hace spoiler. ¿Y tú con quién vas? 👇")]},
}

def palabras_de(x, tx, t):
    hop = SR // 100; e = np.array([np.sqrt((x[i:i + hop] ** 2).mean()) for i in range(0, len(x), hop)]); thr = e.max() * 0.06
    on = np.where(e > thr)[0]; a, b = on[0] / 100, (on[-1] + 1) / 100
    ps = tx.split(); pes = [len(re.sub(r"[^\wáéíóúñü]", "", p, flags=re.I)) + 1.5 for p in ps]; tot = sum(pes)
    ws, u = [], t + a
    for p, w in zip(ps, pes):
        d = (b - a) * w / tot; ws.append((p, u, u + d)); u += d
    return ws

def hacer(k):
    G = GUIONES[k]; D = P + k + "/"; t = 0.35; lin = []; caps = []; voces = []
    for i, L in enumerate(G["lineas"]):
        quien, tx = L if isinstance(L, tuple) else ("freddy", L)
        if k == "f4": t += 0.55  # "escribiendo…" antes de cada mensaje
        x = leer(D + f"{i + 1:02d}.wav"); d = len(x) / SR
        ws = palabras_de(x, tx, t)
        toks, j = [], 0
        while j < len(ws):
            hecho = False
            for frase, cif in G["num"]:
                n = len(frase.split())
                if " ".join(q[0] for q in ws[j:j + n]).lower() == frase:
                    toks.append((cif, ws[j][1], ws[j + n - 1][2])); j += n; hecho = True; break
            if not hecho: toks.append(ws[j]); j += 1
        g = []
        for p, s0, s1 in toks:
            g.append((p, s0, s1))
            if len(g) == 3 or re.search(r"[.,:?!…]$", p) or (len(g) == 2 and len(p) > 7):
                caps.append({"t0": round(g[0][1], 2), "t1": round(g[-1][2] + 0.05, 2), "txt": " ".join(q[0] for q in g).strip(".,:")}); g = []
        if g: caps.append({"t0": round(g[0][1], 2), "t1": round(g[-1][2] + 0.05, 2), "txt": " ".join(q[0] for q in g).strip(".,:")})
        voces.append((x, t))
        lin.append({"id": i + 1, "quien": quien, "texto": tx, "t0": round(t, 3), "t1": round(t + d, 3),
                    "palabras": [{"w": p, "t0": round(s0, 2), "t1": round(s1, 2)} for p, s0, s1 in ws]})
        t += d + (0.35 if k == "f4" else G["gap"])
    FIN = t + 1.0
    for i, e in enumerate(lin):
        e["a"] = round(0 if i == 0 else e["t0"] - (0.7 if k == "f4" else 0.1), 3)
        e["b"] = round(lin[i + 1]["t0"] - (0.7 if k == "f4" else 0.1) if i + 1 < len(lin) else FIN, 3)
    N = int(FIN * SR) + SR; mix = np.zeros(N); voz = np.zeros(N)
    for x, t0 in voces: s = int(t0 * SR); voz[s:s + len(x)] += x * (0.9 / max(1e-6, np.abs(x).max()))
    voz *= 0.85
    mix += voz
    def pon(f, t0, g):
        x = leer(P + "fx/" + f); s = int(max(0, t0) * SR); j = min(N, s + len(x)); mix[s:j] += x[:j - s] * g
    golpes = []
    if k == "f4":
        for e in lin: pon("pop_2.mp3", e["t0"] - 0.12, 0.55)
        pon("impact_1.mp3", lin[9]["t0"], 0.5); golpes.append(lin[9]["t0"])
    else:
        for e in lin[1:]: pon("whoosh_1.mp3" if e["id"] % 2 else "whoosh_2.mp3", e["a"] - 0.08, 0.4)
        if k == "f1":
            for w, f, gg in (("mienten", "impact_1.mp3", 0.6), ("ruido...", "tick_1.mp3", 0.0)): pass
            pon("impact_1.mp3", lin[0]["palabras"][2]["t0"], 0.6); golpes.append(lin[0]["palabras"][2]["t0"])
            pon("shimmer_1.mp3", lin[4]["palabras"][-1]["t0"], 0.5)
            pon("pop_1.mp3", lin[6]["palabras"][-1]["t0"], 0.6); golpes.append(lin[6]["palabras"][-1]["t0"])
        if k == "f2":
            pon("impact_2.mp3", lin[0]["palabras"][-1]["t0"], 0.5); golpes.append(lin[0]["palabras"][-1]["t0"])
            pon("pop_1.mp3", lin[4]["palabras"][-2]["t0"], 0.6)
            pon("pop_2.mp3", lin[6]["palabras"][-1]["t0"], 0.6)
            for q in range(6): pon("pop_1.mp3", lin[7]["t0"] + 0.4 + q * 0.35, 0.35)
    m = leer(P + "fx/musica.mp3"); m = np.tile(m, int(np.ceil(N / len(m))))[:N]
    hab = uniform_filter1d((np.abs(voz) > 0.02).astype(float), int(0.4 * SR))
    vol = G["musica"] * (1 - 0.5 * np.clip(hab * 3, 0, 1))
    if k == "f1":  # el "silencio": la música se apaga al cancelarse las ondas
        tt = np.arange(N) / SR; s0 = lin[4]["palabras"][-1]["t0"]; vol *= np.where((tt > s0) & (tt < s0 + 1.1), 0.05, 1)
    fade = np.minimum(1, np.arange(N) / (0.3 * SR)) * np.minimum(1, (N - np.arange(N)) / (1.2 * SR))
    mix += m * vol * fade; mix = np.tanh(mix * 1.05) * 0.92
    sf.write(D + "mezcla.wav", np.stack([mix, mix], 1).astype(np.float32), SR)
    json.dump({"duracion": round(FIN, 2), "audio": f"{k}/mezcla.wav", "lineas": lin, "subs": caps, "golpes": [round(g, 2) for g in golpes]},
              open(D + "plan.json", "w"), ensure_ascii=False)
    print(k, round(FIN, 2), [(e["id"], e["a"], e["b"]) for e in lin])

for k in sys.argv[1:] or ["f1", "f2", "f4"]: hacer(k)
