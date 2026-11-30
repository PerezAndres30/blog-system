"""Tipos del esquema GraphQL (la forma pública de la API)."""
import strawberry
from strawberry.types import Info

from app.schemas.stats import PostStatsData


@strawberry.type
class DailyViews:
    date: str
    views: int


@strawberry.type
class TrackResult:
    accepted: bool


@strawberry.type
class PostStats:
    post_id: int
    views: int
    unique_sessions: int
    last_view_at: str | None

    @strawberry.field
    async def daily(self, info: Info) -> list[DailyViews]:
        """Visitas por día. Solo se consulta a Mongo si el cliente incluye este campo."""
        rows = await info.context["stats"].daily(self.post_id)
        return [DailyViews(date=r.date, views=r.views) for r in rows]


def to_gql(data: PostStatsData) -> PostStats:
    return PostStats(post_id=data.post_id, views=data.views, unique_sessions=data.unique_sessions,
                     last_view_at=data.last_view_at)
