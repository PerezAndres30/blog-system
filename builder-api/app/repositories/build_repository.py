from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Build

ACTIVE = ("building", "deploying")


class BuildRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, build_id: str) -> Build | None:
        return self.db.get(Build, build_id)

    def next_id(self, day: datetime) -> str:
        prefix = f"b_{day:%Y%m%d}_"
        count = self.db.scalar(select(func.count()).select_from(Build).where(Build.id.like(prefix + "%"))) or 0
        return f"{prefix}{count + 1:03d}"

    def find_queued(self, target: str = "blog") -> Build | None:
        return self.db.scalar(select(Build).where(Build.status == "queued", Build.target == target).order_by(Build.created_at).limit(1))

    def list_by_status(self, *statuses: str) -> list[Build]:
        return list(self.db.scalars(select(Build).where(Build.status.in_(statuses)).order_by(Build.created_at)))

    def add(self, build: Build) -> Build:
        self.db.add(build)
        self.db.commit()
        return build

    def save(self, build: Build) -> Build:
        self.db.commit()
        return build
