from __future__ import annotations

import re

from app.ai.base import (
    AIProvider,
    AddedPage,
    PageAdditions,
    AnalyzedCandidate,
    CarouselCopy,
    ClipDescription,
    PostCopy,
    SubtitleCorrections,
    TranscriptAnalysis,
    TranscriptInput,
    VideoSummary,
)
from app.ai.post_edits import EditPlan, PostEditRequest, PostEdits, TextChange
from app.editorial import EditorialStyle
from app.schemas.api import AIStatus


class MockAIProvider(AIProvider):
    def __init__(self, max_candidates: int = 8) -> None:
        self.max_candidates = max_candidates

    async def analyze_transcript(
        self,
        title: str,
        duration_seconds: int,
        segments: list[TranscriptInput],
        *,
        clickbait_focus: bool = False,
        clip_prompt: str = "",
        editorial_style: EditorialStyle = EditorialStyle.CURIOSITY,
    ) -> TranscriptAnalysis:
        if not segments:
            return TranscriptAnalysis(candidates=[])
        target = min(self.max_candidates, max(1, min(6, duration_seconds // 30)))
        step = max(1, len(segments) // target)
        candidates: list[AnalyzedCandidate] = []
        offsets = list(range(0, len(segments), step))
        # Approximate a strong opening for offline tests without rewriting the source.
        if clickbait_focus:
            offsets.sort(key=lambda i: not re.search(r"[?!]", segments[i].text))
        # Approximate topical relevance for offline tests. Stable ties retain hook order.
        if clip_prompt:
            keywords = set(re.findall(r"\w{4,}", clip_prompt.casefold()))

            def matches(offset: int) -> int:
                text = " ".join(item.text for item in segments[offset : offset + step])
                return len(keywords.intersection(re.findall(r"\w+", text.casefold())))

            offsets.sort(key=matches, reverse=True)
        for offset in offsets:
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
                    title=(
                        excerpt[:100] if clickbait_focus and excerpt.strip()
                        else f"{title}: key moment {len(candidates) + 1}"
                    ),
                    summary=excerpt[:180],
                    suggested_caption=excerpt[:220],
                    reason="A clear, self-contained excerpt selected by the offline test provider.",
                    editorial_score=max(0.5, 0.9 - len(candidates) * 0.05),
                )
            )
            if len(candidates) >= target:
                break
        return TranscriptAnalysis(candidates=candidates)

    async def proofread_subtitles(self, lines: list[str]) -> SubtitleCorrections:
        changes = []
        for index, line in enumerate(lines):
            cleaned = re.sub(r"\b(në|me|the|is) \1\b", r"\1", line, flags=re.I)
            if cleaned != line:
                changes.append(dict(index=index, text=cleaned))
        return SubtitleCorrections(changes=changes)

    async def edit_post(self, request: PostEditRequest) -> PostEdits:
        # Deterministic stand-in for exercising the review workflow offline.
        match = re.search(r"\b(?:add|append)\s+(\d+)\s+(?:(?:more|other|new|additional)\s+)?(?:pages?|slides?)\b",
                          request.prompt, re.I)
        if match and request.scope == "post":
            return EditPlan(changes=[], append_count=int(match[1]))
        changes = []
        if request.scope != "caption":
            for number, page in enumerate(request.pages, 1):
                if request.scope == "post" or number == request.page:
                    field = "headline" if number == 1 else "body"
                    limit = 150 if number == 1 else 420
                    value = " ".join(f"{request.prompt} — {getattr(page, field)}".split())[:limit]
                    changes.append(TextChange(page=number, field=field, value=value))
        if request.scope != "page":
            caption = f"{request.prompt} — {request.caption}"[:2200]
            changes.append(TextChange(page=0, field="caption", value=caption))
        return PostEdits(changes=changes)

    async def extend_post(self, request: PostEditRequest, source: str, count: int) -> PageAdditions:
        words = (source or request.caption or request.prompt).split()
        pages = []
        for i in range(count):
            excerpt = words[i * len(words) // count:(i + 1) * len(words) // count] or words
            pages.append(AddedPage(body=" ".join(excerpt)[:420]))
        return PageAdditions(pages=pages)

    async def write_carousel(
        self, prompt: str, source: str, count: int, *, editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    ) -> CarouselCopy:
        copy = await self.write_post(prompt, source, editorial_style=editorial_style)
        words = (source or prompt).split()
        followups = []
        for i in range(count - 1):
            excerpt = words[i * len(words) // (count - 1):(i + 1) * len(words) // (count - 1)] or words
            followups.append(AddedPage(body=" ".join(excerpt)[:420]))
        return CarouselCopy(headline=copy.headline, caption=copy.caption, followups=followups)

    async def write_post(
        self, prompt: str, source: str, *, editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    ) -> PostCopy:
        text = source.strip() or prompt.strip()
        return PostCopy(headline=text.splitlines()[0][:100], caption=text[:1800])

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
            message="Mock AI provider is ready. No live requests are made.",
        )

