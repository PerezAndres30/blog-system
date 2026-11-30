"""Contenido de la landing (portafolio). Se publica en un sitio Next.js aparte; el Builder lo descarga de GET /api/landing/content."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.utils import utcnow


class LandingProfile(Base):
    """Una sola fila (id=1): textos de la presentación + marcas de tiempo de cambios y publicación."""

    __tablename__ = "landing_profile"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)  # site, nav, hero, sections (validado con schemas.landing.Profile)
    changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Technology(Base):
    __tablename__ = "landing_technologies"

    id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(60))
    image_url: Mapped[str] = mapped_column(String(500))
    image_width: Mapped[int] = mapped_column(Integer, default=360)
    image_height: Mapped[int] = mapped_column(Integer, default=360)


class Credential(Base):
    """Curso o certificado (kind = 'course' | 'certificate'). En la landing salen juntos en «Certificaciones y cursos»."""

    __tablename__ = "landing_credentials"

    id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, index=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(200))
    issuer: Mapped[str] = mapped_column(String(200))
    year: Mapped[str] = mapped_column(String(20))


class LandingEvent(Base):
    __tablename__ = "landing_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, index=True)
    tag: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str] = mapped_column(String(500))
    image_alt: Mapped[str] = mapped_column(String(300))
    image_width: Mapped[int] = mapped_column(Integer, default=1600)
    image_height: Mapped[int] = mapped_column(Integer, default=1200)


class LandingProject(Base):
    __tablename__ = "landing_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    tech: Mapped[list] = mapped_column(JSON, default=list)
