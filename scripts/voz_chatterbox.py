"""Genera audio con tu voz clonada (Chatterbox Multilingual). Corre en .venv-voz (Python 3.11).
Uso: python voz_chatterbox.py trabajos.json
trabajos.json = {"sample": "...wav", "language": "es", "exaggeration": 0.5, "cfg": 0.5,
                 "items": [{"text": "...", "out": "...wav"}, ...]}
Carga el modelo una sola vez para todas las frases.
Frases mixtas: lo que va entre [[en:...]] se dice en INGLÉS con tu misma voz (nombres de películas, actores,
frases en inglés) y se une al resto en español, así se pronuncia como un nativo."""
import json, re, sys
from pathlib import Path
import torch, torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

job = json.load(open(sys.argv[1], encoding="utf-8"))
device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
model = ChatterboxMultilingualTTS.from_pretrained(device=device)
model.prepare_conditionals(job["sample"], exaggeration=job.get("exaggeration", 0.5))   # una sola vez (antes en cada trozo)


def trim(w, sr, th=0.015, pre=0.02, post=0.05):
    """Recorta silencios usando energía por ventanas de 10 ms (más estable que muestra por muestra)."""
    hop = int(0.01 * sr)
    n = w.shape[1] // hop
    if n < 3:
        return w
    rms = w[:, : n * hop].reshape(w.shape[0], n, hop).pow(2).mean((0, 2)).sqrt()
    idx = (rms > max(th, 0.04) * rms.max()).nonzero()
    if len(idx) == 0:
        return w
    s_, e_ = max(0, int(idx[0]) * hop - int(pre * sr)), min(w.shape[1], (int(idx[-1]) + 1) * hop + int(post * sr))
    return w[:, s_:e_]


def squeeze(w, sr, max_pause=0.22):
    """Acorta cualquier silencio interno a max_pause (los modelos a veces dejan huecos de 0.6 s entre trozos)."""
    hop = int(0.01 * sr)
    n = w.shape[1] // hop
    rms = w[:, : n * hop].reshape(w.shape[0], n, hop).pow(2).mean((0, 2)).sqrt()
    quiet = (rms < 0.03 * rms.max()).tolist() + [False]
    keep = torch.ones(w.shape[1], dtype=torch.bool)
    lim, start = int(max_pause * 100), None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if i - start > lim:
                keep[(start + lim // 2) * hop:(i - lim // 2) * hop] = False
            start = None
    return w[:, keep]


def join(pieces, sr):
    """Une trozos español/inglés sin huecos raros: mismo volumen, fundido corto y pausa solo donde hay puntuación."""
    xf = int(0.025 * sr)
    lv = [p.pow(2).mean().sqrt() for _, p in pieces]
    ref = sorted(lv)[len(lv) // 2]
    out = None
    for (txt_prev, p), l in zip(pieces, lv):
        p = p * min(2.0, max(0.5, float(ref / (l + 1e-9))))
        if out is None:
            out, last_txt = p, txt_prev
            continue
        fin = re.sub(r"\b(Jr|Sr|Dr|Mr|Mrs|St|Vol)\.$", r"\1", last_txt.strip())
        pausa = 0.24 if re.search(r"[.!?:;]$", fin) else 0.11 if fin.endswith(",") else 0.0
        if pausa:
            out = torch.cat([out, torch.zeros(1, int(pausa * sr)), p], 1)
        else:
            k = min(xf, out.shape[1], p.shape[1])
            ramp = torch.linspace(0, 1, k)
            mid = out[:, -k:] * (1 - ramp) + p[:, :k] * ramp
            out = torch.cat([out[:, :-k], mid, p[:, k:]], 1)
        last_txt = txt_prev
    return out


def say(text, lang, ex, cfg):
    for t in (text, text + "...", text + ", " + text.split()[-1] if len(text.split()) < 2 else None):
        if not t:
            continue
        try:
            return model.generate(t, language_id=lang, exaggeration=ex, cfg_weight=cfg)
        except (IndexError, RuntimeError) as e:
            print("reintento", lang, repr(t), e, flush=True)
    if lang != job["language"]:
        return say(text, job["language"], ex, cfg)
    raise RuntimeError(f"no se pudo sintetizar: {text!r}")


def segments(text):
    """[(idioma, texto)]; los conectores sueltos entre dos nombres en inglés ('Anthony y Joe Russo') van en inglés."""
    parts = re.split(r"\[\[en:(.*?)\]\]", text)
    seg = []
    for i, p in enumerate(parts):
        lang = "en" if i % 2 else "es"
        lead = re.match(r"^\s*([.,;:!?]+)", p) if lang == "es" else None
        if lead and seg:                                   # la puntuación pegada al nombre anterior
            seg[-1][1] += lead.group(1)
            p = p[lead.end():]
        if re.search(r"\w", p):
            seg.append([lang, p.strip()])
    out = []
    for i, (lang, t) in enumerate(seg):
        between = 0 < i < len(seg) - 1 and seg[i - 1][0] == seg[i + 1][0] == "en"
        if lang == "es" and between and t.lower().strip(" ,") in ("y", "e", "o", "&"):
            t, lang = {"o": "or"}.get(t.lower().strip(" ,"), "and"), "en"
        if out and out[-1][0] == lang:
            out[-1][1] += " " + t
        else:
            out.append([lang, t])
    return [(job["language"] if l == "es" else "en", t.strip().lstrip(",").strip()) for l, t in out if re.search(r"\w", t)]


for it in job["items"]:
    if Path(it["out"]).exists() and Path(it["out"]).stat().st_size > 2000:   # ya grabada (reanudar)
        print("ya estaba", it["out"], flush=True)
        continue
    ex, cfg = it.get("ex", job["exaggeration"]), it.get("cfg", job["cfg"])
    seg = segments(it["text"])
    if len(seg) == 1 and seg[0][0] == job["language"]:
        wav = say(seg[0][1], job["language"], ex, cfg)
    else:
        pieces = []
        for k, (lang, p) in enumerate(seg):
            first, last = k == 0, k == len(seg) - 1
            pieces.append((p, trim(say(p, lang, ex, cfg), model.sr, pre=0.02 if first else 0.008,
                                   post=0.05 if last else 0.02)))
        wav = squeeze(join(pieces, model.sr), model.sr)
    torchaudio.save(it["out"], wav, model.sr)
    print("ok", it["out"], flush=True)
