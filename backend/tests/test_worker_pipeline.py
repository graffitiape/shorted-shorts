from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import ClipCandidate, Job, TranscriptSegment, Video
from app.services.jobs import enqueue_job
from app.services.transcription import NormalizedSegment
from app.services.youtube import VideoMetadata
from app.settings import get_settings
from app.worker.main import Worker


async def fake_metadata(url: str, _limit: int) -> VideoMetadata:
    return VideoMetadata(
        video_id="dQw4w9WgXcQ",
        canonical_url=url,
        title="Mocked YouTube briefing",
        channel_name="Fixture channel",
        thumbnail_url="https://i.ytimg.com/fixture.jpg",
        duration_seconds=60,
        raw_info={},
    )


async def fake_captions(_metadata: VideoMetadata):
    return (
        "youtube_manual",
        [
            NormalizedSegment(0, 0, 20_000, "The speaker introduces the proposal clearly."),
            NormalizedSegment(1, 20_000, 40_000, "What happened? The source provides the relevant explanation."),
            NormalizedSegment(2, 40_000, 60_000, "The speaker completes the thought without added claims."),
        ],
    )


@pytest.mark.parametrize(("focus", "prompt", "first"), [
    (False, "", 0), (True, "", 20_000), (True, "Find added claims", 40_000),
])
async def test_mocked_youtube_to_candidate_worker_flow(client, db, monkeypatch, focus, prompt, first) -> None:
    monkeypatch.setattr("app.worker.main.fetch_metadata", fake_metadata)
    monkeypatch.setattr("app.worker.main.retrieve_youtube_captions", fake_captions)
    payload = {"youtube_url": "https://youtu.be/dQw4w9WgXcQ", "rights_confirmed": True}
    if focus:
        payload.update(clickbait_focus=True, editorial_style="explainer")
    if prompt:
        payload["clip_prompt"] = f"  {prompt}  "
    response = client.post("/api/v1/videos", json=payload)
    assert response.status_code == 201
    assert response.json()["editorial_style"] == ("explainer" if focus else "curiosity")
    video = db.get(Video, response.json()["id"])
    path = f"/api/v1/videos/{video.id}"
    assert client.get(path).json()["clip_prompt"] == prompt
    assert client.get(path).json()["clickbait_focus"] is focus
    process_job = db.scalar(select(Job).where(Job.video_id == video.id, Job.job_type == "PROCESS_VIDEO"))
    db.expunge(process_job)

    worker = Worker()
    await worker.process_video(process_job)

    db.expire_all()
    stored_video = db.get(Video, video.id)
    assert stored_video is not None
    assert stored_video.transcript_source == "youtube_manual"
    assert len(list(db.scalars(select(TranscriptSegment).where(TranscriptSegment.video_id == video.id)))) == 3

    analysis_job = db.scalar(
        select(Job).where(Job.job_type == "ANALYZE_VIDEO", Job.video_id == video.id)
    )
    assert analysis_job is not None
    db.expunge(analysis_job)
    await worker.analyze_video(analysis_job)

    db.expire_all()
    assert db.get(Video, video.id).status == "ready"
    candidates = list(
        db.scalars(select(ClipCandidate).where(ClipCandidate.video_id == video.id))
    )
    assert candidates
    assert all(candidate.source == "ai" for candidate in candidates)
    picks = client.get(path + "/candidates").json()
    assert picks[0]["start_ms"] == first

    analysis_job.status = "succeeded"
    db.add(analysis_job)
    db.commit()
    url = path + "/analyze"
    assert client.post(url, params={"editorial_style": "invalid"}).status_code == 422
    assert client.post(url, json={"clip_prompt": "a" * 2001}).status_code == 422
    assert client.post(url, params={"clickbait_focus": not focus, "editorial_style": "human"},
                       json={"clip_prompt": "  Pyetje për çmimet  "}).status_code == 202
    assert client.post(url, json={"clip_prompt": "change while running"}).status_code == 409
    assert client.post(url, params={"editorial_style": "bold"}).status_code == 409
    assert client.get(path).json()["editorial_style"] == "human"
    assert client.get(path).json()["clickbait_focus"] is not focus
    assert client.post(url, params={"clickbait_focus": focus}).status_code == 409
    assert client.post(url).status_code == 202
    assert client.get(path).json()["clickbait_focus"] is not focus
    assert client.get(path).json()["clip_prompt"] == "Pyetje për çmimet"
    queued = db.scalar(select(Job).where(Job.job_type == "ANALYZE_VIDEO", Job.status == "queued"))
    queued.status = "succeeded"
    db.commit()
    assert client.post(url, json={"clip_prompt": "  "}).status_code == 202
    assert client.get(path).json()["clip_prompt"] == ""


async def test_processing_stops_without_artifacts_if_video_is_deleted(db, monkeypatch) -> None:
    monkeypatch.setattr("app.worker.main.fetch_metadata", fake_metadata)
    video = Video(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        rights_confirmed=True,
    )
    db.add(video)
    db.flush()
    video_id = video.id
    process_job = enqueue_job(db, "PROCESS_VIDEO", video_id=video_id)
    db.commit()
    db.expunge(process_job)

    async def delete_video_before_returning_captions(metadata: VideoMetadata):
        stored_video = db.get(Video, video_id)
        assert stored_video is not None
        db.delete(stored_video)
        db.commit()
        return await fake_captions(metadata)

    monkeypatch.setattr(
        "app.worker.main.retrieve_youtube_captions",
        delete_video_before_returning_captions,
    )

    await Worker().process_video(process_job)

    db.expunge_all()
    transcript_path = get_settings().media_root / "transcripts" / f"{video_id}.json"
    assert db.get(Video, video_id) is None
    assert not transcript_path.exists()
    assert not list(db.scalars(select(TranscriptSegment).where(TranscriptSegment.video_id == video_id)))
    assert not list(db.scalars(select(Job).where(Job.video_id == video_id)))
