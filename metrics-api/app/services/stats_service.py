"""Lectura de estadísticas: convierte las filas de Mongo en DTOs."""
from datetime import timedelta

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.core.utils import iso, utcnow
from app.repositories.view_repository import ViewRepository
from app.schemas.stats import DailyViewsData, PostStatsData


def _to_data(row: dict) -> PostStatsData:
    return PostStatsData(post_id=row["_id"], views=row["views"], unique_sessions=row["unique"], last_view_at=iso(row["last"]))


class StatsService:
    def __init__(self, repo: ViewRepository):
        self.repo = repo

    async def post_stats(self, post_id: int) -> PostStatsData:
        """Un post sin visitas devuelve ceros (no null), así el panel no tiene que tratar ese caso."""
        row = await self.repo.stats_row(post_id)
        return _to_data(row) if row else PostStatsData(post_id=post_id, views=0, unique_sessions=0, last_view_at=None)

    async def ranking(self, limit: int) -> list[PostStatsData]:
        if not 1 <= limit <= 100:
            raise ValidationError("limit debe estar entre 1 y 100")
        return [_to_data(r) for r in await self.repo.ranking_rows(limit)]

    async def daily(self, post_id: int) -> list[DailyViewsData]:
        """Visitas por día de los últimos DAILY_DAYS días."""
        since = utcnow() - timedelta(days=settings.daily_days)
        return [DailyViewsData(date=r["_id"], views=r["views"]) for r in await self.repo.daily_rows(post_id, since)]
