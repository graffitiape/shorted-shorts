"""Post cues are always relative to the full excerpt, including after a trim."""

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.utils import api_error
from app.models import Clip, TranscriptSegment
from app.services.subtitles import SubtitleSegment, clean_subtitle, clip_cues, readable_segments


class PostSubtitles(BaseModel):
    enabled: bool = True
    position: int = Field(default=0, ge=0, le=100, strict=True)
    background_opacity: int = Field(default=0, ge=0, le=100, strict=True)
    edits: dict[str, str] = Field(default_factory=dict, max_length=1000)

    def bottom_margin(self, height: int, top: int, bottom: int) -> int:
        # Mirror subtitleMargin in the live player. Keep the lower edge above
        # the logo and leave room for three 52px lines plus padding at the top.
        travel = max(0, bottom - top - 86 - 182)
        return height - bottom + 86 + (travel * self.position + 50) // 100

    @field_validator("edits")
    @classmethod
    def clean_edits(cls, edits):
        cleaned = {key: clean_subtitle(value) for key, value in edits.items()}
        if any(not value or len(value) > 80 for value in cleaned.values()):
            raise ValueError("Enter 1–80 characters per subtitle or restore the original.")
        return cleaned


def post_cues(db: Session, source: dict, edits: dict[str, str] | None = None) -> list[SubtitleSegment]:
    if source.get("kind") not in ("clip", "video") or "start_ms" not in source:
        if edits:
            raise api_error(422, "invalid_subtitles", "Only video posts support subtitles.")
        return []
    clip = db.get(Clip, source["clip_id"]) if source.get("clip_id") else None
    start, end = source["start_ms"], source["end_ms"]
    rows = db.execute(select(TranscriptSegment.id, TranscriptSegment.start_ms, TranscriptSegment.end_ms,
                             TranscriptSegment.text).where(TranscriptSegment.video_id == source.get("video_id")))
    cues = readable_segments(clip_cues(rows, start, end, clip.subtitle_edits_json if clip else None))
    if edits:
        if edits.keys() - {cue.id for cue in cues}:
            raise api_error(422, "invalid_subtitles", "These subtitles have changed. Reload the post.")
        for cue in cues:
            cue.text = edits.get(cue.id, cue.text)
    return cues
