from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Tag


class TaxonomyRepository:
    """Acceso a datos de un catálogo (categorías o tags)."""

    model: type

    def __init__(self, db: Session):
        self.db = db

    def list_all(self):
        return list(self.db.scalars(select(self.model).order_by(self.model.name)))

    def get_by_slug(self, slug: str):
        return self.db.scalar(select(self.model).where(self.model.slug == slug))

    def get_many(self, ids: list[int]):
        if not ids:
            return []
        return list(self.db.scalars(select(self.model).where(self.model.id.in_(ids))))

    def add(self, item):
        self.db.add(item)
        self.db.commit()
        return item


class CategoryRepository(TaxonomyRepository):
    model = Category


class TagRepository(TaxonomyRepository):
    model = Tag
