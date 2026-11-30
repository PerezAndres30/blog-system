import httpx

from app.core.config import settings
from app.core.exceptions import PipelineError

PAGE_SIZE = 100


class CmsClient:
    """Lee los posts publicados de la API de Contenido (GET /api/posts?status=published)."""

    def fetch_published(self) -> list[dict]:
        posts: list[dict] = []
        page = 1
        while True:
            try:
                resp = httpx.get(
                    settings.cms_url.rstrip("/") + "/api/posts",
                    params={"status": "published", "page": page, "page_size": PAGE_SIZE},
                    headers={"X-API-Key": settings.cms_api_key},
                    timeout=20,
                )
            except httpx.HTTPError as exc:
                raise PipelineError(f"No se pudo contactar al CMS: {exc}") from exc
            if resp.status_code != 200:
                raise PipelineError(f"El CMS respondió HTTP {resp.status_code}")
            data = resp.json()
            posts.extend(data["results"])
            if len(posts) >= data["count"] or not data["results"]:
                return posts
            page += 1

    def fetch_landing_content(self) -> dict:
        """Lee todo el contenido de la landing (GET /api/landing/content), en la forma de lib/content.ts."""
        try:
            resp = httpx.get(settings.cms_url.rstrip("/") + "/api/landing/content", headers={"X-API-Key": settings.cms_api_key}, timeout=20)
        except httpx.HTTPError as exc:
            raise PipelineError(f"No se pudo contactar al CMS: {exc}") from exc
        if resp.status_code != 200:
            raise PipelineError(f"El CMS respondió HTTP {resp.status_code} al pedir el contenido de la landing")
        return resp.json()
