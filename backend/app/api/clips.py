from pathlib import Path

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.utils import api_error, guard_instagram_deletion
from app.db.session import get_db
from app.models import Clip
from app.schemas.api import ActionResult, ClipOut
from app.services.storage import open_in_file_manager


router = APIRouter()


@router.get("/clips", response_model=list[ClipOut])
def list_clips(db: Session = Depends(get_db)) -> list[Clip]:
    return list(db.scalars(select(Clip).order_by(Clip.created_at.desc())))


@router.get("/clips/{clip_id}", response_model=ClipOut)
def get_clip(clip_id: str, db: Session = Depends(get_db)) -> Clip:
    clip = db.get(Clip, clip_id)
    if not clip:
        raise api_error(404, "clip_not_found", "Clip not found.")
    return clip


@router.get("/clips/{clip_id}/file")
def get_clip_file(clip_id: str, download: bool = False, db: Session = Depends(get_db)) -> FileResponse:
    clip = db.get(Clip, clip_id)
    if not clip or not clip.file_path or not Path(clip.file_path).exists():
        raise api_error(404, "clip_file_not_found", "Generated MP4 is not available.")
    return FileResponse(
        clip.file_path,
        media_type="video/mp4",
        filename=f"{clip.title}.mp4" if download else None,
        content_disposition_type="attachment" if download else "inline",
    )


@router.post("/clips/{clip_id}/open", response_model=ActionResult)
def open_clip_folder(clip_id: str, db: Session = Depends(get_db)) -> ActionResult:
    clip = db.get(Clip, clip_id)
    if not clip or not clip.file_path:
        raise api_error(404, "clip_file_not_found", "Generated MP4 is not available.")
    open_in_file_manager(Path(clip.file_path).parent)
    return ActionResult(message="Opened the generated clips folder.")


@router.delete("/clips/{clip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_clip(clip_id: str, db: Session = Depends(get_db)) -> Response:
    guard_instagram_deletion(db, Clip.id == clip_id)
    clip = db.get(Clip, clip_id)
    if not clip:
        raise api_error(404, "clip_not_found", "Clip not found.")
    file_path = Path(clip.file_path) if clip.file_path else None
    db.delete(clip)
    db.commit()
    if file_path:
        file_path.unlink(missing_ok=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
