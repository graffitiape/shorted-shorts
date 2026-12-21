from __future__ import annotations

import textwrap
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class SubtitleSegment:
    start_ms: int
    end_ms: int
    text: str


def shift_segments_for_clip(
    segments: list[SubtitleSegment], clip_start_ms: int, clip_end_ms: int
) -> list[SubtitleSegment]:
    shifted: list[SubtitleSegment] = []
    clip_duration = clip_end_ms - clip_start_ms
    for segment in sorted(segments, key=lambda item: (item.start_ms, item.end_ms)):
        if segment.end_ms <= clip_start_ms or segment.start_ms >= clip_end_ms:
            continue
        start = max(0, segment.start_ms - clip_start_ms)
        end = min(clip_duration, segment.end_ms - clip_start_ms)
        if end > start:
            current = SubtitleSegment(start_ms=start, end_ms=end, text=segment.text)
            while shifted and shifted[-1].end_ms > current.start_ms:
                shifted[-1].end_ms = current.start_ms
                if shifted[-1].end_ms > shifted[-1].start_ms:
                    break
                shifted.pop()
            shifted.append(current)
    return shifted


def _ass_time(milliseconds: int) -> str:
    centiseconds = max(0, milliseconds // 10)
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    seconds, centiseconds = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"


def _ass_escape(text: str) -> str:
    clean = " ".join(
        text.replace("\\", r"\\").replace("{", "(").replace("}", ")").split()
    )
    lines = textwrap.wrap(clean, width=38, break_long_words=False, break_on_hyphens=False)
    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])]
    return r"\N".join(lines)


def generate_ass(
    output_path: Path,
    segments: list[SubtitleSegment],
    font_size: int,
    position: str,
    width: int = 1080,
    height: int = 1920,
) -> None:
    alignment = {"bottom": 2, "middle": 5, "top": 8}.get(position, 2)
    margin_v = 230 if position == "bottom" else 100
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Mobile,Arial,{font_size},&H00FFFFFF,&H000000FF,&H00101825,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,{alignment},80,80,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = [
        f"Dialogue: 0,{_ass_time(item.start_ms)},{_ass_time(item.end_ms)},Mobile,,0,0,0,,{_ass_escape(item.text)}"
        for item in segments
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
