"""Cableado de capas: Controller -> Service -> Repository."""
import hmac

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.repositories.build_repository import BuildRepository
from app.services.build_service import BuildService
from app.services.idempotency_service import IdempotencyService


def get_build_service(request: Request, db: Session = Depends(get_db)) -> BuildService:
    return BuildService(BuildRepository(db), request.app.state.worker)


def require_webhook_secret(x_webhook_secret: str | None = Header(default=None)) -> None:
    if x_webhook_secret is None or not hmac.compare_digest(x_webhook_secret, settings.webhook_secret):
        raise UnauthorizedError("Webhook secret inválido")


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if x_api_key is None or not hmac.compare_digest(x_api_key, settings.service_api_key):
        raise UnauthorizedError("API key inválida")


def get_idempotency_service(db: Session = Depends(get_db)) -> IdempotencyService:
    return IdempotencyService(db)
