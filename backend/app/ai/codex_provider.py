from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from app.ai.structured import SYSTEM_PROMPT, StructuredOutputError, StructuredProvider
from app.schemas.api import AIStatus
from app.settings import Settings


CodexAnalysisError = StructuredOutputError


class CodexProvider(StructuredProvider):
    display_name = "Codex"
    login_command = "codex login"

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.codex_binary = shutil.which("codex")

    async def _login_status(self) -> AIStatus:
        if not self.codex_binary:
            return AIStatus(
                provider="codex",
                status="not_available",
                message="Codex CLI was not found.",
            )
        try:
            process = await asyncio.create_subprocess_exec(
                self.codex_binary,
                "login",
                "status",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=10)
            version_process = await asyncio.create_subprocess_exec(
                self.codex_binary,
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            version_stdout, _ = await asyncio.wait_for(version_process.communicate(), timeout=5)
            version = version_stdout.decode(errors="replace").strip() or None
            output = f"{stdout.decode(errors='replace')} {stderr.decode(errors='replace')}".lower()
            if process.returncode == 0 and "logged in" in output:
                return AIStatus(
                    provider="codex",
                    status="connected",
                    message="Codex is authenticated and ready.",
                    codex_version=version, cli_version=version,
                )
            return AIStatus(
                provider="codex",
                status="authentication_required",
                message="Authentication required. Run: codex login",
                codex_version=version, cli_version=version,
            )
        except (OSError, TimeoutError):
            return AIStatus(
                provider="codex",
                status="error",
                message="Codex status could not be checked.",
            )

    async def _run_prompt(self, prompt: str, output_schema: dict, working_directory: Path) -> str:
        if not self.codex_binary:
            raise CodexAnalysisError("Codex CLI was not found.")
        try:
            from openai_codex import ApprovalMode, AsyncCodex, CodexConfig, Sandbox

            config = CodexConfig(codex_bin=self.codex_binary, cwd=str(working_directory))
            async with AsyncCodex(config) as codex:
                start_options = {
                    "approval_mode": ApprovalMode.deny_all,
                    "base_instructions": SYSTEM_PROMPT,
                    "cwd": str(working_directory),
                    "ephemeral": True,
                    "sandbox": Sandbox.read_only,
                }
                if self.settings.codex_model:
                    start_options["model"] = self.settings.codex_model
                thread = await codex.thread_start(**start_options)
                result = await thread.run(
                    prompt,
                    approval_mode=ApprovalMode.deny_all,
                    cwd=str(working_directory),
                    output_schema=output_schema,
                    sandbox=Sandbox.read_only,
                )
                if not result.final_response:
                    raise CodexAnalysisError("Codex returned no final response.")
                return result.final_response
        except ImportError as error:
            raise CodexAnalysisError("The openai-codex Python SDK is not installed.") from error
