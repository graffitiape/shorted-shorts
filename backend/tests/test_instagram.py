import os
import shutil
import subprocess
from urllib.parse import parse_qs

import httpx
import pytest
from sqlalchemy import select

from app.models import Clip, InstagramDraft, Job, Video
from app.services.instagram import InstagramError, credential_path
from app.services.instagram_publish import prepare_video
from app.services.jobs import claim_next_job
from app.settings import get_settings
from app.worker.main import Worker


ROOT = "/api/v1/instagram"
ACCOUNT = f"{ROOT}/account"
DRAFT = f"{ROOT}/drafts/reel"
HEADERS = {"X-Media-Hub": "instagram"}
TOKEN = "fixture-page-token"
PUBLISH = {"confirm": "publish", "account_id": "123"}


@pytest.fixture(autouse=True)
def clip(db):
    credential_path().unlink(missing_ok=True)
    path = get_settings().media_root / "clips" / "reel.mp4"
    path.write_bytes(b"fake mp4")
    video = Video(id="source", youtube_url="fixture", youtube_video_id="test",
                  topics_json='["Tiranë", "New music", "Tiranë"]', rights_confirmed=True)
    item = Clip(id="reel", video=video, start_ms=0, end_ms=20000, duration_ms=20000,
                title="Song", caption="Përshëndetje", file_path=str(path), status="ready")
    db.add(item)
    db.commit()
    yield item
    credential_path().unlink(missing_ok=True)


@pytest.fixture
def meta(monkeypatch):
    state = {"calls": [], "status": "FINISHED", "account": "123", "timeout": False}

    def handle(request):
        path = request.url.path
        state["calls"].append(path)
        assert TOKEN not in str(request.url)
        if request.url.host == "rupload.facebook.com":
            assert path == "/ig-api-upload/v27.0/456"
            assert request.headers["authorization"] == f"OAuth {TOKEN}"
            assert request.headers["file_size"] == str(len(request.content))
            assert request.headers["offset"] == "0"
            assert request.content == b"fake mp4"
            return httpx.Response(200, json={"success": True})
        assert request.url.host == "graph.facebook.com"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        if path == "/v27.0/me/assigned_instagram_accounts":
            assert request.url.params["fields"] == "id,username"
            if "after" not in request.url.params:
                return httpx.Response(200, json={
                    "data": [{"id": "777", "username": "unrelated"}],
                    "paging": {"next": "https://invalid.example/", "cursors": {"after": "continue"}},
                })
            assert request.url.params["after"] == "continue"
            return httpx.Response(200, json={"data": [{"id": state["account"], "username": "example"}]})
        if path == "/v27.0/me":
            if not state["account"]:
                return httpx.Response(400, json={"error": {"code": 190, "message": TOKEN}})
            return httpx.Response(200, json={"instagram_business_account": {
                "id": state["account"], "username": "example",
            }})
        if path == "/v27.0/123/media":
            assert parse_qs(request.content.decode()) == {
                "media_type": ["REELS"], "upload_type": ["resumable"],
                "caption": ["Përshëndetje\n\n#tiranë #newmusic"],
            }
            return httpx.Response(200, json={"id": "456", "uri": "https://invalid.example/"})
        if path == "/v27.0/456":
            return httpx.Response(200, json={"status_code": state["status"]})
        assert path == "/v27.0/123/media_publish"
        assert request.content == b"creation_id=456"
        if state["timeout"]:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(200, json={"id": "789"})

    client_type = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: client_type(transport=httpx.MockTransport(handle), **kwargs))
    monkeypatch.setattr("app.services.instagram_publish.prepare_video", shutil.copyfile)
    return state


def test_local_draft_edit_reopen_delete(client, db, clip):
    assert client.post(DRAFT).status_code == 403
    client.headers.update(HEADERS)
    draft = client.post(DRAFT).json()
    assert draft["caption"] == "Përshëndetje\n\n#tiranë #newmusic"
    assert client.post(DRAFT).json() == draft
    revision = {"revision": draft["revision"]}
    assert client.post(DRAFT + "/publish", json={**revision, **PUBLISH}).status_code == 409
    assert client.patch(DRAFT, json={**revision, "caption": "x" * 2201}).status_code == 422
    saved = client.patch(DRAFT, json={**revision, "caption": "New #caption"}).json()
    assert saved["revision"] != draft["revision"]
    assert client.patch(DRAFT, json={**revision, "caption": "stale"}).status_code == 409
    assert client.post(DRAFT).json()["caption"] == "New #caption"
    assert db.scalar(select(Job)) is None
    assert client.request("DELETE", DRAFT, json={"revision": saved["revision"]}).status_code == 204
    assert client.get(ROOT + "/drafts").json() == []
    db.refresh(clip)
    assert clip.caption == "Përshëndetje"
    client.post(DRAFT)
    assert client.delete("/api/v1/videos/source").status_code == 204
    assert client.get(ROOT + "/drafts").json() == []


def test_requires_ready_existing_file_and_rights(client, db, clip):
    for field, value in [("status", "failed"), ("file_path", None), ("file_path", __file__)]:
        original = getattr(clip, field)
        setattr(clip, field, value)
        db.commit()
        assert client.post(DRAFT, headers=HEADERS).status_code == 409
        setattr(clip, field, original)
    clip.video.rights_confirmed = False
    db.commit()
    assert client.post(DRAFT, headers=HEADERS).status_code == 409


def test_account_privacy(client, meta, caplog):
    client.headers.update(HEADERS)
    assert client.post(ACCOUNT, json={"token": TOKEN}).json() == {"account_id": "123", "username": "example", "method": "page"}
    if os.name != "nt":
        assert credential_path().stat().st_mode & 0o777 == 0o600
    assert TOKEN not in client.get(ACCOUNT).text
    meta["account"] = None
    error = client.post(ACCOUNT, json={"token": TOKEN})
    assert error.status_code == 422 and TOKEN not in error.text and TOKEN not in caplog.text
    assert client.delete(ACCOUNT).status_code == 204
    assert not credential_path().exists()


def queue(client, db):
    client.headers.update(HEADERS)
    draft = client.post(DRAFT).json()
    client.post(ACCOUNT, json={"token": TOKEN}).raise_for_status()
    payload = {**PUBLISH, "revision": draft["revision"]}
    assert client.post(DRAFT + "/publish", json={"revision": draft["revision"]}).status_code == 422
    for field in ("revision", "account_id"):
        assert client.post(DRAFT + "/publish", json={**payload, field: "old"}).status_code == 409
    assert client.post(DRAFT + "/publish", json=payload).status_code == 202
    assert client.post(DRAFT + "/publish", json=payload).status_code == 409
    assert client.delete("/api/v1/clips/reel").status_code == 409
    assert client.delete("/api/v1/videos/source").status_code == 409
    assert client.delete(ACCOUNT).status_code == 409
    return claim_next_job(db)


async def test_upload_publish_once(client, db, meta):
    job = queue(client, db)
    assert meta["calls"] == ["/v27.0/me"]
    worker = Worker()
    await worker.execute(job)
    worker.finish_job(job.id)
    await worker.execute(job)
    draft = client.get(ROOT + "/drafts").json()[0]
    assert draft["status"] == "published" and draft["media_id"] == "789"
    assert meta["calls"].count("/v27.0/123/media_publish") == 1
    assert client.post(DRAFT + "/publish", json={**PUBLISH, "revision": draft["revision"]}).status_code == 409


@pytest.mark.parametrize("result", ["PUBLISHED", "EXPIRED"])
async def test_timeout_never_replays_submission(client, db, meta, result):
    job = queue(client, db)
    meta["timeout"] = True
    worker = Worker()
    with pytest.raises(InstagramError) as error:
        await worker.execute(job)
    db.expire_all()
    assert db.get(InstagramDraft, "reel").status == "submitting"
    worker.fail_job(job, error.value)
    draft = client.get(ROOT + "/drafts").json()[0]
    assert draft["status"] == "unknown"
    assert client.post(DRAFT + "/publish", json={**PUBLISH, "revision": draft["revision"]}).status_code == 409
    meta["status"] = result
    checked = client.post(DRAFT + "/check", json={"revision": draft["revision"]}).json()
    assert checked["status"] == ("published" if result == "PUBLISHED" else "failed")
    assert meta["calls"].count("/v27.0/123/media_publish") == 1


async def test_account_changed_before_worker(client, db, meta):
    job = queue(client, db)
    meta["account"] = "999"
    worker = Worker()
    with pytest.raises(InstagramError) as error:
        await worker.execute(job)
    worker.fail_job(job, error.value)
    assert client.get(ROOT + "/drafts").json()[0]["status"] == "failed"
    assert meta["calls"] == ["/v27.0/me", "/v27.0/me"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="Requires FFmpeg")
def test_reel_preparation_preserves_original(tmp_path):
    source, target = tmp_path / "source.mp4", tmp_path / "reel.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=180x320:rate=30",
                    "-f", "lavfi", "-i", "sine", "-t", "4", "-c:v", "libx264", "-c:a", "aac",
                    "-b:a", "160k", str(source)], check=True)
    original = source.read_bytes()
    prepare_video(source, target)
    output = target.read_bytes()
    assert source.read_bytes() == original
    assert b"elst" not in output and output.index(b"moov") < output.index(b"mdat")


async def test_recovery_after_crash_only_checks_status(client, db, meta):
    job = queue(client, db)
    draft = db.get(InstagramDraft, "reel")
    draft.status = "submitting"
    draft.container_id = "456"
    job.attempt_count = 2
    db.commit()
    meta["status"] = "PUBLISHED"
    await Worker().execute(job)
    db.refresh(draft)
    assert draft.status == "published"
    assert meta["calls"] == ["/v27.0/me", "/v27.0/456"]


async def test_failed_processing_can_be_edited_and_retried(client, db, meta):
    job = queue(client, db)
    meta["status"] = "ERROR"
    worker = Worker()
    with pytest.raises(InstagramError) as error:
        await worker.execute(job)
    worker.fail_job(job, error.value)
    draft = client.get(ROOT + "/drafts").json()[0]
    assert draft["status"] == "failed"
    assert "/v27.0/123/media_publish" not in meta["calls"]
    saved = client.patch(DRAFT, json={"revision": draft["revision"], "caption": "Edited"}).json()
    assert saved["status"] == "draft"
    assert client.post(DRAFT + "/publish", json={**PUBLISH, "revision": saved["revision"]}).status_code == 202

async def test_unified_login_matches_username_and_rechecks_before_posting(client, db, meta):
    client.headers.update(HEADERS)
    credentials = {"token": TOKEN, "method": "unified", "username": "@Example"}
    account = client.post(ACCOUNT, json=credentials)
    assert account.json() == {"account_id": "123", "username": "example", "method": "unified"}
    assert client.get(ACCOUNT).json() == account.json()
    assert TOKEN not in account.text
    for wrong in ("", "missing", "@invalid name"):
        assert client.post(ACCOUNT, json={**credentials, "username": wrong}).status_code == 422
        assert client.get(ACCOUNT).json() == account.json()
    draft = client.post(DRAFT).json()
    payload = {**PUBLISH, "revision": draft["revision"]}
    assert client.post(DRAFT + "/publish", json=payload).status_code == 202
    meta["calls"].clear()
    worker = Worker()
    job = claim_next_job(db)
    await worker.execute(job)
    worker.finish_job(job.id)
    assert meta["calls"][:2] == ["/v27.0/me/assigned_instagram_accounts"] * 2
    assert "/v27.0/me" not in meta["calls"]
    assert meta["calls"].count("/v27.0/123/media_publish") == 1
    assert client.get(ROOT + "/drafts").json()[0]["status"] == "published"


def test_existing_page_connection_still_loads(client):
    credential_path().write_text('{"account_id":"123","username":"example","token":"fixture"}')
    assert client.get(ACCOUNT).json() == {"account_id": "123", "username": "example", "method": "page"}
