from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ai.post_edits import PostEditRequest, PostEdits
from app.editorial import EditorialStyle
from app.schemas.api import AIStatus


class TranscriptInput(BaseModel):
    start_ms: int
    end_ms: int
    text: str


class AIStructuredModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SubtitleCorrection(AIStructuredModel):
    index: int = Field(ge=0, strict=True)
    text: str = Field(min_length=1, max_length=4000)


class SubtitleCorrections(AIStructuredModel):
    changes: list[SubtitleCorrection]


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


class PostCopy(AIStructuredModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    headline: str = Field(min_length=1, max_length=150)
    caption: str = Field(min_length=1, max_length=2200)


class AddedPage(AIStructuredModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=420)


class PageAdditions(AIStructuredModel):
    pages: list[AddedPage] = Field(min_length=1, max_length=19)


class EditSuggestions(PostEdits):
    new_pages: list[AddedPage] = Field(default_factory=list, max_length=19)


class CarouselCopy(PostCopy):
    followups: list[AddedPage] = Field(min_length=1, max_length=19)


class AIProvider(ABC):
    @abstractmethod
    async def proofread_subtitles(self, lines: list[str]) -> SubtitleCorrections: ...

    @abstractmethod
    async def extend_post(self, request: PostEditRequest, source: str, count: int) -> PageAdditions: ...

    @abstractmethod
    async def edit_post(self, request: PostEditRequest) -> PostEdits: ...

    @abstractmethod
    async def write_carousel(
        self, prompt: str, source: str, count: int, *, editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    ) -> CarouselCopy: ...

    @abstractmethod
    async def write_post(
        self, prompt: str, source: str, *, editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    ) -> PostCopy: ...

    @abstractmethod
    async def analyze_transcript(
        self,
        title: str,
        duration_seconds: int,
        segments: list[TranscriptInput],
        *,
        clickbait_focus: bool = False,
        clip_prompt: str = "",
        editorial_style: EditorialStyle = EditorialStyle.CURIOSITY,
    ) -> TranscriptAnalysis: ...

    @abstractmethod
    async def describe_clip(
        self, start_seconds: float, end_seconds: float, excerpt: str
    ) -> ClipDescription: ...

    @abstractmethod
    async def summarize_video(self, title: str, segments: list[TranscriptInput]) -> VideoSummary: ...

    @abstractmethod
    async def health_check(self, perform_request: bool = False) -> AIStatus: ...
