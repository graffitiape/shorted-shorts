from __future__ import annotations

import argparse
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from app.settings import REPOSITORY_ROOT, Settings, get_settings


def create_backup(settings: Settings) -> Path:
    backup_directory = REPOSITORY_ROOT / "backups"
    backup_directory.mkdir(parents=True, exist_ok=True)
    target = backup_directory / f"mediahub-{datetime.now().strftime('%Y-%m-%d-%H%M')}.zip"
    with tempfile.TemporaryDirectory(prefix="media-hub-backup-") as temporary:
        snapshot = Path(temporary) / "mediahub.db"
        if settings.database_path.exists():
            with sqlite3.connect(settings.database_path) as source, sqlite3.connect(snapshot) as destination:
                source.backup(destination)
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            if snapshot.exists():
                archive.write(snapshot, "data/mediahub.db")
            for item in (
                settings.media_root / "brand",
                settings.media_root / "transcripts",
                settings.media_root / "clips",
            ):
                if not item.exists():
                    continue
                for file_path in item.rglob("*"):
                    if file_path.is_file():
                        archive.write(file_path, file_path.relative_to(REPOSITORY_ROOT))
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a local Media Hub backup")
    parser.parse_args()
    path = create_backup(get_settings())
    print(path)


if __name__ == "__main__":
    main()
