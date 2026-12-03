import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from app.core import database
from app.core.config import settings
from app.core.rate_limit import traffic_limiter
from app.core.utils import client_ip
from app.graphql.context import get_context
from app.graphql.schema import schema

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = None
    try:
        if app.state.use_default_db:
            client = database.connect()
        await database.ensure_indexes()
        yield
    finally:
        if client:
            client.close()


app = FastAPI(title="API de Métricas (GraphQL)", version="1.0.0", lifespan=lifespan)
app.state.use_default_db = True  # las pruebas lo ponen en False e inyectan una colección falsa


@app.middleware("http")
async def limit_traffic(request: Request, call_next):
    if request.url.path != "/health" and request.method != "OPTIONS" and settings.rate_limit_per_second > 0:
        wait = traffic_limiter.hit(client_ip(request), settings.rate_limit_per_second, 1)
        if wait:
            body = {"data": None, "errors": [{"message": "Demasiadas solicitudes", "extensions": {"code": "TOO_MANY_REQUESTS"}}]}
            return JSONResponse(body, status_code=429, headers={"Retry-After": str(wait)})
    return await call_next(request)


# CORS: solo el dominio del blog puede llamar a la mutation desde un navegador.
# OJO: CORS no es seguridad (cualquiera puede llamar con curl); la defensa real es el límite por IP + validación.
app.add_middleware(CORSMiddleware, allow_origins=settings.blog_origins, allow_credentials=False,
                   allow_methods=["POST", "OPTIONS"], allow_headers=["Content-Type", "X-API-Key"])

app.include_router(
    GraphQLRouter(schema, context_getter=get_context, graphql_ide="graphiql" if settings.graphql_ide else None),
    prefix="/graphql",
)


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
