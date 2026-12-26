"""Partitura y música de los videos satisfactorios. Obras de dominio público tocadas por sintetizador propio (sin grabaciones ajenas)."""
import wave
import numpy as np
SR = 48000
CH = {"D": (2, 6, 9), "A": (9, 1, 4), "Bm": (11, 2, 6), "F#m": (6, 9, 1), "G": (7, 11, 2), "C": (0, 4, 7), "F": (5, 9, 0), "Am": (9, 0, 4),
      "Em": (4, 7, 11), "E": (4, 8, 11), "Dm": (2, 5, 9), "A7": (9, 1, 7), "D7": (2, 6, 0)}
# slot = segundos por acorde · sub = pasos por acorde · mel = [(pasos, nota MIDI)], 0 = silencio (lo rellena el acorde)
_can = ["D", "A", "Bm", "F#m", "G", "D", "G", "A"]
_ode = [2, 2, 2, 2]
def q(n, *ns): return [(n, m) for m in ns]
PIEZAS = {
 "canon": dict(titulo="Canon in D", autor="Pachelbel", slot=1.25, sub=4, partes={
   "a": (_can, q(4, 78, 76, 74, 73, 71, 69, 71, 73)),
   "b": (_can, q(4, 74, 73, 71, 69, 67, 66, 67, 64)),
   "c": (_can, q(2, 74, 78, 81, 79, 78, 74, 78, 76, 74, 71, 74, 81, 79, 83, 81, 79)),
   "d": (_can, [(1, 81), (.5, 78), (.5, 79), (1, 81), (.5, 78), (.5, 79)] + q(.5, 81, 69, 71, 73, 74, 76, 78, 79) + [(1, 78), (.5, 74), (.5, 76), (1, 78), (.5, 66), (.5, 67)] + q(.5, 69, 71, 69, 67, 69, 66, 67, 69)
              + [(1, 67), (.5, 71), (.5, 69), (1, 67), (.5, 66), (.5, 64)] + q(.5, 66, 64, 62, 64, 66, 67, 69, 71) + [(1, 67), (.5, 71), (.5, 69), (1, 71), (.5, 73), (.5, 74)] + q(.5, 69, 71, 73, 74, 76, 78, 79, 81))},
   orden="abcbada", final=("D", 74)),
 "oda": dict(titulo="Ode to Joy", autor="Beethoven", slot=1.2, sub=4, partes={
   "a": (["D", "D", "A", "D", "D", "A", "D", "A"], q(2, 78, 78, 79, 81, 81, 79, 78, 76, 74, 74, 76, 78) + [(3, 78), (1, 76), (4, 76)]),
   "b": (["D", "D", "A", "D", "D", "A", "A", "D"], q(2, 78, 78, 79, 81, 81, 79, 78, 76, 74, 74, 76, 78) + [(3, 76), (1, 74), (4, 74)]),
   "c": (["A", "D", "A", "D", "A", "Bm", "E", "A"], q(2, 76, 76, 78, 74, 76) + q(1, 78, 79) + q(2, 78, 74, 76) + q(1, 78, 79) + q(2, 78, 76, 74, 76) + [(4, 69)])},
   orden="abcabcb", final=("D", 74)),
 "estrellita": dict(titulo="Twinkle Twinkle", autor="Mozart's theme", slot=1.2, sub=4, partes={
   "a": (["C", "C", "F", "C", "F", "C", "G", "C"], q(2, 72, 72, 79, 79, 81, 81) + [(4, 79)] + q(2, 77, 77, 76, 76, 74, 74) + [(4, 72)]),
   "b": (["C", "F", "C", "G", "C", "F", "C", "G"], (q(2, 79, 79, 77, 77, 76, 76) + [(4, 74)]) * 2)},
   orden="abaabba", final=("C", 72)),
 "minueto": dict(titulo="Minuet in G", autor="Petzold", slot=1.32, sub=6, partes={
   "a": (["G", "G", "C", "G", "Am", "G", "D", "D"], [(2, 74)] + q(1, 67, 69, 71, 72) + q(2, 74, 67, 67) + [(2, 76)] + q(1, 72, 74, 76, 78) + q(2, 79, 67, 67) + [(2, 72)] + q(1, 74, 72, 71, 69) + [(2, 71)] + q(1, 72, 71, 69, 67) + [(2, 66)] + q(1, 67, 69, 71, 67) + [(6, 69)]),
   "b": (["G", "G", "C", "G", "Am", "G", "D", "G"], [(2, 74)] + q(1, 67, 69, 71, 72) + q(2, 74, 67, 67) + [(2, 76)] + q(1, 72, 74, 76, 78) + q(2, 79, 67, 67) + [(2, 72)] + q(1, 74, 72, 71, 69) + [(2, 71)] + q(1, 72, 71, 69, 67) + [(2, 69)] + q(1, 71, 69, 67, 66) + [(6, 67)]),
   "c": (["G", "D", "Em", "A", "A", "Em", "A", "D"], [(2, 83)] + q(1, 79, 81, 83, 79) + [(2, 81)] + q(1, 74, 76, 78, 74) + [(2, 79)] + q(1, 76, 78, 79, 74) + [(2, 73), (1, 71), (1, 73), (2, 69)] + q(1, 69, 71, 73, 74, 76, 78) + q(2, 79, 78, 76) + q(2, 78, 69, 73) + [(6, 74)])},
   orden="abcabcb", final=("G", 67)),
 "elisa": dict(titulo="Für Elise", autor="Beethoven", slot=1.26, sub=6, partes={
   "a": (["Am", "Am", "E", "Am", "Am", "Am", "E", "Am"], q(1, 76, 75, 76, 71, 74, 72) + [(3, 69)] + q(1, 60, 64, 69) + [(3, 71)] + q(1, 64, 68, 71) + [(3, 72)] + q(1, 64, 76, 75) + q(1, 76, 75, 76, 71, 74, 72) + [(3, 69)] + q(1, 60, 64, 69) + [(3, 71)] + q(1, 64, 72, 71) + [(6, 69)]),
   "b": (["Am", "C", "G", "Am", "E", "Am", "Am", "E"], [(3, 69)] + q(1, 71, 72, 74) + [(3, 76)] + q(1, 67, 77, 76) + [(3, 74)] + q(1, 65, 76, 74) + [(3, 72)] + q(1, 64, 74, 72) + [(2, 71), (1, 64), (2, 76), (1, 75)] + q(1, 76, 75, 76, 71, 74, 72) + [(3, 69)] + q(1, 60, 64, 69) + [(3, 71)] + q(1, 64, 72, 71))},
   orden="aababba", final=("Am", 69)),
}
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def tonos(ac, arriba, abajo=48):
    return [m for m in range(int(arriba) - 1, abajo, -1) if m % 12 in CH[ac]]

def partitura(nombre, escenas, textura=None):
    """escenas = lista de 7 tipos (0-6). Devuelve (marcas de escena, notas visuales, notas de audio, tiempo final)."""
    textura = textura or {}   # las escenas nuevas (7 en adelante) usan la textura musical de una de las primeras
    P = PIEZAS[nombre]; paso = P["slot"] / P["sub"]; T = 0.0; mar, vis, aud = [], [], []
    for n, (parte, tipo) in enumerate(zip(P["orden"], escenas)):
        k = textura.get(tipo, tipo)
        ac, mel = P["partes"][parte]; dur = len(ac) * P["slot"]; mel_t, s = [], 0
        for d, m in mel: mel_t.append((s, d, m)); s += d
        assert abs(s - len(ac) * P["sub"]) < 1e-6, (nombre, parte, s)
        bajo = [(i, 36 + (CH[a][0] - 36) % 12 + (12 if (CH[a][0] - 36) % 12 < 2 else 0)) for i, a in enumerate(ac)]
        def fig(div, alt=0):   # melodía + relleno del acorde en una rejilla de `div` pasos por acorde
            out = []; en = {round(a * div / P["sub"]): m for a, d, m in mel_t if abs(a * div / P["sub"] - round(a * div / P["sub"])) < 1e-6}
            act = 74
            for i in range(len(ac) * div):
                if i in en and en[i]: act = en[i]; out.append((i * P["slot"] / div, act, 1.0)); j = 0
                else:
                    t = tonos(ac[i // div], act); pat = (1, 0, 1, 2) if alt else (0, 1, 0, 2); out.append((i * P["slot"] / div, t[pat[j % 4]], .62)); j += 1
            return out
        if k in (0, 1, 6): ev = fig(P["sub"], k == 1)
        elif k == 3:
            ev = []; div = 8 if P["sub"] == 4 else 6
            for i, a in enumerate(ac):   # arpa que sube y baja; empieza cada acorde en la nota de la melodía
                top = max([m for s0, d, m in mel_t if i * P["sub"] <= s0 < (i + 1) * P["sub"] and m] or [76]); t = [top] + tonos(a, top); sec = [t[3], t[2], t[1], t[0], t[1], t[2], t[3], t[4]] if div == 8 else [t[3], t[2], t[1], t[0], t[1], t[2]]
                ev += [((i + j / div) * P["slot"], m, 1.0 if m == top else .7) for j, m in enumerate(sec)]
        elif k == 4: ev = fig(2 if P["sub"] == 4 else 3, 0)
        else: ev = [(a * paso, m, 1.0) for a, d, m in mel_t if m]
        seg = []
        if k == 2:
            for i, a in enumerate(ac):   # la segunda bola contesta a contratiempo
                t = [m for m in range(50, 68) if m % 12 in CH[a]]; c = [t[0], t[2]] if P["sub"] == 4 else [t[0], t[2]]
                seg += [((i + (j + .5) / 2) * P["slot"], m, .8) for j, m in enumerate(c)]
        elif k in (0, 1): seg = [(i * P["slot"], m + 12, .8) for i, m in bajo]
        mar.append((tipo, T, T + dur)); ins = {0: "caja", 1: "pizz", 2: "marimba", 3: "arpa", 4: "piano", 5: "campana", 6: "caja"}[k]
        for t, m, v in ev: vis.append((T + t, m, v, 0)); aud.append((ins, T + t, m, v))
        for t, m, v in seg: vis.append((T + t, m, v, 1))
        if k == 2: aud += [("marimba", T + t, m, v * .8) for t, m, v in seg]
        for i, m in bajo: aud.append(("bajo", T + i * P["slot"], m + 12, .75 + .05 * n))
        for i, a in enumerate(ac):
            tt = T + i * P["slot"]
            for x in tonos(a, 72, 54)[:3]: aud.append(("cuerdas", tt, x, (.45, .5, .55, .6, .9, 1.0, .9)[n], P["slot"]))
            if k == 5:   # clímax: arpegio y octava debajo de la melodía
                t = tonos(a, 70, 50)[:4]; d = P["sub"] * 2 if P["sub"] == 4 else 6
                aud += [("arpa", tt + j * P["slot"] / d, t[(0, 1, 2, 3, 2, 1, 0, 1)[j % 8] % len(t)], .42) for j in range(d)]
            if n >= 1 and k != 4:   # pulso suave que entra de a poco
                b = 2 if P["sub"] == 4 else 1
                aud += [("bombo", tt + j * P["slot"] / b, 0, .5 + .08 * n) for j in range(b)]
                if n >= 2: aud += [("shaker", tt + (j + .5) * P["slot"] / (2 * b if b == 2 else 3), 0, .5 + (j % 2) * .25) for j in range(2 * b if b == 2 else 3)]
        if k == 5: aud += [("piano", T + a * paso, m - 12, .5) for a, d, m in mel_t if m]
        if k == 3: aud += [("clac", T + t, m, .55) for t, m, v in ev]
        if k == 4: aud += [("golpe", T + t, m, .8) for t, m, v in ev]
        if n in (4, 5): aud.append(("subida", T + dur - 1.6, 0, .6))
        T += dur
    ac, m0 = P["final"]; fin = T
    for x in [m0 - 24, m0 - 12] + tonos(ac, m0 + 13, m0 - 8): aud.append(("piano", fin, x, .8)); aud.append(("campana", fin, x + (12 if x < 72 else 0), .35))
    aud.append(("bajo", fin, 36 + (CH[ac][0] - 36) % 12, 1.0)); aud.append(("bombo", fin, 0, 1.0))
    for x in tonos(ac, 74, 52): aud.append(("cuerdas", fin, x, .8, 3.0))
    mar[-1] = (mar[-1][0], mar[-1][1], fin + 4.0)
    return mar, vis, aud, fin

def de_cancion(r, escenas, textura=None):
    """Lo mismo que partitura(), pero con una canción ya grabada (lo que devuelve escuchar.escuchar). Devuelve
    (marcas, notas visuales, golpes que se suman a la canción, tiempo final, segundo de la canción donde empieza el video)."""
    from .escuchar import partes
    textura = textura or {}
    ini = max(0.0, r["t0"] - .40); q16 = r["compas"] / 16; cortes = partes(r, len(escenas)); fin = r["final"] - ini
    pb = [c * r["compas"] + r["t0"] - ini for c in cortes]; pb[0] = 0.0
    en = {n[3]: n for n in r["notas"]}; mar, vis, golpes = [], [], []
    for x, tipo in enumerate(escenas):
        k = textura.get(tipo, tipo); c0, c1 = cortes[x] * 16, cortes[x + 1] * 16
        ult = x == len(escenas) - 1
        a, b = pb[x], (min(fin + 4.0, r["dur"] + 1.5 - ini) if ult else pb[x + 1]); mar.append((tipo, a, b))
        T = lambda g: r["t0"] - ini + g * q16
        cab = [g for g in range(c0, c1) if g in en and T(g) < fin - .05]
        act = en[cab[0]][1] if cab else 72
        if k == 3:   # dominó: una ficha por semicorchea; se ilumina con la nota que suena
            for g in range(c0, c1):
                if g in en: act = en[g][1]
                if T(g) < fin - .05: vis.append((T(g), act, 1.0 if g in en else .5, 0)); golpes.append(("clac", T(g), act, .9 if g in en else .45))
        elif k == 4:   # torre: un bloque por tiempo
            for g in range(c0, c1, 4):
                act = en[g][1] if g in en else act
                if T(g) < fin - .05: vis.append((T(g), act, 1.0, 0)); golpes.append(("golpe", T(g), 60, .9))
        else:
            oct_ = [g for g in cab if g % 2 == 0] or cab
            if k == 2:   # marimba: la canica dorada lleva las notas altas y la azul contesta con las graves
                med = float(np.median([en[g][1] for g in cab])) if cab else 66
                alt = [g for g in oct_ if en[g][1] >= med] or oct_; baj = [g for g in oct_ if en[g][1] < med]
                vis += [(T(g), en[g][1], 1.0, 0) for g in alt] + [(T(g), en[g][1], .8, 1) for g in baj]
            else:
                if k == 6: oct_ = oct_[:max(1, 62)]
                vis += [(T(g), en[g][1], en[g][2], 0) for g in oct_]
                if k in (0, 1): vis += [(T(g), 50, .8, 1) for g in range(c0, c1, 8) if T(g) < fin - .05]
    return mar, vis, golpes, fin, ini

def para_mundo(mus):
    """Notas para un mundo continuo: siete etapas seguidas, sin cambiar de escena. Devuelve (etapas, notas, golpes o audio, final, inicio, datos de la canción)."""
    if mus["archivo"]:
        from .escuchar import escuchar
        r = escuchar(mus["archivo"]); mar, vis, aud, fin, ini = de_cancion(r, [0] * 7)
        return mar, vis, aud, fin, ini, r
    mar, vis, aud, fin = partitura(mus["clave"], [0, 1, 0, 5, 1, 5, 6])
    return mar, vis, aud, fin, 0.0, None

def texto_notas(mar, vis, fin):
    """Etapas, notas y final en el formato del motor (falta la línea E con el número de escena y la paleta)."""
    return "".join(f"S {a:.4f}\n" for _, a, _ in mar) + "".join(f"N {t:.4f} {m} {v:.2f} {z}\n" for t, m, v, z in vis) + f"F {fin:.4f}\n"

_rng = np.random.default_rng(5); _c = {}
def _pb(x, k):   # paso bajo barato
    return np.convolve(x, np.hanning(k + 2)[1:-1] / np.hanning(k + 2).sum(), "same")
def nota(ins, m, d=0):
    key = (ins, m, round(d, 3))
    if key in _c: return _c[key]
    f = hz(m) if m else 0; s, p = np.sin, 2 * np.pi
    def T(x): return np.arange(int(x * SR)) / SR
    def ruido(t, tau, k): return _pb(_rng.normal(size=len(t)), k) * np.exp(-t / tau)
    if ins == "caja":
        t = T(2.2); y = s(p*f*t)*np.exp(-t/.55)+.32*s(p*3.93*f*t)*np.exp(-t/.10)+.10*s(p*9.4*f*t)*np.exp(-t/.03)+.12*s(p*2*f*t)*np.exp(-t/.3); y = y*(1-np.exp(-t/.0012))+.10*ruido(t,.004,6)*2
    elif ins == "marimba":
        t = T(1.6); y = s(p*f*t)*np.exp(-t/(.30*(440/f)**.35))+.30*s(p*3.98*f*t)*np.exp(-t/.07)+.12*s(p*10.1*f*t)*np.exp(-t/.022)+.5*ruido(t,.006,14); y *= 1-np.exp(-t/.0015); y *= 1.25
    elif ins == "pizz":
        t = T(1.2); y = sum(a*s(p*f*h*t*(1+.0004*h*h))*np.exp(-t/(.26/h**.75)) for h, a in ((1,1),(2,.62),(3,.36),(4,.22),(5,.13),(6,.08))); y = y*(1-np.exp(-t/.002))+.35*ruido(t,.008,20); y *= .85
    elif ins == "arpa":
        t = T(2.4); y = sum(a*s(p*f*h*t)*np.exp(-t/(.85/h**.8)) for h, a in ((1,1),(2,.45),(3,.22),(4,.12),(5,.06))); y = y*(1-np.exp(-t/.0025))+.12*ruido(t,.005,10); y *= .72
    elif ins == "piano":
        t = T(3.6); y = sum(a*s(p*f*h*np.sqrt(1+.00035*h*h)*t+h)*(.6*np.exp(-t/(.5/h**.5))+.4*np.exp(-t/(1.9/h**.6))) for h, a in ((1,1),(2,.5),(3,.28),(4,.2),(5,.1),(6,.07),(7,.04),(8,.03))); y = y*(1-np.exp(-t/.003))+.18*ruido(t,.012,30); y *= .75
    elif ins == "campana":
        t = T(3.0); y = s(p*f*t)*np.exp(-t/.9)+.45*s(p*2*f*t+.3)*np.exp(-t/.6)+.22*s(p*3.01*f*t)*np.exp(-t/.35)+.14*s(p*5.4*f*t)*np.exp(-t/.09); y *= (1-np.exp(-t/.0015))*.8
    elif ins == "bajo":
        t = T(2.4); y = sum(w*s(p*f*h*t)*np.exp(-t/dd) for h, w, dd in ((1,1,1.1),(2,.5,.8),(3,.2,.45),(4,.1,.3)))*(1-np.exp(-t/.005))
    elif ins == "cuerdas":
        t = T(d + .9); y = np.zeros(len(t))
        for det in (-.0045, -.0016, .0013, .0042):
            ff = f*(1+det); vib = .0028*np.sin(p*(5.1+det*60)*t)*np.clip(t/.6,0,1); ph = p*ff*np.cumsum(1+vib)/SR + det*900
            y += sum(s(ph*h)/h**1.55 for h in range(1, 9))
        y *= .25*np.clip(t/.28,0,1)**1.3*np.clip((d+.9-t)/.9,0,1)**1.2
    elif ins == "bombo": t = T(.5); y = s(p*(48*t+2.6*(1-np.exp(-t/.035))))*np.exp(-t/.16)*(1-np.exp(-t/.002))
    elif ins == "shaker": t = T(.14); n = _rng.normal(size=len(t)); y = (n-_pb(n,5))*np.exp(-t/.030)*(1-np.exp(-t/.006))
    elif ins == "clac": t = T(.12); g = 900+18*(m-60); y = (s(p*g*t)*np.exp(-t/.012)+.6*s(p*g*2.4*t)*np.exp(-t/.006)+.6*ruido(t,.003,4))*(1-np.exp(-t/.0004))
    elif ins == "golpe": t = T(.35); y = s(p*(95*t+1.2*(1-np.exp(-t/.02))))*np.exp(-t/.07)+.5*ruido(t,.018,40)
    elif ins == "subida": t = T(1.6); n = _rng.normal(size=len(t)); y = (n-_pb(n,9))*(t/1.6)**2.6*.5
    _c[key] = y; return y

GAN = dict(caja=.27, marimba=.26, pizz=.27, arpa=.20, piano=.21, campana=.19, bajo=.22, cuerdas=.040, bombo=.30, shaker=.030, clac=.050, golpe=.16, subida=.07)
ECO = dict(caja=.34, marimba=.22, pizz=.28, arpa=.36, piano=.30, campana=.42, bajo=.06, cuerdas=.45, bombo=.03, shaker=.12, clac=.18, golpe=.15, subida=.3)
def sonar(aud, total, salida):
    n = int(total * SR); seco = np.zeros((2, n + SR * 5)); eco = np.zeros((2, n + SR * 5))
    for e in aud:
        ins, t0, m, v = e[:4]; y = nota(ins, m, e[4] if len(e) > 4 else 0) * GAN[ins] * v * _rng.uniform(.94, 1.04)
        i = int(round(t0 * SR)); y = y[:seco.shape[1] - i]; pan = .5 + (0 if ins in ("bajo", "bombo", "golpe") else (.30 if ins == "shaker" else np.clip((m - 71) / 60, -.22, .22)))
        for c, g in ((0, np.cos(pan * np.pi / 2)), (1, np.sin(pan * np.pi / 2))):
            seco[c, i:i + len(y)] += y * g; eco[c, i:i + len(y)] += y * g * ECO[ins]
    L = int(2.4 * SR); tt = np.arange(L) / SR; N = 1 << int(np.ceil(np.log2(seco.shape[1] + L)))
    for c in (0, 1):
        ir = _pb(_rng.normal(size=L), 7) * np.exp(-tt / .50) * np.clip(tt / .014, 0, 1); ir /= np.sqrt((ir ** 2).sum())
        seco[c] += np.fft.irfft(np.fft.rfft(eco[c], N) * np.fft.rfft(ir, N), N)[:seco.shape[1]]
    x = seco[:, :n].T; f = int(1.2 * SR); x[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.4
    x /= np.percentile(np.abs(x), 99.95) / .72; x = np.tanh(x * 1.15) / np.tanh(1.15) * .93
    with wave.open(str(salida), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def sobre_cancion(cancion, golpes, ini, total, salida, vol=.55):
    """Recorta la canción a la duración del video y le suma, bajito, los golpes de fichas y bloques."""
    from .escuchar import leer
    x = leer(cancion, SR, 2)[int(ini * SR):].astype(np.float64); n = int(total * SR)
    x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]; x *= .80 / max(1e-6, np.percentile(np.abs(x), 99.95))
    for ins, t, m, v in golpes:
        y = nota(ins, m) * GAN[ins] * v * vol; i = int(round(t * SR)); y = y[:max(0, n - i)]
        x[i:i + len(y)] += y[:, None] * .7
    f = int(1.0 * SR); x[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.3
    x = np.tanh(x * 1.05) / np.tanh(1.05) * .95
    with wave.open(str(salida), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
