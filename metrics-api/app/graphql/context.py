from fastapi import Depends, Request, Response

from app.dependencies import get_stats_service, get_track_service
from app.services.stats_service import StatsService
from app.services.track_service import TrackService


async def get_context(
    request: Request,
    response: Response,
    track: TrackService = Depends(get_track_service),
    stats: StatsService = Depends(get_stats_service),
) -> dict:
    """Lo que ven los resolvers en `info.context`: la petición, la respuesta HTTP y los services."""
    return {"request": request, "response": response, "track": track, "stats": stats}
