"""Scope and validate text replacements and proposed carousel additions."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.editorial import EditorialStyle


class DraftText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str = Field(max_length=150)
    body: str = Field(max_length=420)


class PostEditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    editorial_style: EditorialStyle = EditorialStyle.CURIOSITY
    prompt: str = Field(min_length=1, max_length=4000)
    scope: Literal["post", "page", "caption"]
    page: int = Field(ge=1, le=20)
    pages: list[DraftText] = Field(min_length=1, max_length=20)
    caption: str = Field(max_length=2200)
    additional_pages: int | None = Field(default=None, ge=1, le=19)

    @field_validator("prompt", mode="before")
    @classmethod
    def trim_instruction(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def valid_selection(self):
        if self.additional_pages is not None and self.scope != "post":
            raise ValueError("Choose Entire post to add pages.")
        for page in self.pages[1:]:
            page.headline = ""
        if self.page > len(self.pages):
            raise ValueError("Select an existing page.")
        return self

    def original(self, change: "TextChange") -> str:
        if change.field == "caption":
            if self.scope == "page":
                raise ValueError("Page edits cannot change the shared caption.")
            return self.caption
        if (self.scope == "caption" or change.page > len(self.pages)
                or (self.scope == "page" and change.page != self.page)):
            raise ValueError("Page outside the requested scope.")
        return getattr(self.pages[change.page - 1], change.field)


class TextChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(ge=0, le=20)
    field: Literal["headline", "body", "caption"]
    value: str = Field(max_length=2200)

    @model_validator(mode="after")
    def valid_copy(self):
        if (self.field == "caption") != (self.page == 0):
            raise ValueError("Use page zero only for the shared caption.")
        if self.page > 1 and (self.field != "body" or not self.value.strip()):
            raise ValueError("Follow-up pages contain only body text.")
        if self.field == "headline" and (
            not self.value.strip() or len(self.value) > 150 or len(self.value.splitlines()) > 12
        ):
            raise ValueError("A headline needs 1–150 characters and at most 12 lines.")
        if self.field == "body" and len(self.value) > 420:
            raise ValueError("Page text cannot exceed 420 characters.")
        return self


class PostEdits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    changes: list[TextChange] = Field(max_length=41)

    @model_validator(mode="after")
    def unique_fields(self):
        if len({(item.page, item.field) for item in self.changes}) != len(self.changes):
            raise ValueError("Each field can only be edited once.")
        return self

    def checked(self, request: PostEditRequest) -> "PostEdits":
        return PostEdits(changes=[item for item in self.changes if request.original(item) != item.value])


class EditPlan(PostEdits):
    # Infer the number of new pages separately from their source-grounded content.
    append_count: int = Field(ge=0)
