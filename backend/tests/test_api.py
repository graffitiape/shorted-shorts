from datetime import UTC, datetime

from app.models import Clip, ClipCandidate, Job, TranscriptSegment, Video
from app.settings import get_settings


def test_rejects_non_youtube_video(client) -> None:
    response = client.post(
        "/api/v1/videos",
        json={"youtube_url": "https://example.com/video", "rights_confirmed": True},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unsupported_youtube_url"


def test_rights_confirmation_is_required(client) -> None:
    response = client.post(
        "/api/v1/videos",
        json={"youtube_url": "https://youtu.be/dQw4w9WgXcQ", "rights_confirmed": False},
    )
    assert response.status_code == 422


def test_candidate_duration_limits(client, db) -> None:
    video = Video(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        title="Fixture",
        duration_seconds=60,
        rights_confirmed=True,
        rights_confirmed_at=datetime.now(UTC),
        status="ready",
    )
    db.add(video)
    db.commit()
    too_short = client.post(
        f"/api/v1/videos/{video.id}/candidates",
        json={"start_ms": 0, "end_ms": 500, "title": "Too short", "source": "manual"},
    )
    assert too_short.status_code == 422
    valid = client.post(
        f"/api/v1/videos/{video.id}/candidates",
        json={"start_ms": 0, "end_ms": 15_000, "title": "Valid", "source": "manual"},
    )
    assert valid.status_code == 201


def test_delete_video_removes_related_records_and_local_media(client, db) -> None:
    settings = get_settings()
    video = Video(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        title="Delete fixture",
        duration_seconds=60,
        rights_confirmed=True,
        rights_confirmed_at=datetime.now(UTC),
        status="ready",
    )
    db.add(video)
    db.flush()
    transcript = TranscriptSegment(
        video_id=video.id,
        segment_index=0,
        start_ms=0,
        end_ms=2_000,
        text="Fixture transcript",
    )
    candidate = ClipCandidate(
        video_id=video.id,
        start_ms=0,
        end_ms=15_000,
        title="Fixture candidate",
    )
    db.add_all([transcript, candidate])
    db.flush()
    clip_path = settings.media_root / "clips" / "delete-fixture.mp4"
    clip = Clip(
        id="delete-fixture",
        video_id=video.id,
        candidate_id=candidate.id,
        start_ms=0,
        end_ms=15_000,
        duration_ms=15_000,
        title="Fixture clip",
        file_path=str(clip_path),
        status="ready",
    )
    db.add(clip)
    db.flush()
    job = Job(job_type="RENDER_CLIP", video_id=video.id, clip_id=clip.id)
    db.add(job)
    db.commit()
    video_id = video.id
    transcript_id = transcript.id
    candidate_id = candidate.id
    clip_id = clip.id
    job_id = job.id

    transcript_path = settings.media_root / "transcripts" / f"{video_id}.json"
    cache_path = settings.media_root / "cache" / video_id / "source.mp4"
    render_temp_path = settings.media_root / "temp" / f"render-{clip_id}" / "subtitles.ass"
    transcribe_temp_path = settings.media_root / "temp" / f"transcribe-{video_id}" / "audio.m4a"
    for path in (clip_path, transcript_path, cache_path, render_temp_path, transcribe_temp_path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")

    response = client.delete(f"/api/v1/videos/{video_id}")

    assert response.status_code == 204
    db.expunge_all()
    assert db.get(Video, video_id) is None
    assert db.get(TranscriptSegment, transcript_id) is None
    assert db.get(ClipCandidate, candidate_id) is None
    assert db.get(Clip, clip_id) is None
    assert db.get(Job, job_id) is None
    for path in (clip_path, transcript_path, cache_path, render_temp_path, transcribe_temp_path):
        assert not path.exists()


def test_delete_missing_video_returns_not_found(client) -> None:
    response = client.delete("/api/v1/videos/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "video_not_found"


def test_system_status_is_local_only(client) -> None:
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    assert response.json()["local_only"] is True
    assert response.json()["host"] == "127.0.0.1"
