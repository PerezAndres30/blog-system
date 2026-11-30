from fastapi import APIRouter, Depends

from app.dependencies import get_build_service, require_webhook_secret
from app.schemas.build import BuildQueued, WebhookIn
from app.services.build_service import BuildService

router = APIRouter(tags=["webhook"])


@router.post("/webhook/cms-published", response_model=BuildQueued, status_code=202, dependencies=[Depends(require_webhook_secret)])
def cms_published(data: WebhookIn, service: BuildService = Depends(get_build_service)):
    build = service.enqueue(trigger="webhook", post_id=data.post_id, target=data.target)
    return BuildQueued(build_id=build.id, status=build.status)
