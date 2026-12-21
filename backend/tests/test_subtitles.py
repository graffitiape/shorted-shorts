from app.services.subtitles import SubtitleSegment, generate_ass, shift_segments_for_clip


def test_shifts_and_clips_subtitle_timestamps() -> None:
    result = shift_segments_for_clip(
        [
            SubtitleSegment(start_ms=12_000, end_ms=15_000, text="Before and in"),
            SubtitleSegment(start_ms=15_000, end_ms=19_000, text="Inside"),
            SubtitleSegment(start_ms=23_000, end_ms=26_000, text="In and after"),
        ],
        14_000,
        24_000,
    )
    assert [(item.start_ms, item.end_ms) for item in result] == [(0, 1000), (1000, 5000), (9000, 10000)]


def test_sorts_and_removes_rolling_caption_overlaps() -> None:
    result = shift_segments_for_clip(
        [
            SubtitleSegment(start_ms=39_000, end_ms=41_640, text="Next caption"),
            SubtitleSegment(start_ms=37_320, end_ms=40_440, text="Previous caption"),
            SubtitleSegment(start_ms=40_440, end_ms=43_720, text="Final caption"),
        ],
        0,
        45_000,
    )

    assert [(item.start_ms, item.end_ms, item.text) for item in result] == [
        (37_320, 39_000, "Previous caption"),
        (39_000, 40_440, "Next caption"),
        (40_440, 43_720, "Final caption"),
    ]


def test_keeps_only_the_latest_caption_when_start_times_match() -> None:
    result = shift_segments_for_clip(
        [
            SubtitleSegment(start_ms=1_000, end_ms=4_000, text="Superseded"),
            SubtitleSegment(start_ms=1_000, end_ms=5_000, text="Visible"),
        ],
        0,
        6_000,
    )

    assert [(item.start_ms, item.end_ms, item.text) for item in result] == [
        (1_000, 5_000, "Visible")
    ]


def test_generates_valid_ass_file(tmp_path) -> None:
    path = tmp_path / "captions.ass"
    generate_ass(
        path,
        [SubtitleSegment(start_ms=5000, end_ms=9000, text="A faithful source sentence")],
        56,
        "bottom",
    )
    content = path.read_text()
    assert "[V4+ Styles]" in content
    assert "0:00:05.00,0:00:09.00" in content
    assert "A faithful source sentence" in content
