from io import BytesIO
import json
import shutil
import subprocess

from PIL import Image
import pytest

from app.ai.base import SubtitleCorrections
from app.ai.claude_provider import ClaudeProvider
from app.ai.codex_provider import CodexProvider
from app.api import posts, subtitles
from app.models import Clip, Post, TranscriptSegment, Video
from app.services.subtitles import SubtitleSegment, clean_subtitle, clean_subtitle_correction, readable_segments
from app.services.transcription import normalize_segments, parse_vtt
from app.settings import get_settings


HEADERS = {"X-Media-Hub": "posts"}
PROOF = {"X-Media-Hub": "subtitles"}
URL = "/api/v1/posts/story"


def test_cleaning_keeps_numbers_and_single_comparisons():
    assert clean_subtitle(">> Në   Vlorë ,po!>> Edhe 2,5 > 1.") == "Në Vlorë, po! Edhe 2,5 > 1."
    assert clean_subtitle("&gt;&gt; Po &#62;&#62; jo") == "Po jo"
    assert clean_subtitle(">>> >") == ""
    assert not normalize_segments([dict(text=">> ", start=1, end=2)])
    assert parse_vtt("00:00:01.000 --> 00:00:02.000\n&gt;&gt; Test.\n")[0].text == "Test."
    text = " ".join(["Përshëndetje"] * 24)
    parts = readable_segments([SubtitleSegment(50, 7000, text, "abc")])
    assert len(parts) > 1 and len({cue.id for cue in parts}) == len(parts)
    assert parts[0].start_ms == 50 and parts[-1].end_ms == 7000
    assert all(a.end_ms == b.start_ms for a, b in zip(parts, parts[1:]))
    assert " ".join(part.text for part in parts) == text


@pytest.fixture(params=["video", "clip"])
def story(db, request, tmp_path, monkeypatch):
    kind = request.param
    path = tmp_path / "sample.mp4"
    video = Video(id="source", youtube_video_id="story", youtube_url="https://youtu.be/story",
                  duration_seconds=6, rights_confirmed=True)
    clip = Clip(id="short", video=video, title="Test", start_ms=2000, end_ms=5000, duration_ms=3000,
                file_path=str(path), status="ready", subtitle_enabled=False,
                subtitle_edits_json=json.dumps({"a": ">> Korrigjim."}))
    source = dict(kind=kind, video_id="source", clip_id="short" if kind == "clip" else None,
                  start_ms=2000, end_ms=5000, trim_padding=kind == "clip")
    post = Post(id="story", source=source, design=dict(format="portrait", caption="Caption",
                pages=[dict(headline="Title", stamp=None, credit="")]))
    db.add_all([video, clip, post])
    for i, (key, start, end, text) in enumerate([
        ("a", 1500, 3400, ">> Fjalë ,këtu."), ("b", 3000, 4000, ">> Në në Vlorë. Ë?"),
        ("noise", 4000, 4450, "[kruan fytin]"), ("c", 4450, 5500, ">> Fund."), ("d", 5100, 6000, "Outside"),
    ]):
        db.add(TranscriptSegment(id=key, video=video, segment_index=i, start_ms=start, end_ms=end, text=text))
    db.commit()

    async def footage(*_args):
        return path

    monkeypatch.setattr(posts, "ensure_source_video", footage)
    return path, kind


def test_post_subtitles_corrections_and_source_isolation(client, db, story):
    _, kind = story
    assert client.get("/api/v1/videos/source/transcript").json()[0]["text"] == "Fjalë, këtu."
    cues = client.get(URL + "/subtitles").json()
    assert [line["clip_edited"] for line in cues] == [kind == "clip", False, False]
    assert [line["text"] for line in cues] == [
        "Korrigjim." if kind == "clip" else "Fjalë, këtu.", "Në në Vlorë.", "Fund.",
    ]
    assert [(line["start_ms"], line["end_ms"]) for line in cues] == [(0, 1000), (1000, 2000), (2450, 3000)]
    post = client.get(URL).json()
    assert post["design"]["subtitles"] == {"enabled": True, "edits": {}, "position": 0, "background_opacity": 0}
    for key, value in (("position", -1), ("position", 101), ("background_opacity", 101), ("background_opacity", 1.5)):
        invalid = {**post["album"], "subtitles": {key: value}}
        assert client.put(URL, headers=HEADERS, params={"revision": post["revision"]}, json=invalid).status_code == 422
    for edits in ({"d": "Outside"}, {"b": ">>"}, {"b": "x" * 81}):
        invalid = {**post["album"], "subtitles": {"edits": edits}}
        assert client.put(URL, headers=HEADERS, params={"revision": post["revision"]}, json=invalid).status_code == 422
    style = {"position": 60, "background_opacity": 45}
    updated = {**post["album"], "subtitles": {**style, "enabled": False, "edits": {"b": ">> Në Vlorë."}}}
    result = client.put(URL, headers=HEADERS, params={"revision": post["revision"]}, json=updated)
    assert result.status_code == 200
    assert client.get(URL).json()["design"]["subtitles"] == {**style, "enabled": False, "edits": {"b": "Në Vlorë."}}
    assert client.get(URL + "/subtitles").json() == cues
    assert db.get(TranscriptSegment, "a").text.startswith(">>")
    assert json.loads(db.get(Clip, "short").subtitle_edits_json)["a"] == ">> Korrigjim."


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")
def test_trimmed_movie_captions_visible_only_during_spoken_cues(client, story, monkeypatch):
    from app.services import post_rendering
    path, _ = story
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:d=6",
                    "-c:v", "libx264", str(path)], check=True)
    tracks = []
    original = post_rendering.generate_ass

    def record(file, *args, **kwargs):
        original(file, *args, **kwargs)
        tracks.append(file.read_text())

    monkeypatch.setattr(post_rendering, "generate_ass", record)
    design = client.get(URL).json()["design"]
    design.update(trim=dict(start_ms=1300, end_ms=2750), subtitles=dict(edits={"b": "Në Vlorë."}))
    for enabled in (True, False):
        design["subtitles"]["enabled"] = enabled
        result = client.post(URL + "/movie", headers=HEADERS, json=design)
        assert result.status_code == 200
        movie = path.with_name("result.mp4")
        movie.write_bytes(result.content)
        for second, expected in [(0.15, enabled), (0.95, False), (1.25, enabled)]:
            frame = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(second), "-i", str(movie),
                                             "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"])
            image = Image.open(BytesIO(frame)).convert("L")
            assert (image.crop((0, 420, 1080, 670)).getextrema()[1] > 160) == expected
    assert len(tracks) == 1
    assert "0:00:00.00,0:00:00.70" in tracks[0] and "0:00:01.15,0:00:01.45" in tracks[0]
    assert "Në Vlorë." in tracks[0] and "Fund." in tracks[0] and ">>" not in tracks[0]


@pytest.mark.parametrize("provider_type", [CodexProvider, ClaudeProvider])
def test_proofreading_checks_indices_keeps_numbers_and_does_not_write(client, monkeypatch, provider_type):
    provider = provider_type(get_settings())
    monkeypatch.setattr(subtitles, "get_ai_provider", lambda _: provider)
    rows = [dict(index=0, text="“Në Vlorë.”"), dict(index=1, text="Ka 12 raste.")]

    async def capture(model, prompt):
        assert model is SubtitleCorrections
        assert "conversational video subtitles" in prompt and "Do not add quotation marks" in prompt
        assert "Në në Vlorë" in prompt and ">>" not in prompt and "Albanian" in prompt
        return model(changes=rows)

    monkeypatch.setattr(provider, "_structured_request", capture)
    data = {"lines": [">> Në në Vlorë", "Ka 2 raste."]}
    url = "/api/v1/subtitles/proofread"
    assert client.post(url, json=data).status_code == 403
    assert client.post(url, headers=PROOF, json=data).json() == {"changes": [{"index": 0, "text": "Në Vlorë."}]}
    rows.append(rows[0])
    assert client.post(url, headers=PROOF, json=data).status_code == 503
    rows[-1] = dict(index=4, text="Invented")
    assert client.post(url, headers=PROOF, json=data).status_code == 503


@pytest.mark.parametrize(("source", "proposed", "expected"), [
    ("Dikush më shkruan tani Arlind që jemi votues të Arlindit",
     "Dikush më shkruan tani, Arlind, që “jemi votues të Arlindit”,",
     "Dikush më shkruan tani Arlind që jemi votues të Arlindit"),
    ("thotë. Po. Dhe thotë jemi një grup që", "thotë. Po. Dhe thotë: “Jemi një grup që",
     "thotë. Po. Dhe thotë jemi një grup që"),
    ("Ajo thote s'kam kohe", "Ajo thotë: «s'kam kohë»,", "Ajo thotë s'kam kohë"),
    ("dhe ata eshte ketu", "dhe ata janë këtu.", "dhe ata janë këtu."),
    ("A erdhe ne 12:30", "A erdhe në 12:30?", "A erdhe në 12:30?"),
    ("Po, 2,5 euro.", "Po, 2,5 euro.", "Po, 2,5 euro."),
    ("Tha: “Ku je?”", "Tha: “Ku je?”", "Tha: “Ku je?”"),
    ("Arra molle dardha", "Arra, mollë, dardha.", "Arra, mollë, dardha."),
])
def test_light_punctuation_for_video_subtitles(source, proposed, expected):
    assert clean_subtitle_correction(source, proposed) == expected


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg required")
def test_saved_subtitle_position_and_translucent_background_in_movie(client, story):
    path, _ = story
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=lightblue:s=320x180:d=6",
                    "-c:v", "libx264", str(path)], check=True)
    post = client.get(URL).json()
    album = post["album"]
    album["subtitles"].update(position=75, background_opacity=45)
    album["trim"] = dict(start_ms=1100, end_ms=2350)
    saved = client.put(URL, headers=HEADERS, params={"revision": post["revision"]}, json=album)
    assert saved.status_code == 200
    design = client.get(URL).json()["design"]
    assert design.pop("subtitles") == album["subtitles"]  # omit to test the saved-style fallback
    movie = client.post(URL + "/movie", headers=HEADERS, json=design)
    assert movie.status_code == 200
    output = path.with_name("styled.mp4")
    output.write_bytes(movie.content)

    def at(seconds):
        frame = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(output),
                                         "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"])
        return Image.open(BytesIO(frame)).convert("L")

    active = at(.25)
    # 748 - 86 - 75% of 480 = 302. The box pads the text on both sides.
    assert active.crop((250, 240, 830, 315)).getextrema()[1] > 240
    assert 95 < active.getpixel((540, 309)) < 130
    assert active.getpixel((50, 309)) > 190
    assert active.crop((0, 510, 1080, 665)).getextrema()[0] > 190
    assert at(1.05).crop((250, 210, 830, 320)).getextrema()[0] > 190


@pytest.mark.parametrize("height,top,bottom", [(1080, 0, 428), (1350, 0, 748), (1920, 270, 1020)])
def test_subtitle_position_keeps_clear_of_logo_and_frame(height, top, bottom):
    from app.services.post_subtitles import PostSubtitles
    def margin(position):
        return PostSubtitles(position=position).bottom_margin(height, top, bottom)
    assert height - margin(0) == bottom - 86
    assert height - margin(100) == top + 182
    assert margin(0) < margin(50) < margin(100)
