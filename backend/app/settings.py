from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    database_path: Path = Path("./data/mediahub.db")
    media_root: Path = Path("./media")
    ai_provider: Literal["codex", "claude", "mock"] = "codex"
    codex_model: str = ""
    claude_model: str = ""
    whisper_model: Literal["tiny", "base", "small", "medium", "large-v3"] = "small"
    max_video_duration_minutes: int = 120
    max_ai_candidates: int = 8
    transcript_chunk_minutes: int = 15
    min_clip_duration_seconds: int = 15
    max_clip_duration_seconds: int = 90
    source_video_cache_enabled: bool = True
    source_video_retention_hours: int = 24
    worker_poll_interval_seconds: float = 2
    job_stale_after_seconds: int = 120
    render_width: int = 1080
    render_height: int = 1920
    log_level: str = "INFO"
    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost", "testserver"]
    )

    @field_validator("host")
    @classmethod
    def localhost_by_default(cls, value: str) -> str:
        if value == "0.0.0.0":
            return value
        if value not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("HOST must be localhost unless deliberately set to 0.0.0.0")
        return value

    def resolve_paths(self) -> "Settings":
        if not self.database_path.is_absolute():
            self.database_path = (REPOSITORY_ROOT / self.database_path).resolve()
        if not self.media_root.is_absolute():
            self.media_root = (REPOSITORY_ROOT / self.media_root).resolve()
        if self.media_root in {Path(self.media_root.anchor), Path.home().resolve()}:
            raise ValueError("MEDIA_ROOT cannot be a filesystem root or the user home directory")
        return self

    @property
    def frontend_dist(self) -> Path:
        return REPOSITORY_ROOT / "frontend" / "dist"

    @property
    def logs_dir(self) -> Path:
        return self.database_path.parent / "logs"


@lru_cache
def get_settings() -> Settings:
    return Settings().resolve_paths()
