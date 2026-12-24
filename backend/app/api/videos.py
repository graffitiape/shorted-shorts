from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Body, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.utils import api_error, guard_instagram_deletion, validate_clip_range, video_out
from app.db.session import get_db
from app.editorial import EditorialStyle
from app.models import Clip, ClipCandidate, Job, TranscriptSegment, Video
from app.schemas.api import (
    CandidateCreate,
    CandidateOut,
    ClipPrompt,
    JobOut,
    TranscriptSegmentOut,
    VideoCreate,
    VideoOut,
)
from app.services.jobs import ACTIVE_JOB_STATUSES, enqueue_job
from app.services.subtitles import sentence_cues
from app.services.youtube import UnsupportedYouTubeUrl, normalize_youtube_url
from app.settings import get_settings


router = APIRouter()
settings = get_settings()


@router.get("/videos", response_model=list[VideoOut])
def list_videos(db: Session = Depends(get_db)) -> list[VideoOut]:
    videos = db.scalars(select(Video).order_by(Video.created_at.desc())).all()
    return [video_out(video) for video in videos]


@router.post("/videos", response_model=VideoOut, status_code=status.HTTP_201_CREATED)
def create_video(payload: VideoCreate, db: Session = Depends(get_db)) -> VideoOut:
    try:
        video_id, canonical_url = normalize_youtube_url(payload.youtube_url)
    except UnsupportedYouTubeUrl as error:
        raise api_error(422, "unsupported_youtube_url", str(error)) from error
    existing = db.scalar(select(Video).where(Video.youtube_video_id == video_id))
    if existing:
        raise api_error(409, "video_exists", "This YouTube video is already in the library.")
    video = Video(
        youtube_url=canonical_url,
        youtube_video_id=video_id,
        rights_confirmed=True,
        editorial_style=payload.editorial_style,
        clickbait_focus=payload.clickbait_focus,
        clip_prompt=payload.clip_prompt,
        rights_confirmed_at=datetime.now(UTC),
        status="pending",
    )
    db.add(video)
    db.flush()
    enqueue_job(db, "PROCESS_VIDEO", video_id=video.id)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise api_error(409, "video_exists", "This YouTube video is already in the library.") from error
    db.refresh(video)
    return video_out(video)


@router.get("/videos/{video_id}", response_model=VideoOut)
def get_video(video_id: str, db: Session = Depends(get_db)) -> VideoOut:
    video = db.get(Video, video_id)
    if not video:
        raise api_error(404, "video_not_found", "Video not found.")
    return video_out(video)


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: str, db: Session = Depends(get_db)) -> Response:
    guard_instagram_deletion(db, Clip.video_id == video_id)
    video = db.get(Video, video_id)
    if not video:
        raise api_error(404, "video_not_found", "Video not found.")
    clips = list(db.execute(select(Clip.id, Clip.file_path).where(Clip.video_id == video_id)))
    db.delete(video)
    db.commit()
    for clip_id, file_path in clips:
        if file_path:
            Path(file_path).unlink(missing_ok=True)
        (settings.media_root / "clips" / f"{clip_id}.mp4").unlink(missing_ok=True)
        shutil.rmtree(settings.media_root / "temp" / f"render-{clip_id}", ignore_errors=True)
    (settings.media_root / "transcripts" / f"{video_id}.json").unlink(missing_ok=True)
    shutil.rmtree(settings.media_root / "cache" / video_id, ignore_errors=True)
    shutil.rmtree(settings.media_root / "temp" / f"transcribe-{video_id}", ignore_errors=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/videos/{video_id}/transcript", response_model=list[TranscriptSegmentOut])
def get_transcript(video_id: str, db: Session = Depends(get_db)) -> list[TranscriptSegmentOut]:
    if not db.get(Video, video_id):
        raise api_error(404, "video_not_found", "Video not found.")
    rows = list(db.scalars(select(TranscriptSegment).where(TranscriptSegment.video_id == video_id)))
    indices = {row.id: row.segment_index for row in rows}
    return [
        TranscriptSegmentOut(id=cue.id, segment_index=indices[cue.id], text=cue.text,
                             start_ms=cue.start_ms, end_ms=cue.end_ms)
        for cue in sentence_cues(rows)
    ]


@router.post("/videos/{video_id}/analyze", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def analyze_video(
    video_id: str, db: Session = Depends(get_db), clickbait_focus: bool | None = None,
    editorial_style: EditorialStyle | None = None,
    clip_prompt: ClipPrompt | None = Body(default=None, embed=True),
) -> Job:
    video = db.get(Video, video_id)
    if not video:
        raise api_error(404, "video_not_found", "Video not found.")
    has_transcript = db.scalar(
        select(TranscriptSegment.id).where(TranscriptSegment.video_id == video_id).limit(1)
    )
    if not has_transcript:
        raise api_error(409, "transcript_not_ready", "The transcript is not ready yet.")
    focus = video.clickbait_focus if clickbait_focus is None else clickbait_focus
    style = editorial_style or video.editorial_style
    # Omitting the prompt reuses it. Sending an empty string clears it.
    prompt = video.clip_prompt if clip_prompt is None else clip_prompt
    if focus != video.clickbait_focus or style != video.editorial_style or prompt != video.clip_prompt:
        active = db.scalar(select(Job.id).where(
            Job.video_id == video_id, Job.job_type == "ANALYZE_VIDEO", Job.status.in_(ACTIVE_JOB_STATUSES)
        ).limit(1))
        if active:
            raise api_error(409, "analysis_active", "Wait for the current analysis to finish before changing settings.")
        video.clip_prompt = prompt
        video.clickbait_focus = focus
        video.editorial_style = style
    video.status = "analyzing"
    video.error_message = None
    job = enqueue_job(db, "ANALYZE_VIDEO", video_id=video_id)
    db.commit()
    db.refresh(job)
    return job


@router.get("/videos/{video_id}/candidates", response_model=list[CandidateOut])
def list_candidates(video_id: str, db: Session = Depends(get_db)) -> list[ClipCandidate]:
    if not db.get(Video, video_id):
        raise api_error(404, "video_not_found", "Video not found.")
    return list(
        db.scalars(
            select(ClipCandidate)
            .where(ClipCandidate.video_id == video_id)
            .order_by(ClipCandidate.editorial_score.desc(), ClipCandidate.start_ms)
        )
    )


@router.post(
    "/videos/{video_id}/candidates",
    response_model=CandidateOut,
    status_code=status.HTTP_201_CREATED,
)
def create_candidate(
    video_id: str, payload: CandidateCreate, db: Session = Depends(get_db)
) -> ClipCandidate:
    video = db.get(Video, video_id)
    if not video:
        raise api_error(404, "video_not_found", "Video not found.")
    validate_clip_range(payload.start_ms, payload.end_ms, video, settings)
    candidate = ClipCandidate(
        video_id=video_id,
        start_ms=payload.start_ms,
        end_ms=payload.end_ms,
        title=payload.title,
        summary=payload.summary,
        suggested_caption=payload.suggested_caption,
        reason=payload.reason or "Manually selected from the source transcript.",
        editorial_score=0,
        source="manual",
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate
