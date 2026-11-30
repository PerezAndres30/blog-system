"""Esquema GraphQL de la API de Métricas.

Query:    postStats(postId), ranking(limit)      -> requieren X-API-Key
Mutation: track(postId, sessionId, event)        -> pública (CORS al dominio del blog + límite por IP)

Los resolvers solo traducen entre GraphQL y los services (igual que un controller en el CMS): no tienen reglas ni consultas.
"""
import strawberry
from strawberry.types import Info

from app.core.errors import to_graphql_error
from app.core.exceptions import DomainError
from app.core.utils import client_ip
from app.graphql.permissions import IsApiKey
from app.graphql.types import PostStats, TrackResult, to_gql


@strawberry.type
class Query:
    @strawberry.field(permission_classes=[IsApiKey])
    async def post_stats(self, info: Info, post_id: int) -> PostStats | None:
        return to_gql(await info.context["stats"].post_stats(post_id))

    @strawberry.field(permission_classes=[IsApiKey])
    async def ranking(self, info: Info, limit: int = 10) -> list[PostStats]:
        try:
            return [to_gql(d) for d in await info.context["stats"].ranking(limit)]
        except DomainError as exc:
            raise to_graphql_error(info, exc)


@strawberry.type
class Mutation:
    @strawberry.mutation
    async def track(self, info: Info, post_id: int, session_id: str, event: str = "view") -> TrackResult:
        request = info.context["request"]
        try:
            accepted = await info.context["track"].track(
                post_id, session_id, event, ip=client_ip(request), user_agent=request.headers.get("user-agent", ""))
        except DomainError as exc:
            raise to_graphql_error(info, exc)
        return TrackResult(accepted=accepted)


schema = strawberry.Schema(query=Query, mutation=Mutation)
