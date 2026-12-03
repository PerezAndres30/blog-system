class AppError(Exception):
    """Error de negocio que se traduce a una respuesta HTTP."""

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


class RateLimitedError(AppError):
    status_code = 429

    def __init__(self, retry_after: int, message: str = "Demasiadas solicitudes"):
        super().__init__(message)
        self.headers = {"Retry-After": str(retry_after)}


class PipelineError(Exception):
    """Falla controlada durante un build (CMS, Astro o despliegue). Su mensaje queda en el build."""
