from fastapi import APIRouter, Depends

from app.dependencies import get_auth_service
from app.schemas.auth import LoginIn, TokenOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, service: AuthService = Depends(get_auth_service)):
    return service.login(data)
