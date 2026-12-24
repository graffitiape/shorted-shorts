import pytest

from app.ai.base import TranscriptAnalysis, TranscriptInput
from app.ai.claude_provider import ClaudeProvider
from app.ai.codex_provider import CodexAnalysisError, CodexProvider
from app.ai.mock_provider import MockAIProvider
from app.editorial import EditorialStyle
from app.settings import get_settings


@pytest.mark.asyncio
async def test_mock_provider_returns_structured_candidates() -> None:
    provider = MockAIProvider(max_candidates=8)
    segments = [
        TranscriptInput(start_ms=index * 10_000, end_ms=(index + 1) * 10_000, text=f"Source sentence {index}.")
        for index in range(12)
    ]
    result = await provider.analyze_transcript("Test video", 120, segments)
    assert 1 <= len(result.candidates) <= 8
    assert all(candidate.start_seconds < candidate.end_seconds for candidate in result.candidates)


@pytest.mark.parametrize("provider_type", [ClaudeProvider, CodexProvider])
@pytest.mark.parametrize("focus", [False, True])
async def test_focus_applies_to_all_chunks_and_final_ranking(provider_type, focus, monkeypatch):
    settings = get_settings().model_copy(update={"max_ai_candidates": 1, "transcript_chunk_minutes": 1})
    provider = provider_type(settings)
    prompts = []

    async def analyze(model, prompt):
        prompts.append(prompt)
        start = 0 if len(prompts) == 1 else 70
        return model(candidates=[dict(
            start_seconds=start, end_seconds=start + 20, title="Title", summary="Summary",
            suggested_caption="Caption", reason="Reason", editorial_score=0.9,
        )])

    monkeypatch.setattr(provider, "_structured_request", analyze)
    segments = [TranscriptInput(start_ms=t, end_ms=t + 20_000, text="source " * 5200)
                for t in (0, 70_000)]
    result = await provider.analyze_transcript("Test", 90, segments, clickbait_focus=focus, editorial_style=EditorialStyle.HUMAN)
    assert len(result.candidates) == 1
    assert len(prompts) == 3 and prompts[-1].startswith("Rank")
    for prompt in prompts:
        assert "Editorial style: human." in prompt
        assert ("Clickbait focus" in prompt) is focus
        assert ("payoff" in prompt) is focus
        assert ("informational" in prompt) is not focus


@pytest.mark.parametrize("provider_type", [ClaudeProvider, CodexProvider])
async def test_clip_prompt_reaches_every_part_of_a_two_hour_source(provider_type, monkeypatch):
    provider = provider_type(get_settings().model_copy(update={"max_ai_candidates": 2, "transcript_chunk_minutes": 15}))
    prompts = []
    direction = "Vetëm pyetjet për çmimet në Vlorë."

    async def capture(model, prompt):
        prompts.append(prompt)
        if prompt.startswith("Rank"):
            return model(candidates=[])
        start = (len(prompts) - 1) * 870
        return model(candidates=[dict(
            start_seconds=start, end_seconds=start + 20, title="Prices", summary="Summary",
            suggested_caption="Caption", reason="Reason", editorial_score=0.9,
        )])

    monkeypatch.setattr(provider, "_structured_request", capture)
    segments = [TranscriptInput(start_ms=t, end_ms=t + 20_000, text="source " * 40)
                for t in range(0, 7_200_000, 20_000)]
    await provider.analyze_transcript("Interview", 7200, segments, clip_prompt=direction, clickbait_focus=True)
    assert len(prompts) == 10 and prompts[-1].startswith("Rank")
    assert "[7180.0-7200.0]" in prompts[-2]
    assert all(direction in prompt and "Clickbait focus" in prompt for prompt in prompts)
    prompts.clear()
    await provider.analyze_transcript("Short", 20, segments[:1], clip_prompt=direction)
    assert direction in prompts[0]
    prompts.clear()
    await provider.analyze_transcript("Short", 20, segments[:1])
    assert "clip_prompt" not in prompts[0]


class StubCodexProvider(CodexProvider):
    def __init__(self, outputs: list[str]) -> None:
        super().__init__(get_settings())
        self.outputs = outputs

    async def _run_prompt(self, prompt, output_schema, working_directory):
        return self.outputs.pop(0)


@pytest.mark.asyncio
async def test_malformed_ai_output_is_corrected_once() -> None:
    valid = TranscriptAnalysis(candidates=[]).model_dump_json()
    provider = StubCodexProvider(["not-json", valid])
    result = await provider._structured_request(TranscriptAnalysis, "analyze")
    assert result.candidates == []
    assert provider.outputs == []


@pytest.mark.asyncio
async def test_malformed_ai_output_fails_after_one_retry() -> None:
    provider = StubCodexProvider(["not-json", "still-not-json"])
    with pytest.raises(CodexAnalysisError):
        await provider._structured_request(TranscriptAnalysis, "analyze")

