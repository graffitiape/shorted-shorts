import asyncio
import json
import os
from pathlib import Path

import pytest

from app.ai.base import TranscriptInput
from app.ai.claude_provider import ClaudeProvider
from app.ai.codex_provider import CodexProvider
from app.ai.factory import active_provider, get_ai_provider, preference_path
from app.ai.post_edits import PostEditRequest
from app.ai.structured import StructuredOutputError
from app.settings import Settings, get_settings


@pytest.fixture
def provider(monkeypatch, tmp_path):
    monkeypatch.setattr("app.ai.claude_provider.claude_binary", lambda: "/local/claude")
    return ClaudeProvider(Settings(ai_provider="claude", database_path=tmp_path / "test.db", claude_model="sonnet"))


async def test_claude_transport_all_workflows(provider, monkeypatch):
    results = {
        "HealthResult": {"ok": True},
        "PostCopy": {"headline": "Çfarë ndodhi?", "caption": "Një provë."},
        "OrderedCarousel": {"headline": "Test", "caption": "Test", "followups": [{"body": "Details"}]},
        "EditPlan": {"changes": [{"field": "headline", "page": 1, "value": "Edited"}], "append_count": 1},
        "AdditionalPages": {"pages": [{"body": "More details"}]},
        "TranscriptAnalysis": {"candidates": [{"title": "Test", "start_seconds": 0, "end_seconds": 20,
            "summary": "Test", "suggested_caption": "Caption", "reason": "Clear", "editorial_score": 0.9}]},
        "VideoSummary": {"summary": "Overview", "topics": ["a", "b", "c"]},
        "ClipDescription": {"title": "Title", "summary": "Summary", "caption": "Caption"},
    }
    dirs = []

    async def execute(binary, *args, cwd, stdin, stdout, stderr):
        assert binary == "/local/claude"
        assert Path(cwd).is_dir() and not list(Path(cwd).iterdir())
        dirs.append(Path(cwd))

        class Process:
            returncode = 0

            async def communicate(self, data):
                if args == ("--version",):
                    return b"Claude 2", None
                if args == ("auth", "status", "--json"):
                    return b'{"loggedIn":true, "email":"private"}', None
                assert args[args.index("--tools") + 1] == ""
                assert "--strict-mcp-config" in args and "--no-session-persistence" in args
                assert args[args.index("--model") + 1] == "sonnet"
                assert "sample text" not in " ".join(args)
                schema = json.loads(args[args.index("--json-schema") + 1])
                assert schema["additionalProperties"] is False
                if schema["title"] == "PostCopy":
                    assert "sample text" in data.decode()
                return json.dumps({"structured_output": results.pop(schema["title"])}).encode(), None
        return Process()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", execute)
    info = await provider.health_check(True)
    assert info.status == "connected" and info.cli_version == "Claude 2"
    assert "private" not in info.model_dump_json()
    assert (await provider.write_post("sample text", "")).headline == "Çfarë ndodhi?"
    assert (await provider.write_carousel("", "Article", 2)).followups[0].body == "Details"
    req = PostEditRequest(prompt="Edit", scope="post", page=1, pages=[dict(headline="Test", body="")], caption="")
    assert (await provider.edit_post(req)).checked(req).changes[0].value == "Edited"
    assert (await provider.extend_post(req, "Article", 1)).pages[0].body == "More details"
    segments = [TranscriptInput(start_ms=0, end_ms=20000, text="Transcript")]
    assert (await provider.analyze_transcript("Test", 20, segments)).candidates[0].title == "Test"
    assert (await provider.summarize_video("Test", segments)).summary == "Overview"
    assert (await provider.describe_clip(0, 20, "Test")).caption == "Caption"
    assert not results and all(not path.exists() for path in dirs)


async def test_claude_auth_errors_and_invalid_responses(provider, monkeypatch):
    replies = iter([
        (1, b'{"loggedIn":false}'), (0, b"2.1"),
        (1, b'{"is_error":true,"result":"Not logged in. private text"}'),
        (0, b'{"structured_output":{"headline":"missing caption"}}'),
        (0, b'{"result":"{\\"headline\\":\\"Fixed\\",\\"caption\\":\\"Text\\"}"}'),
    ])

    async def execute(*args):
        return next(replies)

    monkeypatch.setattr(provider, "_execute", execute)
    assert (await provider.health_check(True)).status == "authentication_required"
    with pytest.raises(StructuredOutputError, match="claude auth login") as error:
        await provider.write_post("test", "")
    assert "private" not in str(error.value)
    assert (await provider.write_post("test", "")).headline == "Fixed"
    provider.binary = None
    assert (await provider.health_check()).status == "not_available"


async def test_cancelled_process_is_reaped(provider, monkeypatch, tmp_path):
    class Process:
        returncode = None
        waited = False

        async def communicate(self, data):
            raise asyncio.CancelledError

        def kill(self):
            self.returncode = -9

        async def wait(self):
            self.waited = True

    process = Process()

    async def execute(*args, **kwargs):
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", execute)
    with pytest.raises(asyncio.CancelledError):
        await provider._execute([], tmp_path, 1, "test")
    assert process.returncode == -9 and process.waited


def test_settings_route_switches_independent_worker_and_editor(client, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "database_path", tmp_path / "test.db")
    monkeypatch.setattr(settings, "ai_provider", "codex")
    worker_settings = settings.model_copy()
    monkeypatch.setattr("app.ai.claude_provider.claude_binary", lambda: None)
    monkeypatch.setattr("app.ai.codex_provider.shutil.which", lambda name: None)
    route = "/api/v1/ai/provider"
    headers = {"X-Media-Hub": "settings"}
    assert client.put(route, json={"provider": "claude"}).status_code == 403
    assert client.put(route, headers=headers, json={"provider": "unknown"}).status_code == 422
    assert not preference_path(settings).exists()
    assert active_provider(settings) == "codex"
    changed = client.put(route, headers=headers, json={"provider": "claude"}).json()
    assert changed["provider"] == "claude" and changed["status"] == "not_available"
    assert client.get("/api/v1/ai/status").json() == changed
    assert isinstance(get_ai_provider(worker_settings), ClaudeProvider)
    assert client.put(route, headers=headers, json={"provider": "codex"}).json()["provider"] == "codex"
    assert isinstance(get_ai_provider(worker_settings), CodexProvider)


@pytest.mark.skipif(os.getenv("RUN_CLAUDE_INTEGRATION_TESTS") != "1", reason="Opt-in live Claude CLI check")
async def test_claude_integration():
    status = await ClaudeProvider(get_settings()).health_check(True)
    assert status.status == "connected", status.message
