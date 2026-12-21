from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import select

from app.ai.base import TranscriptInput
from app.ai.mock_provider import MockAIProvider
from app.models import BrandSettings, Clip, ClipCandidate, Job, TranscriptSegment, Video
from app.services.rendering import render_clip
from app.settings import get_settings


def create_tiny_video(path: Path) -> None:
    subprocess.run(
        [
            shutil.which("ffmpeg") or "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=24:duration=3",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
@pytest.mark.asyncio
async def test_ffmpeg_clip_generation_with_subtitles_and_logo(tmp_path) -> None:
    source = tmp_path / "source.mp4"
    logo = tmp_path / "logo.png"
    create_tiny_video(source)
    Image.new("RGBA", (80, 40), (237, 98, 55, 220)).save(logo)
    settings = get_settings()
    video = Video(
        id="render-video",
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ",
        title="Fixture",
        duration_seconds=3,
        rights_confirmed=True,
    )
    clip = Clip(
        id="render-clip",
        video_id=video.id,
        start_ms=0,
        end_ms=2000,
        duration_ms=2000,
        title="Rendered fixture",
        caption="Faithful caption",
        framing_mode="fit_blur",
        subtitle_enabled=True,
        logo_enabled=True,
    )
    transcript = [TranscriptSegment(video_id=video.id, segment_index=0, start_ms=200, end_ms=1600, text="Faithful source words.")]
    brand = BrandSettings(id="default", logo_path=str(logo), subtitle_font_size=36, subtitle_position="bottom")
    output = await render_clip(clip, video, transcript, brand, settings, source_path=source)
    assert output.exists()
    assert output.stat().st_size > 0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
@pytest.mark.asyncio
async def test_mock_end_to_end_workflow(tmp_path) -> None:
    source = tmp_path / "source.mp4"
    create_tiny_video(source)
    settings = get_settings()
    provider = MockAIProvider(max_candidates=5)
    inputs = [
        TranscriptInput(start_ms=0, end_ms=1000, text="The proposal is explained clearly."),
        TranscriptInput(start_ms=1000, end_ms=2500, text="This is the complete source thought."),
    ]
    analysis = await provider.analyze_transcript("Fixture", 3, inputs)
    assert analysis.candidates
    candidate = analysis.candidates[0]
    video = Video(id="e2e-video", youtube_url="https://youtu.be/dQw4w9WgXcQ", youtube_video_id="dQw4w9WgXcQ", title="Fixture", duration_seconds=3, rights_confirmed=True)
    clip = Clip(id="e2e-clip", video_id=video.id, start_ms=0, end_ms=2000, duration_ms=2000, title=candidate.title, caption=candidate.suggested_caption, framing_mode="center_crop", subtitle_enabled=True, logo_enabled=False)
    transcript = [TranscriptSegment(video_id=video.id, segment_index=index, start_ms=item.start_ms, end_ms=item.end_ms, text=item.text) for index, item in enumerate(inputs)]
    output = await render_clip(clip, video, transcript, BrandSettings(id="default"), settings, source_path=source)
    assert output.exists()



@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
@pytest.mark.asyncio
async def test_corrected_subtitles_are_used_by_ffmpeg_without_changing_source(tmp_path, monkeypatch) -> None:
    source = tmp_path / "corrected-source.mp4"
    create_tiny_video(source)
    settings = get_settings()
    video = Video(id="corrected-video", youtube_url="https://youtu.be/dQw4w9WgXcQ", youtube_video_id="dQw4w9WgXcQ", duration_seconds=3, rights_confirmed=True)
    clip = Clip(id="corrected-clip", video_id=video.id, start_ms=0, end_ms=2000, duration_ms=2000, title="Corrected", framing_mode="center_crop", subtitle_enabled=True, logo_enabled=False, subtitle_edits_json=json.dumps({"corrected-line": "The corrected subtitle."}))
    transcript = [TranscriptSegment(id="corrected-line", video_id=video.id, segment_index=0, start_ms=0, end_ms=2000, text="The misspelled subtitel.")]
    from app.services.subtitles import generate_ass
    captured = []

    def capture_ass(path, *args):
        generate_ass(path, *args)
        captured.append(path.read_text())

    monkeypatch.setattr("app.services.rendering.generate_ass", capture_ass)
    output = await render_clip(clip, video, transcript, BrandSettings(id="default", subtitle_font_size=36, subtitle_position="bottom"), settings, source_path=source)
    assert output.exists() and output.stat().st_size > 0
    assert "The corrected subtitle." in captured[0]
    assert "misspelled" not in captured[0]
    assert transcript[0].text == "The misspelled subtitel."


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg is not installed")
def test_preview_returns_corrected_cut_without_saving_it(client, db, tmp_path, monkeypatch) -> None:
    settings = get_settings()
    video = Video(
        id="preview-video", youtube_url="https://youtu.be/dQw4w9WgXcQ",
        youtube_video_id="dQw4w9WgXcQ", duration_seconds=3, rights_confirmed=True,
    )
    db.add(video)
    db.flush()
    candidate = ClipCandidate(
        id="preview-candidate", video_id=video.id, start_ms=0, end_ms=2000, title="Draft"
    )
    segment = TranscriptSegment(
        id="preview-line", video_id=video.id, segment_index=0,
        start_ms=250, end_ms=2000, text="An uncorrected subtitel.",
    )
    db.add_all([candidate, segment])
    db.commit()
    source = settings.media_root / "cache" / video.id / "source.mp4"
    source.parent.mkdir(parents=True)
    create_tiny_video(source)

    from app.services.subtitles import generate_ass

    captured = []

    def capture_ass(path, *args):
        generate_ass(path, *args)
        captured.append(path.read_text())

    monkeypatch.setattr("app.services.rendering.generate_ass", capture_ass)
    response = client.post(f"/api/v1/candidates/{candidate.id}/preview", json={
        "start_ms": 500, "end_ms": 2500, "framing_mode": "center_crop",
        "subtitle_edits": [{"segment_id": segment.id, "text": "A corrected subtitle."}],
    })
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "video/mp4"
    assert response.headers["Cache-Control"] == "no-store"
    assert "A corrected subtitle." in captured[0]
    assert "An uncorrected subtitel." not in captured[0]

    output = tmp_path / "preview.mp4"
    output.write_bytes(response.content)
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(output),
    ]))
    assert float(info["format"]["duration"]) == pytest.approx(2.0, abs=0.05)
    assert {stream["codec_type"] for stream in info["streams"]} == {"video", "audio"}
    db.expire_all()
    assert (candidate.start_ms, candidate.end_ms) == (0, 2000)
    assert segment.text == "An uncorrected subtitel."
    assert db.scalars(select(Clip)).first() is None
    assert db.scalars(select(Job)).first() is None
    assert not list((settings.media_root / "temp").glob("preview-*"))
