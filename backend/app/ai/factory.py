from app.ai.base import AIProvider
from app.ai.codex_provider import CodexProvider
from app.ai.mock_provider import MockAIProvider
from app.settings import Settings


def get_ai_provider(settings: Settings) -> AIProvider:
    if settings.ai_provider == "mock":
        return MockAIProvider(settings.max_ai_candidates)
    return CodexProvider(settings)

