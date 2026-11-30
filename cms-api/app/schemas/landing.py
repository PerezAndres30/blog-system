"""Esquemas de la landing. Las reglas de seguridad importantes: las URL de imagen y los enlaces solo admiten
esquemas seguros (nada de javascript: ni data:), porque el contenido termina incrustado en el sitio público."""
import re
from datetime import datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, create_model

from app.schemas.common import UtcDatetime

_HREF_OK = re.compile(r"^(#[\w\-]*|/(?!/)[^\s]*|https?://[^\s]+|mailto:[^\s]+|tel:[+\d\s\-()]+)$")
_IMG_OK = re.compile(r"^(/(?!/)[^\s]+|https://[^\s]+)$")


def _check_href(v: str) -> str:
    if not _HREF_OK.match(v):
        raise ValueError("enlace inválido: usa #ancla, /ruta, https://…, mailto: o tel:")
    return v


def _check_image(v: str) -> str:
    if not _IMG_OK.match(v) or ".." in v.split("?")[0].split("/"):
        raise ValueError("imagen inválida: usa una ruta local (/img/logo.png) o una URL https://…")
    return v


Href = Annotated[str, Field(min_length=1, max_length=500), AfterValidator(_check_href)]
ImageUrl = Annotated[str, Field(min_length=1, max_length=500), AfterValidator(_check_image)]


def partial(model: type[BaseModel], name: str | None = None) -> type[BaseModel]:
    """Versión del modelo con todos los campos opcionales (para PATCH). La validación estricta se hace
    después de mezclar con lo guardado, así que aquí solo importa el tipo."""
    fields: dict[str, Any] = {}
    for fname, info in model.model_fields.items():
        ann = info.annotation
        if isinstance(ann, type) and issubclass(ann, BaseModel):
            ann = partial(ann)
        fields[fname] = (Optional[ann], None)
    return create_model(name or f"{model.__name__}Patch", **fields)


# ---------- Presentación (textos) ----------
class SiteInfo(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=160, description="Título de la pestaña del navegador")
    description: str = Field(min_length=1, max_length=400, description="Descripción para buscadores")
    whatsapp: Href
    github: Href
    footer: str = Field(min_length=1, max_length=200)


class NavItem(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    href: Href


class HeroInfo(BaseModel):
    greeting: str = Field(min_length=1, max_length=60)
    title_lines: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(min_length=1, max_length=4)
    tagline: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=800)
    cta_label: str = Field(min_length=1, max_length=60)
    cta_href: Href
    logo_alt: str = Field(min_length=1, max_length=120)
    photo_alt: str = Field(min_length=1, max_length=120)


class SectionTitles(BaseModel):
    eyebrow: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=120)


class Sections(BaseModel):
    skills: SectionTitles
    projects: SectionTitles
    events: SectionTitles
    credentials: SectionTitles


class Profile(BaseModel):
    site: SiteInfo
    nav: list[NavItem] = Field(max_length=8)
    hero: HeroInfo
    sections: Sections


ProfilePatch = partial(Profile, "ProfilePatch")


# ---------- Tecnologías ----------
class TechnologyIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    image_url: ImageUrl
    image_width: int = Field(default=360, ge=1, le=4000)
    image_height: int = Field(default=360, ge=1, le=4000)


class TechnologyOut(TechnologyIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int


TechnologyPatch = partial(TechnologyIn, "TechnologyPatch")


# ---------- Cursos y certificados ----------
class CredentialIn(BaseModel):
    kind: Literal["course", "certificate"]
    title: str = Field(min_length=1, max_length=200)
    issuer: str = Field(min_length=1, max_length=200)
    year: str = Field(min_length=1, max_length=20, examples=["2026"])


class CredentialOut(CredentialIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int


CredentialPatch = partial(CredentialIn, "CredentialPatch")


# ---------- Eventos ----------
class EventIn(BaseModel):
    tag: str = Field(min_length=1, max_length=60)
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=800)
    image_url: ImageUrl
    image_alt: str = Field(min_length=1, max_length=300, description="Texto alternativo (accesibilidad)")
    image_width: int = Field(default=1600, ge=1, le=8000)
    image_height: int = Field(default=1200, ge=1, le=8000)


class EventOut(EventIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int


EventPatch = partial(EventIn, "EventPatch")


# ---------- Proyectos ----------
class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=800)
    tech: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=12)


class ProjectOut(ProjectIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    position: int


ProjectPatch = partial(ProjectIn, "ProjectPatch")


# ---------- Orden, estado y exportación ----------
class OrderIn(BaseModel):
    ids: list[int] = Field(min_length=1, description="IDs en el nuevo orden. Debe incluir exactamente los elementos de la lista")


class LandingStatus(BaseModel):
    has_unpublished_changes: bool
    changed_at: UtcDatetime | None
    published_at: UtcDatetime | None


class _Img(BaseModel):
    src: str
    alt: str
    w: int
    h: int


class _Skill(BaseModel):
    name: str
    src: str
    w: int
    h: int


class _Project(BaseModel):
    index: str
    title: str
    description: str
    tech: list[str]


class _Event(BaseModel):
    tag: str
    title: str
    description: str
    image: _Img


class _Cert(BaseModel):
    title: str
    issuer: str
    year: str
    kind: Literal["course", "certificate"]


class _Cta(BaseModel):
    label: str
    href: str


class _Hero(BaseModel):
    greeting: str
    titleLines: list[str]
    tagline: str
    description: str
    cta: _Cta
    logoAlt: str
    photoAlt: str


class _Titles(BaseModel):
    eyebrow: str
    title: str


class LandingContent(BaseModel):
    """Misma forma (nombres incluidos) que los exports de lib/content.ts de la landing."""
    site: SiteInfo
    nav: list[NavItem]
    hero: _Hero
    skillsSection: _Titles
    skills: list[_Skill]
    projectsSection: _Titles
    projects: list[_Project]
    eventsSection: _Titles
    events: list[_Event]
    certsSection: _Titles
    certifications: list[_Cert]
