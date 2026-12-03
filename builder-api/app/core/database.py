from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings

_kwargs: dict = {}
if settings.database_url.startswith("sqlite"):
    _kwargs["connect_args"] = {"check_same_thread": False}
    if settings.database_url in ("sqlite://", "sqlite:///:memory:"):
        _kwargs["poolclass"] = StaticPool

engine = create_engine(settings.database_url, hide_parameters=True, **_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_columns() -> None:
    """create_all no modifica tablas existentes: si builder.db es anterior a la landing, se le añade `target`."""
    insp = inspect(engine)
    if "builds" in insp.get_table_names() and "target" not in {c["name"] for c in insp.get_columns("builds")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE builds ADD COLUMN target VARCHAR(10) NOT NULL DEFAULT 'blog'"))
