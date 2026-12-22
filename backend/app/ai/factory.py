from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from app.ai.base import AIProvider
from app.ai.claude_provider import ClaudeProvider
from app.ai.codex_provider import CodexProvider
from app.ai.mock_provider import MockAIProvider
from app.settings import Settings


ProviderName = Literal["codex", "claude"]


def preference_path(settings: Settings) -> Path:
    return settings.database_path.with_suffix(".ai-provider")


def active_provider(settings: Settings) -> str:
    if settings.ai_provider == "mock":
        return "mock"
    try:
        name = preference_path(settings).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return settings.ai_provider
    if name not in ("codex", "claude"):
        raise ValueError("Invalid AI provider preference. Select a provider in Settings.")
    return name


def save_provider(settings: Settings, name: ProviderName) -> None:
    # The API and worker are separate processes. Replace atomically between requests.
    path = preference_path(settings)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(name.encode())
    try:
        Path(temp.name).replace(path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def get_ai_provider(settings: Settings) -> AIProvider:
    name = active_provider(settings)
    if name == "mock":
        return MockAIProvider(settings.max_ai_candidates)
    if name == "claude":
        return ClaudeProvider(settings)
    return CodexProvider(settings)

