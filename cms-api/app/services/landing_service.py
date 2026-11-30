"""Reglas de la landing: textos de la presentación, listas ordenables, exportación para el Builder y publicación."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.utils import utcnow
from app.models import Credential, LandingEvent, LandingProject, Technology
from app.repositories.landing_repository import LandingStateRepository, OrderedRepository
from app.schemas import landing as s

Notifier = Callable[[str, int | None], None]
SEED_FILE = Path(__file__).resolve().parent.parent / "seed" / "landing_seed.json"


@dataclass(frozen=True)
class Resource:
    key: str
    label: str  # para los mensajes: «Ya existe una tecnología con…»
    model: type
    in_: type[BaseModel]
    out: type[BaseModel]
    patch: type[BaseModel]
    unique_field: str  # la landing usa este campo como key de React: no puede repetirse


RESOURCES: dict[str, Resource] = {
    "technologies": Resource("technologies", "una tecnología", Technology, s.TechnologyIn, s.TechnologyOut, s.TechnologyPatch, "name"),
    "credentials": Resource("credentials", "un curso o certificado", Credential, s.CredentialIn, s.CredentialOut, s.CredentialPatch, "title"),
    "events": Resource("events", "un evento", LandingEvent, s.EventIn, s.EventOut, s.EventPatch, "title"),
    "projects": Resource("projects", "un proyecto", LandingProject, s.ProjectIn, s.ProjectOut, s.ProjectPatch, "title"),
}


def _seed() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def _aware(dt: datetime | None) -> datetime | None:
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def deep_merge(base: dict, patch: dict) -> dict:
    out = dict(base)
    for key, value in patch.items():
        out[key] = deep_merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def _validate(model: type[BaseModel], raw: dict) -> BaseModel:
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        detail = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        raise UnprocessableError(f"Datos inválidos: {detail}") from exc


def _row_dict(row) -> dict:
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


class LandingService:
    def __init__(self, db: Session, notify: Notifier):
        self.db = db
        self.state = LandingStateRepository(db)
        self.repos = {key: OrderedRepository(db, r.model) for key, r in RESOURCES.items()}
        self.notify = notify

    # ---------- estado y publicación ----------
    def _row(self):
        return self.state.get_or_create(_seed()["profile"])

    def _touch(self) -> None:
        row = self._row()
        row.changed_at = utcnow()
        self.state.save(row)

    def status(self) -> s.LandingStatus:
        row = self._row()
        changed, published = _aware(row.changed_at), _aware(row.published_at)
        pending = changed is not None and (published is None or changed > published)
        return s.LandingStatus(has_unpublished_changes=pending, changed_at=changed, published_at=published)

    def publish(self) -> s.LandingStatus:
        """Avisa al Builder para regenerar y desplegar la landing. Los cambios solo salen al público al publicar."""
        row = self._row()
        row.published_at = utcnow()
        self.state.save(row)
        self.notify("landing.updated", None)
        return self.status()

    # ---------- presentación (textos) ----------
    def get_profile(self) -> dict:
        return self._row().data

    def replace_profile(self, data: s.Profile) -> dict:
        row = self._row()
        row.data = data.model_dump()
        self.state.save(row)
        self._touch()
        return row.data

    def patch_profile(self, patch: dict) -> dict:
        row = self._row()
        merged = _validate(s.Profile, deep_merge(row.data, patch)).model_dump()
        row.data = merged  # se reasigna entero para que SQLAlchemy detecte el cambio del JSON
        self.state.save(row)
        self._touch()
        return merged

    # ---------- listas ordenables ----------
    def _repo(self, key: str) -> OrderedRepository:
        return self.repos[key]

    def list_items(self, key: str, **filters) -> list:
        return self._repo(key).list(**filters)

    def get_item(self, key: str, item_id: int):
        row = self._repo(key).get(item_id)
        if row is None:
            raise NotFoundError("Elemento no encontrado")
        return row

    def _ensure_unique(self, key: str, value: str, exclude_id: int | None = None) -> None:
        res = RESOURCES[key]
        other = self._repo(key).find_ci(res.unique_field, value)
        if other is not None and other.id != exclude_id:
            raise ConflictError(f"Ya existe {res.label} con {'el nombre' if res.unique_field == 'name' else 'el título'} '{value}'")

    def create_item(self, key: str, data: BaseModel):
        res, repo = RESOURCES[key], self._repo(key)
        self._ensure_unique(key, getattr(data, res.unique_field))
        row = repo.add(res.model(**data.model_dump(), position=repo.next_position()))
        self._touch()
        return row

    def update_item(self, key: str, item_id: int, patch: dict):
        res, repo = RESOURCES[key], self._repo(key)
        row = self.get_item(key, item_id)
        merged = _validate(res.in_, {**_row_dict(row), **patch})
        self._ensure_unique(key, getattr(merged, res.unique_field), exclude_id=row.id)
        for field, value in merged.model_dump().items():
            setattr(row, field, value)
        repo.save(row)
        self._touch()
        return row

    def delete_item(self, key: str, item_id: int) -> None:
        row = self.get_item(key, item_id)
        self._repo(key).delete(row)
        self._touch()

    def reorder(self, key: str, ids: list[int], **filters) -> list:
        repo = self._repo(key)
        rows = repo.list(**filters)
        by_id = {r.id: r for r in rows}
        if len(set(ids)) != len(ids) or set(ids) != set(by_id):
            raise UnprocessableError("ids debe incluir exactamente los elementos de la lista, sin repetir")
        # se reutilizan las posiciones que ya ocupaban: así no se alteran los elementos que no están en este filtro
        for position, item_id in zip(sorted(r.position for r in rows), ids):
            by_id[item_id].position = position
        repo.save()
        self._touch()
        return repo.list(**filters)

    # ---------- exportación para el Builder ----------
    def export_content(self) -> s.LandingContent:
        p = _validate(s.Profile, self._row().data)
        h, sec = p.hero, p.sections
        return s.LandingContent(
            site=p.site,
            nav=p.nav,
            hero=dict(greeting=h.greeting, titleLines=h.title_lines, tagline=h.tagline, description=h.description,
                      cta=dict(label=h.cta_label, href=h.cta_href), logoAlt=h.logo_alt, photoAlt=h.photo_alt),
            skillsSection=sec.skills.model_dump(),
            skills=[dict(name=t.name, src=t.image_url, w=t.image_width, h=t.image_height) for t in self.list_items("technologies")],
            projectsSection=sec.projects.model_dump(),
            projects=[dict(index=f"{i:02d}", title=x.title, description=x.description, tech=list(x.tech or []))
                      for i, x in enumerate(self.list_items("projects"), start=1)],
            eventsSection=sec.events.model_dump(),
            events=[dict(tag=e.tag, title=e.title, description=e.description,
                         image=dict(src=e.image_url, alt=e.image_alt, w=e.image_width, h=e.image_height))
                    for e in self.list_items("events")],
            certsSection=sec.credentials.model_dump(),
            certifications=[dict(title=c.title, issuer=c.issuer, year=c.year, kind=c.kind) for c in self.list_items("credentials")],
        )

    # ---------- datos de partida ----------
    def seed(self, force: bool = False) -> dict[str, Any]:
        """Carga el contenido actual de la landing (app/seed/landing_seed.json). Sin force, no pisa datos existentes."""
        has_data = any(self._repo(k).list() for k in RESOURCES)
        if has_data and not force:
            raise ConflictError("La landing ya tiene contenido; usa force=True para reemplazarlo")
        seed = _seed()
        row = self._row()
        row.data = _validate(s.Profile, seed["profile"]).model_dump()
        self.state.save(row)
        counts = {}
        for key, res in RESOURCES.items():
            self._repo(key).clear()
            for position, raw in enumerate(seed[key], start=1):
                self.db.add(res.model(**res.in_.model_validate(raw).model_dump(), position=position))
            self.db.commit()
            counts[key] = len(seed[key])
        # Los datos de partida reflejan lo que ya está en la landing: no cuentan como «cambios sin publicar»
        row.changed_at = row.published_at = utcnow()
        self.state.save(row)
        return counts
