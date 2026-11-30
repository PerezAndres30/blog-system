from fastapi import APIRouter, Depends

from app.dependencies import current_user, get_category_service, get_tag_service
from app.models import User
from app.schemas.taxonomy import TaxonomyIn, TaxonomyOut
from app.services.taxonomy_service import TaxonomyService

categories_router = APIRouter(prefix="/api/categories", tags=["categories"])
tags_router = APIRouter(prefix="/api/tags", tags=["tags"])


@categories_router.get("", response_model=list[TaxonomyOut])
def list_categories(service: TaxonomyService = Depends(get_category_service), _: User = Depends(current_user)):
    return service.list_all()


@categories_router.post("", response_model=TaxonomyOut, status_code=201)
def create_category(
    data: TaxonomyIn, service: TaxonomyService = Depends(get_category_service), _: User = Depends(current_user)
):
    return service.create(data)


@tags_router.get("", response_model=list[TaxonomyOut])
def list_tags(service: TaxonomyService = Depends(get_tag_service), _: User = Depends(current_user)):
    return service.list_all()


@tags_router.post("", response_model=TaxonomyOut, status_code=201)
def create_tag(data: TaxonomyIn, service: TaxonomyService = Depends(get_tag_service), _: User = Depends(current_user)):
    return service.create(data)
