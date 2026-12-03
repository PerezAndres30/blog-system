"""Errores de dominio. Los services los lanzan; errors.py los traduce a HTTP."""


class AppError(Exception):
    status_code = 400
    headers: dict | None = None

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class UnauthorizedError(AppError):
    status_code = 401


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class UnprocessableError(AppError):
    status_code = 422


class ServiceUnavailableError(AppError):
    """Un servicio del que depende la petición (p. ej. Métricas) no está disponible."""
    status_code = 503


class ForbiddenError(AppError):
    """El usuario está autenticado pero su rol no alcanza para la acción."""
    status_code = 403


class RateLimitedError(AppError):
    status_code = 429

    def __init__(self, retry_after: int, message: str = "Demasiadas solicitudes"):
        super().__init__(message)
        self.headers = {"Retry-After": str(retry_after)}
