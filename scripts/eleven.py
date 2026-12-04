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
    "riser": ("tension riser building up into a hit, cinematic, rising pitch", 2.0),
    "impact": ("deep cinematic boom impact hit with short tail, trailer", 1.5),
    "shimmer": ("magical sparkle shimmer chime, bright, short", 1.2),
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
                f.write_bytes(api("/v1/music?output_format=mp3_44100_128",
                                  {"prompt": prompt, "music_length_ms": 90000, "force_instrumental": True},
                                  accept="audio/mpeg", timeout=600))
                print("musica", f.name, flush=True)
            except Exception as e:
                print("musica falló", nombre, e, flush=True)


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
    audio = api(f"/v1/text-to-speech/{voz}?output_format=mp3_44100_128", body, accept="audio/mpeg")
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
        elif cmd == "todo":
            sfx(); musica(); info()
        else:
            sys.exit("comando desconocido")
    except Exception as e:
        (OUT / "error.txt").write_text(str(e)); print("ERROR", e); sys.exit(1)
