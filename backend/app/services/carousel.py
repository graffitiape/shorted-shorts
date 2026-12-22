from io import BytesIO
from zipfile import ZipFile

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.utils import api_error
from app.models import Post, PostImage
from app.services.post_rendering import Design, Page, PostFormat, artwork, jpeg


class Album(BaseModel):
    caption: str = Field(max_length=2200)
    format: PostFormat
    pages: list[Page] = Field(min_length=1, max_length=20)

    def design_at(self, index: int) -> Design:
        if not 0 <= index < len(self.pages):
            raise api_error(422, "missing_page", "Select an existing page.")
        return Design(**self.pages[index].model_dump(), caption=self.caption, format=self.format,
                      page_number=index + 1, page_count=len(self.pages))


def load_album(post: Post) -> Album:
    if "pages" in post.design:
        return Album.model_validate(post.design)
    # A pre-carousel post keeps its original photo and can be opened without a data rewrite.
    page = Page.model_validate({
        **post.design, "image_key": "original" if post.source.get("has_image") else None,
        "frame_seconds": post.source.get("frame_seconds"),
    })
    return Album(caption=post.design["caption"], format=post.design["format"], pages=[page])


def store_album(db: Session, post: Post, album: Album):
    if not album.pages[0].headline.strip():
        raise api_error(422, "missing_headline", "Enter a cover headline.")
    referenced = {page.image_key for page in album.pages if page.image_key}
    existing = set(db.scalars(select(PostImage.id).where(PostImage.post_id == post.id)))
    if referenced - existing - {"original"} or ("original" in referenced and post.image is None):
        raise api_error(422, "unknown_image", "An image is unavailable. Reload the post.")
    if "original" not in referenced:
        post.image = None
    if existing - referenced:
        db.execute(delete(PostImage).where(PostImage.post_id == post.id, PostImage.id.in_(existing - referenced)))
    post.design = album.model_dump(mode="json")
    cover = album.pages[0]
    post.source = {**post.source, "has_image": bool(cover.image_key), "frame_seconds": cover.frame_seconds}
    db.commit()


def photo(db: Session, post: Post, design: Design) -> bytes | None:
    if design.page_number > 1 or not design.show_image or not design.image_key:
        return None
    if design.image_key == "original":
        return post.image
    return db.scalar(select(PostImage.content).where(
        PostImage.id == design.image_key, PostImage.post_id == post.id
    ))


def export_album(db: Session, post: Post) -> bytes:
    output = BytesIO()
    album = load_album(post)
    with ZipFile(output, "w") as archive:
        for index in range(len(album.pages)):
            design = album.design_at(index)
            if index and not design.body.strip():
                raise ValueError(f"Enter text on page {index + 1} before exporting.")
            image = artwork(design, photo(db, post, design))
            archive.writestr(f"{index + 1:02d}-demokracia-sot.jpg", jpeg(image))
        archive.writestr("caption.txt", album.caption)
    return output.getvalue()
