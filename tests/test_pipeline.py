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
            settings = Settings(mode="mock", output_dir=Path(tmp))
            ctx = run_pipeline(settings)

            for name in ["trends.json", "pick.json", "story.json", "subtitles.srt", "publish.json"]:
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

    def test_until_stops_early(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctx = run_pipeline(Settings(mode="mock", output_dir=Path(tmp)), until="story")
            self.assertIsNotNone(ctx.story)
            self.assertFalse((ctx.run_dir / "images").exists())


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
