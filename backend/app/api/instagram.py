from __future__ import annotations

import re
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.utils import api_error, video_out
from app.db.session import get_db
from app.models import Clip, InstagramDraft, Job
from app.services.instagram import (
    Instagram, InstagramError, LoginMethod, credential_path, load_connection, save_connection,
)
from app.services.instagram_publish import (
    EDITABLE, PUBLISH_JOB, clip_file, reconcile, validate_caption,
)
from app.services.jobs import ACTIVE_JOB_STATUSES, enqueue_job


def local_request(request: Request) -> None:
    # A custom header requires a CORS preflight from another origin. Never allow public clients.
    if not request.client or request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise api_error(403, "local_only", "Instagram actions require a local connection.")
    if request.method != "GET" and request.headers.get("X-Media-Hub") != "instagram":
        raise api_error(403, "invalid_request", "Open Instagram settings in Media Hub.")


router = APIRouter(prefix="/instagram", dependencies=[Depends(local_request)])


class Login(BaseModel):
    token: SecretStr = Field(min_length=1, max_length=4096)
    method: LoginMethod = "page"
    username: str = Field(default="", max_length=64)


class Revision(BaseModel):
    revision: str


class Edit(Revision):
    caption: str = Field(max_length=2200)


class Publish(Revision):
    account_id: str
    confirm: Literal["publish"]


class DraftOut(BaseModel):
    clip_id: str
    revision: str
    title: str
    caption: str
    status: str
    username: str | None
    media_id: str | None
    error_message: str | None
    step: str | None = None


def serialize(draft: InstagramDraft, step: str | None = None) -> DraftOut:
    return DraftOut(title=draft.clip.title, clip_id=draft.clip_id, revision=draft.revision,
                    caption=draft.caption, status=draft.status, username=draft.username,
                    media_id=draft.media_id, error_message=draft.error_message, step=step)


def ensure_idle(db: Session, clip_id: str | None = None) -> None:
    query = select(Job.id).where(Job.job_type == PUBLISH_JOB, Job.status.in_(ACTIVE_JOB_STATUSES))
    if db.scalar(query.where(Job.clip_id == clip_id) if clip_id else query):
        raise api_error(409, "publishing", "Wait for Instagram publishing to finish.")


@router.get("/account")
def get_account() -> dict:
    connection = load_connection()
    if not connection:
        return {"account_id": None, "username": None}
    return {"account_id": connection.account_id, "username": connection.username, "method": connection.method}


@router.post("/account")
def connect(payload: Login, db: Session = Depends(get_db)) -> dict:
    token = payload.token.get_secret_value().strip()
    if not token.isascii() or not token.isprintable() or not token or " " in token:
        raise api_error(422, "invalid_token", "Enter a Meta access token.")
    try:
        with httpx.Client(timeout=15) as client:
            connection = Instagram(client, token).identify(payload.method, payload.username)
    except InstagramError as error:
        raise api_error(422, "connection_failed", str(error)) from None
    db.execute(text("BEGIN IMMEDIATE"))
    ensure_idle(db)
    save_connection(connection)
    db.commit()
    return get_account()


@router.delete("/account", status_code=204)
def disconnect(db: Session = Depends(get_db)) -> Response:
    db.execute(text("BEGIN IMMEDIATE"))
    ensure_idle(db)
    credential_path().unlink(missing_ok=True)
    db.commit()
    return Response(status_code=204)


@router.get("/drafts")
def list_drafts(db: Session = Depends(get_db)) -> list[DraftOut]:
    steps = dict(db.execute(select(Job.clip_id, Job.current_step).where(
        Job.job_type == PUBLISH_JOB, Job.status.in_(ACTIVE_JOB_STATUSES),
    )).all())
    drafts = db.scalars(select(InstagramDraft).order_by(InstagramDraft.updated_at.desc()))
    return [serialize(draft, steps.get(draft.clip_id)) for draft in drafts]


def initial_caption(clip: Clip) -> str:
    caption = clip.caption.strip() or clip.title.strip()
    if re.search(r"#\w", caption):
        return caption
    tags = []
    for topic in video_out(clip.video).topics or [clip.title]:
        word = "".join(re.findall(r"\w+", topic))
        if 2 <= len(word) <= 35 and not word.isnumeric() and word.casefold() not in tags:
            tags.append(word.casefold())
        if len(tags) == 3:
            break
    suffix = " ".join(f"#{tag}" for tag in tags)
    return f"{caption}\n\n{suffix}" if suffix and len(caption) + len(suffix) <= 2198 else caption


@router.post("/drafts/{clip_id}")
def create_draft(clip_id: str, db: Session = Depends(get_db)) -> DraftOut:
    db.execute(text("BEGIN IMMEDIATE"))
    existing = db.get(InstagramDraft, clip_id)
    if existing:
        return serialize(existing)
    clip = db.get(Clip, clip_id)
    if not clip:
        raise api_error(404, "missing_clip", "Clip not found.")
    try:
        clip_file(clip)
    except InstagramError as error:
        raise api_error(409, "clip_unavailable", str(error)) from None
    draft = InstagramDraft(clip=clip, caption=initial_caption(clip))
    db.add(draft)
    db.commit()
    return serialize(draft)


def current(db: Session, clip_id: str, revision: str, allowed=EDITABLE) -> InstagramDraft:
    # Serialise revision check + mutation with other edits, deletes and publish requests.
    db.execute(text("BEGIN IMMEDIATE"))
    ensure_idle(db, clip_id)
    draft = db.get(InstagramDraft, clip_id)
    if not draft or draft.revision != revision or draft.status not in allowed:
        raise api_error(409, "draft_changed", "Draft changed or is locked. Reload before continuing.")
    return draft


@router.patch("/drafts/{clip_id}")
def edit(clip_id: str, payload: Edit, db: Session = Depends(get_db)) -> DraftOut:
    draft = current(db, clip_id, payload.revision)
    draft.caption = payload.caption
    draft.status, draft.error_message = "draft", None
    db.commit()
    return serialize(draft)


@router.delete("/drafts/{clip_id}", status_code=204)
def discard(clip_id: str, payload: Revision, db: Session = Depends(get_db)) -> Response:
    db.delete(current(db, clip_id, payload.revision))
    db.commit()
    return Response(status_code=204)


@router.post("/drafts/{clip_id}/publish", status_code=202)
def publish(clip_id: str, payload: Publish, db: Session = Depends(get_db)) -> DraftOut:
    draft = current(db, clip_id, payload.revision)
    account = load_connection()
    if not account or account.account_id != payload.account_id:
        raise api_error(409, "account_changed", "Check the Instagram account in Settings before publishing.")
    try:
        clip_file(draft.clip)
        validate_caption(draft.caption)
    except InstagramError as error:
        raise api_error(422, "invalid_reel", str(error)) from None
    if not 3000 <= draft.clip.duration_ms <= 900000:
        raise api_error(422, "duration", "Choose a clip between 3 seconds and 15 minutes.")
    draft.account_id, draft.username = account.account_id, account.username
    draft.status, draft.error_message, draft.container_id = "queued", None, None
    job = enqueue_job(db, PUBLISH_JOB, clip_id=clip_id)
    db.commit()
    return serialize(draft, job.current_step)


@router.post("/drafts/{clip_id}/check")
def check(clip_id: str, payload: Revision, db: Session = Depends(get_db)) -> DraftOut:
    draft = current(db, clip_id, payload.revision, ("unknown",))
    account = load_connection()
    if not account or account.account_id != draft.account_id:
        raise api_error(409, "account_changed", f"Reconnect @{draft.username} to check this Reel.")
    # Check outside the write transaction, then verify the same revision still exists.
    db.expunge(draft)
    db.commit()
    try:
        with httpx.Client(timeout=15) as client:
            reconcile(draft, Instagram(client, account.token))
    except InstagramError as error:
        raise api_error(502, "status_unavailable", str(error)) from None
    stored = current(db, clip_id, payload.revision, ("unknown",))
    stored.status, stored.error_message = draft.status, draft.error_message
    db.commit()
    return serialize(stored)
