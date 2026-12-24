from io import BytesIO
import json
import shutil
import subprocess

from PIL import Image
import pytest

from app.api import posts
from app.models import Clip, Video

URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


def create(client, db, tmp_path, monkeypatch, kind):
    path = tmp_path / "source.mp4"
    path.touch()
    video = Video(id="source", youtube_url="https://youtu.be/source", youtube_video_id="source",
                  title="Example", duration_seconds=6, rights_confirmed=True)
    db.add(video)
    db.add(Clip(id="clip", video=video, title="Sample", status="ready", file_path=str(path),
                start_ms=2000, end_ms=5000, duration_ms=3000, framing_mode="center_crop"))
    db.commit()

    async def source(*args):
        return path

    monkeypatch.setattr(posts, "ensure_source_video", source)
    monkeypatch.setattr(posts, "frame", lambda *args, **kwargs: None)
    payload = {"clip_id": "clip"} if kind == "clip" else {"video_id": "source", "start_ms": 2000, "end_ms": 5000}
    result = client.post(URL, json={**payload, "manual": True, "prompt": "Title"}, headers=HEADERS)
    assert result.status_code == 201
    return result.json(), path


@pytest.mark.parametrize("kind", ["video", "clip"])
def test_trim_persists_and_resets_without_changing_source(client, db, tmp_path, monkeypatch, kind):
    post, _ = create(client, db, tmp_path, monkeypatch, kind)
    url = f"{URL}/{post['id']}"
    cut = {"start_ms": 450, "end_ms": 1980}
    updated = client.put(url, headers=HEADERS, params={"revision": post["revision"]},
                         json={**post["album"], "trim": cut}).json()
    assert updated["revision"] != post["revision"]
    assert updated["source"] == post["source"]
    assert client.get(url).json()["design"]["trim"] == cut
    assert client.put(url, headers=HEADERS, params={"revision": post["revision"]},
                      json=post["album"]).status_code == 409
    legacy = dict(updated["album"], caption="Edited")
    legacy.pop("trim")
    saved = client.put(url, headers=HEADERS, params={"revision": updated["revision"]}, json=legacy).json()
    assert saved["album"]["trim"] == cut
    reset = client.put(url, headers=HEADERS, params={"revision": saved["revision"]},
                       json={**saved["design"], "trim": None}).json()
    assert reset["album"]["trim"] is None
    assert reset["source"] == post["source"]
    assert db.get(Clip, "clip").duration_ms == 3000


def test_reject_invalid_ranges_and_non_video_posts(client, db, tmp_path, monkeypatch):
    video, _ = create(client, db, tmp_path, monkeypatch, "clip")
    still = client.post(URL, headers=HEADERS, json={"manual": True, "prompt": "Test"}).json()
    for post, pair in [(video, (-1, 900)), (video, (100, 100)), (video, (800, 100)),
                       (video, (100, 3001)), (video, (1, 90)), (still, (0, 500))]:
        url = f"{URL}/{post['id']}"
        trim = dict(start_ms=pair[0], end_ms=pair[1])
        assert client.put(url, headers=HEADERS, params={"revision": post["revision"]},
                          json={**post["album"], "trim": trim}).status_code == 422
        assert client.post(url + "/movie", headers=HEADERS,
                           json={**post["design"], "trim": trim}).status_code == 422
        assert client.get(url).json() == post


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
@pytest.mark.parametrize("kind", ["video", "clip"])
def test_trim_encodes_the_selected_picture_and_audio(client, db, tmp_path, monkeypatch, kind):
    post, path = create(client, db, tmp_path, monkeypatch, kind)
    # At +1 second the short has a blue frame, while the longer source is at 2+1 seconds (red).
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    "color=blue:s=320x180:d=2[blue];color=red:s=320x180:d=4[red];"
                    "[blue][red]concat=n=2:v=1:a=0", "-f", "lavfi", "-i", "sine=duration=6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    url = f"{URL}/{post['id']}"
    original = path.read_bytes()
    trim = {"start_ms": 1000, "end_ms": 1700}
    if kind == "video":
        proxy = client.post(url + "/excerpt", headers=HEADERS)
        assert proxy.status_code == 200 and b"ftyp" in proxy.content[:20]
    result = client.post(url + "/movie", headers=HEADERS, json={**post["design"], "trim": trim})
    assert result.status_code == 200
    out = tmp_path / "cut.mp4"
    out.write_bytes(result.content)
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                  "-of", "json", str(out)]))["streams"]
    assert {stream["codec_type"] for stream in streams} == {"audio", "video"}
    assert all(abs(float(stream["duration"]) - 0.7) < 0.06 for stream in streams)
    from app.services.post_rendering import frame
    assert Image.open(BytesIO(frame(out, 0.2))).getpixel((300, 200))[2 if kind == "clip" else 0] > 200
    assert path.read_bytes() == original
    assert client.get(url).json() == post
