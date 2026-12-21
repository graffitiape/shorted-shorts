from __future__ import annotations

import re

from app.ai.base import (
    AIProvider,
    AnalyzedCandidate,
    ClipDescription,
    TranscriptAnalysis,
    TranscriptInput,
    VideoSummary,
)
from app.schemas.api import AIStatus


class MockAIProvider(AIProvider):
    def __init__(self, max_candidates: int = 8) -> None:
        self.max_candidates = max_candidates

    async def analyze_transcript(
        self,
        title: str,
        duration_seconds: int,
        segments: list[TranscriptInput],
    ) -> TranscriptAnalysis:
        if not segments:
            return TranscriptAnalysis(candidates=[])
        target = min(self.max_candidates, max(1, min(6, duration_seconds // 30)))
        step = max(1, len(segments) // target)
        candidates: list[AnalyzedCandidate] = []
        for offset in range(0, len(segments), step):
            group = segments[offset : offset + step]
            if not group:
                continue
            start = group[0].start_ms / 1000
            maximum_end = min(duration_seconds, start + 60)
            end = min(maximum_end, max(item.end_ms for item in group) / 1000)
            if end - start < 15:
                end = min(duration_seconds, start + 30)
            if end <= start:
                continue
            excerpt = " ".join(item.text for item in group)
            candidates.append(
                AnalyzedCandidate(
                    start_seconds=start,
                    end_seconds=end,
                    title=f"{title}: key moment {len(candidates) + 1}",
                    summary=excerpt[:180],
                    suggested_caption=excerpt[:220],
                    reason="A clear, self-contained excerpt selected by the offline test provider.",
                    editorial_score=max(0.5, 0.9 - len(candidates) * 0.05),
                )
            )
            if len(candidates) >= target:
                break
        return TranscriptAnalysis(candidates=candidates)

    async def describe_clip(
        self, start_seconds: float, end_seconds: float, excerpt: str
    ) -> ClipDescription:
        return ClipDescription(
            title="Selected source excerpt",
            caption=excerpt[:220],
            summary=excerpt[:180],
        )

    async def summarize_video(self, title: str, segments: list[TranscriptInput]) -> VideoSummary:
        text = " ".join(segment.text for segment in segments)
        words = [word.lower() for word in re.findall(r"[A-Za-z]{5,}", text)]
        topics = list(dict.fromkeys(words))[:5]
        return VideoSummary(summary=f"Local summary for {title}: {text[:280]}", topics=topics)

    async def health_check(self, perform_request: bool = False) -> AIStatus:
        return AIStatus(
            provider="mock",
            status="connected",
            message="Mock AI provider is ready. No Codex allowance is used.",
        )

