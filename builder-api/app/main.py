from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import models  # noqa: F401
from app.controllers import build_controller, webhook_controller
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine, ensure_columns
from app.core.errors import error_body, register_error_handlers
from app.core.rate_limit import client_ip, traffic_limiter
from app.core.utils import utcnow
from app.repositories.build_repository import BuildRepository
from app.services.pipeline_service import make_pipeline
from app.worker import BuildWorker


def _process(build_id: str) -> None:
    with SessionLocal() as db:
        make_pipeline(db).run(build_id)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    ensure_columns()
    worker = BuildWorker(_process, inline=settings.worker_mode == "inline")
    app.state.worker = worker

    # Recuperación tras un reinicio: lo que quedó a medias falla; lo que seguía en cola se vuelve a encolar.
    with SessionLocal() as db:
        repo = BuildRepository(db)
        for build in repo.list_by_status("building", "deploying"):
            build.status, build.error, build.finished_at = "failed", "Interrumpido por un reinicio del servicio", utcnow()
            repo.save(build)
        waiting = [b.id for b in repo.list_by_status("queued")]
    worker.start()
    for build_id in waiting:
        worker.enqueue(build_id)
    yield
    worker.stop()


app = FastAPI(title="API de Orquestación (Builder)", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def limit_traffic(request: Request, call_next):
    if request.url.path != "/health" and request.method != "OPTIONS":
        wait = traffic_limiter.hit(client_ip(request), settings.rate_limit_per_second, 1)
        if wait:
            return JSONResponse(error_body(429, "Demasiadas solicitudes"), status_code=429, headers={"Retry-After": str(wait)})
    return await call_next(request)
register_error_handlers(app)
app.include_router(webhook_controller.router)
app.include_router(build_controller.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
