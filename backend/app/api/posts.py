import asyncio
from dataclasses import asdict
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.ai.base import EditSuggestions
from app.ai.factory import get_ai_provider
from app.ai.post_edits import EditPlan, PostEditRequest
from app.api.utils import api_error, validate_clip_range
from app.db.session import SessionLocal, get_db
from app.editorial import EditorialStyle
from app.models import Clip, Post, PostImage, Video
from app.services.clip_posts import clip_source, link_clip
from app.services.carousel import Album, export_album, load_album, photo, store_album, validate_trim
from app.services.articles import ArticleError, read_article
from app.services.post_rendering import Design, Page, artwork, frame, jpeg, layout, prepare_image, preview_excerpt, render_movie
from app.services.post_subtitles import post_cues
from app.services.subtitles import clip_cues, shift_segments_for_clip
from app.services.rendering import ensure_source_video
from app.services.youtube import YouTubeError
from app.settings import get_settings


def local_request(request: Request):
    if not request.client or request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise api_error(403, "local_only", "Posts require a local connection.")
    if request.method != "GET" and request.headers.get("X-Media-Hub") != "posts":
        raise api_error(403, "invalid_request", "Open Posts in Media Hub.")


router = APIRouter(prefix="/posts", dependencies=[Depends(local_request)])
settings = get_settings()
render_lock = asyncio.Lock()


class Compose(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    prompt: str = Field(default="", max_length=20000)
    url: str = Field(default="", max_length=2048)
    video_id: str | None = None
    clip_id: str | None = None
    start_ms: int = Field(default=0, ge=0)
    end_ms: int | None = Field(default=None, gt=0)
    manual: bool = False
    page_count: int = Field(default=1, ge=1, le=20)


def video_input(payload: Compose):
    with SessionLocal() as db:
        clip = db.get(Clip, payload.clip_id) if payload.clip_id else None
        if payload.clip_id and (not clip or clip.status != "ready"):
            raise api_error(404, "clip_missing", "Choose a finished clip.")
        video = db.get(Video, clip.video_id if clip else payload.video_id)
        if not video or not video.rights_confirmed:
            raise api_error(404, "video_missing", "Choose a video with confirmed rights.")
        start = clip.start_ms if clip else payload.start_ms
        end = clip.end_ms if clip else payload.end_ms
        if not end:
            raise api_error(422, "missing_range", "Select a video excerpt.")
        validate_clip_range(start, end, video, settings)
        cues = clip_cues(video.transcript_segments, start, end, clip.subtitle_edits_json if clip else None)
        excerpt = " ".join(cue.text for cue in cues)
        if not excerpt and not payload.manual:
            raise api_error(422, "no_transcript", "No transcript in this range. Choose another excerpt or write manually.")
        source = clip_source(clip, video) if clip else dict(
            kind="video", title=video.title, url=video.youtube_url, video_id=video.id,
            clip_id=None, start_ms=start, end_ms=end,
        )
        return source, excerpt[:40000], video.channel_name or "YouTube"


async def footage(source: dict) -> tuple[Path, float, float]:
    duration = (source["end_ms"] - source["start_ms"]) / 1000
    with SessionLocal() as db:
        if source["clip_id"]:
            clip = db.get(Clip, source["clip_id"])
            if clip and clip.file_path and Path(clip.file_path).is_file():
                return Path(clip.file_path), 0, duration
            raise api_error(404, "clip_missing", "This clip is no longer available. The saved image can still be exported.")
        video = db.get(Video, source["video_id"])
        if not video:
            raise api_error(404, "video_missing", "The source video was removed. The saved image can still be exported.")
    path = await ensure_source_video(video, settings)
    return path, source["start_ms"] / 1000, duration


def serialize(post: Post):
    album = load_album(post)
    design = album.design_at(0)
    result = dict(id=post.id, revision=post.revision, design=design, album=album, source=post.source)
    if post.source["kind"] in ("clip", "video"):
        height, top, split = layout(design)
        result["video_panel"] = dict(height=height, top=top, bottom=split)
    else:
        # Preserve the existing response shape for still posts.
        result["album"] = album.model_dump(mode="json", exclude={"trim", "subtitles"})
        result["design"] = design.model_dump(mode="json", exclude={"trim", "subtitles"})
    return result


def lookup(db: Session, post_id: str, revision: str | None = None) -> Post:
    if revision is not None:
        db.execute(text("BEGIN IMMEDIATE"))
    post = db.get(Post, post_id)
    if not post:
        raise api_error(404, "missing_post", "Post not found.")
    if revision is not None and revision != post.revision:
        raise api_error(409, "post_changed", "This post changed in another window. Reload before editing.")
    return post


@router.get("")
def posts(db: Session = Depends(get_db)):
    return [serialize(post) for post in db.scalars(select(Post).order_by(Post.updated_at.desc()))]


@router.get("/{post_id}")
def post_detail(post_id: str, db: Session = Depends(get_db)):
    return serialize(lookup(db, post_id))


@router.post("", status_code=201)
async def create_post(payload: Compose):
    if sum(map(bool, [payload.video_id, payload.clip_id, payload.url])) > 1:
        raise api_error(422, "multiple_sources", "Choose one article, video or clip.")
    source = dict(kind="prompt", title="Prompt", url="")
    material = credit = ""
    image = None
    if payload.video_id or payload.clip_id:
        source, material, credit = await asyncio.to_thread(video_input, payload)
    elif payload.url:
        try:
            article = await asyncio.to_thread(read_article, payload.url)
        except ArticleError as exc:
            raise api_error(422, "article_unavailable", str(exc)) from exc
        material = article.text
        credit = (urlsplit(article.url).hostname or "").removeprefix("www.")
        source = dict(kind="article", url=article.url, title=material.splitlines()[0][:200])
        if article.image:
            try:
                image = await asyncio.to_thread(prepare_image, article.image)
            except ValueError:
                pass
    elif not payload.prompt and not payload.manual:
        raise api_error(422, "missing_source", "Enter a prompt or choose a source.")

    followups = []
    if payload.manual:
        headline = (payload.prompt or material or "Your headline").splitlines()[0][:100]
        caption = payload.prompt[:2200]
        followups = [""] * (payload.page_count - 1)
    else:
        try:
            provider = get_ai_provider(settings)
            if payload.page_count > 1:
                carousel = await asyncio.wait_for(
                    provider.write_carousel(
                        payload.prompt, material, payload.page_count, editorial_style=payload.editorial_style
                    ),
                    timeout=180,
                )
                headline, caption = carousel.headline, carousel.caption
                followups = [page.body for page in carousel.followups]
            else:
                copy = await asyncio.wait_for(
                    provider.write_post(payload.prompt, material, editorial_style=payload.editorial_style), timeout=150
                )
                headline, caption = copy.headline, copy.caption
        except Exception as exc:
            raise api_error(503, "generation_failed", "Could not generate copy. Check your AI connection in Settings or write manually.") from exc

    if source["kind"] in ("clip", "video"):
        try:
            async with render_lock:
                path, start, duration = await footage(source)
                offset = min(1, duration / 2)
                image = await asyncio.to_thread(frame, path, start + offset,
                                                trim_padding=source.get("trim_padding", False))
                source["frame_seconds"] = offset
        except (YouTubeError, OSError, subprocess.SubprocessError, ValueError):
            pass  # Keep generated text even if a source download or frame fails.
    common = dict(credit=credit[:60], stamp=date.today())
    cover = Page(headline=" ".join(headline.split()), **common, show_image=bool(image),
                 image_key="original" if image else None, frame_seconds=source.get("frame_seconds"))
    pages = [cover] + [Page(body=body, credit="", stamp=None, show_image=False) for body in followups]
    design = Album(editorial_style=payload.editorial_style, caption=caption, format="portrait", pages=pages)
    with SessionLocal() as db:
        post = Post(source={**source, "has_image": bool(image)}, design=design.model_dump(mode="json"), image=image)
        db.add(post)
        if payload.clip_id:
            db.flush()
            if db.get(Clip, payload.clip_id):
                link_clip(db, payload.clip_id, post)
        db.commit()
        return serialize(post)


def expansion_source(source: dict) -> str:
    # Resolve only the post's stored source. Never fetch URLs supplied in edit instructions.
    if source["kind"] == "article":
        try:
            return read_article(source["url"], include_image=False).text
        except ArticleError as exc:
            raise api_error(422, "source_unavailable", "Could not read the saved article. Try again or add a page manually.") from exc
    if source["kind"] in ("video", "clip"):
        payload = Compose(clip_id=source.get("clip_id"), video_id=source.get("video_id"),
                          start_ms=source["start_ms"], end_ms=source["end_ms"])
        return video_input(payload)[1]
    return ""


@router.post("/{post_id}/suggest-edits", response_model_exclude_defaults=True)
async def suggest_edits(post_id: str, revision: str, request: PostEditRequest) -> EditSuggestions:
    # Check both sides of a slow provider call without holding a database transaction open.
    def check_revision():
        with SessionLocal() as db:
            post = lookup(db, post_id)
            if post.revision != revision:
                raise api_error(409, "post_changed", "This post changed in another window. Reload before editing.")
            return post.source

    source = check_revision()
    try:
        provider = get_ai_provider(settings)
        if request.additional_pages is not None:
            edits = EditPlan(changes=[], append_count=request.additional_pages)
        else:
            edits = await asyncio.wait_for(provider.edit_post(request), timeout=180)
        checked = edits.checked(request)
        count = edits.append_count if isinstance(edits, EditPlan) else 0
        additions = []
        if count:
            if request.scope != "post":
                raise api_error(422, "invalid_scope", "Choose Entire post to add pages.")
            remaining = 20 - len(request.pages)
            if count > remaining:
                raise api_error(422, "page_limit", f"A post can have up to 20 pages. Space remaining for {remaining}.")
            material = await asyncio.to_thread(expansion_source, source)
            result = await asyncio.wait_for(provider.extend_post(request, material, count), timeout=180)
            if len(result.pages) != count:
                raise ValueError("Incorrect number of new pages.")
            additions = result.pages
    except HTTPException:
        raise
    except TimeoutError as exc:
        raise api_error(504, "edit_timeout", "The edit timed out. Try again with a shorter request.") from exc
    except Exception as exc:
        raise api_error(503, "edit_failed", "Could not suggest edits. Check your AI connection in Settings or rephrase the request.") from exc
    check_revision()
    return EditSuggestions(changes=checked.changes, new_pages=additions)


@router.put("/{post_id}")
def save_post(post_id: str, revision: str, design: Album | Design, db: Session = Depends(get_db)):
    post = lookup(db, post_id, revision)
    if isinstance(design, Design):
        # Single-page clients may edit a cover without deleting any later pages.
        album = load_album(post)
        album.caption, album.format = design.caption, design.format
        if "subtitles" in design.model_fields_set:
            album.subtitles = design.subtitles
        if "trim" in design.model_fields_set:
            album.trim = design.trim
        album.pages[0] = Page.model_validate({**album.pages[0].model_dump(), **design.model_dump(exclude_unset=True)})
    else:
        album = design
    store_album(db, post, album)
    return serialize(post)


@router.post("/{post_id}/image")
def upload_image(post_id: str, revision: str, image: UploadFile, page: int = 0,
                 draft: str | None = Form(None), db: Session = Depends(get_db)):
    try:
        album = Album.model_validate_json(draft) if draft else None
    except ValidationError as exc:
        raise api_error(422, "invalid_pages", "Check the cover headline and page text before uploading.") from exc
    data = image.file.read(8_000_001)
    if len(data) > 8_000_000:
        raise api_error(413, "large_image", "Choose an image under 8 MB.")
    try:
        normalized = prepare_image(data)
    except ValueError as exc:
        raise api_error(422, "bad_image", str(exc)) from exc
    return set_cover(db, post_id, revision, normalized, None, page, album)


@router.post("/{post_id}/frame")
async def select_frame(post_id: str, revision: str, seconds: float, page: int = 0,
                       album: Album | None = None):
    with SessionLocal() as db:
        source = lookup(db, post_id).source
    if source["kind"] not in ("video", "clip") or not 0 <= seconds < (source["end_ms"] - source["start_ms"]) / 1000:
        raise api_error(422, "invalid_frame", "Select a frame inside the excerpt.")
    try:
        async with render_lock:
            path, start, _ = await footage(source)
            image = await asyncio.to_thread(frame, path, start + seconds,
                                            trim_padding=source.get("trim_padding", False))
    except (YouTubeError, OSError, subprocess.SubprocessError, ValueError) as exc:
        raise api_error(503, "frame_failed", "Could not read that frame. Check the source or try an earlier time.") from exc
    with SessionLocal() as db:
        return set_cover(db, post_id, revision, image, seconds, page, album)


def set_cover(db: Session, post_id: str, revision: str, image: bytes, seconds: float | None,
              index: int, album: Album | None):
    post = lookup(db, post_id, revision)
    album = album or load_album(post)
    if not 0 <= index < len(album.pages):
        raise api_error(422, "missing_page", "Select an existing page.")
    asset = PostImage(post_id=post.id, content=image)
    db.add(asset)
    db.flush()
    page = album.pages[index]
    page.image_key, page.frame_seconds, page.show_image = asset.id, seconds, True
    store_album(db, post, album)
    return serialize(post)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: str, revision: str, db: Session = Depends(get_db)):
    db.delete(lookup(db, post_id, revision))
    db.commit()
    return Response(status_code=204)


def draw_post(db: Session, post: Post, design: Design, preview: bool):
    try:
        picture = artwork(design, photo(db, post, design))
    except ValueError as exc:
        raise api_error(422, "layout", str(exc)) from exc
    if preview:
        picture.thumbnail((540, 960))
    return Response(jpeg(picture), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/{post_id}/preview")
def preview(post_id: str, design: Design, db: Session = Depends(get_db)):
    return draw_post(db, lookup(db, post_id), design, True)


@router.post("/{post_id}/overlay.png")
def preview_overlay(post_id: str, design: Design, db: Session = Depends(get_db)):
    if lookup(db, post_id).source["kind"] not in ("clip", "video") or design.page_number != 1:
        raise api_error(422, "no_video", "Select a video cover.")
    return overlay_image(design)


@router.get("/{post_id}/overlay.png")
def clip_overlay(post_id: str, revision: str, db: Session = Depends(get_db)):
    post = lookup(db, post_id)
    if post.revision != revision or post.source["kind"] not in ("clip", "video"):
        raise api_error(409, "post_changed", "Refresh the post to load this clip.")
    return overlay_image(load_album(post).design_at(0))


def overlay_image(design: Design):
    try:
        layer = artwork(design, overlay=True)
    except ValueError as exc:
        raise api_error(422, "layout", str(exc)) from exc
    layer.thumbnail((540, 960))
    buffer = BytesIO()
    layer.save(buffer, "PNG")
    height, top, split = layout(design)
    return Response(buffer.getvalue(), media_type="image/png", headers={
        "Cache-Control": "no-store",
        "X-Video-Panel": json.dumps(dict(height=height, top=top, bottom=split)),
    })


@router.get("/{post_id}/image")
def download(post_id: str, thumbnail: bool = False, page: int = 0, db: Session = Depends(get_db)):
    post = lookup(db, post_id)
    return draw_post(db, post, load_album(post).design_at(page), thumbnail)


@router.get("/{post_id}/carousel.zip")
def download_carousel(post_id: str, revision: str, db: Session = Depends(get_db)):
    post = lookup(db, post_id)
    if post.revision != revision:
        raise api_error(409, "post_changed", "Reload the post before downloading.")
    try:
        archive = export_album(db, post)
    except ValueError as exc:
        raise api_error(422, "layout", str(exc)) from exc
    return Response(archive, media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="demokracia-sot.zip"'})


@router.get("/{post_id}/subtitles")
def subtitles(post_id: str, db: Session = Depends(get_db)):
    source = lookup(db, post_id).source
    clip = db.get(Clip, source["clip_id"]) if source.get("clip_id") else None
    saved = json.loads(clip.subtitle_edits_json or "{}") if clip else {}
    edited = saved.get("sentence_edits", saved)
    # Wrapped lines inherit the original cue's correction (id, id:1, ...).
    return [{**asdict(cue), "clip_edited": cue.id.partition(":")[0] in edited}
            for cue in post_cues(db, source)]


@router.post("/{post_id}/excerpt")
async def excerpt_preview(post_id: str):
    with SessionLocal() as db:
        source = lookup(db, post_id).source
    if source["kind"] != "video":
        raise api_error(422, "no_excerpt", "Choose a source video excerpt.")
    try:
        async with render_lock:
            path, start, duration = await footage(source)
            with TemporaryDirectory(dir=settings.media_root / "temp", prefix="excerpt-") as temp:
                result = await asyncio.to_thread(preview_excerpt, path, start, duration, Path(temp))
                content = await asyncio.to_thread(result.read_bytes)
        return Response(content, media_type="video/mp4", headers={"Cache-Control": "no-store"})
    except (YouTubeError, OSError, subprocess.SubprocessError) as exc:
        raise api_error(503, "excerpt_failed", "Could not prepare the video preview. Check the source.") from exc


@router.post("/{post_id}/movie")
async def movie(post_id: str, design: Design):
    if design.page_number != 1:
        raise api_error(422, "text_page", "Only the cover can include video.")
    with SessionLocal() as db:
        post = lookup(db, post_id)
        source = post.source
        album = load_album(post)
        trim = design.trim if "trim" in design.model_fields_set else album.trim
        if "subtitles" not in design.model_fields_set:
            design.subtitles = album.subtitles
        cues = post_cues(db, source, design.subtitles.edits) if design.subtitles.enabled else []
    if source["kind"] not in ("video", "clip"):
        raise api_error(422, "no_video", "This post has no footage.")
    validate_trim(source, trim)
    temp = TemporaryDirectory(dir=settings.media_root / "temp", prefix="post-")
    try:
        async with render_lock:
            path, start, duration = await footage(source)
            if trim:
                cues = shift_segments_for_clip(cues, trim.start_ms, trim.end_ms)
                start += trim.start_ms / 1000
                duration = (trim.end_ms - trim.start_ms) / 1000
            result = await asyncio.to_thread(render_movie, path, start, duration, design, Path(temp.name),
                                             subtitles=cues, trim_padding=source.get("trim_padding", False))
        return FileResponse(result, media_type="video/mp4", filename="post.mp4",
                            background=BackgroundTask(temp.cleanup))
    except HTTPException:
        temp.cleanup()
        raise
    except (YouTubeError, OSError, subprocess.SubprocessError, ValueError) as exc:
        temp.cleanup()
        raise api_error(503, "movie_failed", "Could not render this excerpt. Check the source, layout and FFmpeg.") from exc
