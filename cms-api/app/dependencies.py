"""Cableado de capas: Controller -> Service -> Repository -> Model."""
import hmac
from dataclasses import dataclass

from fastapi import BackgroundTasks, Depends, Header
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models import User
from app.repositories.post_repository import PostRepository
from app.repositories.taxonomy_repository import CategoryRepository, TagRepository
from app.repositories.user_repository import UserRepository
from app.services import webhook_service
from app.services.auth_service import AuthService
from app.services.idempotency_service import IdempotencyService
from app.services.landing_service import LandingService
from app.services.metrics_service import MetricsService
from app.services.post_service import PostService
from app.services.taxonomy_service import TaxonomyService


# ---------- services ----------
def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    return AuthService(UserRepository(db))


def get_notifier(background: BackgroundTasks):
    def notify(event: str, post_id: int | None = None) -> None:
        background.add_task(webhook_service.notify_generator, event, post_id)

    return notify


def get_post_service(db: Session = Depends(get_db), notify=Depends(get_notifier)) -> PostService:
    return PostService(PostRepository(db), CategoryRepository(db), TagRepository(db), notify)


def get_landing_service(db: Session = Depends(get_db), notify=Depends(get_notifier)) -> LandingService:
    return LandingService(db, notify)


def get_idempotency_service(db: Session = Depends(get_db)) -> IdempotencyService:
    return IdempotencyService(db)


def get_metrics_service() -> MetricsService:
    return MetricsService()


def get_category_service(db: Session = Depends(get_db)) -> TaxonomyService:
    return TaxonomyService(CategoryRepository(db))


def get_tag_service(db: Session = Depends(get_db)) -> TaxonomyService:
    return TaxonomyService(TagRepository(db))


# ---------- autenticación ----------
@dataclass
class Access:
    user: User | None = None
    is_service: bool = False


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def current_user(authorization: str | None = Header(default=None), auth: AuthService = Depends(get_auth_service)) -> User:
    token = _bearer(authorization)
    if not token:
        raise UnauthorizedError("Falta el token de autenticación")
    return auth.user_from_token(token)


def admin_user(user: User = Depends(current_user)) -> User:
    """Solo rol admin (la landing es la presentación pública: editarla y publicarla es de administrador)."""
    if user.role != "admin":
        raise ForbiddenError("Se requiere rol admin para esta acción")
    return user


def reader(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    auth: AuthService = Depends(get_auth_service),
) -> Access:
    """JWT (administrador) o X-API-Key (servicios como la API de Orquestación)."""
    if x_api_key is not None:
        if hmac.compare_digest(x_api_key, settings.service_api_key):
            return Access(is_service=True)
        raise UnauthorizedError("API key inválida")
    token = _bearer(authorization)
    if not token:
        raise UnauthorizedError("Falta el token o la API key")
    return Access(user=auth.user_from_token(token))
