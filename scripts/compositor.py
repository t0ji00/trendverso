"""Compositor de Trendverso: escribe piezas MIDI con instrumentos reales (piano, cuerdas, metales, arpa,
guitarra, coro, timbales…) y las renderiza con FluidSynth + soundfont GeneralUser GS.
Salida: musica/<estado>/<nombre>.mp3  (estados = energías de sonido.py: tranquila, media, alta, suspenso,
inspirador, epica).  Uso: python compositor.py [--seed N] [--solo nombre]
"""
import math, random, subprocess, sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SF2 = ROOT / "marca" / "soundfonts" / "GeneralUser.sf2"
OUT = ROOT / "musica"
TPQ = 480
MAJ, MIN = [0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10]
GM = dict(piano=0, epiano=4, celesta=8, nylon=24, steel=25, bajo=32, fretless=35, violin=40, viola=41, cello=42,
          contrabajo=43, tremolo=44, pizz=45, arpa=46, timbal=47, cuerdas=48, cuerdas_lentas=49, coro=52,
          trompeta=56, trombon=57, corno=60, metales=61, oboe=68, clarinete=71, flauta=73)


def vlq(n):
    b = [n & 0x7F]
    while n > 127:
        n >>= 7
        b.insert(0, (n & 0x7F) | 0x80)
    return bytes(b)


def write_mid(path, bpm, tracks):
    """tracks: [(programa, canal, [(inicio_tick, dur_tick, nota, vel)], pan, vol)]"""
    def chunk(tag, data): return tag + len(data).to_bytes(4, "big") + data
    head = chunk(b"MThd", (1).to_bytes(2, "big") + (len(tracks) + 1).to_bytes(2, "big") + TPQ.to_bytes(2, "big"))
    tempo = int(60_000_000 / bpm)
    t0 = vlq(0) + b"\xff\x51\x03" + tempo.to_bytes(3, "big") + vlq(0) + b"\xff\x2f\x00"
    body = chunk(b"MTrk", t0)
    for prog, ch, notes, pan, vol in tracks:
        ev = [(0, bytes([0xB0 | ch, 10, pan])), (0, bytes([0xB0 | ch, 7, vol])), (0, bytes([0xB0 | ch, 91, 60]))]
        if ch != 9:
            ev.append((0, bytes([0xC0 | ch, prog])))
        for s, d, n, v in notes:
            n = max(0, min(127, n))
            ev += [(s, bytes([0x90 | ch, n, max(1, min(127, v))])), (s + max(1, d), bytes([0x80 | ch, n, 0]))]
        ev.sort(key=lambda e: (e[0], e[1][0] & 0xF0 == 0x90))
        data, last = b"", 0
        for t, m in ev:
            data += vlq(t - last) + m
            last = t
        body += chunk(b"MTrk", data + vlq(0) + b"\xff\x2f\x00")
    path.write_bytes(head + body)


# ───────── piezas: (estado, nombre, tónica, modo, grados, bpm, compás_por_acorde, capas) ─────────
PIEZAS = [
    ("tranquila", "piano-nocturno", 57, MIN, [0, 5, 2, 6], 68, 1, ["arp:piano", "bajo:piano", "mel:piano@soft"]),
    ("tranquila", "guitarra-y-flauta", 55, MAJ, [0, 4, 5, 3], 84, 1, ["picado:nylon", "bajo:bajo", "mel:flauta"]),
    ("tranquila", "cuarteto-calido", 53, MAJ, [0, 5, 3, 4], 72, 2, ["bloque:cuerdas_lentas", "mel:cello", "arp:arpa@soft"]),
    ("media", "piano-pop-cuerdas", 60, MAJ, [0, 4, 5, 3], 96, 1, ["ritmo:piano", "bajo:bajo", "bloque:cuerdas@soft", "bateria:pop"]),
    ("media", "acustica-groove", 52, MIN, [0, 5, 2, 6], 100, 1, ["picado:steel", "bajo:bajo", "bateria:suave", "mel:clarinete@soft"]),
    ("media", "jazz-noir", 50, MIN, [1, 4, 0, 0], 82, 1, ["ritmo:epiano", "walk:contrabajo", "bateria:escobillas", "mel:trompeta@soft"]),
    ("alta", "cuerdas-pulso", 57, MIN, [0, 5, 2, 6], 120, 1, ["ostinato:cuerdas", "bajo:contrabajo", "bateria:fuerte", "ritmo:piano"]),
    ("alta", "metales-latinos", 55, MAJ, [0, 3, 4, 3], 116, 1, ["ritmo:piano", "bajo:bajo", "bateria:latina", "riff:metales"]),
    ("suspenso", "tremolo-oscuro", 50, MIN, [0, 5, 0, 4], 60, 2, ["bloque:tremolo", "timbal:timbal", "notas:piano@grave", "mel:cello@soft"]),
    ("suspenso", "reloj-pizzicato", 52, MIN, [0, 2, 5, 4], 76, 1, ["ostinato:pizz", "bloque:cuerdas_lentas@soft", "notas:celesta", "timbal:timbal"]),
    ("suspenso", "piano-misterio", 49, MIN, [0, 6, 5, 4], 64, 2, ["notas:piano@grave", "bloque:coro@soft", "arp:arpa@soft"]),
    ("inspirador", "amanecer-orquestal", 60, MAJ, [0, 4, 5, 3], 88, 1, ["arp:piano", "bloque:cuerdas", "bajo:contrabajo", "mel:corno", "crece:"]),
    ("inspirador", "piano-que-crece", 55, MAJ, [5, 3, 0, 4], 92, 1, ["arp:piano", "bloque:cuerdas_lentas", "mel:violin", "bateria:suave", "crece:"]),
    ("epica", "trailer-heroico", 50, MIN, [0, 5, 2, 6], 104, 1, ["ostinato:cuerdas", "bloque:metales", "bajo:contrabajo", "timbal:timbal", "bloque:coro", "bateria:epica", "crece:"]),
    ("epica", "batalla-final", 52, MIN, [0, 5, 6, 4], 112, 1, ["ostinato:cuerdas", "riff:trombon", "mel:corno", "timbal:timbal", "bateria:epica", "crece:"]),
]


def chord(tonica, modo, g, oct_=0):
    return [tonica + 12 * oct_ + modo[(g + k) % 7] + 12 * ((g + k) // 7) for k in (0, 2, 4)]


def componer(p, seed, segundos=95):
    estado, nombre, ton, modo, grados, bpm, cpa, capas = p
    R = random.Random(seed)
    beat = TPQ
    bar = 4 * beat
    n_bars = max(16, int(math.ceil(segundos / (4 * 60 / bpm))))
    crece = any(c.startswith("crece") for c in capas)
    tracks, ch = [], 0
    escala = [ton + 12 + modo[i % 7] + 12 * (i // 7) for i in range(-7, 14)]
    for capa in capas:
        rol, _, inst = capa.partition(":")
        inst, _, flag = inst.partition("@")
        if rol == "crece":
            continue
        notes = []
        mel_prev = len(escala) // 2 + 2
        for b in range(n_bars):
            g = grados[(b // cpa) % len(grados)]
            c = chord(ton, modo, g)
            t = b * bar
            sec = b / n_bars
            if crece and rol not in ("bloque", "arp", "bajo") and sec < 0.25:
                continue
            if rol in ("mel", "riff") and (sec < 0.12 or sec > 0.94):
                continue
            dyn = (0.55 + 0.45 * sec) if crece else 0.85
            if sec > 0.9: dyn *= 1 - (sec - 0.9) * 5
            v = lambda base: int(base * dyn * (0.7 if flag == "soft" else 1) * R.uniform(0.92, 1.05))
            if rol == "arp":
                pat = [0, 1, 2, 1, 0 + 3, 1, 2, 1] if R.random() < 0.5 else [0, 1, 2, 3, 2, 1, 0, 1]
                notas = c + [c[0] + 12]
                for k in range(8):
                    notes.append((t + k * beat // 2, beat, notas[pat[k] % 4], v(62)))
            elif rol == "picado":
                notas = [c[0] - 12, c[2], c[1] + 12, c[2], c[0], c[2], c[1] + 12, c[2]]
                for k in range(8):
                    notes.append((t + k * beat // 2, beat, notas[k], v(64)))
            elif rol == "bloque":
                off = -12 if flag == "grave" else (0 if inst not in ("coro", "metales") else 0)
                for n in c: notes.append((t, bar - 20, n + off, v(58)))
            elif rol == "bajo":
                notes.append((t, bar // 2 - 10, c[0] - 24, v(78)))
                notes.append((t + bar // 2, bar // 2 - 10, c[0] - 24 + (7 if R.random() < 0.4 else 0), v(70)))
            elif rol == "walk":
                for k in range(4):
                    notes.append((t + k * beat, beat - 30, c[k % 3] - 24 + (2 if k == 3 else 0), v(76)))
            elif rol == "ritmo":
                for k in (0, 3, 6) if bpm > 100 else (0, 2, 4, 6):
                    for n in c: notes.append((t + k * beat // 2, beat // 2, n, v(56)))
            elif rol == "ostinato":
                base_n = c[0] - (12 if inst in ("cuerdas",) else 0)
                for k in range(16):
                    n = base_n + (12 if k % 4 == 2 else 0) + (c[1] - c[0] if k % 8 == 7 else 0)
                    notes.append((t + k * beat // 4, beat // 4 - 10, n, v(70 if k % 4 == 0 else 55)))
            elif rol == "notas":
                for k in (0, 3, 6) if R.random() < 0.5 else (0, 4):
                    notes.append((t + k * beat // 2, beat, R.choice(c) - (12 if flag == "grave" else -12), v(66)))
            elif rol == "timbal":
                notes.append((t, beat, c[0] - 24, v(95)))
                if b % 2 == 1 or sec > 0.6:
                    notes.append((t + 3 * beat, beat // 2, c[0] - 24, v(70)))
                    notes.append((t + 3 * beat + beat // 2, beat // 2, c[0] - 24, v(80)))
            elif rol in ("mel", "riff"):
                ritmo = R.choice([[2, 1, 1], [1, 1, 2], [3, 1], [2, 2], [1, 1, 1, 1]] if rol == "mel" else [[0.5, 0.5, 1, 0.5, 0.5, 1], [1, 0.5, 0.5, 2]])
                pos = 0.0
                for d in ritmo:
                    paso = R.choice([-2, -1, -1, 0, 1, 1, 2, 3, -3])
                    mel_prev = max(4, min(len(escala) - 4, mel_prev + paso))
                    n = escala[mel_prev]
                    if pos == 0:  # tiempo fuerte: nota del acorde
                        n = min(c, key=lambda x: abs((x + 12) - n)) + 12
                    notes.append((t + int(pos * beat), int(d * beat) - 15, n + (-12 if inst in ("cello", "trombon") else 0), v(80)))
                    pos += d
            elif rol == "bateria":
                for k in range(16):
                    tk = t + k * beat // 4
                    if inst == "epica":
                        if k in (0, 6, 10) or (b % 2 and k in (12, 14)): notes.append((tk, 60, 45 if k else 41, v(100)))
                        if k in (4, 12) and sec > 0.4: notes.append((tk, 60, 38, v(90)))
                        if k == 0 and b % 4 == 0: notes.append((tk, 120, 49, v(90)))
                    elif inst == "escobillas":
                        if k % 4 == 0: notes.append((tk, 60, 51, v(50)))
                        if k in (6, 14): notes.append((tk, 60, 51, v(38)))
                        if k in (4, 12): notes.append((tk, 60, 40, v(30)))
                    elif inst == "latina":
                        if k in (0, 8): notes.append((tk, 60, 36, v(95)))
                        if k in (3, 6, 11, 14): notes.append((tk, 60, 38, v(70)))
                        if k % 2 == 0: notes.append((tk, 40, 42, v(55)))
                        if k in (2, 10): notes.append((tk, 60, 75, v(70)))
                    else:
                        fuerte = inst == "fuerte"
                        if k in (0, 8) or (fuerte and k in (10,)): notes.append((tk, 60, 36, v(92 if fuerte else 70)))
                        if k in (4, 12): notes.append((tk, 60, 38 if fuerte else 37, v(80 if fuerte else 55)))
                        if k % 2 == 0: notes.append((tk, 40, 42, v(50)))
        if rol == "bateria":
            tracks.append((0, 9, notes, 64, 95))
        else:
            if ch == 9: ch += 1
            pan = [64, 40, 88, 52, 76, 30, 98, 64][ch % 8]
            tracks.append((GM[inst], ch, notes, pan, 100))
            ch += 1
    # acorde final
    c = chord(ton, modo, grados[0])
    tracks.append((GM["cuerdas_lentas"], ch if ch != 9 else 10, [(n_bars * bar, bar * 2, n, 60) for n in c + [c[0] - 12]], 64, 90))
    return bpm, tracks


def main():
    seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 7
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    if not SF2.exists():
        sys.exit(f"Falta el soundfont: {SF2}")
    fs = shutil.which("fluidsynth") or "/opt/homebrew/bin/fluidsynth"
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    for i, p in enumerate(PIEZAS):
        if solo and p[1] != solo:
            continue
        d = OUT / p[0]
        d.mkdir(parents=True, exist_ok=True)
        mid, wav, mp3 = d / f"{p[1]}.mid", d / f"{p[1]}.wav", d / f"{p[1]}.mp3"
        bpm, tracks = componer(p, seed * 100 + i)
        write_mid(mid, bpm, tracks)
        subprocess.run([fs, "-ni", "-g", "0.7", "-r", "48000", "-F", str(wav), str(SF2), str(mid)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(wav), "-af",
                        "silenceremove=start_periods=1:start_threshold=-60dB,loudnorm=I=-18:TP=-1.5",
                        "-ar", "48000", "-b:a", "192k", str(mp3)], check=True)
        wav.unlink(); mid.unlink()
        print("ok", p[0], p[1], flush=True)


if __name__ == "__main__":
    main()
