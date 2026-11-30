from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (registra las tablas)
from app.controllers import auth_controller, landing_controller, post_controller, taxonomy_controller
from app.core.config import settings
from app.core.database import Base, engine
from app.core.errors import register_error_handlers


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Para el proyecto escolar basta crear las tablas al arrancar (en producción: migraciones con Alembic).
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="API de Contenido (CMS)", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

app.include_router(auth_controller.router)
app.include_router(post_controller.router)
app.include_router(taxonomy_controller.categories_router)
app.include_router(taxonomy_controller.tags_router)
app.include_router(landing_controller.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
