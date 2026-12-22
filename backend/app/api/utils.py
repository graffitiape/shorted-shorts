from __future__ import annotations

import json

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Clip, InstagramDraft, Video
from app.schemas.api import VideoOut
from app.settings import Settings


def api_error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def video_out(video: Video) -> VideoOut:
    topics: list[str] = []
    if video.topics_json:
        try:
            parsed = json.loads(video.topics_json)
            if isinstance(parsed, list):
                topics = [str(item) for item in parsed]
        except json.JSONDecodeError:
            pass
    payload = VideoOut.model_validate(video, from_attributes=True)
    payload.topics = topics
    return payload


def validate_clip_range(start_ms: int, end_ms: int, video: Video, settings: Settings) -> None:
    if start_ms >= end_ms:
        raise api_error(422, "invalid_clip_range", "Clip start must be before clip end.")
    duration = end_ms - start_ms
    if duration < settings.min_clip_duration_seconds * 1000:
        raise api_error(
            422,
            "clip_too_short",
            f"Clip must be at least {settings.min_clip_duration_seconds} seconds.",
        )
    if duration > settings.max_clip_duration_seconds * 1000:
        raise api_error(
            422,
            "clip_too_long",
            f"Clip must be no longer than {settings.max_clip_duration_seconds} seconds.",
        )
    if video.duration_seconds and end_ms > video.duration_seconds * 1000 + 500:
        raise api_error(422, "clip_out_of_bounds", "Clip end exceeds the source video duration.")


def guard_instagram_deletion(db: Session, *criteria) -> None:
    db.execute(text("BEGIN IMMEDIATE"))
    locked = db.scalar(
        select(InstagramDraft.clip_id).join(Clip).where(
            *criteria, InstagramDraft.status.in_(("queued", "submitting", "unknown"))
        ).limit(1)
    )
    if locked:
        raise api_error(409, "instagram_active", "Resolve the Instagram publishing status in Drafts before deleting.")
