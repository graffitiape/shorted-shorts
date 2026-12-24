from __future__ import annotations

import asyncio
import json
import logging
import shutil
import signal
import time
from pathlib import Path

from sqlalchemy import delete, select

from app.ai import get_ai_provider
from app.ai.base import TranscriptInput
from app.db.session import SessionLocal
from app.editorial import EditorialStyle
from app.models import BrandSettings, Clip, ClipCandidate, InstagramDraft, Job, TranscriptSegment, Video
from app.models.entities import utc_now
from app.services.clip_posts import backfill_clip_posts, ensure_clip_post
from app.services.instagram import InstagramError
from app.services.instagram_publish import PUBLISH_JOB, publish_reel, record_failure
from app.services.jobs import JobHeartbeat, claim_next_job, enqueue_job, recover_stale_jobs, update_job
from app.services.logging import configure_logging
from app.services.rendering import cleanup_expired_sources, render_clip
from app.services.storage import ensure_storage
from app.services.subtitles import sentence_cues
from app.services.transcription import (
    NormalizedSegment,
    retrieve_youtube_captions,
    save_transcript,
    transcribe_with_whisper,
)
from app.services.youtube import fetch_metadata
from app.settings import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()


class Worker:
    def __init__(self) -> None:
        self.stopping = False
        self.last_cache_cleanup = 0.0

    def stop(self, *_args) -> None:
        self.stopping = True

    async def process_video(self, job: Job) -> None:
        if not job.video_id:
            raise RuntimeError("PROCESS_VIDEO job is missing video_id")
        with SessionLocal() as db:
            video = db.get(Video, job.video_id)
            if not video:
                raise RuntimeError("Video no longer exists")
            video.status = "fetching_metadata"
            video.error_message = None
            url = video.youtube_url
            db.commit()

        update_job(job.id, progress_percent=8, current_step="Retrieving YouTube metadata")
        metadata = await fetch_metadata(url, settings.max_video_duration_minutes)
        with SessionLocal() as db:
            video = db.get(Video, job.video_id)
            if not video:
                raise RuntimeError("Video no longer exists")
            video.title = metadata.title
            video.channel_name = metadata.channel_name
            video.thumbnail_url = metadata.thumbnail_url
            video.duration_seconds = metadata.duration_seconds
            video.status = "retrieving_transcript"
            db.commit()

        update_job(job.id, progress_percent=25, current_step="Looking for YouTube captions")
        captions = await retrieve_youtube_captions(metadata)
        source: str
        segments: list[NormalizedSegment]
        if captions:
            source, segments = captions
        else:
            with SessionLocal() as db:
                video = db.get(Video, job.video_id)
                if video:
                    video.status = "transcribing"
                    db.commit()
            update_job(
                job.id,
                progress_percent=40,
                current_step="No captions found; transcribing locally with Whisper",
            )
            temporary = settings.media_root / "temp" / f"transcribe-{job.video_id}"
            try:
                segments = await transcribe_with_whisper(url, temporary, settings.whisper_model)
            finally:
                shutil.rmtree(temporary, ignore_errors=True)
            source = "whisper"

        if not segments:
            raise RuntimeError("Transcription produced no readable segments.")
        update_job(job.id, progress_percent=76, current_step="Saving timestamped transcript")
        transcript_path = settings.media_root / "transcripts" / f"{job.video_id}.json"
        save_transcript(transcript_path, segments)
        with SessionLocal() as db:
            video = db.get(Video, job.video_id)
            if not video:
                transcript_path.unlink(missing_ok=True)
                return
            db.execute(delete(TranscriptSegment).where(TranscriptSegment.video_id == job.video_id))
            db.add_all(
                [
                    TranscriptSegment(
                        video_id=job.video_id,
                        segment_index=item.segment_index,
                        start_ms=item.start_ms,
                        end_ms=item.end_ms,
                        text=item.text,
                    )
                    for item in segments
                ]
            )
            video.transcript_source = source
            video.status = "analyzing"
            enqueue_job(db, "ANALYZE_VIDEO", video_id=job.video_id)
            try:
                db.commit()
            except Exception:
                db.rollback()
                transcript_path.unlink(missing_ok=True)
                raise
        update_job(job.id, progress_percent=100, current_step="Transcript ready; analysis queued")

    async def analyze_video(self, job: Job) -> None:
        if not job.video_id:
            raise RuntimeError("ANALYZE_VIDEO job is missing video_id")
        with SessionLocal() as db:
            video = db.get(Video, job.video_id)
            if not video:
                raise RuntimeError("Video no longer exists")
            title = video.title or "Untitled video"
            duration = video.duration_seconds or 0
            editorial_style = EditorialStyle(video.editorial_style)
            clickbait_focus = video.clickbait_focus
            clip_prompt = video.clip_prompt
            transcript = list(
                db.scalars(
                    select(TranscriptSegment)
                    .where(TranscriptSegment.video_id == job.video_id)
                    .order_by(TranscriptSegment.segment_index)
                )
            )
        segments = [
            TranscriptInput(start_ms=item.start_ms, end_ms=item.end_ms, text=item.text)
            for item in sentence_cues(transcript)
        ]
        provider = get_ai_provider(settings)
        update_job(job.id, progress_percent=15, current_step="Analyzing the transcript")
        analysis = await provider.analyze_transcript(
            title, duration, segments, clickbait_focus=clickbait_focus,
            editorial_style=editorial_style, clip_prompt=clip_prompt,
        )
        update_job(job.id, progress_percent=78, current_step="Saving suggested clips")
        with SessionLocal() as db:
            db.execute(
                delete(ClipCandidate).where(
                    ClipCandidate.video_id == job.video_id, ClipCandidate.source == "ai"
                )
            )
            db.add_all(
                [
                    ClipCandidate(
                        video_id=job.video_id,
                        start_ms=round(candidate.start_seconds * 1000),
                        end_ms=round(candidate.end_seconds * 1000),
                        title=candidate.title,
                        summary=candidate.summary,
                        suggested_caption=candidate.suggested_caption,
                        reason=candidate.reason,
                        editorial_score=candidate.editorial_score,
                        source="ai",
                    )
                    for candidate in analysis.candidates
                ]
            )
            video = db.get(Video, job.video_id)
            if video:
                video.status = "ready"
                video.error_message = None
            db.commit()

        try:
            update_job(job.id, progress_percent=86, current_step="Summarizing video for the library")
            summary = await provider.summarize_video(title, segments)
            with SessionLocal() as db:
                video = db.get(Video, job.video_id)
                if video:
                    video.summary = summary.summary
                    video.topics_json = json.dumps(summary.topics, ensure_ascii=False)
                    db.commit()
        except Exception:
            logger.warning(
                "Video summary failed after clip analysis succeeded",
                extra={"job_id": job.id, "video_id": job.video_id, "stage": "summarize"},
                exc_info=True,
            )
        update_job(job.id, progress_percent=100, current_step="Suggested clips ready")

    async def render_clip_job(self, job: Job) -> None:
        if not job.clip_id:
            raise RuntimeError("RENDER_CLIP job is missing clip_id")
        with SessionLocal() as db:
            clip = db.get(Clip, job.clip_id)
            if not clip:
                raise RuntimeError("Clip no longer exists")
            clip.status = "rendering"
            clip.error_message = None
            video = db.get(Video, clip.video_id)
            transcript = list(
                db.scalars(
                    select(TranscriptSegment)
                    .where(TranscriptSegment.video_id == clip.video_id)
                    .order_by(TranscriptSegment.segment_index)
                )
            )
            brand = db.get(BrandSettings, "default") or BrandSettings(id="default")
            db.commit()
            db.expunge(clip)
            if video:
                db.expunge(video)
            db.expunge(brand)
            for segment in transcript:
                db.expunge(segment)
        if not video:
            raise RuntimeError("Source video no longer exists")
        update_job(job.id, progress_percent=12, current_step="Preparing source video")
        output = await render_clip(clip, video, transcript, brand, settings)
        update_job(job.id, progress_percent=92, current_step="Finalizing MP4")
        with SessionLocal() as db:
            stored = db.get(Clip, job.clip_id)
            if stored:
                stored.status = "ready"
                stored.file_path = str(output.resolve())
                stored.file_size_bytes = output.stat().st_size
                stored.error_message = None
                db.commit()
            else:
                output.unlink(missing_ok=True)
                shutil.rmtree(settings.media_root / "cache" / clip.video_id, ignore_errors=True)
        if stored:
            await asyncio.to_thread(ensure_clip_post, job.clip_id)
        if not settings.source_video_cache_enabled:
            cleanup_expired_sources(settings)
        update_job(job.id, progress_percent=100, current_step="Clip ready")

    async def execute(self, job: Job) -> None:
        if job.job_type == "PROCESS_VIDEO":
            await self.process_video(job)
        elif job.job_type == "ANALYZE_VIDEO":
            await self.analyze_video(job)
        elif job.job_type == "RENDER_CLIP":
            await self.render_clip_job(job)
        elif job.job_type == PUBLISH_JOB:
            await asyncio.to_thread(publish_reel, job)
        else:
            raise RuntimeError(f"Unsupported job type: {job.job_type}")

    def finish_job(self, job_id: str) -> None:
        with SessionLocal() as db:
            stored = db.get(Job, job_id)
            if stored:
                stored.status = "succeeded"
                stored.progress_percent = 100
                stored.finished_at = utc_now()
                stored.heartbeat_at = utc_now()
                db.commit()

    def fail_job(self, job: Job, error: Exception) -> None:
        safe_message = str(error)[:1000] or error.__class__.__name__
        if job.job_type == PUBLISH_JOB and not isinstance(error, InstagramError):
            safe_message = "Instagram publishing stopped unexpectedly. Check the draft status."
        with SessionLocal() as db:
            stored = db.get(Job, job.id)
            if stored:
                stored.status = "failed"
                stored.error_message = safe_message
                stored.current_step = "Failed"
                stored.finished_at = utc_now()
                stored.heartbeat_at = utc_now()
            if job.job_type == PUBLISH_JOB:
                record_failure(db.get(InstagramDraft, job.clip_id), safe_message)
            elif job.job_type == "PROCESS_VIDEO" and job.video_id:
                video = db.get(Video, job.video_id)
                if video:
                    video.status = "failed"
                    video.error_message = safe_message
            elif job.job_type == "ANALYZE_VIDEO" and job.video_id:
                video = db.get(Video, job.video_id)
                if video:
                    video.status = "ready"
                    video.error_message = (
                        "AI analysis failed. You can still create clips manually."
                    )
            elif job.job_type == "RENDER_CLIP" and job.clip_id:
                clip = db.get(Clip, job.clip_id)
                if clip:
                    clip.status = "failed"
                    clip.error_message = "Video rendering failed. Your candidate and transcript were preserved."
            db.commit()
        logger.error(
            "Background job failed",
            extra={
                "job_id": job.id,
                "video_id": job.video_id,
                "clip_id": job.clip_id,
                "stage": job.job_type,
            },
            exc_info=None if job.job_type == PUBLISH_JOB else (type(error), error, error.__traceback__),
        )

    async def run_forever(self) -> None:
        ensure_storage(settings)
        configure_logging(settings)
        with SessionLocal() as db:
            recovered = recover_stale_jobs(db, settings.job_stale_after_seconds)
        if recovered:
            logger.info("Recovered stale jobs", extra={"count": recovered})
        cleanup_expired_sources(settings)
        await asyncio.to_thread(backfill_clip_posts)
        self.last_cache_cleanup = time.monotonic()
        # A quick restart can initially leave jobs with a recent heartbeat but no worker.
        next_recovery = time.monotonic() + settings.job_stale_after_seconds
        while not self.stopping:
            if time.monotonic() >= next_recovery:
                with SessionLocal() as db:
                    recover_stale_jobs(db, settings.job_stale_after_seconds)
                next_recovery = time.monotonic() + settings.job_stale_after_seconds
            if time.monotonic() - self.last_cache_cleanup >= 3600:
                cleanup_expired_sources(settings)
                self.last_cache_cleanup = time.monotonic()
            with SessionLocal() as db:
                job = claim_next_job(db)
            if not job:
                await asyncio.sleep(settings.worker_poll_interval_seconds)
                continue
            try:
                with JobHeartbeat(job.id):
                    await self.execute(job)
                self.finish_job(job.id)
            except Exception as error:
                self.fail_job(job, error)


async def main() -> None:
    worker = Worker()
    loop = asyncio.get_running_loop()
    for signal_name in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_name, worker.stop)
    await worker.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
