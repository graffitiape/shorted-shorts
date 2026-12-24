from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlparse

import yt_dlp
from yt_dlp.networking.impersonate import ImpersonateTarget


YOUTUBE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


class YouTubeError(RuntimeError):
    pass


class UnsupportedYouTubeUrl(YouTubeError):
    pass


class VideoTooLong(YouTubeError):
    pass


@dataclass(slots=True)
class VideoMetadata:
    video_id: str
    canonical_url: str
    title: str
    channel_name: str
    thumbnail_url: str | None
    duration_seconds: int
    raw_info: dict


def _youtube_dl_options(**overrides: object) -> dict:
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 30,
        # Python's networking stack can wait on an unreachable IPv6 route instead
        # of falling back as quickly as a browser. Bind yt-dlp to IPv4 so media
        # downloads use the route that is available on this machine.
        "source_address": "0.0.0.0",
        # curl-cffi gives yt-dlp the same browser-compatible HTTP behavior that
        # succeeds here when the standard urllib handler stalls on YouTube.
        "impersonate": ImpersonateTarget.from_str("chrome"),
    }
    options.update(overrides)
    return options


def normalize_youtube_url(value: str) -> tuple[str, str]:
    value = value.strip()
    try:
        parsed = urlparse(value)
    except ValueError as error:
        raise UnsupportedYouTubeUrl("This is not a supported YouTube URL.") from error
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError as error:
        raise UnsupportedYouTubeUrl("This is not a supported YouTube URL.") from error
    if (
        parsed.scheme not in {"http", "https"}
        or host not in YOUTUBE_HOSTS
        or (port is not None and port not in {80, 443})
    ):
        raise UnsupportedYouTubeUrl("This is not a supported YouTube URL.")

    video_id: str | None = None
    if host == "youtu.be":
        parts = [part for part in parsed.path.split("/") if part]
        video_id = parts[0] if parts else None
    else:
        parts = [part for part in parsed.path.split("/") if part]
        if parsed.path.rstrip("/") == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif len(parts) >= 2 and parts[0] in {"shorts", "embed", "live"}:
            video_id = parts[1]

    if not video_id or not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        raise UnsupportedYouTubeUrl("This is not a supported YouTube URL.")
    return video_id, f"https://www.youtube.com/watch?v={video_id}"


def _extract_info(canonical_url: str) -> dict:
    options = _youtube_dl_options(
        skip_download=True,
    )
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            return downloader.extract_info(canonical_url, download=False)
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError("YouTube metadata could not be retrieved.") from error


async def fetch_metadata(canonical_url: str, max_duration_minutes: int) -> VideoMetadata:
    info = await asyncio.to_thread(_extract_info, canonical_url)
    duration = int(info.get("duration") or 0)
    if duration <= 0:
        raise YouTubeError("YouTube did not provide a valid video duration.")
    if duration > max_duration_minutes * 60:
        raise VideoTooLong(f"This video exceeds the {max_duration_minutes}-minute source limit.")
    return VideoMetadata(
        video_id=str(info.get("id") or normalize_youtube_url(canonical_url)[0]),
        canonical_url=canonical_url,
        title=str(info.get("title") or "Untitled video"),
        channel_name=str(info.get("channel") or info.get("uploader") or "Unknown channel"),
        thumbnail_url=info.get("thumbnail"),
        duration_seconds=duration,
        raw_info=info,
    )


def cached_source_video(directory: Path) -> Path | None:
    return next(
        (
            item
            for item in directory.glob("source.*")
            if item.stem == "source" and item.suffix not in {".part", ".ytdl", ".temp"} and item.is_file()
        ),
        None,
    )


def _download_source(canonical_url: str, output_directory: Path) -> Path:
    output_directory.mkdir(parents=True, exist_ok=True)
    # A preview and the worker can share the cache. Publish only a fully merged
    # file so either process can safely open it while another is downloading.
    try:
        with TemporaryDirectory(prefix=".download-", dir=output_directory) as directory:
            staging = Path(directory)
            options = _youtube_dl_options(
                format="bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                merge_output_format="mp4",
                outtmpl=str(staging / "source.%(ext)s"),
            )
            with yt_dlp.YoutubeDL(options) as downloader:
                downloader.extract_info(canonical_url, download=True)
            source = cached_source_video(staging)
            if source:
                return source.replace(output_directory / source.name)
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError("The source video could not be downloaded.") from error
    raise YouTubeError("The source video download did not produce a usable file.")


async def download_source_video(canonical_url: str, output_directory: Path) -> Path:
    return await asyncio.to_thread(_download_source, canonical_url, output_directory)


def _download_audio(canonical_url: str, output_directory: Path) -> Path:
    output_directory.mkdir(parents=True, exist_ok=True)
    options = _youtube_dl_options(
        format="bestaudio/best",
        outtmpl=str(output_directory / "audio.%(ext)s"),
    )
    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.extract_info(canonical_url, download=True)
        for candidate in output_directory.glob("audio.*"):
            if candidate.suffix not in {".part", ".ytdl"}:
                return candidate
    except yt_dlp.utils.DownloadError as error:
        raise YouTubeError("The audio track could not be downloaded for transcription.") from error
    raise YouTubeError("The audio download did not produce a usable file.")


async def download_audio(canonical_url: str, output_directory: Path) -> Path:
    return await asyncio.to_thread(_download_audio, canonical_url, output_directory)
