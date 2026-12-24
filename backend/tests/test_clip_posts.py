from io import BytesIO
import json
import shutil
import subprocess

from PIL import Image
import pytest

from app.models import Clip, ClipPost, Job, Post, Video
from app.services import clip_posts
from app.worker import main as worker


URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


def short(db, path, status="ready"):
    video = Video(id="source", youtube_url="https://youtu.be/story", youtube_video_id="story",
                  channel_name="Television", duration_seconds=10, rights_confirmed=True)
    clip = Clip(id="short", video=video, title="A short", caption="A caption", status=status,
                file_path=str(path), start_ms=2000, end_ms=4000, duration_ms=2000)
    db.add(clip)
    db.commit()
    return clip


def test_backfill_uses_existing_clip_post_and_respects_deletion(client, db, tmp_path):
    clip = short(db, tmp_path / "missing.mp4")
    original = Post(source={"kind": "clip", "clip_id": clip.id, "has_image": False},
                    design={"format": "portrait", "caption": "Keep me", "pages": [
                        {"headline": "My existing post", "stamp": None, "credit": ""}
                    ]})
    db.add(original)
    db.commit()
    clip_posts.backfill_clip_posts()
    assert client.get("/api/v1/clips/short").json()["post_id"] == original.id
    post, = client.get(URL).json()
    assert post["design"]["caption"] == "Keep me"
    assert post["album"]["editorial_style"] == "curiosity"
    assert client.delete(f"{URL}/{original.id}?revision={original.revision}", headers=HEADERS).status_code == 204
    assert db.get(ClipPost, clip.id).post_id is None
    clip_posts.backfill_clip_posts()
    assert client.get(URL).json() == []
    assert client.get("/api/v1/clips/short").json()["status"] == "ready"


def test_backfill_skips_unfinished_missing_and_unconfirmed(client, db, tmp_path):
    path = tmp_path / "short.mp4"
    clip = short(db, path)
    clip_posts.backfill_clip_posts()
    path.touch()
    for status, rights in [("failed", True), ("queued", True), ("rendering", True), ("ready", False)]:
        clip.status = status
        clip.video.rights_confirmed = rights
        db.commit()
        clip_posts.backfill_clip_posts()
    assert client.get(URL).json() == []


def test_backfill_fallback_and_manual_edits_survive_restart(client, db, tmp_path, monkeypatch):
    path = tmp_path / "short.mp4"
    path.touch()
    clip = short(db, path)
    clip.video.editorial_style = "human"
    clip.title, clip.caption = "a" * 300, ""
    db.commit()

    def fail(*args, **kwargs):
        raise ValueError("Frame unavailable")

    monkeypatch.setattr(clip_posts, "frame", fail)
    clip_posts.backfill_clip_posts()
    post, = client.get(URL).json()
    assert not post["source"]["has_image"]
    assert len(post["design"]["headline"]) == 150 and post["design"]["caption"] == clip.title
    url = f"{URL}/{post['id']}"
    design = {**post["design"], "headline": "Edited"}
    saved = client.put(url, params={"revision": post["revision"]}, headers=HEADERS, json=design).json()
    clip_posts.backfill_clip_posts()
    assert client.get(URL).json() == [saved]
    assert saved["design"]["headline"] == "Edited"
    assert saved["album"]["editorial_style"] == "human"
    assert client.get(url + "/overlay.png", params={"revision": post["revision"]}).status_code == 409


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
async def test_worker_short_becomes_playable_branded_post(client, db, tmp_path, monkeypatch):
    path = tmp_path / "short.mp4"
    clip = short(db, path, "queued")
    job = Job(job_type="RENDER_CLIP", video_id=clip.video_id, clip_id=clip.id)
    db.add(job)
    db.commit()

    async def render(*args):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "color=blue:s=320x180,pad=320:568:0:194:red",
                        "-f", "lavfi", "-i", "sine=frequency=440", "-t", "2", str(path)], check=True)
        return path

    monkeypatch.setattr(worker, "render_clip", render)
    await worker.Worker().render_clip_job(job)
    post, = client.get(URL).json()
    assert post["design"]["headline"] == "A short"
    assert post["design"]["caption"] == "A caption"
    assert post["design"]["credit"] == "Television"
    assert post["video_panel"] == {"top": 0, "bottom": 748, "height": 1350}
    assert post["source"]["clip_id"] == clip.id
    assert client.get("/api/v1/clips").json()[0]["post_id"] == post["id"]
    clip_posts.backfill_clip_posts()
    assert client.get(URL).json() == [post]
    url = f"{URL}/{post['id']}"
    cover = client.get(url + "/image").content
    still = Image.open(BytesIO(cover))
    assert still.size == (1080, 1350)
    assert still.getpixel((500, 20))[2] > 200  # blue footage, no red padding
    layer = Image.open(BytesIO(client.get(url + "/overlay.png", params={"revision": post["revision"]}).content))
    assert layer.size == (540, 675)
    assert layer.getpixel((50, 50))[3] == 0 and layer.getpixel((50, 500))[3] == 255
    movie = client.post(url + "/movie", headers=HEADERS, json=post["design"])
    assert movie.status_code == 200
    out = tmp_path / "branded.mp4"
    out.write_bytes(movie.content)
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json",
                                                  "-show_streams", str(out)]))["streams"]
    assert (streams[0]["width"], streams[0]["height"]) == (1080, 1350)
    assert streams[1]["codec_type"] == "audio"
    assert Image.open(BytesIO(clip_posts.frame(out, 1))).getpixel((500, 20))[2] > 200
    assert client.delete("/api/v1/clips/short").status_code == 204
    assert client.get(url + "/image").content == cover
