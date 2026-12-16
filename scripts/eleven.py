"""ElevenLabs para Trendverso (solo biblioteca estándar; corre en la Mac).
python3 scripts/eleven.py info            -> marca/eleven/cuenta.json + candidatas.json (voces en español de la biblioteca)
python3 scripts/eleven.py agregar IDS...  -> agrega voces de la biblioteca a "My Voices" (public_owner_id:voice_id)
python3 scripts/eleven.py sfx             -> genera la biblioteca de efectos marca/eleven/sfx/*.mp3 (una sola vez)
python3 scripts/eleven.py musica          -> genera pistas en musica/<estado>/eleven-*.mp3 (una sola vez)
"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "marca" / "eleven"
OUT.mkdir(parents=True, exist_ok=True)


def key():
    for l in (ROOT / ".env").read_text().splitlines():
        if l.startswith("ELEVENLABS_API_KEY="):
            return l.split("=", 1)[1].strip().strip('"')
    sys.exit("Falta ELEVENLABS_API_KEY en .env")


def api(path, body=None, accept="application/json", method=None, timeout=300):
    req = urllib.request.Request("https://api.elevenlabs.io" + path, method=method or ("POST" if body is not None else "GET"),
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"xi-api-key": key(), "Content-Type": "application/json", "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read()[:300]!r}")
    return json.loads(data) if accept == "application/json" else data


def info():
    try:
        sub = api("/v1/user/subscription")
    except RuntimeError as e:
        sub = {"status": "sin permiso user_read: " + str(e)[:80]}
    (OUT / "cuenta.json").write_text(json.dumps({k: sub.get(k) for k in (
        "tier", "status", "character_count", "character_limit", "voice_slots_used", "voice_limit",
        "professional_voice_limit", "next_character_count_reset_unix", "can_use_instant_voice_cloning")}, indent=1))
    try:
        mine = api("/v2/voices?page_size=100").get("voices", [])
    except RuntimeError as e:
        mine = []; print("mis voces:", e)
    cands = []
    for q in ("", "&use_cases=narrative_story", "&use_cases=social_media", "&use_cases=characters_animation"):
        for page in range(2):
            r = api(f"/v1/shared-voices?page_size=100&language=es&page={page}{q}")
            for v in r.get("voices", []):
                if v["voice_id"] not in {c["voice_id"] for c in cands}:
                    cands.append({k: v.get(k) for k in ("public_owner_id", "voice_id", "name", "gender", "age", "accent",
                                                       "descriptive", "use_case", "category", "language", "locale",
                                                       "description", "preview_url", "cloned_by_count", "usage_character_count_1y", "free_users_allowed")})
            if not r.get("has_more"):
                break
    (OUT / "candidatas.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1))
    (OUT / "mis_voces.json").write_text(json.dumps([{k: v.get(k) for k in ("voice_id", "name", "category", "labels")} for v in mine], ensure_ascii=False, indent=1))
    print("ok", len(cands), "candidatas,", len(mine), "mías")


SFX = {   # tipo del director -> (prompt, segundos); 2 variantes de cada uno, se generan una sola vez
    "whoosh": ("fast cinematic whoosh swoosh transition, clean, no music", 1.0),
    "swipe": ("quick soft swipe transition sound, paper slide, short", 0.6),
    "pop": ("cartoon bubble pop, playful, short and clean", 0.5),
    "click": ("crisp UI click, modern, subtle", 0.5),
    "tick": ("clock tick, single, crisp, dry", 0.5),
    "riser": ("musical tonal riser, warm synth and strings swelling upward in pitch in a minor key, builds tension and stops abruptly, no noise, no whoosh, no drums", 2.0),  # 10 dic: TONAL (reel itsruiz.jr)
    "impact": ("deep cinematic boom impact hit with short tail, trailer", 1.5),
    "shimmer": ("magical sparkle shimmer chime, bright, short", 1.2),
    "boom": ('deep punchy bass boom hit for a meme punchline, dramatic, short reverb tail, original sound', 1.2),
    "boing": ('cartoon spring boing, comedic, bouncy, short', 0.8),
    "scratch": ('vinyl record scratch stop, comedic freeze moment, short', 0.8),
    "cash": ('cash register cha-ching with coins, bright, short', 1.0),
    "ding": ('bright correct answer ding bell, clean, short', 0.7),
    "glitch": ('digital glitch stutter transition, modern, short', 0.7),
}
MUSICA = {   # estado -> {nombre: prompt} (instrumental, 90 s). Varias por estado para que no se repitan.
    "epica": {
        "eleven-epica": "Epic orchestral trailer score, real strings, brass, choir and taiko drums, heroic, building, instrumental, no vocals",
        "eleven-epica-oscura": "Dark epic hybrid orchestral, low brass stabs, staccato cellos, war drums, villain theme, instrumental, no vocals",
        "eleven-epica-aventura": "Adventurous orchestral theme, soaring french horns, fast strings ostinato, triumphant, instrumental, no vocals",
        "eleven-epica-coro": "Cinematic choir and organ with pounding percussion, mythic and grand, slow build, instrumental, no vocals",
    },
    "suspenso": {
        "eleven-suspenso": "Dark suspense underscore, pizzicato strings, low piano, ticking percussion, mysterious documentary, instrumental, no vocals",
        "eleven-suspenso-noir": "Film noir jazz suspense, muted trumpet, upright bass, brushed drums, smoky and mysterious, instrumental",
        "eleven-suspenso-pulso": "Tense investigative pulse, synth bass and cello ostinato, clock-like percussion, true crime documentary, instrumental",
        "eleven-suspenso-cuerdas": "Eerie strings tremolo, celesta and harp, slow creeping tension, mystery, instrumental, no vocals",
    },
    "inspirador": {
        "eleven-inspirador": "Inspiring cinematic piano and strings, uplifting, warm, gradually building, instrumental, no vocals",
        "eleven-inspirador-guitarra": "Uplifting acoustic guitar and light percussion, hopeful, bright documentary, instrumental",
        "eleven-inspirador-epico": "Emotional orchestral rise, piano melody into full strings and brass, triumphant ending, instrumental",
        "eleven-inspirador-latino": "Uplifting latin acoustic, nylon guitar, cajon and soft piano, warm and positive, instrumental",
    },
    "media": {
        "eleven-media": "Upbeat modern pop instrumental for social media, acoustic guitar, claps, light drums, positive, no vocals",
        "eleven-media-funk": "Groovy funk instrumental, slap bass, wah guitar, tight drums, fun and confident, no vocals",
        "eleven-media-lofi": "Chill lofi hip hop beat with warm electric piano and vinyl crackle, relaxed, instrumental",
        "eleven-media-tropical": "Light tropical house with marimba, plucks and soft four on the floor, sunny, instrumental",
    },
    "alta": {
        "eleven-alta-reggaeton": "Energetic reggaeton dembow instrumental, latin percussion, deep bass, festive, no vocals",
        "eleven-alta-rock": "Driving rock instrumental, electric guitars, punchy drums, energetic sports vibe, no vocals",
        "eleven-alta-electro": "High energy electro pop instrumental, big synth leads, punchy drums, hype, no vocals",
    },
    "tranquila": {
        "eleven-tranquila-piano": "Soft solo piano, gentle and reflective, calm, instrumental",
        "eleven-tranquila-ambient": "Calm ambient pads with soft guitar harmonics, peaceful, instrumental",
        "eleven-tranquila-cuerdas": "Warm chamber strings and harp, tender and calm, instrumental",
    },
}


def sfx():
    d = OUT / "sfx"
    d.mkdir(exist_ok=True)
    for kind, (prompt, secs) in SFX.items():
        for n in (1, 2):
            f = d / f"{kind}_{n}.mp3"
            if f.exists():
                continue
            f.write_bytes(api("/v1/sound-generation", {"text": prompt, "duration_seconds": secs, "prompt_influence": 0.5},
                              accept="audio/mpeg"))
            print("sfx", f.name, flush=True)


def musica():
    for estado, temas in MUSICA.items():
        d = ROOT / "musica" / estado
        d.mkdir(parents=True, exist_ok=True)
        for nombre, prompt in temas.items():
            f = d / f"{nombre}.mp3"
            if f.exists():
                continue
            try:
                f.write_bytes(api("/v1/music?output_format=mp3_44100_192",
                                  {"prompt": prompt, "music_length_ms": 90000, "force_instrumental": True},
                                  accept="audio/mpeg", timeout=600))
                print("musica", f.name, flush=True)
            except Exception as e:
                print("musica falló", nombre, e, flush=True)


MUSICA_NUEVA = {     "epica": {"cine-cuerdas-que-crecen": "Cinematic emotional build instrumental, 75 BPM, starts with soft piano and low strings, slowly builds with layered strings and deep pulses to a powerful but restrained peak, no brass, no trumpets, no horns, instrumental"},
  # 7 dic 2026: 5 virales en EE. UU. + 5 reguetón romántico (sin nombres de artistas ni canciones)
    "alta": {"us-house-bailable": "Upbeat feel-good house track, 122 BPM, punchy four-on-the-floor kick, bouncy bassline, classic house piano chords, claps, uplifting, modern TikTok-ready, instrumental, leaves space for a voiceover"},
    "media": {"us-pop-nostalgico-2010s": "Nostalgic mid-2010s electropop instrumental, 120 BPM, bright shimmering synths, catchy keyboard hook, tight drums, summery and euphoric, instrumental",
              "us-dance-pop-minimal": "Minimal modern dance-pop instrumental, 115 BPM, groovy rubbery bassline, finger snaps, sparse sleek production, confident and catchy, lots of space for narration",
              "reggaeton-romantico-luminoso": "Bright romantic reggaeton instrumental, 95 BPM, latin acoustic guitar, soft dembow percussion, warm synth pads, hopeful and in love, instrumental"},
    "inspirador": {"us-country-pop": "Country-pop instrumental, 100 BPM, strummed acoustic guitar, subtle banjo, stomp-clap drums, warm and upbeat, sing-along feel, instrumental",
                   "us-pop-navidad": "Festive Christmas pop instrumental, 110 BPM, sleigh bells, celesta, glockenspiel, wordless choir oohs, joyful holiday energy, instrumental"},
    "tranquila": {"cine-rnb-oscuro-lento": "Dark slow R&B instrumental, 70 BPM, moody atmospheric synth pads, deep sub bass, sparse reverb-soaked electric piano, soft muted drums, nostalgic late-night cinematic edit vibe, no brass, instrumental",
              "cine-piano-emocional": "Emotional minimal cinematic piano instrumental, 68 BPM, slow felt piano melody, soft string pad underneath, gentle swell, reflective and bittersweet, no brass, instrumental",
                  "reggaeton-romantico-melancolico": "Melancholic romantic reggaeton instrumental, 90 BPM, soft dembow drum pattern, dark synth pads, clean electric guitar with delay, heartbroken late-night mood, instrumental",
                  "reggaeton-romantico-nocturno": "Late-night romantic reggaeton instrumental, 88 BPM, deep 808 bass, sad piano melody, light bell plucks, intimate and emotional, instrumental",
                  "rnb-latino-dembow-lento": "Latin R&B instrumental with slow dembow groove, 85 BPM, Rhodes electric piano, round smooth bass, wide reverb, sensual and nostalgic, instrumental"},
    "suspenso": {"cine-trap-piano-oscuro": "Original dark piano trap instrumental, 70 BPM half-time, haunting minor-key piano melody, deep sliding 808s, crisp hi-hats with triplet rolls, subtle vinyl texture, cinematic tension and night mood, no vocals, no brass, no trumpets, instrumental",
                 "cine-trap-latino-melodico": "Original melodic latin trap instrumental, 75 BPM half-time, nylon guitar melody in a minor key, warm 808 bass, trap hi-hats with light latin percussion accents, emotional and confident late-night vibe, no vocals, no brass, no trumpets, instrumental",
                 "cine-trap-epico-ascenso": "Original epic cinematic trap instrumental, 72 BPM half-time, building dark synth choir pads and strings without brass, heavy 808 hits, punchy snares, tension that rises and drops hard, trailer-like energy, no vocals, no brass, no trumpets, no horns, instrumental",
                 "cine-trap-rnb-suave": "Original smooth R&B trap instrumental, 68 BPM, soft Rhodes chords, airy pads, gentle 808, relaxed hi-hats, romantic and reflective late-night city mood, no vocals, no brass, no trumpets, instrumental",
                 "cine-trap-romantico-noche": "Original romantic melodic trap instrumental, 140 BPM half-time, warm emotional guitar and bell melody in a minor key, soft airy pads, deep smooth 808s, crisp hi-hats with gentle rolls, bittersweet late-night mood, cinematic but catchy, no vocals, no brass, no trumpets, instrumental",
                 "cine-tech-futuro-pulso": "Original cinematic tech instrumental, 95 BPM, modern dark synthwave pulse, tight punchy electronic drums with sidechained bass, glassy arpeggiated synths, subtle glitch textures, curious and confident mood like an investigative tech review, clear drops after short pauses, no vocals, no brass, no trumpets, instrumental",
                 "cine-trap-vice-noche": "Original dark cinematic trap instrumental, 70 BPM half-time feel, deep distorted 808 bass, crisp trap hi-hats with rolls, moody detuned synth pads, distant reverb pluck motif in a minor key, neon Miami night drive atmosphere, tense and confident, no vocals, no brass, no trumpets, instrumental",
                 "cine-ambiente-oscuro": "Dark ambient cinematic instrumental, 65 BPM, low drones, distant piano notes, subtle heartbeat-like pulse, tense and introspective, minimal, no brass, instrumental",
                 "reggaeton-despecho-trap": "Heartbreak reggaeton-trap instrumental, 92 BPM, sliding 808s, triplet hi-hats, soft strings, moody and emotional, instrumental"},
}


LOFI = {   # 9 dic 2026: música para el EN VIVO de YouTube (fábrica de videos). 2 min cada una, instrumental.
    "lofi-lluvia-cafe": "Lofi hip hop instrumental, 75 BPM, dusty vinyl crackle, soft rain ambience, mellow Rhodes chords, lazy boom-bap drums, warm cozy cafe mood, study beat",
    "lofi-noche-ciudad": "Chill lofi beat, 80 BPM, jazzy muted electric guitar, deep warm bass, soft swung drums, late-night city lights mood, relaxing study music, instrumental",
    "lofi-retro-8bit": "Lofi chiptune instrumental, 78 BPM, soft 8-bit retro video game melody, warm tape saturation, mellow hip hop drums, nostalgic and cozy, instrumental",
    "lofi-piano-tarde": "Lofi piano instrumental, 72 BPM, gentle detuned piano, soft brushed drums, light vinyl noise, calm sunset afternoon, focus music",
    "lofi-tropical-suave": "Tropical lofi instrumental, 82 BPM, soft nylon guitar, light bongos and shaker over a lazy hip hop beat, warm Caribbean evening breeze, relaxing, instrumental",
    "lofi-espacio": "Space lofi instrumental, 70 BPM, dreamy synth pads, soft arpeggios, muffled kick and snare, floating among the stars, calm and focused, instrumental",
}


def lofi():
    d = ROOT / "musica" / "lofi"; d.mkdir(parents=True, exist_ok=True)
    for nombre, prompt in LOFI.items():
        f = d / f"{nombre}.mp3"
        if f.exists():
            continue
        try:
            f.write_bytes(api("/v1/music?output_format=mp3_44100_192",
                              {"prompt": prompt, "music_length_ms": 120000, "force_instrumental": True},
                              accept="audio/mpeg", timeout=600))
            print("lofi", f.name, flush=True)
        except Exception as e:
            print("lofi falló", nombre, str(e)[:300], flush=True)


def musica_nueva():
    for estado, temas in MUSICA_NUEVA.items():
        d = ROOT / "musica" / estado
        d.mkdir(parents=True, exist_ok=True)
        for nombre, prompt in temas.items():
            f = d / f"{nombre}.mp3"
            if f.exists():
                continue
            try:
                f.write_bytes(api("/v1/music?output_format=mp3_44100_192",
                                  {"prompt": prompt, "music_length_ms": 45000, "force_instrumental": True},
                                  accept="audio/mpeg", timeout=600))
                print("musica", estado, f.name, flush=True)
            except Exception as e:
                print("musica falló", nombre, str(e)[:300], flush=True)


def muestras():
    """Descarga las muestras públicas (preview_url) de las voces en marca/eleven/muestras_freddy/lista.json. No gasta créditos."""
    d = OUT / "muestras_freddy"
    for i, v in enumerate(json.loads((d / "lista.json").read_text())):
        nombre = f"{i+1:02d}_" + "".join(c for c in v["name"].split(" - ")[0] if c.isalnum()) + ".mp3"
        try:
            req = urllib.request.Request(v["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                (d / nombre).write_bytes(r.read())
            print("ok", nombre, flush=True)
        except Exception as e:
            print("falló", nombre, e, flush=True)


def tts(voz, salida, texto):
    """Genera UNA frase con la misma configuración del pipeline (para corregir una línea sin rehacer el video)."""
    body = {"text": texto, "model_id": "eleven_multilingual_v2", "language_code": "es",
            "voice_settings": {"stability": 0.42, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": 1.0}}
    audio = api(f"/v1/text-to-speech/{voz}?output_format=mp3_44100_192", body, accept="audio/mpeg")
    (ROOT / salida).write_bytes(audio); print("ok", salida, len(audio))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "info"
    try:
        if cmd == "info":
            info()
        elif cmd == "agregar":
            for pair in sys.argv[2:]:
                owner, vid, name = pair.split(":", 2)
                print(api(f"/v1/voices/add/{owner}/{vid}", {"new_name": name}))
                time.sleep(0.5)
        elif cmd == "tts":
            linea = (OUT / "tts.txt").read_text(encoding="utf-8").strip().split("|", 2)
            tts(*linea)
        elif cmd == "muestras":
            muestras()
        elif cmd == "sfx":
            sfx()
        elif cmd == "musica":
            musica()
        elif cmd == "lofi":
            lofi(); info()
        elif cmd == "musica_nueva":
            musica_nueva(); info()
        elif cmd == "todo":
            sfx(); musica(); info()
        else:
            sys.exit("comando desconocido")
    except Exception as e:
        (OUT / "error.txt").write_text(str(e)); print("ERROR", e); sys.exit(1)
