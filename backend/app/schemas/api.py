from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.editorial import EditorialStyle
from app.services.subtitles import clean_subtitle


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TranscriptSegmentOut(ORMModel):
    id: str
    segment_index: int
    start_ms: int
    end_ms: int
    text: str


ClipPrompt = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class VideoCreate(BaseModel):
    clip_prompt: ClipPrompt = ""
    editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    youtube_url: str
    rights_confirmed: bool
    clickbait_focus: bool = False

    @model_validator(mode="after")
    def require_rights(self) -> "VideoCreate":
        if not self.rights_confirmed:
            raise ValueError("You must confirm you own the video or have permission to use it.")
        return self


class VideoOut(ORMModel):
    id: str
    youtube_url: str
    youtube_video_id: str
    title: str | None
    channel_name: str | None
    thumbnail_url: str | None
    duration_seconds: int | None
    status: str
    transcript_source: str | None
    editorial_style: EditorialStyle
    clickbait_focus: bool
    clip_prompt: str
    rights_confirmed: bool
    rights_confirmed_at: datetime | None
    error_message: str | None
    summary: str | None
    topics: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CandidateBase(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=300)
    summary: str = ""
    suggested_caption: str = ""
    reason: str = ""

    @model_validator(mode="after")
    def ordered_times(self) -> "CandidateBase":
        if self.start_ms >= self.end_ms:
            raise ValueError("Clip start must be before clip end.")
        return self


class CandidateCreate(CandidateBase):
    source: Literal["manual"] = "manual"


class CandidateUpdate(BaseModel):
    start_ms: int | None = Field(default=None, ge=0)
    end_ms: int | None = Field(default=None, gt=0)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    summary: str | None = None
    suggested_caption: str | None = None
    reason: str | None = None


class CandidateOut(ORMModel):
    id: str
    video_id: str
    start_ms: int
    end_ms: int
    title: str
    summary: str
    suggested_caption: str
    reason: str
    editorial_score: float
    source: str
    created_at: datetime
    updated_at: datetime


class SubtitleEdit(BaseModel):
    segment_id: str = Field(min_length=1, max_length=36)
    text: str = Field(min_length=1, max_length=4000)

    @field_validator("text")
    @classmethod
    def nonempty_text(cls, value: str) -> str:
        value = clean_subtitle(value)
        if not value:
            raise ValueError("Subtitle text cannot be empty.")
        return value


class RenderRequest(BaseModel):
    start_ms: int | None = Field(default=None, ge=0)
    end_ms: int | None = Field(default=None, gt=0)
    subtitle_edits: list[SubtitleEdit] = Field(default_factory=list, max_length=1000)
    framing_mode: Literal["fit_blur", "center_crop"] = "fit_blur"
    logo_enabled: bool = True
    subtitle_enabled: bool = True
    title: str | None = Field(default=None, min_length=1, max_length=300)
    caption: str | None = None


class ClipOut(ORMModel):
    id: str
    post_id: str | None = None
    video_id: str
    candidate_id: str | None
    start_ms: int
    end_ms: int
    title: str
    caption: str
    status: str
    framing_mode: str
    logo_enabled: bool
    subtitle_enabled: bool
    file_path: str | None
    file_size_bytes: int | None
    duration_ms: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class JobOut(ORMModel):
    id: str
    job_type: str
    video_id: str | None
    clip_id: str | None
    status: str
    progress_percent: int
    current_step: str
    attempt_count: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    heartbeat_at: datetime | None


class RenderQueued(BaseModel):
    clip: ClipOut
    job: JobOut


class BrandUpdate(BaseModel):
    organization_name: str = Field(min_length=1, max_length=300)
    primary_color: str
    secondary_color: str
    subtitle_font_size: int = Field(ge=24, le=96)
    subtitle_position: Literal["bottom", "middle", "top"]

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def valid_hex(cls, value: str) -> str:
        if len(value) != 7 or not value.startswith("#"):
            raise ValueError("Color must use #RRGGBB format.")
        int(value[1:], 16)
        return value.upper()


class BrandOut(ORMModel):
    id: str
    organization_name: str
    logo_path: str | None
    primary_color: str
    secondary_color: str
    subtitle_font_size: int
    subtitle_position: str
    updated_at: datetime


class AIStatus(BaseModel):
    provider: str
    status: Literal["connected", "not_available", "authentication_required", "error"]
    message: str
    codex_version: str | None = None
    cli_version: str | None = None


class StorageStatus(BaseModel):
    database_path: str
    media_root: str
    generated_clips_bytes: int
    cache_bytes: int
    temporary_bytes: int


class SystemStatus(BaseModel):
    max_video_duration_minutes: int
    local_only: bool = True
    host: str
    ffmpeg_available: bool
    codex_available: bool
    claude_available: bool
    database_writable: bool
    media_writable: bool
    videos: int
    generated_clips: int
    running_jobs: int
    disk_usage_bytes: int


class ActionResult(BaseModel):
    message: str


class BackupResult(BaseModel):
    path: str


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail

