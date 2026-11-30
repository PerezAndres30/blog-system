"""Landing (portafolio): textos, tecnologías, cursos y certificados, eventos y proyectos.

Lectura: cualquier usuario con sesión. Escritura y publicación: solo rol admin.
Los cambios se guardan sin afectar el sitio; se publican con POST /api/landing/publish.
"""
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from app.dependencies import Access, admin_user, current_user, get_landing_service, reader
from app.models import User
from app.schemas import landing as s
from app.services.landing_service import RESOURCES, LandingService

router = APIRouter(prefix="/api/landing", tags=["landing"])


# ---------- publicación y exportación ----------
@router.get("/status", response_model=s.LandingStatus)
def status(service: LandingService = Depends(get_landing_service), _: User = Depends(current_user)):
    """¿Hay cambios guardados que todavía no están en el sitio público?"""
    return service.status()


@router.post("/publish", response_model=s.LandingStatus, status_code=202)
def publish(service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):
    """Avisa al Builder para regenerar y desplegar la landing con el contenido actual."""
    return service.publish()


@router.get("/content", response_model=s.LandingContent)
def content(service: LandingService = Depends(get_landing_service), _: Access = Depends(reader)):
    """Todo el contenido en la forma exacta de lib/content.ts. Lo consume el Builder (X-API-Key) o un admin (JWT)."""
    return service.export_content()


# ---------- textos de la presentación ----------
@router.get("/profile", response_model=s.Profile)
def get_profile(service: LandingService = Depends(get_landing_service), _: User = Depends(current_user)):
    return service.get_profile()


@router.put("/profile", response_model=s.Profile)
def replace_profile(data: s.Profile, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):
    """Reemplaza todos los textos."""
    return service.replace_profile(data)


@router.patch("/profile", response_model=s.Profile)
def patch_profile(data: s.ProfilePatch, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):
    """Cambia solo los campos enviados (p. ej. {"hero": {"tagline": "Nuevo lema"}}). Las listas (nav, title_lines) se reemplazan completas."""
    return service.patch_profile(data.model_dump(exclude_unset=True))


# ---------- listas ordenables ----------
def _register(key: str, with_kind: bool = False) -> None:
    res = RESOURCES[key]
    In, Out, Patch = res.in_, res.out, res.patch
    base = f"/{key}"

    if with_kind:
        @router.get(base, response_model=list[Out], name=f"list_{key}")
        def list_items(
            kind: Literal["course", "certificate"] | None = Query(default=None, description="Filtra por tipo"),
            service: LandingService = Depends(get_landing_service),
            _: User = Depends(current_user),
        ):
            return service.list_items(key, kind=kind)

        @router.put(base + "/order", response_model=list[Out], name=f"reorder_{key}")
        def reorder(
            data: s.OrderIn,
            kind: Literal["course", "certificate"] | None = Query(default=None, description="Si se indica, ids debe ser la lista de ese tipo"),
            service: LandingService = Depends(get_landing_service),
            _: User = Depends(admin_user),
        ):
            return service.reorder(key, data.ids, kind=kind)
    else:
        @router.get(base, response_model=list[Out], name=f"list_{key}")
        def list_items(service: LandingService = Depends(get_landing_service), _: User = Depends(current_user)):
            return service.list_items(key)

        @router.put(base + "/order", response_model=list[Out], name=f"reorder_{key}")
        def reorder(data: s.OrderIn, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):
            return service.reorder(key, data.ids)

    @router.post(base, response_model=Out, status_code=201, name=f"create_{key}")
    def create_item(data: In, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):  # type: ignore[valid-type]
        return service.create_item(key, data)

    @router.get(base + "/{item_id}", response_model=Out, name=f"get_{key}")
    def get_item(item_id: int, service: LandingService = Depends(get_landing_service), _: User = Depends(current_user)):
        return service.get_item(key, item_id)

    @router.patch(base + "/{item_id}", response_model=Out, name=f"update_{key}")
    def update_item(item_id: int, data: Patch, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):  # type: ignore[valid-type]
        return service.update_item(key, item_id, data.model_dump(exclude_unset=True))

    @router.delete(base + "/{item_id}", status_code=204, name=f"delete_{key}")
    def delete_item(item_id: int, service: LandingService = Depends(get_landing_service), _: User = Depends(admin_user)):
        service.delete_item(key, item_id)
        return Response(status_code=204)


_register("technologies")
_register("credentials", with_kind=True)
_register("events")
_register("projects")
