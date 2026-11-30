from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


UtcDatetime = Annotated[datetime, PlainSerializer(_iso_utc, return_type=str)]


class WebhookIn(BaseModel):
    """post.published / post.unpublished (con post_id) regeneran el blog; landing.updated (sin post_id) regenera la landing."""
    event: Literal["post.published", "post.unpublished", "landing.updated"]
    post_id: int | None = None
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def _post_events_need_post_id(self):
        if self.event.startswith("post.") and self.post_id is None:
            raise ValueError("post_id es obligatorio en los eventos post.*")
        return self

    @property
    def target(self) -> str:
        return "landing" if self.event == "landing.updated" else "blog"


class BuildStartIn(BaseModel):
    target: Literal["blog", "landing"] = Field(default="blog", description="Qué sitio construir")
    trigger: Literal["webhook", "manual"] = "manual"
    post_id: int | None = None
    deploy: bool = Field(default=True, description="false = solo construye el sitio, sin desplegarlo")


class BuildQueued(BaseModel):
    build_id: str
    status: str


class BuildOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    build_id: str = Field(validation_alias="id")
    status: str
    target: str
    trigger: str
    posts_rendered: int
    started_at: UtcDatetime | None
    finished_at: UtcDatetime | None
    deployment_url: str | None
    error: str | None
