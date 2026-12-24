import pytest

from app.api.candidates import preview_inputs
from app.models import Clip, ClipCandidate, Post, TranscriptSegment, Video
from app.schemas.api import RenderRequest
from app.services.subtitles import SubtitleSegment, clean_subtitle, clip_cues, generate_ass, sentence_cues
from app.services.transcription import normalize_segments


@pytest.mark.parametrize(("raw", "expected"), [
    ("Ja një sekondë. Ë?", "Ja një sekondë."),
    ("Ja një sekondë. E\u0308? Dikush më shkruan", "Ja një sekondë. Dikush më shkruan"),
    (">> Hm, hm. Ëhë. Ëë... Ëhm, hmm.", ""),
    ("Ëh, do të flasim ë për këtë çështje.", "do të flasim për këtë çështje."),
    ("Pra, ëh, e zeza jonë", "Pra, e zeza jonë"),
    ("A ka ikur, ëh?", "A ka ikur?"),
    ("[kruan fytin] një [të qeshura] protestë civile", "një protestë civile"),
    ("Um, [music] uh, here we go.", "here we go."),
    ("Hë? Po. Jo! A e dëgjove? Është më mirë.", "Hë? Po. Jo! A e dëgjove? Është më mirë."),
    ("Shkronja Ë dhe “ë” në [Tiranë].", "Shkronja Ë dhe “ë” në [Tiranë]."),
])
def test_noise_cleanup_only_removes_standalone_sounds(raw, expected):
    assert clean_subtitle(raw) == expected
    assert clean_subtitle(expected) == expected


def test_noise_before_a_new_sentence_preserves_the_break_and_original_text(tmp_path):
    source = [
        SubtitleSegment(5127347, 5133187, ">> Ja një sekondë. Ë? Dikush më shkruan", "first"),
        SubtitleSegment(5129867, 5137187, "tani Arlind që jemi votues të Arlindit", "next"),
    ]
    first, second = sentence_cues(source)
    assert first.text == "Ja një sekondë."
    assert second.text == "Dikush më shkruan tani Arlind që jemi votues të Arlindit"
    assert first.end_ms == second.start_ms
    assert "Ë?" in source[0].text
    path = tmp_path / "sample.ass"
    generate_ass(path, clip_cues(source, 5127347, 5133187), 52, "bottom")
    assert "Ja një sekondë." in path.read_text() and "Ë?" not in path.read_text()


def test_noise_only_lines_keep_a_gap_for_old_and_new_captions():
    rows = [dict(start=0, end=4, text="E para."), dict(start=1, end=4, text=">> Ëh."),
            dict(start=2, end=5, text="E dyta.")]
    existing = sentence_cues([
        SubtitleSegment(row["start"] * 1000, row["end"] * 1000, row["text"], str(i))
        for i, row in enumerate(rows)
    ])
    for cues in (existing, normalize_segments(rows)):
        assert [(cue.start_ms, cue.end_ms, cue.text) for cue in cues] == [
            (0, 1000, "E para."), (2000, 5000, "E dyta."),
        ]


def sample():
    # The source has rolling YouTube cues. Only the next start identifies the visible end.
    return [
        SubtitleSegment(5137187, 5140987, "kemi votuar Arlind Qorin. Por po", "left"),
        SubtitleSegment(5139507, 5144387, "shikojmë thotë që Arlindi nuk po", "right"),
        SubtitleSegment(5140987, 5146069, "distancohet nga dhuna.", "last"),
    ]


def test_sentence_starts_a_fresh_cue_and_keeps_the_audio_window(tmp_path):
    source = sample()
    left, right, last = sentence_cues(source)
    assert left.text == "kemi votuar Arlind Qorin."
    assert right.text == "Por po shikojmë thotë që Arlindi nuk po"
    assert left.start_ms == 5137187 and last.end_ms == 5146069
    assert 5138807 <= left.end_ms == right.start_ms < 5139507
    assert right.end_ms == last.start_ms == 5140987
    assert source == sample()
    assert " ".join(c.text for c in source) == " ".join(c.text for c in (left, right, last))

    # Existing cuts keep their original edge words. New cuts honor the new shared boundary.
    assert clip_cues(source, left.start_ms, 5139507)[0].text == source[0].text
    assert clip_cues(source, 5139507, last.end_ms)[0].text == source[1].text
    assert [c.text for c in clip_cues(source, left.start_ms, left.end_ms)] == [left.text]
    excerpt = clip_cues(source, right.start_ms, right.end_ms)
    assert [c.text for c in excerpt] == [right.text]
    path = tmp_path / "sample.ass"
    generate_ass(path, excerpt, 52, "bottom")
    assert r"Por po shikojmë thotë\Nqë Arlindi nuk po" in path.read_text()


@pytest.mark.parametrize(("first", "second", "end"), [
    ("I spoke to Dr. Arlind", "about the interview.", 2000),
    ("The price was 4.50 euros.", "Here is why.", 2000),
    ("Kjo mbaroi. Por po", ">> Tani flas unë.", 2000),
    ("Përfundoi. Por", "ende presim.", 1200),  # pause
    ("Kjo mbaroi. Por", "ende presim.", 2100),  # too short after normalizing below
    ("Kjo mbaroi. Por", "fjalë " * 11 + "fundi.", 2000),
])
def test_conservative_boundaries(first, second, end):
    start = 1300 if end == 2100 else 0
    left, right = sentence_cues([
        SubtitleSegment(start, end, first, "one"), SubtitleSegment(2000, 4000, second, "two")
    ])
    assert left.text == first and right.text == second.removeprefix(">> ")
    assert right.start_ms == 2000


def test_question_and_quoted_sentence():
    for sentence in ("Si të distancohemi nga dhuna?", "Ai tha “Po!”"):
        left, right = sentence_cues([
            SubtitleSegment(0, 2000, sentence + " Po të", "one"),
            SubtitleSegment(2000, 4000, "ishte ndryshe.", "two"),
        ])
        assert left.text == sentence and right.text == "Po të ishte ndryshe."


@pytest.mark.parametrize("edited", ["left", "right"])
def test_transcript_clip_preview_and_post_agree_after_one_sided_edit(client, db, edited):
    video = Video(id="v", youtube_video_id="test", youtube_url="https://youtu.be/test",
                  duration_seconds=5200, rights_confirmed=True)
    pick = ClipCandidate(id="pick", video=video, title="Test", start_ms=5137187, end_ms=5146069)
    db.add_all([video, pick])
    for i, line in enumerate(sample()):
        db.add(TranscriptSegment(id=line.id, video=video, segment_index=i,
                                 start_ms=line.start_ms, end_ms=line.end_ms, text=line.text))
    db.commit()
    lines = client.get("/api/v1/videos/v/transcript").json()
    assert lines[0]["text"] == "kemi votuar Arlind Qorin."
    assert lines[1]["text"].startswith("Por po shikojmë")
    expected = {line["id"]: line["text"] for line in lines}
    expected[edited] = expected[edited].replace("kemi", "Kemi").replace("shikojmë", "shikojmë,")
    data = {"subtitle_edits": [{"segment_id": edited, "text": expected[edited]}]}
    preview, _, rows, _ = preview_inputs("pick", RenderRequest(**data))
    track = clip_cues(rows, preview.start_ms, preview.end_ms, preview.subtitle_edits_json)
    assert {cue.id: cue.text for cue in track} == expected
    result = client.post("/api/v1/candidates/pick/render", json=data)
    assert result.status_code == 202
    clip = db.get(Clip, result.json()["clip"]["id"])
    assert clip.subtitle_edits_json == preview.subtitle_edits_json
    db.add(Post(id="story", source=dict(kind="clip", video_id="v", clip_id=clip.id,
                start_ms=clip.start_ms, end_ms=clip.end_ms), design={}))
    db.commit()
    cues = client.get("/api/v1/posts/story/subtitles").json()
    assert {cue["id"]: cue["text"] for cue in cues} == expected
    assert cues[1]["start_ms"] == lines[1]["start_ms"] - clip.start_ms
    assert db.get(TranscriptSegment, "left").text.endswith("Por po")


def test_existing_original_line_corrections_are_reflowed_once():
    lines = clip_cues(sample(), 5137187, 5146069, '{"left":"Kemi votuar Arlind Qorin. Por po"}')
    assert lines[0].text == "Kemi votuar Arlind Qorin."
    assert lines[1].text.startswith("Por po shikojmë")
