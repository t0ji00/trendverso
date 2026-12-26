import json
import tempfile
import unittest
from pathlib import Path

from trendverso.agents.publisher import post_text
from trendverso.config import Settings
from trendverso.models import Story
from trendverso.pipeline import run_pipeline, slugify
from trendverso.providers.voices import guess_gender


class MockPipelineTest(unittest.TestCase):
    def test_full_run_in_mock_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = Settings(mode="mock", output_dir=Path(tmp), single_voice=False)
            ctx = run_pipeline(settings)

            for name in ["trends.json", "pick.json", "story.json", "subtitles.srt", "publish.json",
                         "audio/voz.wav", "audio/timing.json"]:
                self.assertTrue((ctx.run_dir / name).exists(), name)

            story = Story.from_dict(json.loads((ctx.run_dir / "story.json").read_text()))
            self.assertGreaterEqual(len(story.scenes), 5)
            for scene in story.scenes:
                self.assertTrue(Path(scene.image_path).exists())
                self.assertTrue(Path(scene.audio_path).exists())
                self.assertGreater(scene.duration, 0)

            voices = {c.name: c.voice_id for c in story.characters}
            self.assertEqual(len(set(voices.values())), len(voices), "cada personaje con voz propia")

            published = json.loads((ctx.run_dir / "publish.json").read_text())
            self.assertEqual({p["platform"] for p in published},
                             {"youtube", "tiktok", "instagram", "facebook"})
            self.assertTrue(all(p["dry_run"] for p in published), "mock nunca publica")
            self.assertTrue((ctx.run_dir / "review.json").exists())

    def test_reviewer_blocks_publication(self):
        from trendverso.agents.publisher import Publisher
        from trendverso.agents.reviewer import Review
        with tempfile.TemporaryDirectory() as tmp:
            settings = Settings(mode="mock", output_dir=Path(tmp))
            ctx = run_pipeline(settings, until="review")
            ctx.review = Review(approved=False)
            Publisher(settings).run(ctx)
            self.assertTrue(all("revisor" in p.detail for p in ctx.published))

    def test_reviewer_flags_long_caption(self):
        from trendverso.agents.reviewer import technical_issues
        from trendverso.agents.story_writer import MOCK_STORY
        story = Story.from_dict({**MOCK_STORY, "caption": "x" * 3000})
        issues, _ = technical_issues(story, None, ["tiktok"], require_video=False)
        self.assertTrue(any(i["severity"] == "alta" for i in issues))

    def test_until_stops_early(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = run_pipeline(Settings(mode="mock", output_dir=Path(tmp)), until="story")
            self.assertIsNotNone(ctx.story)
            self.assertFalse((ctx.run_dir / "images").exists())


class AnimatorTest(unittest.TestCase):
    def test_palette_is_stable_and_valid(self):
        from trendverso.animator import palette_for
        self.assertEqual(palette_for("Hola"), palette_for("Hola"))
        self.assertGreaterEqual(len(palette_for("Hola")), 3)

    def test_props_use_paths_relative_to_run_dir(self):
        from trendverso.animator import build_props
        with tempfile.TemporaryDirectory() as tmp:
            settings = Settings(mode="mock", output_dir=Path(tmp))
            ctx = run_pipeline(settings, until="video")
            props = build_props(ctx, settings)
            self.assertEqual(len(props["scenes"]), len(ctx.story.scenes))
            for sc in props["scenes"]:
                self.assertFalse(Path(sc["image"]).is_absolute())
                self.assertTrue((ctx.run_dir / sc["image"]).exists())


class ChatterboxTest(unittest.TestCase):
    def test_missing_sample_fails_clearly(self):
        from trendverso.providers.voices import ChatterboxVoices
        with self.assertRaises(FileNotFoundError):
            ChatterboxVoices("/no/existe.wav", "es", 0.5, 0.5)

    def test_characters_use_edge_and_narrator_is_clone(self):
        from trendverso.providers.voices import ChatterboxVoices
        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            v = ChatterboxVoices(f.name, "es", 0.5, 0.5)
            self.assertTrue(v.narrator().startswith("clone:"))
            self.assertIn("Neural", v.voice_for("mujer joven", set()))


class FormatTest(unittest.TestCase):
    def test_alternates_by_day(self):
        from datetime import date
        from trendverso.agents.story_writer import pick_format
        a, b = pick_format("auto", date(2026, 12, 1)), pick_format("auto", date(2026, 12, 2))
        self.assertNotEqual(a, b)
        self.assertEqual(pick_format("historia", date(2026, 12, 1)), "historia")

    def test_story_keeps_promise_and_steps(self):
        from trendverso.agents.story_writer import MOCK_STORY
        story = Story.from_dict({**MOCK_STORY, "scenes": [
            {**MOCK_STORY["scenes"][0], "step": "1/3", "keyword": "viral"}]})
        self.assertTrue(story.promise)
        self.assertEqual(story.scenes[0].step, "1/3")


class LongFormatTest(unittest.TestCase):
    def test_largo_is_a_format(self):
        from trendverso.agents.story_writer import pick_format
        self.assertEqual(pick_format("largo"), "largo")

    def test_chapters_start_at_zero(self):
        from trendverso.agents.publisher import chapters_text
        from trendverso.agents.story_writer import MOCK_STORY
        sc = [{**s, "chapter": ["Intro", "Uno", "Dos"][min(i // 2, 2)], "duration": 30} for i, s in enumerate(MOCK_STORY["scenes"])]
        text = chapters_text(Story.from_dict({**MOCK_STORY, "format": "largo", "scenes": sc}))
        self.assertIn("0:00 Intro", text)
        self.assertIn("1:00 Uno", text)


class SourcesTest(unittest.TestCase):
    def test_parse_getdaytrends(self):
        from trendverso.sources import parse_getdaytrends
        page = '<table><tr><th>#</th></tr><tr><td class="main"><a href="/x">Serbia</a><div class="desc">247.3K tweets</div></td></tr></table>'
        self.assertEqual(parse_getdaytrends(page), [("Serbia", "247.3K tweets")])

    def test_parse_trends24(self):
        from trendverso.sources import parse_trends24
        page = '<ol class="trend-card__list"><li><a href="#">#Navidad</a><span class="tweet-count">12K</span></li></ol>'
        self.assertEqual(parse_trends24(page), [("#Navidad", "12K")])

    def test_parse_wikipedia_skips_special_pages(self):
        from trendverso.sources import parse_wikipedia
        data = {"items": [{"articles": [{"article": "Especial:Buscar", "views": 9}, {"article": "Superluna", "views": 5000}]}]}
        out = parse_wikipedia(data)
        self.assertEqual(out[0].title, "Superluna")


class LemoLimitTest(unittest.TestCase):
    def test_parses_reset_time(self):
        from datetime import datetime
        from trendverso.lemo import limit_wait_seconds
        now = datetime(2026, 11, 30, 0, 38)
        w = limit_wait_seconds("You've hit your limit · resets 2:30am (America/Santo_Domingo)", now)
        self.assertEqual(w, (1 * 3600 + 52 * 60) + 120)
        self.assertIsNone(limit_wait_seconds("todo bien", now))


class HelpersTest(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify("¡Michi quiere ser viral!"), "michi-quiere-ser-viral")

    def test_gender_guess(self):
        self.assertEqual(guess_gender("niña alegre"), "female")
        self.assertEqual(guess_gender("hombre joven"), "male")

    def test_post_text_hashtags(self):
        from trendverso.agents.story_writer import MOCK_STORY
        text = post_text(Story.from_dict(MOCK_STORY))
        self.assertIn("#trendverso", text)
        self.assertNotIn("##", text)


if __name__ == "__main__":
    unittest.main()


class ArchitectureV2Test(unittest.TestCase):
    def test_similarity_tolerates_numbers_and_accents(self):
        from trendverso.providers.voices import similarity
        self.assertGreater(similarity("Llegó el 10 de septiembre de 1984", ["Llegó el diez de septiembre de mil novecientos ochenta y cuatro"]), 0.95)
        self.assertLess(similarity("Henry Cavill interpreta", ["Henry Cávil interpreta al Rey de Altea, no a un piloto"]), 0.6)

    def test_scene_starts_follow_audio_with_pauses(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = run_pipeline(Settings(mode="mock", output_dir=Path(tmp)), until="timing")
            t = json.loads((ctx.run_dir / "audio" / "timing.json").read_text())
            starts = [s["start"] for s in t["scenes"]]
            self.assertEqual(starts, sorted(starts))
            self.assertGreater(len(t["words"]), 10)

    def test_pipeline_order(self):
        from trendverso.pipeline import STEPS
        keys = list(STEPS)
        self.assertLess(keys.index("voices"), keys.index("director"))
        self.assertLess(keys.index("director"), keys.index("sound"))
        self.assertLess(keys.index("sound"), keys.index("video"))
        self.assertLess(keys.index("verify"), keys.index("pronounce"))

    def test_onthisday_parser(self):
        from trendverso.sources import parse_onthisday
        data = {"events": [{"text": "Se inaugura el canal", "year": 1914, "pages": [{"extract": "x"}]}]}
        self.assertEqual(parse_onthisday(data)[0].title, "1914: Se inaugura el canal")


def test_ningun_video_pasa_de_70_segundos(monkeypatch):
    """el autor, 25 dic 2026: aunque la cola pida 65-90 o 75-100, el tope es 70 s; y el guion se acorta después del corrector."""
    from types import SimpleNamespace
    from trendverso.agents import equipo, story_writer as sw
    for pide, da in (("65-90", (60, 70)), ("75-100", (60, 70)), ("60-70", (60, 70)), ("22-28", (22, 28))):
        monkeypatch.setenv("TV_RANGO", pide)
        assert sw._rango_tema() == da
    monkeypatch.setenv("TV_RANGO", "65-90")
    linea = lambda n: {"text": " ".join(["palabra"] * n), "say": " ".join(["palabra"] * n)}
    story = {"scenes": [{"lines": [linea(12)]}, {"lines": [linea(60), linea(50)]}, {"lines": [linea(60)]}]}
    monkeypatch.setattr(equipo, "ask_json", lambda *a, **k: {"cambios": [
        {"escena": 0, "linea": 0, "texto": "", "voz": ""}, {"escena": 1, "linea": 1, "texto": "", "voz": ""}, {"escena": 2, "linea": 0, "texto": "corta", "voz": "corta"}]})
    equipo.RevisorGuion._a_tiempo(SimpleNamespace(settings=SimpleNamespace(video_format="auto"), log=__import__("logging").getLogger("x")), story)
    assert sum(len(l["say"].split()) for s in story["scenes"] for l in s["lines"]) == 73 and len(story["scenes"][0]["lines"]) == 1
