from __future__ import annotations

import asyncio
import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.models import BrandSettings, Clip, TranscriptSegment, Video
from app.services.subtitles import SubtitleSegment, generate_ass, shift_segments_for_clip
from app.services.youtube import cached_source_video, download_source_video
from app.settings import Settings


class RenderingError(RuntimeError):
    pass


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def _filter_path(path: Path) -> str:
    return (
        str(path.resolve())
        .replace("\\", r"\\")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace(",", r"\,")
        .replace("[", r"\[")
        .replace("]", r"\]")
    )


async def ensure_source_video(video: Video, settings: Settings) -> Path:
    cache_directory = settings.media_root / "cache" / video.id
    existing = cached_source_video(cache_directory)
    if existing:
        return existing
    return await download_source_video(video.youtube_url, cache_directory)


def cleanup_expired_sources(settings: Settings) -> int:
    if not settings.source_video_cache_enabled:
        threshold = datetime.max.replace(tzinfo=UTC)
    else:
        threshold = datetime.now(UTC) - timedelta(hours=settings.source_video_retention_hours)
    removed = 0
    cache_root = settings.media_root / "cache"
    for item in cache_root.glob("*/source.*"):
        modified = datetime.fromtimestamp(item.stat().st_mtime, UTC)
        if modified < threshold:
            removed += item.stat().st_size
            item.unlink(missing_ok=True)
    return removed


def _video_filter(width: int, height: int, framing_mode: str, blur: float) -> list[str]:
    if framing_mode == "center_crop":
        return [
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height}[base]"
        ]
    return [
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma={blur}[bg]",
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease[fg]",
        "[bg][fg]overlay=(W-w)/2:(H-h)/2[base]",
    ]


async def render_clip(
    clip: Clip,
    video: Video,
    transcript_segments: list[TranscriptSegment],
    brand: BrandSettings,
    settings: Settings,
    source_path: Path | None = None,
    *,
    preview_directory: Path | None = None,
) -> Path:
    if not ffmpeg_available():
        raise RenderingError("FFmpeg was not found. Install FFmpeg and restart Media Hub.")
    source_path = source_path or await ensure_source_video(video, settings)
    width, height = settings.render_width, settings.render_height
    preview = preview_directory is not None
    if preview_directory is not None:
        output_path = preview_directory / "preview.mp4"
        temporary_directory = preview_directory / "work"
        scale = min(1, 360 / width, 640 / height)
        width = max(2, round(width * scale / 2) * 2)
        height = max(2, round(height * scale / 2) * 2)
    else:
        output_path = settings.media_root / "clips" / f"{clip.id}.mp4"
        temporary_directory = settings.media_root / "temp" / f"render-{clip.id}"
    temporary_directory.mkdir(parents=True, exist_ok=True)
    subtitle_path = temporary_directory / "subtitles.ass"
    scale = width / settings.render_width

    filters = _video_filter(width, height, clip.framing_mode, 30 * scale)
    current = "base"
    if clip.subtitle_enabled:
        subtitle_edits = json.loads(clip.subtitle_edits_json or "{}")
        shifted = shift_segments_for_clip(
            [
                SubtitleSegment(start_ms=item.start_ms, end_ms=item.end_ms, text=subtitle_edits.get(item.id, item.text))
                for item in transcript_segments
            ],
            clip.start_ms,
            clip.end_ms,
        )
        generate_ass(
            subtitle_path,
            shifted,
            brand.subtitle_font_size,
            brand.subtitle_position,
            settings.render_width,
            settings.render_height,
        )
        filters.append(f"[{current}]ass='{_filter_path(subtitle_path)}'[subtitled]")
        current = "subtitled"

    logo_path = Path(brand.logo_path) if brand.logo_path else None
    use_logo = clip.logo_enabled and logo_path is not None and logo_path.exists()
    if use_logo:
        logo_width = max(2, round(max(80, settings.render_width // 6) * scale))
        margin = round(max(16, settings.render_width // 22) * scale)
        filters.extend(
            [
                f"[1:v]scale={logo_width}:-1[logo]",
                f"[{current}][logo]overlay=W-w-{margin}:{margin}:eof_action=repeat[outv]",
            ]
        )
        current = "outv"

    command = [
        shutil.which("ffmpeg") or "ffmpeg",
        "-y",
        "-ss",
        f"{clip.start_ms / 1000:.3f}",
        "-i",
        str(source_path),
    ]
    if use_logo:
        command.extend(["-i", str(logo_path)])
    command.extend(
        [
            "-t",
            f"{clip.duration_ms / 1000:.3f}",
            "-filter_complex",
            ";".join(filters),
            "-map",
            f"[{current}]",
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast" if preview else "veryfast",
            "-crf",
            "26" if preview else "21",
        ]
    )
    if preview:
        command.extend(["-maxrate", "1200k", "-bufsize", "2400k"])
    command.extend(
        [
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "96k" if preview else "160k",
            "-movflags",
            "+faststart",
            "-r",
            "30",
            str(output_path),
        ]
    )
    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _stdout, stderr = await process.communicate()
    except asyncio.CancelledError:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.communicate()
        raise
    if process.returncode != 0 or not output_path.exists():
        message = stderr.decode(errors="replace")[-2000:]
        raise RenderingError(f"Video rendering failed. {message}")
    shutil.rmtree(temporary_directory, ignore_errors=True)
    return output_path

