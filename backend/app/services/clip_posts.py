"""Create one editable feed post per finished short. Never publish or call AI here."""
import logging
from datetime import date
from pathlib import Path
import subprocess

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Clip, ClipPost, Post, Video
from app.services.carousel import Album
from app.services.post_rendering import Page, frame

logger = logging.getLogger(__name__)


def clip_source(clip: Clip, video: Video) -> dict:
    return dict(kind="clip", title=clip.title, url=video.youtube_url, video_id=video.id,
                clip_id=clip.id, start_ms=clip.start_ms, end_ms=clip.end_ms,
                trim_padding=clip.framing_mode == "fit_blur")


def link_clip(db: Session, clip_id: str, post: Post) -> None:
    # Keep the first link when an editor chooses to create an extra variation.
    link = db.get(ClipPost, clip_id)
    if link is None:
        db.add(ClipPost(clip_id=clip_id, post_id=post.id))
    elif link.post_id is None:
        link.post_id = post.id


def _create_clip_post(clip_id: str) -> None:
    with SessionLocal() as db:
        clip = db.get(Clip, clip_id)
        if not clip or clip.status != "ready" or clip.post_link or not clip.video.rights_confirmed:
            return
        # Adopt a draft made before automatic posts existed, including any custom edits.
        existing = db.scalar(select(Post).where(Post.source["clip_id"].as_string() == clip_id)
                             .order_by(Post.updated_at.desc()).limit(1))
        if existing:
            link_clip(db, clip_id, existing)
            db.commit()
            return
        if not clip.file_path or not Path(clip.file_path).is_file():
            return
        source = clip_source(clip, clip.video)
        path = Path(clip.file_path)
        seconds = min(1.0, clip.duration_ms / 2000)
        title = " ".join(clip.title.split()) or " ".join((clip.video.title or "").split()) or "Video"
        caption = clip.caption.strip() or title
        editorial_style = clip.video.editorial_style
        credit = " ".join((clip.video.channel_name or "").split())[:60]

    try:
        image = frame(path, seconds, trim_padding=source["trim_padding"])
    except (OSError, ValueError, subprocess.SubprocessError):
        logger.warning("Frame unavailable for clip %s. Keeping its editable post.", clip_id)
        image = None
    cover = Page(headline=title if len(title) <= 150 else title[:149].rstrip() + "…",
                 credit=credit, stamp=date.today(), show_image=bool(image),
                 image_key="original" if image else None, frame_seconds=seconds if image else None)
    album = Album(editorial_style=editorial_style, pages=[cover], caption=caption[:2200], format="portrait")
    source.update(has_image=bool(image), frame_seconds=cover.frame_seconds)
    with SessionLocal() as db:
        # Recheck after FFmpeg, without holding a write lock while extracting the frame.
        db.execute(text("BEGIN IMMEDIATE"))
        clip = db.get(Clip, clip_id)
        if not clip or clip.status != "ready" or clip.post_link or not clip.video.rights_confirmed:
            return
        post = Post(source=source, design=album.model_dump(mode="json"), image=image)
        db.add(post)
        db.flush()
        link_clip(db, clip_id, post)
        db.commit()


def ensure_clip_post(clip_id: str) -> None:
    try:
        _create_clip_post(clip_id)
    except Exception:
        # An independent draft failure must never turn a playable MP4 into a failed render.
        logger.exception("Could not prepare the post for clip %s. Will retry on worker startup.", clip_id)


def backfill_clip_posts() -> None:
    with SessionLocal() as db:
        ids = list(db.scalars(select(Clip.id).where(
            Clip.status == "ready", ~Clip.post_link.has()
        ).order_by(Clip.created_at)))
    for clip_id in ids:
        ensure_clip_post(clip_id)
