from __future__ import annotations

import shutil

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
    if not shutil.which("codex"):
        print("Codex CLI was not found. Manual clipping is available; AI analysis is disabled.")


if __name__ == "__main__":
    main()

