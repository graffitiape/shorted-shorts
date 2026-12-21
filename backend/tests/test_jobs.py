from datetime import UTC, datetime, timedelta

from app.models import Job, Video
from app.services.jobs import claim_next_job, enqueue_job, recover_stale_jobs


def make_video(db) -> Video:
    video = Video(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        rights_confirmed=True,
    )
    db.add(video)
    db.commit()
    return video


def test_duplicate_active_jobs_are_reused(db) -> None:
    video = make_video(db)
    first = enqueue_job(db, "PROCESS_VIDEO", video_id=video.id)
    db.commit()
    second = enqueue_job(db, "PROCESS_VIDEO", video_id=video.id)
    assert first.id == second.id


def test_only_one_worker_claims_a_job(db) -> None:
    video = make_video(db)
    enqueue_job(db, "PROCESS_VIDEO", video_id=video.id)
    db.commit()
    first = claim_next_job(db)
    second = claim_next_job(db)
    assert first is not None
    assert first.status == "running"
    assert second is None


def test_stale_running_job_is_requeued(db) -> None:
    video = make_video(db)
    job = Job(
        job_type="PROCESS_VIDEO",
        video_id=video.id,
        status="running",
        heartbeat_at=datetime.now(UTC) - timedelta(minutes=10),
    )
    db.add(job)
    db.commit()
    assert recover_stale_jobs(db, stale_after_seconds=60) == 1
    db.refresh(job)
    assert job.status == "queued"

