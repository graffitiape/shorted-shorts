import os

import pytest

from app.ai.codex_provider import CodexProvider
from app.settings import get_settings


@pytest.mark.skipif(
    os.getenv("RUN_CODEX_INTEGRATION_TESTS") != "1",
    reason="Set RUN_CODEX_INTEGRATION_TESTS=1 to use one minimal Codex request.",
)
@pytest.mark.asyncio
async def test_authenticated_local_codex_responds() -> None:
    status = await CodexProvider(get_settings()).health_check(perform_request=True)
    assert status.status == "connected", status.message

