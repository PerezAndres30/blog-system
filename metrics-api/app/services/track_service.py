"""Reglas de la mutation `track`: límite por IP, validación, bots y una visita por sesión."""
import re
import uuid
from datetime import timedelta

from app.core.config import settings
from app.core.exceptions import RateLimitedError, ValidationError
from app.core.rate_limit import SlidingWindow, track_limiter
from app.core.utils import utcnow
from app.repositories.view_repository import ViewRepository

ALLOWED_EVENTS = {"view"}
BOT_RE = re.compile(r"bot|crawl|spider|slurp|headless|phantom|lighthouse|curl|wget|python-requests|httpx", re.I)


class TrackService:
    def __init__(self, repo: ViewRepository, limiter: SlidingWindow = track_limiter):
        self.repo, self.limiter = repo, limiter

    async def track(self, post_id: int, session_id: str, event: str, ip: str, user_agent: str) -> bool:
        """True = visita guardada. False = ignorada (bot o repetida). Lanza RateLimitedError / ValidationError."""
        # 1) Límite por IP -> 429 (se cuenta antes de validar, para que el spam inválido también gaste cupo)
        wait = self.limiter.hit(ip, settings.track_rate_per_min)
        if wait:
            raise RateLimitedError(wait)

        # 2) Validación -> 400
        problems = []
        if post_id <= 0:
            problems.append("postId debe ser un entero positivo")
        try:
            uuid.UUID(session_id)
        except ValueError:
            problems.append("sessionId debe tener formato UUID")
        if event not in ALLOWED_EVENTS:
            problems.append(f"event debe ser uno de {sorted(ALLOWED_EVENTS)}")
        if problems:
            raise ValidationError("; ".join(problems))

        # 3) Bots conocidos: no se cuentan
        if BOT_RE.search(user_agent or ""):
            return False

        # 4) Una visita por (post, sesión) cada DEDUP_MINUTES
        now = utcnow()
        if await self.repo.has_visit_since(post_id, session_id, now - timedelta(minutes=settings.dedup_minutes)):
            return False

        await self.repo.add(post_id, session_id, event, now)
        return True
