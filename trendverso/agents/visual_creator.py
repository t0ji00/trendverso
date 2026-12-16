"""Agente 3: da vida a la historia. Genera una imagen por escena y luego monta el video
(movimiento suave sobre cada imagen + voces + subtítulos)."""

from __future__ import annotations

import json
from pathlib import Path

from .. import animator, kit, lemo
from ..media import has_ffmpeg, has_filter, normalize_loudness, run_ffmpeg, srt_time
from ..models import RunContext
from ..providers.images import make_image_provider
from .base import Agent

FPS = 30



def _es_limite(e: Exception) -> bool:
    t = str(e).lower()
    return "hit your" in t and "limit" in t or "límite de uso" in t or "usage limit" in t

class ImageCreator(Agent):
    """Fase 1 del agente 3: imágenes de cada escena."""

    name = "image_creator"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        if self.settings.animator in ("lemo", "kit") and not self.settings.is_mock:
            self.log.info("Animador Lemo: sin imágenes de IA (todo se dibuja en código).")
            return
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
        self._run(ctx)
        if ctx.video_path and has_ffmpeg() and not self.settings.is_mock:
            normalize_loudness(Path(ctx.video_path))
            self.log.info("Volumen normalizado a -14 LUFS.")

    def _run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        self._write_subtitles(ctx)
        mode = self.settings.animator
        if self.settings.is_mock:
            pass  # el modo simulado nunca usa Remotion
        elif mode == "kit":
            # método del canal: si el juez eligió otra animación (formatos 1-5 o un estilo lemo:/mg:), la dibuja el
            # animador libre; si falla o eligió «kit», sigue el kit (formato 6).
            try:
                from .. import libre
                import os as _os
                tres_d = _os.getenv("TOMAS_3D", "").strip().lower() in ("1", "si", "sí", "siempre")
                if libre.animacion_elegida(ctx) not in ("", "kit") or tres_d:
                    ctx.video_path = str(libre.render(ctx, self.settings))
                    self.log.info("Video listo (animador libre, %s): %s", libre.animacion_elegida(ctx), ctx.video_path)
                    return
            except Exception as e:
                # 13 dic 2026: con el plan de Claude agotado NO se hace kit ni Lemo (salió un GTA sin la animación pedida):
                # se corta el video; la cola devuelve el tema y espera a que se renueve.
                if _es_limite(e):
                    raise RuntimeError(f"Límite del plan de Claude: el video espera (hit your limit). {str(e)[:200]}")
                # No caer en silencio al kit: reintentar UNA vez con la animación del nicho (un estilo inválido
                # pasa a un estilo lemo parecido); si vuelve a fallar, se marca para revisar y se avisa a Freddy.
                self.log.warning("Animador libre falló (%s); reintento.", str(e)[:300])
                try:
                    import os as _os
                    from .. import libre
                    elegido = libre.animacion_elegida(ctx)
                    if "No existe el estilo" in str(e):
                        _os.environ["ANIMACION"] = "lemo:comic-history" + ("+3d" if "+3d" in elegido else "")
                        self.log.warning("Estilo «%s» no existe; uso %s.", elegido, _os.environ["ANIMACION"])
                    ctx.video_path = str(libre.render(ctx, self.settings))
                    self.log.info("Video listo (animador libre, reintento): %s", ctx.video_path)
                    return
                except Exception as e2:
                    if _es_limite(e2):
                        raise RuntimeError(f"Límite del plan de Claude: el video espera (hit your limit). {str(e2)[:200]}")
                    self.log.warning("Animador libre falló otra vez (%s); uso el kit y lo marco para revisar.", str(e2)[:300])
                    (ctx.run_dir / "retener.txt").write_text(
                        f"La animación del nicho falló dos veces ({str(e2)[:200]}); salió con el kit. Revisar antes de publicar.",
                        encoding="utf-8")
            try:
                ctx.video_path = str(kit.render(ctx, self.settings))
                self.log.info("Video listo (kit plano moderno + Remotion): %s", ctx.video_path)
                return
            except Exception as e:
                self.log.warning("El kit falló (%s); uso Lemo.", str(e)[:400])
                mode = "lemo"
        if mode == "lemo" and lemo.available() and not self.settings.is_mock:
            try:
                ctx.video_path = str(lemo.render(ctx, self.settings))
                self.log.info("Video listo (Lemo): %s", ctx.video_path)
                return
            except Exception as e:
                self.log.warning("Lemo falló (%s); uso Remotion.", str(e)[:300])
        if mode == "lemo" and not self.settings.is_mock and not all(s.image_path for s in story.scenes):
            self.log.info("Respaldo: genero las imágenes que Lemo no usaba.")
            self.settings.animator = "auto"
            try:
                ImageCreator(self.settings).run(ctx)
            except Exception as e:
                self.log.error("No se pudieron generar las imágenes de respaldo: %s", str(e)[:200])
        if not self.settings.is_mock and mode in ("auto", "remotion", "lemo") and animator.available():
            try:
                ctx.video_path = str(animator.render(ctx, self.settings))
                self.log.info("Video listo (Remotion): %s", ctx.video_path)
                return
            except Exception as e:  # el montaje simple evita quedarse sin video
                self.log.warning("Remotion falló (%s); uso el montaje simple con ffmpeg.",
                                 str(e)[:300])
        elif mode == "remotion":
            self.log.warning("ANIMATOR=remotion pero falta `npm install` en animador/; uso ffmpeg.")

        # Montaje simple con ffmpeg (último respaldo): necesita imágenes reales.
        images_ok = all(Path(s.image_path).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
                        for s in story.scenes)
        if not has_ffmpeg() or not images_ok:
            reason = "ffmpeg no está instalado" if not has_ffmpeg() else "no hay imágenes para el montaje simple"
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
        """Un subtítulo por línea de diálogo. Usa los tiempos reales medidos (audio/timing.json) si existen."""
        import json as _json
        tj = ctx.run_dir / "audio" / "timing.json"
        try:
            lines = _json.loads(tj.read_text(encoding="utf-8")).get("lines") or []
        except Exception:
            lines = []
        if lines:
            entries = [f"{i}\n{srt_time(l['start'])} --> {srt_time(l['end'])}\n{l['text']}\n" for i, l in enumerate(lines, 1)]
            (ctx.run_dir / "subtitles.srt").write_text("\n".join(entries), encoding="utf-8")
            return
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
