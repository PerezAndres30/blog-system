from fastapi import APIRouter, Depends, Request

from app.core.config import settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limit import client_ip, login_limiter
from app.dependencies import get_auth_service
from app.schemas.auth import LoginIn, TokenOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def limit_login(request: Request) -> None:
    wait = login_limiter.hit(client_ip(request), settings.login_rate_per_min, 60)
    if wait:
        raise RateLimitedError(wait, "Demasiados intentos de inicio de sesión")


@router.post("/login", response_model=TokenOut, dependencies=[Depends(limit_login)])
def login(data: LoginIn, service: AuthService = Depends(get_auth_service)):
    return service.login(data)
