"""Agente 5: sube el video a YouTube, TikTok, Instagram y Facebook.

Por seguridad trabaja en modo prueba (dry run) salvo que se pida `--publish`: en ese modo
solo escribe lo que publicaría. YouTube sube como privado por defecto y TikTok lo deja en
borradores, para que revises antes de que sea público.
"""

from __future__ import annotations

import time
from pathlib import Path

from ..models import PublishResult, RunContext, Story
from .base import Agent

GRAPH = "https://graph.facebook.com/v21.0"
GRAPH_VIDEO = "https://graph-video.facebook.com/v21.0"


def chapters_text(story: Story) -> str:
    """Capítulos de YouTube: marcas de tiempo según la duración real de cada escena (la primera en 0:00)."""
    lines, t, last = [], 0.0, None
    for sc in story.scenes:
        if sc.chapter and sc.chapter != last:
            lines.append(f"{int(t // 60)}:{int(t % 60):02d} {sc.chapter}")
            last = sc.chapter
        t += sc.duration
    if lines and not lines[0].startswith("0:00"):
        lines[0] = "0:00 " + lines[0].split(" ", 1)[1]
    return "Capítulos\n" + "\n".join(lines) if len(lines) >= 3 else ""


def post_text(story: Story) -> str:
    tags = " ".join(f"#{t.lstrip('#')}" for t in story.hashtags)
    return f"{story.caption}\n\n{tags}".strip()


class Publisher(Agent):
    name = "publisher"

    def run(self, ctx: RunContext) -> None:
        story = ctx.story
        if story is None:
            raise RuntimeError("No hay historia.")
        video = Path(ctx.video_path) if ctx.video_path else None
        dry = self.settings.publish_dry_run or self.settings.is_mock or video is None
        if video is None and not self.settings.publish_dry_run:
            self.log.warning("No hay video renderizado; la publicación queda en modo prueba.")

        review = getattr(ctx, "review", None)
        if review is not None and not review.approved:
            self.log.warning("El revisor rechazó el video; no se publica. Mira review.json.")
            ctx.published = [PublishResult(p, False, True, detail="bloqueado por el revisor")
                             for p in self.settings.platforms]
            ctx.save("publish.json", ctx.published)
            return

        handlers = {
            "youtube": self.youtube, "tiktok": self.tiktok,
            "instagram": self.instagram, "facebook": self.facebook,
        }
        for platform in self.settings.platforms:
            handler = handlers.get(platform)
            if handler is None:
                ctx.published.append(PublishResult(platform, False, dry, detail="plataforma desconocida"))
                continue
            if dry:
                ctx.published.append(PublishResult(platform, True, True,
                                                   detail=f"[prueba] publicaría: {story.title}"))
                continue
            try:
                ctx.published.append(handler(video, story))
            except Exception as e:  # una red fallida no debe impedir las demás
                self.log.error("%s falló: %s", platform, e)
                ctx.published.append(PublishResult(platform, False, False, detail=str(e)))

        ctx.save("publish.json", ctx.published)
        for r in ctx.published:
            self.log.info("%s: %s %s", r.platform, "ok" if r.ok else "ERROR", r.url or r.detail)

    # --- YouTube Shorts ----------------------------------------------------
    def youtube(self, video: Path, story: Story) -> PublishResult:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        scopes = ["https://www.googleapis.com/auth/youtube.upload"]
        token = Path(self.settings.youtube_token_file)
        creds = Credentials.from_authorized_user_file(str(token), scopes) if token.exists() else None
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            # La primera vez abre el navegador para que autorices el canal.
            flow = InstalledAppFlow.from_client_secrets_file(self.settings.youtube_client_secrets, scopes)
            creds = flow.run_local_server(port=0)
            token.parent.mkdir(parents=True, exist_ok=True)
            token.write_text(creds.to_json(), encoding="utf-8")

        youtube = build("youtube", "v3", credentials=creds)
        body = {
            "snippet": {
                "title": (story.title if story.format == "largo" else f"{story.title} #Shorts")[:100],
                "description": (post_text(story) + "\n\n" + chapters_text(story)) if story.format == "largo" else post_text(story),
                "tags": story.hashtags,
                "categoryId": "24",  # Entretenimiento
            },
            "status": {
                "privacyStatus": self.settings.youtube_privacy,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": True,  # contenido generado con IA
            },
        }
        media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=-1, resumable=True)
        response = youtube.videos().insert(part="snippet,status", body=body, media_body=media).execute()
        return PublishResult("youtube", True, False, url=f"https://youtube.com/shorts/{response['id']}",
                             detail=f"privacidad: {self.settings.youtube_privacy}")

    # --- TikTok (a borradores) --------------------------------------------
    def tiktok(self, video: Path, story: Story) -> PublishResult:
        import requests

        token = self.settings.tiktok_access_token
        if not token:
            raise RuntimeError("Falta TIKTOK_ACCESS_TOKEN.")
        size = video.stat().st_size
        init = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            json={"source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                  "chunk_size": size, "total_chunk_count": 1}},
            timeout=60,
        )
        init.raise_for_status()
        data = init.json()["data"]
        with video.open("rb") as f:
            put = requests.put(data["upload_url"], data=f, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
        put.raise_for_status()
        return PublishResult("tiktok", True, False,
                             detail=f"en borradores de TikTok (publish_id {data['publish_id']}); "
                                    f"pega el texto: {post_text(story)[:80]}…")

    # --- Instagram Reels ---------------------------------------------------
    def instagram(self, video: Path, story: Story) -> PublishResult:
        import requests

        s = self.settings
        if not (s.instagram_user_id and s.meta_page_token and s.public_video_base_url):
            raise RuntimeError("Instagram necesita INSTAGRAM_USER_ID, META_PAGE_ACCESS_TOKEN y "
                               "PUBLIC_VIDEO_BASE_URL (Instagram descarga el video desde una URL pública).")
        video_url = f"{s.public_video_base_url.rstrip('/')}/{video.parent.name}/{video.name}"
        container = requests.post(f"{GRAPH}/{s.instagram_user_id}/media", data={
            "media_type": "REELS", "video_url": video_url, "caption": post_text(story),
            "access_token": s.meta_page_token}, timeout=60)
        container.raise_for_status()
        creation_id = container.json()["id"]
        for _ in range(60):  # Instagram procesa el video antes de poder publicarlo
            status = requests.get(f"{GRAPH}/{creation_id}", params={
                "fields": "status_code", "access_token": s.meta_page_token}, timeout=30).json()
            if status.get("status_code") == "FINISHED":
                break
            if status.get("status_code") == "ERROR":
                raise RuntimeError(f"Instagram no pudo procesar el video: {status}")
            time.sleep(10)
        else:
            raise RuntimeError("Instagram tardó demasiado en procesar el video.")
        pub = requests.post(f"{GRAPH}/{s.instagram_user_id}/media_publish", data={
            "creation_id": creation_id, "access_token": s.meta_page_token}, timeout=60)
        pub.raise_for_status()
        return PublishResult("instagram", True, False, detail=f"media id {pub.json()['id']}")

    # --- Facebook (página) -------------------------------------------------
    def facebook(self, video: Path, story: Story) -> PublishResult:
        import requests

        s = self.settings
        if not (s.meta_page_id and s.meta_page_token):
            raise RuntimeError("Facebook necesita META_PAGE_ID y META_PAGE_ACCESS_TOKEN.")
        with video.open("rb") as f:
            resp = requests.post(f"{GRAPH_VIDEO}/{s.meta_page_id}/videos", data={
                "description": post_text(story), "title": story.title,
                "access_token": s.meta_page_token}, files={"source": f}, timeout=600)
        resp.raise_for_status()
        vid = resp.json()["id"]
        return PublishResult("facebook", True, False, url=f"https://www.facebook.com/{vid}")

