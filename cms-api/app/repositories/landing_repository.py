from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import LandingProfile


class LandingStateRepository:
    """Fila única con los textos de la presentación y las marcas de tiempo (cambio / publicación)."""

    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, default_data: dict) -> LandingProfile:
        row = self.db.get(LandingProfile, 1)
        if row is None:
            row = LandingProfile(id=1, data=default_data)
            self.db.add(row)
            self.db.commit()
        return row

    def save(self, row: LandingProfile) -> LandingProfile:
        self.db.commit()
        return row


class OrderedRepository:
    """Acceso a datos de una lista ordenable (tecnologías, cursos y certificados, eventos, proyectos)."""

    def __init__(self, db: Session, model: type):
        self.db, self.model = db, model

    def list(self, **filters) -> list:
        q = select(self.model)
        for field, value in filters.items():
            if value is not None:
                q = q.where(getattr(self.model, field) == value)
        return list(self.db.scalars(q.order_by(self.model.position, self.model.id)))

    def get(self, item_id: int):
        return self.db.get(self.model, item_id)

    def find_ci(self, field: str, value: str):
        col = getattr(self.model, field)
        return self.db.scalar(select(self.model).where(func.lower(col) == value.strip().lower()))

    def next_position(self) -> int:
        return (self.db.scalar(select(func.max(self.model.position))) or 0) + 1

    def add(self, row):
        self.db.add(row)
        self.db.commit()
        return row

    def save(self, row=None):
        self.db.commit()
        return row

    def delete(self, row) -> None:
        self.db.delete(row)
        self.db.commit()

    def clear(self) -> None:
        self.db.execute(delete(self.model))
        self.db.commit()
