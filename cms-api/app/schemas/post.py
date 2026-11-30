from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import SLUG_PATTERN, UtcDatetime
from app.schemas.taxonomy import TaxonomyOut


class PostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=220, pattern=SLUG_PATTERN)
    excerpt: str = ""
    body_md: str = Field(min_length=1)
    cover_url: str | None = Field(default=None, max_length=500)
    category_ids: list[int] = []
    tag_ids: list[int] = []


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, max_length=220, pattern=SLUG_PATTERN)
    excerpt: str | None = None
    body_md: str | None = Field(default=None, min_length=1)
    cover_url: str | None = Field(default=None, max_length=500)
    category_ids: list[int] | None = None
    tag_ids: list[int] | None = None


class PostCreated(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    status: str
    created_at: UtcDatetime


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    slug: str
    excerpt: str
    body_md: str
    cover_url: str | None
    status: str
    published_at: UtcDatetime | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    categories: list[TaxonomyOut]
    tags: list[TaxonomyOut]


class PostPreview(PostOut):
    body_html: str


class PostList(BaseModel):
    count: int
    page: int
    page_size: int
    results: list[PostOut]


class DailyViews(BaseModel):
    date: str
    views: int


class PostStats(BaseModel):
    """Estadísticas de visitas de un post (vienen de la API de Métricas)."""
    post_id: int
    views: int
    unique_sessions: int
    last_view_at: str | None
    daily: list[DailyViews]
