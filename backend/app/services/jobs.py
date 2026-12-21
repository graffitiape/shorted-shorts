from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, and_, select, update
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Job
from app.models.entities import utc_now


ACTIVE_JOB_STATUSES = ("queued", "running")


def enqueue_job(
    db: Session,
    job_type: str,
    *,
    video_id: str | None = None,
    clip_id: str | None = None,
) -> Job:
    filters = [Job.job_type == job_type, Job.status.in_(ACTIVE_JOB_STATUSES)]
    filters.append(Job.video_id == video_id if video_id else Job.video_id.is_(None))
    filters.append(Job.clip_id == clip_id if clip_id else Job.clip_id.is_(None))
    existing = db.scalar(select(Job).where(and_(*filters)).order_by(Job.created_at))
    if existing:
        return existing
    job = Job(job_type=job_type, video_id=video_id, clip_id=clip_id)
    db.add(job)
    db.flush()
    return job


def claim_next_job(db: Session) -> Job | None:
    candidate: Select[tuple[str]] = (
        select(Job.id).where(Job.status == "queued").order_by(Job.created_at).limit(1)
    )
    now = utc_now()
    job_id = db.scalar(candidate)
    if not job_id:
        return None
    claimed_id = db.scalar(
        update(Job)
        .where(Job.id == job_id, Job.status == "queued")
        .values(
            status="running",
            started_at=now,
            heartbeat_at=now,
            attempt_count=Job.attempt_count + 1,
            current_step="Starting",
        )
        .returning(Job.id)
    )
    if not claimed_id:
        db.rollback()
        return None
    db.commit()
    return db.get(Job, claimed_id)


def recover_stale_jobs(db: Session, stale_after_seconds: int) -> int:
    threshold = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    result = db.execute(
        update(Job)
        .where(
            Job.status == "running",
            (Job.heartbeat_at.is_(None)) | (Job.heartbeat_at < threshold),
        )
        .values(
            status="queued",
            progress_percent=0,
            current_step="Recovered after interrupted worker",
            started_at=None,
            heartbeat_at=None,
            error_message=None,
        )
    )
    db.commit()
    return result.rowcount


def update_job(
    job_id: str,
    *,
    progress_percent: int | None = None,
    current_step: str | None = None,
) -> None:
    values: dict = {"heartbeat_at": utc_now()}
    if progress_percent is not None:
        values["progress_percent"] = max(0, min(progress_percent, 100))
    if current_step is not None:
        values["current_step"] = current_step
    with SessionLocal() as db:
        db.execute(update(Job).where(Job.id == job_id).values(**values))
        db.commit()


class JobHeartbeat:
    def __init__(self, job_id: str, interval_seconds: float = 10) -> None:
        self.job_id = job_id
        self.interval_seconds = interval_seconds
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self.stop_event.wait(self.interval_seconds):
            update_job(self.job_id)

    def __enter__(self) -> "JobHeartbeat":
        self.thread.start()
        return self

    def __exit__(self, *_args) -> None:
        self.stop_event.set()
        self.thread.join(timeout=2)

