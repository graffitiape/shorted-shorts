from __future__ import annotations

import shutil

from app.ai.claude_provider import claude_binary
from app.ai.factory import active_provider
from app.services.storage import ensure_storage, is_writable
from app.settings import get_settings


def main() -> None:
    settings = get_settings()
    try:
        ensure_storage(settings)
    except OSError as error:
        raise SystemExit(f"Media Hub could not create its local storage directories: {error}") from error
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg was not found. Install FFmpeg and restart Media Hub.")
    if not is_writable(settings.database_path.parent):
        raise SystemExit(f"The SQLite directory is not writable: {settings.database_path.parent}")
    if not is_writable(settings.media_root):
        raise SystemExit(f"The media directory is not writable: {settings.media_root}")
    provider = active_provider(settings)
    if provider != "mock" and not (claude_binary() if provider == "claude" else shutil.which("codex")):
        print(f"{provider} CLI was not found. Choose another provider in Settings or clip manually.")


if __name__ == "__main__":
    main()

