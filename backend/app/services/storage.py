from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from app.settings import Settings


MEDIA_DIRECTORIES = ("brand", "cache", "clips", "thumbnails", "transcripts", "temp")


def ensure_storage(settings: Settings) -> None:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    settings.media_root.mkdir(parents=True, exist_ok=True)
    for directory in MEDIA_DIRECTORIES:
        (settings.media_root / directory).mkdir(parents=True, exist_ok=True)


def directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def clear_temporary_cache(settings: Settings) -> int:
    removed_bytes = 0
    for directory_name in ("temp", "cache"):
        directory = settings.media_root / directory_name
        if not directory.exists():
            continue
        removed_bytes += directory_size(directory)
        for item in directory.iterdir():
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink(missing_ok=True)
    return removed_bytes


def is_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        marker = path / ".media-hub-write-check"
        marker.write_text("ok", encoding="utf-8")
        marker.unlink()
        return True
    except OSError:
        return False


def open_in_file_manager(path: Path) -> None:
    resolved = path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(str(resolved))
    if sys.platform == "darwin":
        command = ["open", str(resolved)]
    elif os.name == "nt":
        command = ["explorer", str(resolved)]
    else:
        command = ["xdg-open", str(resolved)]
    subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

