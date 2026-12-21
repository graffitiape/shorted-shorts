from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.api.utils import api_error
from app.db.session import get_db
from app.models import BrandSettings
from app.schemas.api import BrandOut, BrandUpdate
from app.settings import get_settings


router = APIRouter()
settings = get_settings()
ALLOWED_FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}


def get_or_create_brand(db: Session) -> BrandSettings:
    brand = db.get(BrandSettings, "default")
    if not brand:
        brand = BrandSettings(id="default")
        db.add(brand)
        db.commit()
        db.refresh(brand)
    return brand


@router.get("/brand", response_model=BrandOut)
def get_brand(db: Session = Depends(get_db)) -> BrandSettings:
    return get_or_create_brand(db)


@router.put("/brand", response_model=BrandOut)
def update_brand(payload: BrandUpdate, db: Session = Depends(get_db)) -> BrandSettings:
    brand = get_or_create_brand(db)
    for key, value in payload.model_dump().items():
        setattr(brand, key, value)
    db.commit()
    db.refresh(brand)
    return brand


@router.get("/brand/logo")
def get_logo(db: Session = Depends(get_db)) -> FileResponse:
    brand = get_or_create_brand(db)
    if not brand.logo_path or not Path(brand.logo_path).exists():
        raise api_error(404, "logo_not_found", "No organization logo has been uploaded.")
    return FileResponse(brand.logo_path)


@router.post("/brand/logo", response_model=BrandOut)
async def upload_logo(
    logo: UploadFile = File(...), db: Session = Depends(get_db)
) -> BrandSettings:
    content = await logo.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise api_error(413, "logo_too_large", "Logo must be smaller than 10 MB.")
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
            image_format = image.format or ""
    except (UnidentifiedImageError, OSError) as error:
        raise api_error(422, "invalid_logo", "Logo must be a valid PNG, JPG, or WEBP image.") from error
    if image_format not in ALLOWED_FORMATS:
        raise api_error(422, "invalid_logo", "Logo must be a PNG, JPG, or WEBP image.")
    target = settings.media_root / "brand" / f"logo{ALLOWED_FORMATS[image_format]}"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(target)
    brand = get_or_create_brand(db)
    previous = Path(brand.logo_path) if brand.logo_path else None
    brand.logo_path = str(target.resolve())
    db.commit()
    db.refresh(brand)
    if previous and previous != target:
        previous.unlink(missing_ok=True)
    return brand
