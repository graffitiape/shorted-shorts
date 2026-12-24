from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, LargeBinary, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.editorial import EditorialStyle


def uuid_string() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class Video(TimestampMixin, Base):
    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    youtube_url: Mapped[str] = mapped_column(String(512))
    youtube_video_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    channel_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    transcript_source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    editorial_style: Mapped[str] = mapped_column(
        String(24), default=EditorialStyle.CURIOSITY, server_default=EditorialStyle.CURIOSITY
    )
    clip_prompt: Mapped[str] = mapped_column(Text, default="", server_default="")
    clickbait_focus: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    rights_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    rights_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    topics_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    transcript_segments: Mapped[list[TranscriptSegment]] = relationship(
        back_populates="video", cascade="all, delete-orphan", order_by="TranscriptSegment.segment_index"
    )
    candidates: Mapped[list[ClipCandidate]] = relationship(
        back_populates="video", cascade="all, delete-orphan"
    )
    clips: Mapped[list[Clip]] = relationship(back_populates="video", cascade="all, delete-orphan")
    jobs: Mapped[list[Job]] = relationship(back_populates="video", cascade="all, delete-orphan")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"
    __table_args__ = (
        Index("ix_transcript_video_segment", "video_id", "segment_index", unique=True),
        Index("ix_transcript_video_time", "video_id", "start_ms"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    segment_index: Mapped[int] = mapped_column(Integer)
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    video: Mapped[Video] = relationship(back_populates="transcript_segments")


class ClipCandidate(TimestampMixin, Base):
    __tablename__ = "clip_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text, default="")
    suggested_caption: Mapped[str] = mapped_column(Text, default="")
    reason: Mapped[str] = mapped_column(Text, default="")
    editorial_score: Mapped[float] = mapped_column(Float, default=0)
    source: Mapped[str] = mapped_column(String(20), default="manual")

    video: Mapped[Video] = relationship(back_populates="candidates")
    clips: Mapped[list[Clip]] = relationship(back_populates="candidate")


class Clip(TimestampMixin, Base):
    __tablename__ = "clips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[str | None] = mapped_column(
        ForeignKey("clip_candidates.id", ondelete="SET NULL"), nullable=True
    )
    start_ms: Mapped[int] = mapped_column(Integer)
    end_ms: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(300))
    caption: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)
    framing_mode: Mapped[str] = mapped_column(String(30), default="fit_blur")
    logo_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    subtitle_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    subtitle_edits_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    video: Mapped[Video] = relationship(back_populates="clips")
    candidate: Mapped[ClipCandidate | None] = relationship(back_populates="clips")
    jobs: Mapped[list[Job]] = relationship(back_populates="clip", cascade="all, delete-orphan")

    post_link: Mapped[ClipPost | None] = relationship(lazy="joined", viewonly=True)

    @property
    def post_id(self) -> str | None:
        return self.post_link.post_id if self.post_link else None


class ClipPost(Base):
    """A null post_id means the editor intentionally removed this short's post."""
    __tablename__ = "clip_posts"

    clip_id: Mapped[str] = mapped_column(ForeignKey("clips.id", ondelete="CASCADE"), primary_key=True)
    post_id: Mapped[str | None] = mapped_column(ForeignKey("posts.id", ondelete="SET NULL"))


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_queue", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    job_type: Mapped[str] = mapped_column(String(40), index=True)
    video_id: Mapped[str | None] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), nullable=True, index=True
    )
    clip_id: Mapped[str | None] = mapped_column(
        ForeignKey("clips.id", ondelete="CASCADE"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str] = mapped_column(String(300), default="Queued")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    video: Mapped[Video | None] = relationship(back_populates="jobs")
    clip: Mapped[Clip | None] = relationship(back_populates="jobs")


class BrandSettings(TimestampMixin, Base):
    __tablename__ = "brand_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default="default")
    organization_name: Mapped[str] = mapped_column(String(300), default="Your organization")
    logo_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(7), default="#EF5B2A")
    secondary_color: Mapped[str] = mapped_column(String(7), default="#162036")
    subtitle_font_size: Mapped[int] = mapped_column(Integer, default=56)
    subtitle_position: Mapped[str] = mapped_column(String(20), default="bottom")


class Post(TimestampMixin, Base):
    __tablename__ = "posts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    design: Mapped[dict] = mapped_column(JSON)
    source: Mapped[dict] = mapped_column(JSON)
    image: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    revision: Mapped[str] = mapped_column(String(36), default=uuid_string, onupdate=uuid_string)


class PostImage(Base):
    __tablename__ = "post_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_string)
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)


class InstagramDraft(TimestampMixin, Base):
    __tablename__ = "instagram_drafts"

    clip_id: Mapped[str] = mapped_column(ForeignKey("clips.id", ondelete="CASCADE"), primary_key=True)
    clip: Mapped[Clip] = relationship(lazy="joined")
    revision: Mapped[str] = mapped_column(String(36), default=uuid_string, onupdate=uuid_string)
    caption: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    account_id: Mapped[str | None] = mapped_column(String(40))
    username: Mapped[str | None] = mapped_column(String(100))
    container_id: Mapped[str | None] = mapped_column(String(40))
    media_id: Mapped[str | None] = mapped_column(String(40))
    error_message: Mapped[str | None] = mapped_column(Text)
