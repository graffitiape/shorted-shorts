import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest


@pytest.mark.parametrize("existing", [False, True])
def test_subtitle_edit_migration_for_new_and_existing_libraries(tmp_path, existing):
    database = tmp_path / "migration.db"
    if existing:
        with sqlite3.connect(database) as connection:
            connection.executescript("""
                CREATE TABLE videos (id TEXT PRIMARY KEY);
                INSERT INTO videos VALUES ('old-video');
                CREATE TABLE clips (id TEXT PRIMARY KEY, title TEXT);
                INSERT INTO clips VALUES ('old-clip', 'Keep me');
                CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL);
                INSERT INTO alembic_version VALUES ('20260906_0001');
            """)
    backend = Path(__file__).resolve().parents[1]
    env = {**os.environ, "DATABASE_PATH": str(database), "MEDIA_ROOT": str(tmp_path / "media")}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, env=env, check=True, capture_output=True)
    with sqlite3.connect(database) as connection:
        assert "subtitle_edits_json" in {row[1] for row in connection.execute("PRAGMA table_info(clips)")}
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] == "20261224_0009"
        assert {row[1] for row in connection.execute("PRAGMA table_info(clip_posts)")} == {"post_id", "clip_id"}
        assert "post_id" in {row[1] for row in connection.execute("PRAGMA table_info(post_images)")}
        assert "image" in {row[1] for row in connection.execute("PRAGMA table_info(posts)")}
        assert "clickbait_focus" in {row[1] for row in connection.execute("PRAGMA table_info(videos)")}
        assert "editorial_style" in {row[1] for row in connection.execute("PRAGMA table_info(videos)")}
        assert "clip_prompt" in {row[1] for row in connection.execute("PRAGMA table_info(videos)")}
        if existing:
            assert connection.execute("SELECT clip_prompt FROM videos WHERE id = 'old-video'").fetchone() == ("",)
            assert connection.execute("SELECT editorial_style FROM videos WHERE id = 'old-video'").fetchone() == ("curiosity",)
            assert connection.execute("SELECT clickbait_focus FROM videos WHERE id = 'old-video'").fetchone() == (0,)
            assert connection.execute("SELECT title, subtitle_edits_json FROM clips WHERE id = 'old-clip'").fetchone() == ("Keep me", None)
