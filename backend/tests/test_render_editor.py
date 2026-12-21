import json

import pytest
from sqlalchemy import select

from app.models import Clip, ClipCandidate, Job, TranscriptSegment, Video


@pytest.fixture
def editor_candidate(db):
    video = Video(id="editor-video", youtube_url="https://youtu.be/dQw4w9WgXcQ", youtube_video_id="dQw4w9WgXcQ", duration_seconds=120, rights_confirmed=True)
    other = Video(id="other-video", youtube_url="https://youtu.be/Xp0g7R8BRgY", youtube_video_id="Xp0g7R8BRgY", duration_seconds=120, rights_confirmed=True)
    db.add_all([video, other])
    db.flush()
    candidate = ClipCandidate(id="editor-candidate", video_id=video.id, start_ms=0, end_ms=30000, title="Original title", suggested_caption="Original caption")
    db.add(candidate)
    db.add_all([
        TranscriptSegment(id="line-one", video_id=video.id, segment_index=0, start_ms=0, end_ms=10000, text="Original words."),
        TranscriptSegment(id="line-two", video_id=video.id, segment_index=1, start_ms=10000, end_ms=20000, text="A spelling mistke."),
        TranscriptSegment(id="outside", video_id=video.id, segment_index=2, start_ms=40000, end_ms=50000, text="Outside the clip."),
        TranscriptSegment(id="foreign-line", video_id=other.id, segment_index=0, start_ms=0, end_ms=20000, text="Another video."),
    ])
    db.commit()
    return candidate


def test_render_saves_final_range_and_clip_specific_corrections(client, db, editor_candidate):
    response = client.post(f"/api/v1/candidates/{editor_candidate.id}/render", json={
        "start_ms": 5234, "end_ms": 25001, "title": "Final title", "caption": "Final caption",
        "subtitle_edits": [{"segment_id": "line-two", "text": "  A spelling mistake. Është mirë.  "}],
    })
    assert response.status_code == 202
    clip_id = response.json()["clip"]["id"]
    db.expire_all()
    clip = db.get(Clip, clip_id)
    assert (clip.start_ms, clip.end_ms, clip.duration_ms) == (5234, 25001, 19767)
    assert json.loads(clip.subtitle_edits_json) == {"line-two": "A spelling mistake. Është mirë."}
    assert (editor_candidate.start_ms, editor_candidate.end_ms, editor_candidate.title, editor_candidate.suggested_caption) == (5234, 25001, "Final title", "Final caption")
    assert db.get(TranscriptSegment, "line-two").text == "A spelling mistke."
    assert db.scalar(select(Job).where(Job.clip_id == clip_id)).status == "queued"

    # A later render without corrections must keep the original source wording.
    second = client.post(f"/api/v1/candidates/{editor_candidate.id}/render", json={})
    assert second.status_code == 202
    assert json.loads(db.get(Clip, second.json()["clip"]["id"]).subtitle_edits_json) == {}
    assert json.loads(db.get(Clip, clip_id).subtitle_edits_json)["line-two"] == "A spelling mistake. Është mirë."


@pytest.mark.parametrize("changes", [
    {"subtitle_edits": [{"segment_id": "foreign-line", "text": "Edited"}]},
    {"subtitle_edits": [{"segment_id": "missing", "text": "Edited"}]},
    {"subtitle_edits": [{"segment_id": "outside", "text": "Edited"}]},
    {"subtitle_edits": [{"segment_id": "line-one", "text": " "}]},
    {"subtitle_edits": [{"segment_id": "line-one", "text": "a" * 4001}]},
    {"subtitle_edits": [{"segment_id": "line-one", "text": "One"}, {"segment_id": "line-one", "text": "Two"}]},
    {"start_ms": 25000, "end_ms": 5000},
    {"start_ms": 0, "end_ms": 90001},
])
def test_invalid_final_edits_do_not_change_candidate_or_queue_work(client, db, editor_candidate, changes):
    payload = {"start_ms": 5234, "end_ms": 25001, "title": "Must not save", **changes}
    response = client.post(f"/api/v1/candidates/{editor_candidate.id}/render", json=payload)
    assert response.status_code == 422
    db.expire_all()
    assert (editor_candidate.start_ms, editor_candidate.end_ms, editor_candidate.title) == (0, 30000, "Original title")
    assert not list(db.scalars(select(Clip)))
    assert not list(db.scalars(select(Job)))
