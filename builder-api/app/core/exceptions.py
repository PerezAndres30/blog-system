class AppError(Exception):
    """Error de negocio que se traduce a una respuesta HTTP."""

    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class UnauthorizedError(AppError):
    status_code = 401


class NotFoundError(AppError):
    status_code = 404


class PipelineError(Exception):
    """Falla controlada durante un build (CMS, Astro o despliegue). Su mensaje queda en el build."""
