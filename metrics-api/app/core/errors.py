"""Traduce errores de negocio al formato de respuesta de GraphQL (HTTP + `errors[].extensions.code`)."""
from graphql import GraphQLError
from strawberry.types import Info

from app.core.exceptions import DomainError


def set_http_status(info: Info, code: int, headers: dict | None = None) -> None:
    """Strawberry responde 200 aunque haya errores; aquí se fuerza el código HTTP real (400, 401, 429)."""
    response = info.context["response"]
    response.status_code = code
    for key, value in (headers or {}).items():
        response.headers[key] = value


def to_graphql_error(info: Info, exc: DomainError) -> GraphQLError:
    set_http_status(info, exc.status_code, exc.headers)
    return GraphQLError(exc.message, extensions={"code": exc.code})
