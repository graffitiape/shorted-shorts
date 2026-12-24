from __future__ import annotations

import json
import re
import textwrap
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Protocol


# YouTube speaker markers also occur mid-cue and as encoded HTML entities.
_SPEAKER = re.compile(r"(?:(?:>|&(?:amp;)?(?:gt|#0*62|#x0*3e);)[ \t]*){2,}", re.I)


# Only whole hesitation tokens and explicitly labelled sounds are noise.
# Keep short Albanian words (e, a, më, po, jo, hë), quoted letters and names.
_HESITATION = re.compile(
    r"(?:ë+(?:h+ë*m*|m+)?|u+h+m*|u+m+|eh+m+|ehh+|h+m+|m+h+m+|m{2,})([.,;:!?…]*)", re.I
)
_SOUND = re.compile(
    r"[\[(]\s*(?:të qeshura|kruan fytin|merr frymë(?: me vështirësi)?|kollë|turfullon|"
    r"brohoritje|duartrokitje|muzikë|laughter|laughs|clears throat|coughs?|music|applause)"
    r"\s*[\])][.,;:!?…]*", re.I
)
_LETTER_CONTEXT = re.compile(r"(?:shkronj|germ|zanor|tingull)\w*:?|letter:?", re.I)


def clean_subtitle(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = " ".join(_SOUND.sub(" ", _SPEAKER.sub(" ", text)).split())
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"([,!?;])(?=[^\W\d_])", r"\1 ", text)
    words: list[str] = []
    for token in text.split():
        match = _HESITATION.fullmatch(token)
        if not match or (words and _LETTER_CONTEXT.fullmatch(words[-1])):
            words.append(token)
            continue
        # A final hesitation can carry the sentence punctuation. Never append
        # its question mark to an already complete sentence ("sekondë. Ë?").
        mark = match[1]
        if words and mark in (".", "?", "!") and not words[-1].endswith((".", "?", "!", "…")):
            words[-1] = words[-1].rstrip(",;:") + mark
    return " ".join(words)


# Apply only to provider output. Source punctuation, manual edits, apostrophes
# in contractions and numeric separators (12:30, 2,5) stay intact.
_QUOTES = '"“”„«»'
_COMMA = re.compile(r"(?<!\d),|,(?!\d)")


def clean_subtitle_correction(original: str, proposed: str) -> str:
    value = clean_subtitle(proposed)
    if not any(mark in original for mark in _QUOTES):
        value = value.translate(str.maketrans("", "", _QUOTES))
    if ":" not in original:
        value = re.sub(r"(?<!\d):|:(?!\d)", " ", value)
    if ";" not in original:
        value = value.replace(";", " ")
    if "—" not in original and "–" not in original:
        value = re.sub(r"(?<!\d)[—–]|[—–](?!\d)", " ", value)
    if not original.endswith(","):
        value = value.rstrip(",")
    # Avoid a cluster of editorial commas around a reported phrase.
    if any(mark in proposed for mark in _QUOTES) and not _COMMA.search(original) and len(_COMMA.findall(value)) > 1:
        value = _COMMA.sub("", value)
    value = clean_subtitle(value)
    # Discard incidental capitalization from an inserted direct quotation.
    if value.casefold() == original.casefold() and value != proposed:
        return original
    return value


@dataclass(slots=True)
class SubtitleSegment:
    start_ms: int
    end_ms: int
    text: str
    id: str = ""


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
            current = SubtitleSegment(start, end, clean_subtitle(segment.text), segment.id)
            while shifted and shifted[-1].end_ms > current.start_ms:
                shifted[-1].end_ms = current.start_ms
                if shifted[-1].end_ms > shifted[-1].start_ms:
                    break
                shifted.pop()
            shifted.append(current)
    return [cue for cue in shifted if cue.text]


class TimedText(Protocol):
    id: str
    start_ms: int
    end_ms: int
    text: str


# A brief start of the next sentence, not a whole sentence or a long clause.
_TAIL = re.compile(r"""(?P<sentence>.+?[.!?][’”"»)]*) (?P<opening>[^.!?…]{1,22})$""")
_ABBREVIATION = re.compile(
    r"(?:\b(?:dr|prof|mr|mrs|ms|z|znj|nr|fig|shk|p\.sh|etj)|\b[^\W\d_]|\.\.)\.$", re.I
)


def _align_pair(left: SubtitleSegment, right: SubtitleSegment, end: int | None) -> None:
    if left.end_ms != right.start_ms:
        return
    match = _TAIL.fullmatch(left.text)
    if not match:
        return
    sentence, opening = match.groups()
    if _ABBREVIATION.search(sentence) or len(opening.split()) > 4:
        return
    first = opening.lstrip('“"«‘(')
    if not first or not first[0].isupper():
        return
    # Removing a filler can make the preceding sentence shorter in characters
    # even when both phrases have the same number of words.
    if len(opening) > len(sentence) and len(opening.split()) > len(sentence.split()):
        return
    combined = f"{opening} {right.text}"
    if len(combined) > 64 or len(textwrap.wrap(combined, width=36)) > 2:
        return

    # Captions have cue times, not word times. Estimate just the shared cut,
    # bounded so the first line is still readable and the outer times stay put.
    duration = left.end_ms - left.start_ms
    advance = min(700, round(duration * len(opening) / len(left.text)))
    cut = left.end_ms - advance
    if cut - left.start_ms < 800:
        return
    # A pre-existing cut through the opening must not pull an entire later
    # sentence into the final fraction of a second.
    if end is not None and cut < end <= right.start_ms:
        return
    left.text, right.text = sentence, combined
    left.end_ms = right.start_ms = cut


def sentence_cues(
    rows: Iterable[TimedText], start: int = 0, end: int | None = None, *,
    original_edits: dict[str, str] | None = None,
) -> list[SubtitleSegment]:
    """Align on the source timeline before clipping, preserving explicit cut boundaries."""
    edits = original_edits or {}
    source = []
    speaker_starts = set()
    for row in rows:
        source.append(SubtitleSegment(row.start_ms, row.end_ms, edits.get(row.id, row.text), row.id))
        if _SPEAKER.match(row.text.lstrip()):
            speaker_starts.add(row.id)
    if not source:
        return []
    cues = shift_segments_for_clip(source, 0, max(row.end_ms for row in source))
    for left, right in zip(cues, cues[1:]):
        if right.start_ms <= start or (right.id in speaker_starts and right.text[0].isupper()):
            continue
        _align_pair(left, right, end)
    return cues


def encode_clip_edits(rows: list[TimedText], cues: list[SubtitleSegment], edits: dict[str, str]) -> str:
    # A correction to a reflowed cue belongs to its displayed words. Older
    # corrections were entered against the original YouTube lines.
    originals = {row.id: clean_subtitle(row.text) for row in rows if row.id in edits}
    if any(cue.id in originals and originals[cue.id] != cue.text for cue in cues):
        return json.dumps({"sentence_edits": edits}, ensure_ascii=False)
    return json.dumps(edits, ensure_ascii=False)


def clip_cues(rows: Iterable[TimedText], start: int, end: int,
              edits_json: str | None = None) -> list[SubtitleSegment]:
    stored = json.loads(edits_json or "{}")
    edits = stored.get("sentence_edits")
    cues = sentence_cues(rows, start, end, original_edits=stored if edits is None else None)
    if edits:
        for cue in cues:
            cue.text = edits.get(cue.id, cue.text)
    return shift_segments_for_clip(cues, start, end)


def readable_segments(segments: list[SubtitleSegment]) -> list[SubtitleSegment]:
    """Distribute long transcript cues across their own interval, never into the next cue."""
    result = []
    for cue in segments:
        lines = textwrap.wrap(cue.text, width=36, break_on_hyphens=False)
        parts = [" ".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]
        total = sum(map(len, parts))
        start, used = cue.start_ms, 0
        for i, part in enumerate(parts):
            used += len(part)
            end = cue.start_ms + round((cue.end_ms - cue.start_ms) * used / total)
            if end > start:
                result.append(SubtitleSegment(start, end, part, f"{cue.id}:{i}" if i else cue.id))
            start = end
    return result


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
    if len(lines) >= 2:
        # Prefer a sentence break or a balanced pair over a lone trailing word.
        breaks = [i for i, char in enumerate(clean) if char == " " and max(i, len(clean) - i - 1) <= 38]
        if breaks:
            cut = min(breaks, key=lambda i: (clean[i - 1] not in ".!?", abs(2 * i - len(clean))))
            lines = [clean[:cut], clean[cut + 1:]]
        else:
            lines = [lines[0], " ".join(lines[1:])]
    return r"\N".join(lines)


def generate_ass(
    output_path: Path,
    segments: list[SubtitleSegment],
    font_size: int,
    position: str,
    width: int = 1080,
    height: int = 1920,
    *, bottom_margin: int | None = None, background_opacity: int = 0,
) -> None:
    alignment = {"bottom": 2, "middle": 5, "top": 8}.get(position, 2)
    margin_v = bottom_margin if bottom_margin is not None else (230 if position == "bottom" else 100)
    # libass BorderStyle 4 draws one box around the entire cue. Its shadow
    # size gives the box padding, and ASS alpha runs from opaque to clear.
    if background_opacity:
        back = f"&H{round(255 * (100 - background_opacity) / 100):02X}000000"
        border = "4,2,10"
    else:
        back, border = "&H80000000", "1,4,1"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Mobile,Arial,{font_size},&H00FFFFFF,&H000000FF,&H00101825,{back},-1,0,0,0,100,100,0,0,{border},{alignment},80,80,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = [
        f"Dialogue: 0,{_ass_time(item.start_ms)},{_ass_time(item.end_ms)},Mobile,,0,0,0,,{_ass_escape(text)}"
        for item in segments if (text := clean_subtitle(item.text))
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
