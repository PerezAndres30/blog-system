"""Consulta de estadísticas a la API de Métricas (GraphQL).

El CMS hace de intermediario: el panel pide GET /api/posts/{id}/stats con su JWT y el CMS llama a Métricas
con la X-API-Key, que se queda en el servidor y nunca llega al navegador.
"""
import logging

import httpx

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError
from app.schemas.post import DailyViews, PostStats

log = logging.getLogger("cms.metrics")

QUERY = """
query($postId: Int!) {
  postStats(postId: $postId) { postId views uniqueSessions lastViewAt daily { date views } }
}
"""


class MetricsService:
    def post_stats(self, post_id: int) -> PostStats:
        if not settings.metrics_url:
            raise ServiceUnavailableError("Las estadísticas no están configuradas (falta METRICS_URL)")
        try:
            resp = httpx.post(
                settings.metrics_url,
                json={"query": QUERY, "variables": {"postId": post_id}},
                headers={"X-API-Key": settings.metrics_api_key},
                timeout=settings.metrics_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            log.warning("No se pudo contactar a Métricas: %s", exc)
            raise ServiceUnavailableError("No se pudo contactar a la API de Métricas") from exc

        if resp.status_code == 401:
            raise ServiceUnavailableError("La API de Métricas rechazó la API key (revisa METRICS_API_KEY)")
        try:
            body = resp.json()
        except ValueError:
            body = {}
        data = (body.get("data") or {}).get("postStats")
        if resp.status_code != 200 or body.get("errors") or data is None:
            log.warning("Respuesta inesperada de Métricas (HTTP %s): %s", resp.status_code, body.get("errors"))
            raise ServiceUnavailableError("La API de Métricas respondió con un error")

        return PostStats(
            post_id=data["postId"],
            views=data["views"],
            unique_sessions=data["uniqueSessions"],
            last_view_at=data["lastViewAt"],
            daily=[DailyViews(date=d["date"], views=d["views"]) for d in data["daily"]],
        )
