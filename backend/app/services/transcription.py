from __future__ import annotations

import asyncio
import html
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.services.subtitles import clean_subtitle
from app.services.youtube import VideoMetadata, download_audio


@dataclass(slots=True)
class NormalizedSegment:
    segment_index: int
    start_ms: int
    end_ms: int
    text: str


class TranscriptionError(RuntimeError):
    pass


CAPTION_HOST_SUFFIXES = (".youtube.com", ".google.com", ".googlevideo.com", ".ytimg.com")
TIMESTAMP_PATTERN = re.compile(
    r"(?P<start>\d{2}:\d{2}:\d{2}[.,]\d{3})\s+-->\s+(?P<end>\d{2}:\d{2}:\d{2}[.,]\d{3})"
)
TAG_PATTERN = re.compile(r"<[^>]+>")


def _timestamp_ms(value: str) -> int:
    hours, minutes, rest = value.replace(",", ".").split(":")
    seconds, millis = rest.split(".")
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def normalize_segments(items: list[dict]) -> list[NormalizedSegment]:
    normalized: list[NormalizedSegment] = []
    for item in sorted(items, key=lambda entry: (float(entry["start"]), float(entry["end"]))):
        raw = str(item.get("text", ""))
        text = clean_subtitle(raw)
        start_ms = max(0, round(float(item["start"]) * 1000))
        end_ms = max(start_ms + 1, round(float(item["end"]) * 1000))
        # Keep a gap for a removed sound even when rolling captions overlap it.
        if not text and raw.strip() and normalized and normalized[-1].start_ms < start_ms:
            normalized[-1].end_ms = min(normalized[-1].end_ms, start_ms)
        if text:
            normalized.append(
                NormalizedSegment(
                    segment_index=len(normalized),
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=text,
                )
            )
    return normalized


def parse_json3(content: str) -> list[NormalizedSegment]:
    data = json.loads(content)
    items: list[dict] = []
    for event in data.get("events", []):
        text = "".join(segment.get("utf8", "") for segment in event.get("segs", []))
        start = int(event.get("tStartMs", 0)) / 1000
        duration = max(int(event.get("dDurationMs", 0)), 1) / 1000
        items.append({"start": start, "end": start + duration, "text": text})
    return normalize_segments(items)


def parse_vtt(content: str) -> list[NormalizedSegment]:
    lines = content.replace("\r\n", "\n").split("\n")
    items: list[dict] = []
    index = 0
    while index < len(lines):
        match = TIMESTAMP_PATTERN.search(lines[index])
        if not match:
            index += 1
            continue
        text_lines: list[str] = []
        index += 1
        while index < len(lines) and lines[index].strip():
            cleaned = TAG_PATTERN.sub("", lines[index])
            text_lines.append(html.unescape(cleaned))
            index += 1
        items.append(
            {
                "start": _timestamp_ms(match.group("start")) / 1000,
                "end": _timestamp_ms(match.group("end")) / 1000,
                "text": " ".join(text_lines),
            }
        )
    return normalize_segments(items)


def _choose_tracks(metadata: VideoMetadata) -> list[tuple[str, list[dict]]]:
    selected: list[tuple[str, list[dict]]] = []
    for source, tracks in (
        ("youtube_manual", metadata.raw_info.get("subtitles") or {}),
        ("youtube_auto", metadata.raw_info.get("automatic_captions") or {}),
    ):
        languages = [
            language
            for language, formats in tracks.items()
            if language != "live_chat" and formats
        ]
        if not languages:
            continue

        originals = [language for language in languages if language.endswith("-orig")]
        preferences = (
            [*originals, "en-orig", "en", *languages]
            if source == "youtube_auto"
            else ["en", "en-orig", *originals, *languages]
        )
        language = next(language for language in dict.fromkeys(preferences) if language in languages)
        formats = tracks.get(language) or []
        ordered = sorted(formats, key=lambda item: {"json3": 0, "vtt": 1}.get(item.get("ext"), 5))
        if ordered:
            selected.append((source, ordered))
    return selected


def _valid_caption_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"youtube.com", "google.com", "googlevideo.com", "ytimg.com"} or host.endswith(
        CAPTION_HOST_SUFFIXES
    )


async def retrieve_youtube_captions(metadata: VideoMetadata) -> tuple[str, list[NormalizedSegment]] | None:
    selected_tracks = _choose_tracks(metadata)
    if not selected_tracks:
        return None

    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0", retries=2)
    async with httpx.AsyncClient(transport=transport, follow_redirects=True, timeout=30) as client:
        for source, formats in selected_tracks:
            for track in formats:
                url = track.get("url")
                if not url or not _valid_caption_host(url):
                    continue
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                    if not _valid_caption_host(str(response.url)):
                        continue
                    extension = track.get("ext")
                    segments = parse_json3(response.text) if extension == "json3" else parse_vtt(response.text)
                    if segments:
                        return source, segments
                except (httpx.HTTPError, ValueError, json.JSONDecodeError):
                    continue
    return None


def _transcribe_audio(audio_path: Path, model_name: str) -> list[NormalizedSegment]:
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel(model_name, device="cpu", compute_type="int8")
        segments, _info = model.transcribe(str(audio_path), vad_filter=True)
        return normalize_segments(
            [
                {"start": segment.start, "end": segment.end, "text": segment.text}
                for segment in segments
            ]
        )
    except Exception as error:
        raise TranscriptionError("Local transcription failed.") from error


async def transcribe_with_whisper(
    canonical_url: str, temporary_directory: Path, model_name: str
) -> list[NormalizedSegment]:
    audio_path = await download_audio(canonical_url, temporary_directory)
    return await asyncio.to_thread(_transcribe_audio, audio_path, model_name)


def save_transcript(path: Path, segments: list[NormalizedSegment]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps([asdict(segment) for segment in segments], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary.replace(path)
