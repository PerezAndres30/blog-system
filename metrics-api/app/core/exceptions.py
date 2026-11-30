"""Errores de negocio. Los lanzan los services; la capa GraphQL (core/errors.py) los convierte a HTTP + GraphQL."""


class DomainError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

    @property
    def headers(self) -> dict:
        return {}


class ValidationError(DomainError):
    status_code = 400
    code = "VALIDATION_ERROR"


class RateLimitedError(DomainError):
    status_code = 429
    code = "TOO_MANY_REQUESTS"

    def __init__(self, retry_after: int, message: str = "Demasiadas solicitudes"):
        super().__init__(message)
        self.retry_after = retry_after

    @property
    def headers(self) -> dict:
        return {"Retry-After": str(self.retry_after)}
