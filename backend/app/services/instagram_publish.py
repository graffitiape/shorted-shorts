from __future__ import annotations

import re
import subprocess
import tempfile
import time
from pathlib import Path

import httpx
from sqlalchemy import update

from app.db.session import SessionLocal
from app.models import Clip, InstagramDraft, Job
from app.services.instagram import Instagram, InstagramError, load_connection
from app.services.jobs import update_job
from app.settings import get_settings

EDITABLE = ("draft", "failed")
ACTIVE = ("queued", "submitting")
PUBLISH_JOB = "PUBLISH_INSTAGRAM"
UNCERTAIN = "Meta may have published this Reel. Check its status before taking any further action."


def clip_file(clip: Clip) -> Path:
    path = Path(clip.file_path or "")
    expected = get_settings().media_root.resolve() / "clips" / f"{clip.id}.mp4"
    if (clip.status != "ready" or not path.is_file() or path.resolve() != expected
            or not path.stat().st_size):
        raise InstagramError("A finished, local MP4 is required.")
    if not clip.video.rights_confirmed:
        raise InstagramError("Publishing rights have not been confirmed.")
    return path


def validate_caption(caption: str) -> None:
    if len(caption) > 2200:
        raise InstagramError("Shorten the caption to 2,200 characters.")
    if len(re.findall(r"(?<!\w)#\w+", caption)) > 30 or len(re.findall(r"(?<!\w)@[\w.]+", caption)) > 20:
        raise InstagramError("Use at most 30 hashtags and 20 mentions.")


def prepare_video(source: Path, target: Path) -> None:
    # Preserve the H.264 frames and the original export. Older renders have 160 kbps audio.
    try:
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-use_editlist", "0", "-movflags", "+faststart", str(target),
        ], check=True, timeout=180, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        raise InstagramError("FFmpeg could not prepare the clip. Check the MP4 and available disk space.") from None
    if target.stat().st_size > 300_000_000:
        raise InstagramError("The prepared Reel exceeds 300 MB. Render a shorter clip.")


def wait_until_ready(api: Instagram, container: str) -> None:
    for attempt in range(6):
        if attempt:
            time.sleep(60)
        status = api.status(container)
        if status == "FINISHED":
            return
        if status != "IN_PROGRESS":
            raise InstagramError("Instagram could not process the Reel. Check the video format.")
    raise InstagramError("Instagram processing timed out before publishing. Try again later.")


def reconcile(draft: InstagramDraft, api: Instagram) -> None:
    """An interrupted publish must only be queried, never automatically replayed."""
    status = api.status(draft.container_id)
    if status == "PUBLISHED":
        draft.status, draft.error_message = "published", None
    elif status in ("ERROR", "EXPIRED"):
        draft.status, draft.error_message = "failed", "Meta reports the Reel failed or expired. You can retry."
    else:
        draft.status, draft.error_message = "unknown", UNCERTAIN


def publish_reel(job: Job) -> None:
    with SessionLocal() as db, httpx.Client(timeout=30) as client:
        draft = db.get(InstagramDraft, job.clip_id)
        if not draft or draft.status not in ACTIVE:
            return
        connection = load_connection()
        if not connection or connection.account_id != draft.account_id:
            raise InstagramError("Reconnect the selected Instagram account in Settings.")
        api = Instagram(client, connection.token)
        if draft.status == "submitting":
            reconcile(draft, api)
            db.commit()
            return
        if job.attempt_count > 1:
            raise InstagramError("Publishing was interrupted before submission. Review and try again.")
        update_job(job.id, progress_percent=10, current_step="Checking Instagram account")
        if api.identify(connection.method, connection.username) != connection:
            raise InstagramError("The Instagram account changed. Reconnect in Settings.")
        revision = draft.revision
        source = clip_file(draft.clip)
        validate_caption(draft.caption)
        db.commit()
        with tempfile.TemporaryDirectory(prefix="media-hub-reel-") as directory:
            video = Path(directory) / "reel.mp4"
            update_job(job.id, progress_percent=20, current_step="Preparing Reel")
            prepare_video(source, video)
            update_job(job.id, progress_percent=35, current_step="Uploading Reel to Meta")
            container = api.upload(connection.account_id, draft.caption, video)
        update_job(job.id, progress_percent=65, current_step="Waiting for Instagram processing")
        wait_until_ready(api, container)

        # Persist the point of no return before sending the single public publish request.
        claimed = db.execute(
            update(InstagramDraft).where(
                InstagramDraft.clip_id == job.clip_id, InstagramDraft.status == "queued",
                InstagramDraft.revision == revision,
            ).values(status="submitting", container_id=container)
        )
        if not claimed.rowcount:
            return
        db.commit()
        draft.media_id = api.publish(connection.account_id, container)
        draft.status = "published"
        db.commit()
        update_job(job.id, progress_percent=100, current_step="Reel published")


def record_failure(draft: InstagramDraft | None, message: str) -> None:
    if draft and draft.status == "submitting":
        draft.status, draft.error_message = "unknown", UNCERTAIN
    elif draft and draft.status == "queued":
        draft.status, draft.error_message = "failed", message
