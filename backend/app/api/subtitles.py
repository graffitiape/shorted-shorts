"""Return reviewable text changes only. Timestamps and saved transcripts stay local."""
import asyncio
import re
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StringConstraints

from app.ai import get_ai_provider
from app.ai.base import SubtitleCorrections
from app.api.utils import api_error
from app.services.subtitles import clean_subtitle, clean_subtitle_correction
from app.settings import get_settings


router = APIRouter()


class ProofreadRequest(BaseModel):
    lines: list[Annotated[str, StringConstraints(max_length=4000)]] = Field(min_length=1, max_length=500)


@router.post("/subtitles/proofread")
async def proofread(payload: ProofreadRequest, request: Request) -> SubtitleCorrections:
    if (not request.client or request.client.host not in {"127.0.0.1", "::1", "testclient"}
            or request.headers.get("X-Media-Hub") != "subtitles"):
        raise api_error(403, "local_only", "Open the subtitle editor in Media Hub.")
    lines = [clean_subtitle(line) for line in payload.lines]
    if not all(lines) or sum(map(len, lines)) > 40000:
        raise api_error(422, "invalid_lines", "Check for empty subtitles or shorten the selection.")
    try:
        provider = get_ai_provider(get_settings())
        result = await asyncio.wait_for(provider.proofread_subtitles(lines), timeout=160)
        corrected = lines.copy()
        seen = set()
        for change in result.changes:
            i = change.index
            if i >= len(lines) or i in seen:
                raise ValueError("Unexpected subtitle index")
            seen.add(i)
            value = clean_subtitle_correction(lines[i], change.text)
            if not value or re.findall(r"\d+", value) != re.findall(r"\d+", lines[i]):
                continue
            corrected[i] = value
        return SubtitleCorrections(changes=[
            dict(index=i, text=line) for i, line in enumerate(corrected) if line != payload.lines[i]
        ])
    except Exception as exc:
        raise api_error(503, "proofread_failed",
                        "Could not check the subtitles. Retry or edit them manually.") from exc
