from fastapi import APIRouter, Depends, Header, Query, Response

from app.dependencies import Access, current_user, get_idempotency_service, get_metrics_service, get_post_service, reader
from app.models import User
from app.schemas.post import PostCreate, PostCreated, PostList, PostOut, PostPreview, PostStats, PostUpdate
from app.services.idempotency_service import IdempotencyService
from app.services.metrics_service import MetricsService
from app.services.post_service import PostService

router = APIRouter(prefix="/api/posts", tags=["posts"])


@router.post("", response_model=PostCreated, status_code=201)
def create_post(
    data: PostCreate,
    service: PostService = Depends(get_post_service),
    user: User = Depends(current_user),
    idempotency: IdempotencyService = Depends(get_idempotency_service),
    idempotency_key: str | None = Header(default=None),
):
    def create() -> dict:
        return PostCreated.model_validate(service.create(data, author_id=user.id)).model_dump(mode="json")

    return idempotency.run(f"posts:{user.id}", idempotency_key, data.model_dump(mode="json"), create)


@router.get("", response_model=PostList)
def list_posts(
    status: str | None = None,
    category: str | None = None,
    tag: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    service: PostService = Depends(get_post_service),
    access: Access = Depends(reader),
):
    rows, total = service.list_posts(
        status=status, category=category, tag=tag, page=page, page_size=page_size, only_published=access.is_service
    )
    return PostList(count=total, page=page, page_size=page_size, results=rows)


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int, service: PostService = Depends(get_post_service), access: Access = Depends(reader)):
    return service.get(post_id, only_published=access.is_service)


@router.patch("/{post_id}", response_model=PostOut)
def update_post(
    post_id: int, data: PostUpdate, service: PostService = Depends(get_post_service), _: User = Depends(current_user)
):
    return service.update(post_id, data)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    service.delete(post_id)
    return Response(status_code=204)


@router.post("/{post_id}/publish", response_model=PostOut)
def publish_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    return service.publish(post_id)


@router.post("/{post_id}/unpublish", response_model=PostOut)
def unpublish_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    return service.unpublish(post_id)


@router.post("/{post_id}/archive", response_model=PostOut)
def archive_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    return service.archive(post_id)


@router.post("/{post_id}/restore", response_model=PostOut)
def restore_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    return service.restore(post_id)


@router.get("/{post_id}/preview", response_model=PostPreview)
def preview_post(post_id: int, service: PostService = Depends(get_post_service), _: User = Depends(current_user)):
    return service.preview(post_id)


@router.get("/{post_id}/stats", response_model=PostStats)
def post_stats(
    post_id: int,
    service: PostService = Depends(get_post_service),
    metrics: MetricsService = Depends(get_metrics_service),
    _: User = Depends(current_user),
):
    """Visitas del post (las calcula la API de Métricas). 404 si el post no existe; 503 si Métricas no responde."""
    service.get(post_id, only_published=False)
    return metrics.post_stats(post_id)
