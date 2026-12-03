import logging

import jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_token, decode_token, verify_password
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginIn, TokenOut


log = logging.getLogger("cms.auth")


def mask_email(email: str) -> str:
    """andres@correo.com -> a***@correo.com"""
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


class AuthService:
    def __init__(self, users: UserRepository):
        self.users = users

    def login(self, data: LoginIn) -> TokenOut:
        user = self.users.get_by_email(data.email.lower())
        if user is None or not verify_password(data.password, user.password_hash):
            log.warning("Inicio de sesión fallido: %s", mask_email(data.email.lower()))
            raise UnauthorizedError("Correo o contraseña incorrectos")
        return TokenOut(access_token=create_token(user.id, user.role), expires_in=settings.jwt_expire_minutes * 60)

    def user_from_token(self, token: str) -> User:
        try:
            user = self.users.get_by_id(int(decode_token(token)["sub"]))
        except (jwt.PyJWTError, KeyError, ValueError):
            user = None
        if user is None:
            raise UnauthorizedError("Token inválido o expirado")
        return user
