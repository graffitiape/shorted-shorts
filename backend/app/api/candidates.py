import asyncio
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.utils import api_error, validate_clip_range
from app.db.session import SessionLocal, get_db
from app.models import BrandSettings, Clip, ClipCandidate, TranscriptSegment, Video
from app.schemas.api import CandidateOut, CandidateUpdate, RenderQueued, RenderRequest
from app.services.jobs import enqueue_job
from app.services.rendering import RenderingError, render_clip
from app.services.youtube import YouTubeError
from app.settings import get_settings


router = APIRouter()
settings = get_settings()
logger = logging.getLogger(__name__)
preview_lock = asyncio.Lock()


@router.patch("/candidates/{candidate_id}", response_model=CandidateOut)
def update_candidate(
    candidate_id: str, payload: CandidateUpdate, db: Session = Depends(get_db)
) -> ClipCandidate:
    candidate = db.get(ClipCandidate, candidate_id)
    if not candidate:
        raise api_error(404, "candidate_not_found", "Clip candidate not found.")
    values = payload.model_dump(exclude_unset=True, exclude_none=True)
    start_ms = values.get("start_ms", candidate.start_ms)
    end_ms = values.get("end_ms", candidate.end_ms)
    video = db.get(Video, candidate.video_id)
    if not video:
        raise api_error(404, "video_not_found", "Source video not found.")
    validate_clip_range(start_ms, end_ms, video, settings)
    for key, value in values.items():
        setattr(candidate, key, value)
    db.commit()
    db.refresh(candidate)
    return candidate


@router.delete("/candidates/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate(candidate_id: str, db: Session = Depends(get_db)) -> Response:
    candidate = db.get(ClipCandidate, candidate_id)
    if not candidate:
        raise api_error(404, "candidate_not_found", "Clip candidate not found.")
    db.delete(candidate)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def prepare_clip(candidate_id: str, payload: RenderRequest, db: Session) -> tuple[Clip, ClipCandidate, Video]:
    candidate = db.get(ClipCandidate, candidate_id)
    if not candidate:
        raise api_error(404, "candidate_not_found", "Clip candidate not found.")
    video = db.get(Video, candidate.video_id)
    if not video:
        raise api_error(404, "video_not_found", "Source video not found.")
    start_ms = payload.start_ms if payload.start_ms is not None else candidate.start_ms
    end_ms = payload.end_ms if payload.end_ms is not None else candidate.end_ms
    validate_clip_range(start_ms, end_ms, video, settings)
    edits = {edit.segment_id: edit.text for edit in payload.subtitle_edits}
    if len(edits) != len(payload.subtitle_edits):
        raise api_error(422, "duplicate_subtitle_edit", "Each subtitle line can be edited only once.")
    if edits:
        valid_ids = set(db.scalars(select(TranscriptSegment.id).where(
            TranscriptSegment.video_id == video.id,
            TranscriptSegment.id.in_(edits),
            TranscriptSegment.end_ms > start_ms,
            TranscriptSegment.start_ms < end_ms,
        )))
        if valid_ids != set(edits):
            raise api_error(422, "invalid_subtitle_edit", "Subtitle edits must belong to this video's selected range.")

    clip = Clip(
        video_id=video.id,
        candidate_id=candidate.id,
        start_ms=start_ms,
        end_ms=end_ms,
        duration_ms=end_ms - start_ms,
        title=payload.title or candidate.title,
        caption=payload.caption if payload.caption is not None else candidate.suggested_caption,
        framing_mode=payload.framing_mode,
        logo_enabled=payload.logo_enabled,
        subtitle_enabled=payload.subtitle_enabled,
        subtitle_edits_json=json.dumps(edits, ensure_ascii=False),
        status="queued",
    )
    return clip, candidate, video


def preview_inputs(
    candidate_id: str, payload: RenderRequest
) -> tuple[Clip, Video, list[TranscriptSegment], BrandSettings]:
    with SessionLocal() as db:
        clip, _, video = prepare_clip(candidate_id, payload, db)
        transcript = []
        if clip.subtitle_enabled:
            transcript = list(db.scalars(
                select(TranscriptSegment)
                .where(
                    TranscriptSegment.video_id == video.id,
                    TranscriptSegment.end_ms > clip.start_ms,
                    TranscriptSegment.start_ms < clip.end_ms,
                )
                .order_by(TranscriptSegment.segment_index)
            ))
        brand = db.get(BrandSettings, "default") or BrandSettings(
            id="default", subtitle_font_size=56, subtitle_position="bottom"
        )
        return clip, video, transcript, brand


@router.post(
    "/candidates/{candidate_id}/preview",
    responses={200: {"content": {"video/mp4": {}}}},
    response_class=Response,
)
async def preview_cut(candidate_id: str, payload: RenderRequest, request: Request) -> Response:
    # Keep previews from competing for download and encoding resources.
    async with preview_lock:
        if await request.is_disconnected():
            return Response(status_code=204)
        clip, video, transcript, brand = await asyncio.to_thread(preview_inputs, candidate_id, payload)
        try:
            with TemporaryDirectory(prefix="preview-", dir=settings.media_root / "temp") as directory:
                output = await render_clip(
                    clip, video, transcript, brand, settings, preview_directory=Path(directory)
                )
                contents = await asyncio.to_thread(output.read_bytes)
        except YouTubeError as error:
            raise api_error(502, "preview_source_unavailable", str(error)) from error
        except (RenderingError, OSError) as error:
            logger.warning("Clip preview could not be prepared", exc_info=True, extra={"video_id": video.id})
            raise api_error(503, "preview_unavailable", "The video preview could not be prepared. Check FFmpeg and try again.") from error
    return Response(contents, media_type="video/mp4", headers={"Cache-Control": "no-store"})


@router.post(
    "/candidates/{candidate_id}/render",
    response_model=RenderQueued,
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_render(
    candidate_id: str, payload: RenderRequest, db: Session = Depends(get_db)
) -> RenderQueued:
    clip, candidate, _ = prepare_clip(candidate_id, payload, db)
    # Save the final range and queue its corrections in the same transaction.
    candidate.start_ms = clip.start_ms
    candidate.end_ms = clip.end_ms
    if payload.title is not None:
        candidate.title = payload.title
    if payload.caption is not None:
        candidate.suggested_caption = payload.caption
    db.add(clip)
    db.flush()
    job = enqueue_job(db, "RENDER_CLIP", video_id=clip.video_id, clip_id=clip.id)
    db.commit()
    db.refresh(clip)
    db.refresh(job)
    return RenderQueued(clip=clip, job=job)
