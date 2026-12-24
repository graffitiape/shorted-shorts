from __future__ import annotations

import shutil

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.utils import api_error
from app.ai import get_ai_provider
from app.ai.claude_provider import claude_binary
from app.ai.factory import ProviderName, save_provider
from app.backup import create_backup
from app.db.session import get_db
from app.models import Clip, Job, Video
from app.schemas.api import (
    AIStatus,
    ActionResult,
    BackupResult,
    StorageStatus,
    SystemStatus,
)
from app.services.rendering import ffmpeg_available
from app.services.storage import (
    clear_temporary_cache,
    directory_size,
    is_writable,
    open_in_file_manager,
)
from app.settings import get_settings


router = APIRouter()
settings = get_settings()


@router.get("/system/status", response_model=SystemStatus)
def system_status(db: Session = Depends(get_db)) -> SystemStatus:
    videos = db.scalar(select(func.count()).select_from(Video)) or 0
    generated = db.scalar(select(func.count()).select_from(Clip).where(Clip.status == "ready")) or 0
    running = db.scalar(
        select(func.count()).select_from(Job).where(Job.status.in_(("queued", "running")))
    ) or 0
    return SystemStatus(
        host=settings.host,
        max_video_duration_minutes=settings.max_video_duration_minutes,
        ffmpeg_available=ffmpeg_available(),
        codex_available=shutil.which("codex") is not None,
        claude_available=claude_binary() is not None,
        database_writable=is_writable(settings.database_path.parent),
        media_writable=is_writable(settings.media_root),
        videos=videos,
        generated_clips=generated,
        running_jobs=running,
        disk_usage_bytes=directory_size(settings.media_root) + (
            settings.database_path.stat().st_size if settings.database_path.exists() else 0
        ),
    )


@router.get("/system/storage", response_model=StorageStatus)
def storage_status() -> StorageStatus:
    return StorageStatus(
        database_path=str(settings.database_path),
        media_root=str(settings.media_root),
        generated_clips_bytes=directory_size(settings.media_root / "clips"),
        cache_bytes=directory_size(settings.media_root / "cache"),
        temporary_bytes=directory_size(settings.media_root / "temp"),
    )


@router.post("/system/cache/clear", response_model=ActionResult)
def clear_cache(db: Session = Depends(get_db)) -> ActionResult:
    running = db.scalar(
        select(func.count()).select_from(Job).where(Job.status == "running")
    ) or 0
    if running:
        raise api_error(
            409,
            "jobs_running",
            "Wait for active processing jobs to finish before clearing temporary cache.",
        )
    removed = clear_temporary_cache(settings)
    return ActionResult(message=f"Cleared {removed} bytes of temporary and source cache data.")


@router.post("/system/storage/open", response_model=ActionResult)
def open_media_folder() -> ActionResult:
    open_in_file_manager(settings.media_root)
    return ActionResult(message="Opened the local media folder.")


@router.post("/system/backup", response_model=BackupResult)
def backup() -> BackupResult:
    return BackupResult(path=str(create_backup(settings)))


class ProviderSelection(BaseModel):
    provider: ProviderName


@router.put("/ai/provider", response_model=AIStatus)
async def select_provider(payload: ProviderSelection, request: Request) -> AIStatus:
    if (not request.client or request.client.host not in {"127.0.0.1", "::1", "testclient"}
            or request.headers.get("X-Media-Hub") != "settings"):
        raise api_error(403, "local_only", "Change the provider in Media Hub Settings.")
    if settings.ai_provider == "mock":
        raise api_error(409, "mock_enabled", "Live providers are disabled in mock mode.")
    try:
        save_provider(settings, payload.provider)
    except OSError as error:
        raise api_error(500, "provider_save", "Could not save the AI provider locally.") from error
    return await get_ai_provider(settings).health_check(perform_request=False)


@router.get("/ai/status", response_model=AIStatus)
async def ai_status() -> AIStatus:
    return await get_ai_provider(settings).health_check(perform_request=False)


@router.post("/ai/check", response_model=AIStatus)
async def check_ai() -> AIStatus:
    return await get_ai_provider(settings).health_check(perform_request=True)
