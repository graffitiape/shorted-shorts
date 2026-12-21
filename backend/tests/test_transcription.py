import json

from app.services.transcription import _choose_tracks, normalize_segments, parse_json3, parse_vtt
from app.services.youtube import VideoMetadata


def test_ignores_live_chat_and_prefers_original_automatic_captions() -> None:
    albanian = [{"ext": "json3", "url": "https://www.youtube.com/sq"}]
    metadata = VideoMetadata(
        video_id="Xp0g7R8BRgY",
        canonical_url="https://www.youtube.com/watch?v=Xp0g7R8BRgY",
        title="Fixture",
        channel_name="Fixture",
        thumbnail_url=None,
        duration_seconds=1,
        raw_info={
            "subtitles": {"live_chat": [{"ext": "json", "url": "https://www.youtube.com/chat"}]},
            "automatic_captions": {
                "en": [{"ext": "json3", "url": "https://www.youtube.com/en"}],
                "sq-orig": albanian,
            },
        },
    )

    assert _choose_tracks(metadata) == [("youtube_auto", albanian)]


def test_normalizes_transcript_timestamps_and_text() -> None:
    result = normalize_segments(
        [
            {"start": 2.25, "end": 4.0, "text": "  Hello   world  "},
            {"start": 0, "end": 1.2, "text": "Opening"},
        ]
    )
    assert [(item.segment_index, item.start_ms, item.end_ms, item.text) for item in result] == [
        (0, 0, 1200, "Opening"),
        (1, 2250, 4000, "Hello world"),
    ]


def test_parses_youtube_json3() -> None:
    content = json.dumps(
        {"events": [{"tStartMs": 1000, "dDurationMs": 2500, "segs": [{"utf8": "A "}, {"utf8": "sentence."}]}]}
    )
    result = parse_json3(content)
    assert result[0].start_ms == 1000
    assert result[0].end_ms == 3500
    assert result[0].text == "A sentence."


def test_parses_vtt() -> None:
    result = parse_vtt("WEBVTT\n\n00:00:01.000 --> 00:00:03.500\nA <b>useful</b> line.\n")
    assert result[0].start_ms == 1000
    assert result[0].end_ms == 3500
    assert result[0].text == "A useful line."
