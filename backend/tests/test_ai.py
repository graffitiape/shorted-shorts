import pytest

from app.ai.base import TranscriptAnalysis, TranscriptInput
from app.ai.codex_provider import CodexAnalysisError, CodexProvider
from app.ai.mock_provider import MockAIProvider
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

