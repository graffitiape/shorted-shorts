import pytest

from app.settings import Settings
from app.services.youtube import (
    UnsupportedYouTubeUrl,
    VideoTooLong,
    _youtube_dl_options,
    fetch_metadata,
    normalize_youtube_url,
)


def test_youtube_requests_are_forced_over_ipv4() -> None:
    options = _youtube_dl_options(format="bestaudio/best")

    assert options["source_address"] == "0.0.0.0"
    assert options["impersonate"].client == "chrome"
    assert options["format"] == "bestaudio/best"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://youtube.com/shorts/dQw4w9WgXcQ",
        "https://m.youtube.com/watch?v=dQw4w9WgXcQ&feature=share",
    ],
)
def test_normalizes_supported_youtube_urls(url: str) -> None:
    video_id, canonical = normalize_youtube_url(url)
    assert video_id == "dQw4w9WgXcQ"
    assert canonical == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/video.mp4",
        "http://127.0.0.1/video",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com/watch?v=invalid",
        "javascript:alert(1)",
    ],
)
def test_rejects_arbitrary_urls(url: str) -> None:
    with pytest.raises(UnsupportedYouTubeUrl):
        normalize_youtube_url(url)


async def test_two_hour_source_boundary(monkeypatch):
    limit = Settings.model_fields["max_video_duration_minutes"].default
    assert limit == 120
    url = "https://youtu.be/dQw4w9WgXcQ"
    info = {"id": "dQw4w9WgXcQ", "duration": 7200}
    monkeypatch.setattr("app.services.youtube._extract_info", lambda _url: info)
    assert (await fetch_metadata(url, limit)).duration_seconds == 7200
    info["duration"] += 1
    with pytest.raises(VideoTooLong):
        await fetch_metadata(url, limit)


@pytest.mark.asyncio
async def test_duration_limit_is_checked_before_download(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.youtube._extract_info",
        lambda _url: {"id": "dQw4w9WgXcQ", "duration": 6000, "title": "Long"},
    )
    with pytest.raises(VideoTooLong):
        await fetch_metadata("https://www.youtube.com/watch?v=dQw4w9WgXcQ", 90)
