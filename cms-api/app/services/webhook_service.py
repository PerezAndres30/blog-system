import logging
import time
from datetime import datetime, timezone

import httpx

from app.core.config import settings

log = logging.getLogger("cms.webhook")


def notify_generator(event: str, post_id: int | None = None) -> None:
    """Avisa a la API de Orquestación (POST /webhook/cms-published).

    Eventos: post.published · post.unpublished (con post_id) y landing.updated (sin post_id).

    1 intento + reintentos con las esperas de settings.webhook_retry_delays (1 s, 5 s, 20 s).
    Corre en segundo plano: nunca bloquea ni rompe la respuesta al administrador.
    """
    if not settings.generator_url:
        log.info("GENERATOR_URL vacío: webhook omitido (%s, post %s)", event, post_id)
        return

    url = settings.generator_url.rstrip("/") + "/webhook/cms-published"
    payload: dict = {"event": event, "occurred_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if post_id is not None:
        payload["post_id"] = post_id
    headers = {"X-Webhook-Secret": settings.webhook_secret}

    for attempt, wait in enumerate([0.0, *settings.webhook_retry_delays], start=1):
        if wait:
            time.sleep(wait)
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=10)
            if resp.status_code < 300:
                return
            log.warning("Webhook intento %s: HTTP %s", attempt, resp.status_code)
        except httpx.HTTPError as exc:
            log.warning("Webhook intento %s falló: %s", attempt, exc)
    log.error("Webhook agotó los reintentos (%s, post %s)", event, post_id)
