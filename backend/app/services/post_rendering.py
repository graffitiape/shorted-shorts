"""Shared typography and compositing for still posts and moving footage."""
from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import subprocess
from typing import Literal

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.post_subtitles import PostSubtitles
from app.services.rendering import _filter_path
from app.services.subtitles import SubtitleSegment, generate_ass

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "posts"
WIDTH = 1080
HEIGHTS = {"square": 1080, "portrait": 1350, "reel": 1920}
RED = "#e31216"


PostFormat = Literal["square", "portrait", "reel"]


class Page(BaseModel):
    headline: str = Field(default="", max_length=150)
    body: str = Field(default="", max_length=420)
    image_key: str | None = Field(default=None, max_length=36)
    frame_seconds: float | None = Field(default=None, ge=0)
    credit: str = Field(max_length=60)
    stamp: date | None
    theme: Literal["dark", "light"] = "dark"
    focus: int = Field(default=50, ge=0, le=100)
    show_image: bool = True

    @field_validator("credit")
    @classmethod
    def single_line(cls, value):
        return " ".join(value.split())

    @field_validator("headline")
    @classmethod
    def check_headline(cls, value):
        if len(value.splitlines()) > 12:
            raise ValueError("Use at most 12 headline lines.")
        return value


class VideoTrim(BaseModel):
    """Offsets into the original excerpt. The end is exclusive."""
    start_ms: int = Field(ge=0, strict=True)
    end_ms: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def check_order(self):
        if self.end_ms - self.start_ms < 100:
            raise ValueError("Keep at least 0.1 seconds of video.")
        return self


class Design(Page):
    subtitles: PostSubtitles = Field(default_factory=PostSubtitles)
    trim: VideoTrim | None = None
    caption: str = Field(max_length=2200)
    format: PostFormat = "portrait"
    page_number: int = Field(default=1, ge=1, le=20)
    page_count: int = Field(default=1, ge=1, le=20)

    @model_validator(mode="after")
    def validate_cover(self):
        if self.page_number == 1 and not self.headline.strip():
            raise ValueError("Enter a cover headline.")
        return self


def jpeg(image: Image.Image, quality: int = 94) -> bytes:
    buffer = BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=quality, subsampling=0)
    return buffer.getvalue()


def prepare_image(content: bytes) -> bytes:
    try:
        with Image.open(BytesIO(content), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 24000000:
                raise ValueError("Choose an image under 24 megapixels.")
            image.thumbnail((2160, 2160))
            return jpeg(ImageOps.exif_transpose(image))
    except (Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError("Choose a valid JPEG, PNG or WebP image.") from exc


@lru_cache(maxsize=64)
def font(size: int):
    return ImageFont.truetype(str(ASSETS / "Anton-Regular.ttf"), size)


def lines_for(text: str, size: int) -> list[str]:
    face = font(size)
    lines = []
    for paragraph in text.upper().splitlines():
        line = ""
        for word in paragraph.split():
            joined = (line + " " + word).strip()
            if line and face.getlength(joined) > 988:
                lines.append(line)
                line = ""
            line = (line + " " + word).strip()
            while face.getlength(line) > 988:
                cut = max(1, int(len(line) * 980 / face.getlength(line)))
                while cut > 1 and face.getlength(line[:cut]) > 988:
                    cut -= 1
                lines.append(line[:cut])
                line = line[cut:]
        if line:
            lines.append(line)
    return lines


def headline(draw, text, top, bottom, color):
    def measure(size):
        face = font(size)
        lines = lines_for(text, size)
        boxes = [face.getbbox(line, anchor="ls") for line in lines]
        # One baseline interval for the entire title. A cedilla or accent must
        # never push just its neighboring line out of rhythm.
        gap = max(2, round(size * 0.06))
        step = round(size * 1.10)
        for previous, following in zip(boxes, boxes[1:]):
            step = max(step, previous[3] - following[1] + gap)
        height = (len(lines) - 1) * step + boxes[-1][3] - boxes[0][1]
        return height, lines, boxes, step

    if not text.strip():
        return
    low, high = 8, 180
    while low < high:
        size = (low + high + 1) // 2
        if measure(size)[0] <= bottom - top:
            low = size
        else:
            high = size - 1
    height, lines, boxes, step = measure(low)
    if height > bottom - top:
        raise ValueError("Remove some manual line breaks to fit the headline.")
    baseline = top + (bottom - top - height) // 2 - boxes[0][1]
    for line, (left, _, right, _) in zip(lines, boxes):
        draw.text(((WIDTH - right - left) / 2, baseline), line, font=font(low), fill=color, anchor="ls")
        baseline += step


@lru_cache(maxsize=50)
def body_font(size: int):
    face = ImageFont.truetype(str(ASSETS / "DMSans.ttf"), size)
    face.set_variation_by_axes([14, 500])
    return face


def paragraph(draw, text, top, bottom, color):
    words = text.split()
    for size in range(58, 13, -2):
        face = body_font(size)
        lines = []
        line = ""
        for word in words:
            if line and face.getlength(line + " " + word) > 950:
                lines.append(line)
                line = ""
            while face.getlength(word) > 950:
                cut = max(1, int(len(word) * 928 / face.getlength(word)))
                while cut > 1 and face.getlength(word[:cut]) > 950:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = (line + " " + word).strip()
        if line:
            lines.append(line)
        step = round(size * 1.28)
        if step * len(lines) <= bottom - top:
            break
    for i, line in enumerate(lines):
        draw.text((540, top + i * step), line, font=face, fill=color, anchor="mt")


def text_page(draw, text: str, height: int, color: str) -> None:
    """Fit the body in a vertically centered column, preserving paragraph breaks."""
    margin = 88
    width = WIDTH - 2 * margin
    available = min(height - 2 * margin, 1370)
    paragraphs = [part.split() for part in text.splitlines() if part.strip()]
    if not paragraphs:
        return

    def measure(size):
        face = body_font(size)
        step = round(size * 1.32)
        lines = []
        y = 0
        for words in paragraphs:
            if lines:
                y += step // 2
            line = ""
            for word in words:
                if line and face.getlength(line + " " + word) > width:
                    lines.append((line, y))
                    y += step
                    line = ""
                while face.getlength(word) > width:
                    cut = max(1, int(len(word) * width / face.getlength(word)))
                    while cut > 1 and face.getlength(word[:cut]) > width:
                        cut -= 1
                    lines.append((word[:cut], y))
                    y += step
                    word = word[cut:]
                line = (line + " " + word).strip()
            # Share a short final line with the preceding line when both can fit.
            if len(words) > 1 and " " not in line and lines:
                previous, baseline = lines[-1]
                prefix, _, last = previous.rpartition(" ")
                if prefix and face.getlength(last + " " + line) <= width and face.getlength(prefix) >= face.getlength(line):
                    lines[-1] = (prefix, baseline)
                    line = last + " " + line
            lines.append((line, y))
            y += step
        return lines, y

    low, high = 18, 76
    while low < high:
        size = (low + high + 1) // 2
        if measure(size)[1] <= available:
            low = size
        else:
            high = size - 1
    lines, block_height = measure(low)
    if block_height > available:
        raise ValueError("Remove some paragraph breaks to fit this page.")
    top = (height - block_height) // 2
    for line, offset in lines:
        draw.text((margin, top + offset + low), line, font=body_font(low), fill=color, anchor="ls")


def layout(design: Design) -> tuple[int, int, int]:
    height = HEIGHTS[design.format]
    offset = 270 if design.format == "reel" else 0
    split = {"square": 608, "portrait": 748, "reel": 1020}[design.format]
    if design.body.strip():
        split -= 180
    return height, offset, split


def artwork(design: Design, photo: bytes | None = None, *, overlay=False) -> Image.Image:
    height, offset, split = layout(design)
    dark = design.theme == "dark"
    bg, ink = ("#1d1b1b", "white") if dark else ("white", "#111111")
    canvas = Image.new("RGBA", (WIDTH, height), bg)
    draw = ImageDraw.Draw(canvas)
    if design.page_number > 1:
        text_page(draw, design.body, height, ink)
        return canvas
    if overlay:
        draw.rectangle((0, offset, WIDTH, split - 1), fill=(0, 0, 0, 0))
    elif photo and design.show_image:
        with Image.open(BytesIO(photo)) as image:
            focus = design.focus / 100
            canvas.paste(ImageOps.fit(image, (WIDTH, split - offset), centering=(focus, focus)), (0, offset))
    else:
        split = offset + (height - offset * 2) // 4
    with Image.open(ASSETS / ("dark3.png" if dark else "Light3.png")) as logo:
        mark = logo.crop((35, 330, 895, 702)).resize((218, 94), Image.Resampling.LANCZOS)
    draw.rectangle((0, split - 3, WIDTH, split + 2), fill=RED)
    draw.rounded_rectangle((409, split - 61, 671, split + 61), 16, fill=bg)
    canvas.paste(mark, (431, split - 47))
    details = "   •   ".join(filter(None, [
        design.credit.strip().upper(), design.stamp.strftime("%d.%m.%Y") if design.stamp else "",
    ]))
    if details:
        size = 26
        while size > 10 and font(size).getlength(details) > 960:
            size -= 1
        draw.text((540, split + 79), details, font=font(size), fill=ink, anchor="mm")
    top = split + (132 if details else 78)
    bottom = height - (275 if offset else 38)
    if design.body.strip():
        title_bottom = top + int((bottom - top) * 0.39)
        headline(draw, design.headline, top, title_bottom, ink)
        paragraph(draw, design.body, title_bottom + 24, bottom, ink)
    else:
        headline(draw, design.headline, top, bottom, ink)
    return canvas


def clip_crop(trim_padding: bool) -> str:
    # Fit/blur renders put the landscape interview in the middle of a vertical canvas.
    return "crop=iw:'min(ih,round(iw*9/32)*2)'," if trim_padding else ""


def frame(path: Path, seconds: float, *, trim_padding: bool = False) -> bytes:
    process = subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-ss", str(seconds), "-i", str(path),
        "-frames:v", "1", "-vf", clip_crop(trim_padding) + "scale=1440:1440:force_original_aspect_ratio=decrease",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "2", "-",
    ], capture_output=True, check=True, timeout=30)
    return prepare_image(process.stdout)


def preview_excerpt(path: Path, start: float, duration: float, directory: Path) -> Path:
    # Send only the originally selected excerpt to the player. It can then seek locally.
    output = directory / "excerpt.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-i", str(path),
        "-t", str(duration), "-map", "0:v:0", "-map", "0:a:0?", "-vf",
        "scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(output),
    ], check=True, capture_output=True, timeout=180)
    return output


def render_movie(path: Path, start: float, duration: float, design: Design, directory: Path,
                 *, trim_padding: bool = False, subtitles: list[SubtitleSegment] | None = None) -> Path:
    height, offset, split = layout(design)
    media_height = split - offset
    focus = design.focus / 100
    layer = directory / "overlay.png"
    output = directory / "post.mp4"
    artwork(design, overlay=True).save(layer)
    filters = (
        f"[0:v]{clip_crop(trim_padding)}scale={WIDTH}:{media_height}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{media_height}:(iw-ow)*{focus}:(ih-oh)*{focus},setsar=1,"
        f"pad={WIDTH}:{height}:0:{offset}[base];[base][1:v]overlay=0:0:eof_action=repeat[out]"
    )
    if subtitles:
        track = directory / "post.ass"
        generate_ass(track, subtitles, 52, "bottom", WIDTH, height,
                     bottom_margin=design.subtitles.bottom_margin(height, offset, split),
                     background_opacity=design.subtitles.background_opacity)
        filters += f";[out]ass='{_filter_path(track)}'[captioned]"
    subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-i", str(path), "-i", str(layer),
        "-t", str(duration), "-filter_complex", filters, "-map", "[captioned]" if subtitles else "[out]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(output),
    ], check=True, capture_output=True, timeout=300)
    return output
