"""Cableado de capas: Resolver -> Service -> Repository (inyección con FastAPI)."""
from fastapi import Depends

from app.repositories.view_repository import ViewRepository
from app.services.stats_service import StatsService
from app.services.track_service import TrackService


def get_view_repository() -> ViewRepository:
    return ViewRepository()


def get_track_service(repo: ViewRepository = Depends(get_view_repository)) -> TrackService:
    return TrackService(repo)


def get_stats_service(repo: ViewRepository = Depends(get_view_repository)) -> StatsService:
    return StatsService(repo)
