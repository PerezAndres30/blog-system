from fastapi import APIRouter, Depends, Header

from app.dependencies import get_build_service, get_idempotency_service, require_api_key
from app.schemas.build import BuildOut, BuildQueued, BuildStartIn
from app.services.build_service import BuildService
from app.services.idempotency_service import IdempotencyService

router = APIRouter(prefix="/build", tags=["build"], dependencies=[Depends(require_api_key)])


@router.post("/start", response_model=BuildQueued, status_code=202)
def start_build(
    data: BuildStartIn,
    service: BuildService = Depends(get_build_service),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
    idempotency_key: str | None = Header(default=None),
):
    def start() -> dict:
        build = service.enqueue(trigger=data.trigger, post_id=data.post_id, deploy=data.deploy, target=data.target)
        return BuildQueued(build_id=build.id, status=build.status).model_dump(mode="json")

    return idempotency.run("build:start", idempotency_key, data.model_dump(mode="json"), start)


@router.get("/{build_id}", response_model=BuildOut)
def get_build(build_id: str, service: BuildService = Depends(get_build_service)):
    return service.get(build_id)
