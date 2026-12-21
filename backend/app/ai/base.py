from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.api import AIStatus


class TranscriptInput(BaseModel):
    start_ms: int
    end_ms: int
    text: str


class AIStructuredModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnalyzedCandidate(AIStructuredModel):
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    title: str = Field(min_length=1, max_length=300)
    summary: str
    suggested_caption: str
    reason: str
    editorial_score: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def valid_range(self) -> "AnalyzedCandidate":
        if self.start_seconds >= self.end_seconds:
            raise ValueError("Candidate start must be before end.")
        return self


class TranscriptAnalysis(AIStructuredModel):
    candidates: list[AnalyzedCandidate]


class ClipDescription(AIStructuredModel):
    title: str
    caption: str
    summary: str


class VideoSummary(AIStructuredModel):
    summary: str
    topics: list[str]


class AIProvider(ABC):
    @abstractmethod
    async def analyze_transcript(
        self,
        title: str,
        duration_seconds: int,
        segments: list[TranscriptInput],
    ) -> TranscriptAnalysis: ...

    @abstractmethod
    async def describe_clip(
        self, start_seconds: float, end_seconds: float, excerpt: str
    ) -> ClipDescription: ...

    @abstractmethod
    async def summarize_video(self, title: str, segments: list[TranscriptInput]) -> VideoSummary: ...

    @abstractmethod
    async def health_check(self, perform_request: bool = False) -> AIStatus: ...
