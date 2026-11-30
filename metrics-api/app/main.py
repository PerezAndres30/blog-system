import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

from app.core import database
from app.core.config import settings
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
