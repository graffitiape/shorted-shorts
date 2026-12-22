"""Claude Code CLI transport for the shared editorial workflows."""
import asyncio
import json
import shutil
import tempfile
from pathlib import Path

from app.ai.structured import SYSTEM_PROMPT, StructuredOutputError, StructuredProvider
from app.schemas.api import AIStatus
from app.settings import Settings


def claude_binary() -> str | None:
    # macOS launchers may omit the native installer's directory from PATH.
    return shutil.which("claude") or shutil.which(str(Path.home() / ".local/bin/claude"))


class ClaudeProvider(StructuredProvider):
    display_name = "Claude"
    login_command = "claude auth login"

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.binary = claude_binary()

    async def _execute(self, args: list[str], cwd: Path, timeout: int, prompt: str = "") -> tuple[int, bytes]:
        if not self.binary:
            raise StructuredOutputError("Claude CLI was not found.")
        process = await asyncio.create_subprocess_exec(
            self.binary, *args, cwd=cwd, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            output, _ = await asyncio.wait_for(process.communicate(prompt.encode()), timeout)
        except (TimeoutError, asyncio.CancelledError):
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            await process.wait()
            raise
        return process.returncode, output

    async def _login_status(self) -> AIStatus:
        if not self.binary:
            return AIStatus(provider="claude", status="not_available", message="Claude CLI was not found.")
        try:
            with tempfile.TemporaryDirectory(prefix="media-hub-status-") as temp:
                code, data = await self._execute(["auth", "status", "--json"], Path(temp), 12)
                _, version = await self._execute(["--version"], Path(temp), 8)
            info = json.loads(data)
            if not isinstance(info, dict) or not isinstance(info.get("loggedIn"), bool):
                raise ValueError("Unexpected status")
            connected = code == 0 and info["loggedIn"]
            return AIStatus(provider="claude", status="connected" if connected else "authentication_required",
                            message="Claude is signed in and ready." if connected else
                            "Run claude auth login in Terminal, then check again.",
                            cli_version=version.decode(errors="replace").strip()[:100])
        except (OSError, TimeoutError, ValueError):
            return AIStatus(provider="claude", status="error", message="Claude status could not be checked.")

    async def _run_prompt(self, prompt: str, output_schema: dict, working_directory: Path) -> str:
        # Keep subscription authentication. Disable tools, hooks, external servers and persisted chats.
        args = [
            "--print", "--output-format", "json", "--json-schema", json.dumps(output_schema),
            "--tools", "", "--permission-mode", "dontAsk", "--strict-mcp-config",
            "--no-session-persistence", "--disable-slash-commands", "--no-chrome",
            "--setting-sources", "user", "--settings", '{"disableAllHooks":true,"autoMemoryEnabled":false}',
            "--system-prompt", SYSTEM_PROMPT,
        ]
        if self.settings.claude_model:
            args.extend(["--model", self.settings.claude_model])
        try:
            code, output = await self._execute(args, working_directory, 145, prompt)
            data = json.loads(output)
        except (OSError, TimeoutError, ValueError) as exc:
            raise StructuredOutputError("Claude could not complete the request. Check Settings.") from exc
        if not isinstance(data, dict):
            raise StructuredOutputError("Unexpected response from Claude.")
        if code or data.get("is_error"):
            message = str(data.get("result", "")).lower()
            if any(key in message for key in ("not logged in", "login", "unauthorized", "authentication")):
                raise StructuredOutputError("Sign in with claude auth login.")
            raise StructuredOutputError("Claude could not complete the request. Check Settings.")
        if isinstance(data.get("structured_output"), dict):
            return json.dumps(data["structured_output"], ensure_ascii=False)
        # Some versions return the JSON as text. Both forms pass through the same schema checks.
        return data["result"] if isinstance(data.get("result"), str) else ""
