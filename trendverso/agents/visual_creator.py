"""Agente 3: da vida a la historia. Genera una imagen por escena y luego monta el video
(movimiento suave sobre cada imagen + voces + subtítulos)."""

from __future__ import annotations

import json
from pathlib import Path

from ..media import has_ffmpeg, has_filter, run_ffmpeg, srt_time
from ..models import RunContext
from ..providers.images import make_image_provider
from .base import Agent

FPS = 30


class ImageCreator(Agent):
    """Fase 1 del agente 3: imágenes de cada escena."""

    name = "image_creator"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        provider = make_image_provider(self.settings)
        image_dir = ctx.run_dir / "images"
        image_dir.mkdir(exist_ok=True)
        for scene in story.scenes:
            prompt = (
                f"{scene.visual_prompt}. Style: {story.art_style}. "
                "Vertical 9:16 composition, cinematic, no text, no watermark, no logos."
            )
            scene.image_path = str(provider.generate(prompt, image_dir / f"scene{scene.index:02}"))
            self.log.info("Imagen escena %d lista", scene.index)
        ctx.save("story.json", story)


class VideoEditor(Agent):
    """Fase 2 del agente 3: monta el video final cuando ya existen las voces."""

    name = "video_editor"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        self._write_subtitles(ctx)
        images_ok = all(Path(s.image_path).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
                        for s in story.scenes)
        if not has_ffmpeg() or not images_ok:
            reason = "ffmpeg no está instalado" if not has_ffmpeg() else "las imágenes son de prueba (SVG)"
            self.log.warning("No se renderiza el video: %s. Se guarda el plan de montaje.", reason)
            plan = [{"scene": s.index, "image": s.image_path, "audio": s.audio_path,
                     "seconds": s.duration, "text": s.on_screen_text} for s in story.scenes]
            (ctx.run_dir / "render_plan.json").write_text(
                json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
            return

        clips_dir = ctx.run_dir / "clips"
        clips_dir.mkdir(exist_ok=True)
        w, h = self.settings.video_width, self.settings.video_height
        clips = []
        for scene in story.scenes:
            frames = max(1, int(scene.duration * FPS))
            clip = clips_dir / f"scene{scene.index:02}.mp4"
            # Zoom lento ("Ken Burns") para que la imagen fija tenga movimiento.
            zoom = (f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
                    f"zoompan=z='min(zoom+0.0009,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                    f":d={frames}:s={w}x{h}:fps={FPS},format=yuv420p")
            args = ["-loop", "1", "-i", scene.image_path]
            if scene.audio_path:
                args += ["-i", scene.audio_path]
            else:
                args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            args += ["-vf", zoom, "-t", f"{scene.duration:.2f}", "-c:v", "libx264", "-preset", "medium",
                     "-af", "apad", "-c:a", "aac", "-ar", "44100", "-ac", "2", str(clip)]
            run_ffmpeg(args)
            clips.append(clip)

        concat_list = ctx.run_dir / "clips.txt"
        concat_list.write_text("".join(f"file 'clips/{c.name}'\n" for c in clips), encoding="utf-8")
        # Se ejecuta dentro de run_dir para que el filtro de subtítulos reciba una ruta simple.
        if has_filter("subtitles"):
            style = ("FontName=Arial,Fontsize=13,Bold=1,PrimaryColour=&H00FFFFFF,"
                     "OutlineColour=&H00330B1A,Outline=3,MarginV=90")
            video_args = ["-vf", f"subtitles=subtitles.srt:force_style='{style}'",
                          "-c:v", "libx264", "-crf", "20"]
        else:
            self.log.warning("Este ffmpeg no tiene el filtro 'subtitles' (libass): el video sale sin "
                             "subtítulos quemados; súbelos aparte con subtitles.srt.")
            video_args = ["-c:v", "copy"]
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", "clips.txt", *video_args,
                    "-c:a", "aac", "-movflags", "+faststart", "video.mp4"], cwd=ctx.run_dir)
        ctx.video_path = str(ctx.run_dir / "video.mp4")
        self.log.info("Video listo: %s", ctx.video_path)

    @staticmethod
    def _write_subtitles(ctx: RunContext) -> None:
        """Un subtítulo por línea de diálogo, repartido según la longitud del texto."""
        entries, t, n = [], 0.0, 1
        for scene in ctx.story.scenes:
            words = [len(line.text.split()) for line in scene.lines] or [1]
            speak_time = max(scene.duration - 0.4, 0.5)
            start = t
            for line, count in zip(scene.lines, words):
                length = speak_time * count / sum(words)
                entries.append(f"{n}\n{srt_time(start)} --> {srt_time(start + length)}\n{line.text}\n")
                start += length
                n += 1
            t += scene.duration
        (ctx.run_dir / "subtitles.srt").write_text("\n".join(entries), encoding="utf-8")
