from io import BytesIO
import json
import shutil
import subprocess
from unittest.mock import patch

import httpx
from PIL import Image, ImageDraw
import pytest

from app.ai.codex_provider import CodexProvider
from app.api import posts
from app.models import Clip, TranscriptSegment, Video
from app.services import articles
from app.services.post_rendering import headline
from app.settings import get_settings


URL = "/api/v1/posts"
HEADERS = {"X-Media-Hub": "posts"}


def photo():
    buffer = BytesIO()
    Image.new("RGB", (640, 480), "orange").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.mark.parametrize(("text", "count"), [
    ("Çfarë po mbrojnë protestuesit në Vlorë?", 3),
    ("Pa shenja\nNë Tiranë\nÇdo ditë\nVendi", 4),
])
def test_headline_has_even_baselines_and_centered_ink(text, count):
    top, bottom = 880, 1312
    image = Image.new("L", (1080, 1350))
    draw = ImageDraw.Draw(image)
    with patch.object(draw, "text", wraps=draw.text) as traced:
        headline(draw, text, top, bottom, 255)

    rows = traced.call_args_list
    assert len(rows) == count
    assert all(row.kwargs.get("anchor") == "ls" for row in rows)
    baselines = [row.args[0][1] for row in rows]
    assert len({b - a for a, b in zip(baselines, baselines[1:])}) == 1
    _, upper, _, lower = image.getbbox()
    assert top <= upper < lower <= bottom
    assert abs(upper + lower - top - bottom) <= 2


def test_prompt_edit_reopen_image_and_delete(client):
    assert client.post(URL, json={"prompt": "Topic"}).status_code == 403
    assert client.post(URL, headers=HEADERS, json={"prompt": "   "}).status_code == 422
    result = client.post(URL, headers=HEADERS, json={"prompt": "Çfarë është kjo?"})
    assert result.status_code == 201
    post = result.json()
    url = f"{URL}/{post['id']}"
    revision = {"revision": post["revision"]}
    assert post["design"]["headline"] == "Çfarë është kjo?"
    assert client.get(URL).json() == [post]
    assert client.post(url + "/image", headers=HEADERS, params=revision,
                       files={"image": ("image.jpg", b"not an image")}).status_code == 422
    added = client.post(url + "/image", headers=HEADERS, params=revision,
                        files={"image": ("image.png", photo())}).json()
    assert added["source"]["has_image"]
    assert client.delete(url, headers=HEADERS, params=revision).status_code == 409
    design = {**added["design"], "headline": "Është një test", "format": "square",
              "caption": "Edited", "theme": "light", "stamp": None}
    preview = client.post(url + "/preview", headers=HEADERS, json=design)
    assert Image.open(BytesIO(preview.content)).size == (540, 540)
    assert client.get(url).json() == added
    saved = client.put(url, headers=HEADERS, params={"revision": added["revision"]}, json=design).json()
    assert client.get(url).json()["design"] == design
    rendered = Image.open(BytesIO(client.get(url + "/image").content))
    assert rendered.size == (1080, 1080)
    assert rendered.getpixel((5, 5))[0] > 240 and rendered.getpixel((5, 5))[2] < 20
    assert rendered.getpixel((5, 1050))[2] > 230
    assert client.delete(url, headers=HEADERS, params={"revision": saved["revision"]}).status_code == 204
    assert client.get(URL).json() == []


@pytest.mark.parametrize("url", [
    "file:///tmp/test", "http://localhost", "http://127.0.0.1", "http://[::1]/",
    "http://169.254.169.254/", "https://example.org:1234", "http://user:secret@example.org/",
])
def test_block_private_or_non_web_sources(url):
    with pytest.raises(articles.ArticleError):
        articles.fetch(url)


def test_public_redirect_is_rechecked(monkeypatch):
    calls = []
    def redirect(self, method, url, **kwargs):
        calls.append(str(url))
        assert kwargs["headers"]["Host"] == kwargs["extensions"]["sni_hostname"] == "news.test"
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/"})
    monkeypatch.setattr(articles.socket, "getaddrinfo", lambda host, *a, **k: [
        (None, None, None, None, ("1.1.1.1" if host == "news.test" else "127.0.0.1", 80))
    ])
    # Return a context manager like the streaming client.
    from contextlib import nullcontext
    monkeypatch.setattr(httpx.Client, "stream", lambda *a, **kw: nullcontext(redirect(*a, **kw)))
    with pytest.raises(articles.ArticleError):
        articles.fetch("https://news.test/hello")
    assert calls == ["https://1.1.1.1/hello"]


def test_article_body_and_optional_photo(client, monkeypatch):
    page = """<meta property="og:image" content="/cover.jpg"><nav><p>Skip</p></nav>
        <article><h1>A local headline</h1><p>First <em>paragraph</em> is relevant to the story.
        <p>Second paragraph adds enough information to have a meaningful summary here.
        <script>ignore this</script></article><footer><p>Privacy</p></footer>"""
    def fetch(url, *, image=False):
        if image:
            assert url == "https://news.test/cover.jpg"
        return url, photo() if image else page.encode(), "utf-8"
    monkeypatch.setattr(articles, "fetch", fetch)
    result = client.post(URL, headers=HEADERS, json={"url": "https://news.test/a", "prompt": "Short"})
    assert result.status_code == 201
    post = result.json()
    assert post["source"]["has_image"]
    assert post["design"]["credit"] == "news.test"
    assert post["design"]["headline"] == "A local headline"
    assert "First paragraph" in post["design"]["caption"] and "Second paragraph" in post["design"]["caption"]
    assert not any(word in post["design"]["caption"] for word in ("Skip", "Privacy", "ignore"))
    monkeypatch.setattr(articles, "fetch", lambda url: (url, b"<p>Login</p>", "utf-8"))
    assert client.post(URL, headers=HEADERS, json={"url": "https://news.test/b"}).status_code == 422
    assert len(client.get(URL).json()) == 1


async def test_structured_writing_keeps_instructions_separate(monkeypatch):
    provider = CodexProvider(get_settings())
    async def respond(prompt, schema, directory):
        assert '"editor_request": "Albanian"' in prompt
        assert '"source_material": "A source"' in prompt
        assert set(schema["required"]) == {"headline", "caption"}
        return '{"headline":"Lajmi", "caption":"Teksti"}'
    monkeypatch.setattr(provider, "_run_prompt", respond)
    assert (await provider.write_post("Albanian", "A source")).headline == "Lajmi"


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg required")
def test_video_and_corrected_clip_to_post(client, db, tmp_path, monkeypatch):
    video = Video(id="test", youtube_video_id="123", youtube_url="https://youtu.be/123",
                  rights_confirmed=True, duration_seconds=3, title="Source")
    path = tmp_path / "source.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=blue:s=320x180",
                    "-f", "lavfi", "-i", "sine=frequency=440", "-t", "3", str(path)], check=True)
    db.add_all([video, TranscriptSegment(video=video, segment_index=0, start_ms=0, end_ms=1000, text="Outside"),
                TranscriptSegment(id="line", video=video, segment_index=1, start_ms=1000, end_ms=2000, text="Inside"),
                Clip(id="clip", video=video, status="ready", start_ms=1000, end_ms=2000, duration_ms=1000,
                     title="Clip", file_path=str(path), subtitle_edits_json='{"line":"Corrected"}')])
    db.commit()
    async def source(*args):
        return path
    monkeypatch.setattr(posts, "ensure_source_video", source)
    result = client.post(URL, headers=HEADERS, json={"video_id": video.id, "start_ms": 1000, "end_ms": 2000})
    post = result.json()
    assert post["source"]["has_image"] and post["design"]["caption"] == "Inside"
    clip = client.post(URL, headers=HEADERS, json={"clip_id": "clip"}).json()
    assert clip["design"]["caption"] == "Corrected"
    frame_url = f"{URL}/{post['id']}/frame?revision={post['revision']}"
    assert client.post(frame_url + "&seconds=1", headers=HEADERS).status_code == 422
    captured = client.post(frame_url + "&seconds=0", headers=HEADERS)
    assert captured.json()["source"]["frame_seconds"] == 0
    movie = client.post(f"{URL}/{post['id']}/movie", headers=HEADERS, json=post["design"])
    assert movie.status_code == 200
    output = tmp_path / "result.mp4"
    output.write_bytes(movie.content)
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                  "-of", "json", str(output)]))["streams"]
    assert (streams[0]["width"], streams[0]["height"]) == (1080, 1350)
    assert streams[1]["codec_type"] == "audio"
    assert abs(float(streams[0]["duration"]) - 1) < .1
    still = Image.open(BytesIO(posts.frame(output, 0.5)))
    assert still.getpixel((100, 100))[2] > 200 and still.getpixel((5, 1300))[2] < 60
    assert not list((get_settings().media_root / "temp").glob("post-*"))
    assert client.delete("/api/v1/videos/test").status_code == 204
    assert client.get(f"{URL}/{post['id']}/image").status_code == 200
